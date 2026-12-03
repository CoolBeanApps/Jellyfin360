// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "UpdatePackage.h"
#include <algorithm>
#include <cstring>
#include <set>
#include <stdexcept>
#include <zlib.h>
namespace JF360 { namespace Update {
namespace {
void Need(bool b,const char* text){if(!b)throw std::runtime_error(text);}
unsigned L16(const unsigned char* p){return p[0]|(unsigned)p[1]<<8;}
unsigned L32(const unsigned char* p){return L16(p)|L16(p+2)<<16;}
unsigned B32(const unsigned char* p){return (unsigned)p[0]<<24|(unsigned)p[1]<<16|(unsigned)p[2]<<8|p[3];}
struct Handle {FILE* f;explicit Handle(FILE* p):f(p){}~Handle(){if(f)std::fclose(f);}};
void Read(FILE* f,void* p,size_t n){Need(std::fread(p,1,n,f)==n,"Update archive is truncated.");}
void Seek(FILE* f,unsigned n){Need(std::fseek(f,(long)n,SEEK_SET)==0,"Cannot seek in the update archive.");}
struct Entry {std::string name;unsigned flags,method,crc,packed,size,local,begin,end;};
struct Interval {unsigned begin,end;bool operator<(const Interval& b) const{return begin<b.begin;}};
std::map<std::string,Entry> Catalog(FILE* f,const Manifest& m) {
 const unsigned tailSize=std::min(m.packageSize,65557U);std::vector<unsigned char> tail(tailSize);Seek(f,m.packageSize-tailSize);Read(f,&tail[0],tail.size());
 int found=-1;for(int n=(int)tail.size()-22;n>=0;--n)if(L32(&tail[n])==0x06054b50 && (unsigned)n+22+L16(&tail[n+20])==tail.size()){found=n;break;}
 Need(found>=0,"Update archive has no valid ZIP directory.");const unsigned char* end=&tail[found];
 Need(L16(end+4)==0&&L16(end+6)==0&&L16(end+8)==L16(end+10),"Split update archives are unsupported.");
 const unsigned count=L16(end+10),length=L32(end+12),start=L32(end+16),eocd=m.packageSize-tailSize+found;
 Need(count==m.files.size()&&count<=MAX_FILES&&start<=eocd&&length==eocd-start,"Update archive file count or directory bounds are invalid.");
 std::map<std::string,File> wanted;for(size_t n=0;n<m.files.size();++n)wanted[m.files[n].path]=m.files[n];
 std::map<std::string,Entry> result;std::set<std::string> seen;Seek(f,start);unsigned used=0;
 for(unsigned i=0;i<count;++i){unsigned char h[46];Need(length-used>=46,"Invalid update directory entry.");Read(f,h,sizeof(h));Need(L32(h)==0x02014b50,"Invalid ZIP directory signature.");Entry e;e.flags=L16(h+8);e.method=L16(h+10);e.crc=L32(h+16);e.packed=L32(h+20);e.size=L32(h+24);e.local=L32(h+42);
  unsigned names=L16(h+28),extra=L16(h+30),comment=L16(h+32);Need(names>0&&names<=240&&extra<=8192&&comment<=4096&&46+names+extra+comment<=length-used,"Update archive entry is oversized.");
  std::vector<char> name(names);Read(f,&name[0],names);e.name.assign(&name[0],names);Need(e.name.find('\0')==std::string::npos,"Invalid update filename.");
  Need(!(e.flags&~(8U|2048U|2U|4U)) && (e.method==0||e.method==8),"Encrypted or unsupported update compression.");
  Need(L16(h+34)==0 && ((L32(h+38)>>16)&0170000)!=0120000,"Update archive contains a link or another disk.");
  const std::string prefix="Jellyfin360-Direct/";Need(e.name.compare(0,prefix.size(),prefix)==0,"Update archive has the wrong application root.");e.name.erase(0,prefix.size());
  Need(SafeManagedPath(e.name)&&seen.insert(Lower(e.name)).second,"Update archive contains unsafe or duplicate paths.");std::map<std::string,File>::const_iterator w=wanted.find(e.name);Need(w!=wanted.end()&&w->second.size==e.size,"Update archive disagrees with its file manifest.");
  if(extra+comment)Need(std::fseek(f,(long)(extra+comment),SEEK_CUR)==0,"Invalid update directory entry.");used+=46+names+extra+comment;result[e.name]=e;
 }
 Need(used==length,"Unexpected data in the update directory.");std::vector<Interval> intervals;
 for(std::map<std::string,Entry>::iterator i=result.begin();i!=result.end();++i){Entry& e=i->second;Need(e.local<start&&start-e.local>=30,"Invalid local update entry.");Seek(f,e.local);unsigned char h[30];Read(f,h,sizeof(h));Need(L32(h)==0x04034b50&&L16(h+6)==e.flags&&L16(h+8)==e.method,"ZIP local entry does not match its directory.");unsigned names=L16(h+26),extra=L16(h+28);Need(names>0&&names<=240&&extra<=8192&&30+names+extra<=start-e.local,"Invalid update entry bounds.");std::vector<char> name(names);Read(f,&name[0],names);Need(std::string(&name[0],names)=="Jellyfin360-Direct/"+e.name,"ZIP local filename does not match.");e.begin=e.local+30+names+extra;Need(e.packed<=start-e.begin,"Compressed update file exceeds archive bounds.");e.end=e.begin+e.packed;
  if(!(e.flags&8))Need(L32(h+14)==e.crc&&L32(h+18)==e.packed&&L32(h+22)==e.size,"ZIP local sizes or checksum do not match.");
  else{Need(start-e.end>=12,"Missing ZIP data descriptor.");Seek(f,e.end);unsigned char d[16];Read(f,d,12);unsigned skip=L32(d)==0x08074b50?4:0;if(skip){Need(start-e.end>=16,"Truncated ZIP data descriptor.");Read(f,d+12,4);}Need(L32(d+skip)==e.crc&&L32(d+skip+4)==e.packed&&L32(d+skip+8)==e.size,"ZIP data descriptor does not match.");e.end+=12+skip;}
  Interval interval={e.local,e.end};intervals.push_back(interval);
 }
 std::sort(intervals.begin(),intervals.end());for(size_t n=1;n<intervals.size();++n)Need(intervals[n-1].end<=intervals[n].begin,"Update archive entries overlap.");return result;
}
struct Inflater {z_stream stream;bool initialized;Inflater():initialized(false){std::memset(&stream,0,sizeof(stream));}~Inflater(){if(initialized)inflateEnd(&stream);}};
void Extract(Store& s,FILE* archive,const Entry& e,const File& expected,Progress& progress,unsigned base,unsigned total) {
 const std::string temp=StagingTemporaryPath(expected),final="jf360-update/stage/"+e.name;Need(progress.Report("Verifying "+e.name,base,total),"Update cancelled.");s.Parents(temp);Handle out(std::fopen(s.Full(temp).c_str(),"wb"));Need(out.f!=NULL,("Cannot create staged update file: "+temp).c_str());Hash hash;unsigned crc=(unsigned)crc32(0L,Z_NULL,0),produced=0,remaining=e.packed;unsigned char input[32768],output[32768];Seek(archive,e.begin);Inflater z;if(e.method==8){Need(inflateInit2(&z.stream,-MAX_WBITS)==Z_OK,"Cannot initialize update decompression.");z.initialized=true;}
 bool ended=false;
 while(remaining || (e.method==8&&!ended)){
  unsigned n=std::min(remaining,(unsigned)sizeof(input));if(n){Read(archive,input,n);remaining-=n;}
  z.stream.next_in=input;z.stream.avail_in=n;
  do {unsigned written=0;
   if(e.method==0)written=n;
   else{z.stream.next_out=output;z.stream.avail_out=sizeof(output);int code=inflate(&z.stream,Z_NO_FLUSH);Need(code==Z_OK||code==Z_STREAM_END,"Update file cannot be decompressed.");written=sizeof(output)-z.stream.avail_out;if(code==Z_STREAM_END){ended=true;Need(remaining==0&&z.stream.avail_in==0,"Unexpected data after compressed update file.");}else Need(n||written,"Update compressed stream is incomplete.");}
   Need(written<=e.size-produced,"Update expands beyond its declared size.");const unsigned char* bytes=e.method==0?input:output;hash.Add(bytes,written);crc=(unsigned)crc32(crc,bytes,written);Need(std::fwrite(bytes,1,written,out.f)==written,"Not enough storage to unpack the update.");produced+=written;
   Need(progress.Report("Verifying "+e.name,base+produced,total),"Update cancelled.");
   if(e.method==0||ended)break;
  }while(z.stream.avail_in||z.stream.avail_out==0);
  if(e.method==0&&remaining==0)break;
 }
 Need(produced==e.size&&crc==e.crc&&hash.Finish()==expected.sha256,"An update file failed checksum verification.");Need(std::fflush(out.f)==0,"Could not finish a staged update file.");int closed=std::fclose(out.f);out.f=NULL;Need(closed==0,"Could not close a staged update file.");s.Event("stage",temp);s.Remove(final);s.Rename(temp,final);
}
void ValidateXex(Store& s,const std::string& path) {
 Handle f(std::fopen(s.Full(path).c_str(),"rb"));Need(f.f!=NULL,"Staged executable is missing.");unsigned char h[24];Read(f.f,h,24);Need(std::memcmp(h,"XEX2",4)==0,"Update is not an Xbox executable.");unsigned payload=B32(h+8),count=B32(h+20);Need(count<=256&&payload>24+count*8&&s.Size(path)>1024&&payload<=s.Size(path)-1024,"Invalid Xbox executable header.");unsigned format=0,flags=0,execution=0;
 for(unsigned n=0;n<count;++n){unsigned char p[8];Read(f.f,p,8);unsigned key=B32(p),value=B32(p+4);if(key==0x3ff)format=value;if(key==0x30000)flags=value;if(key==0x40006)execution=value;}
 Need((flags&0x41)==0x41&&format&&format<=payload-8&&execution&&execution<=payload-24,"Xbox executable is missing required launch metadata.");Seek(f.f,format);unsigned char fmt[8];Read(f.f,fmt,8);Need(fmt[4]==0&&fmt[5]==0&&fmt[6]==0&&(fmt[7]==0||fmt[7]==1),"Update executable is not the supported homebrew format.");Seek(f.f,execution+12);unsigned char title[4];Read(f.f,title,4);Need(B32(title)==0x4a463336,"Update executable belongs to a different application.");Seek(f.f,payload);unsigned char image[1024];Read(f.f,image,sizeof(image));Need(image[0]=='M'&&image[1]=='Z',"Update contains no plaintext executable image.");unsigned pe=L32(image+60);Need(pe<=sizeof(image)-26&&std::memcmp(image+pe,"PE\0\0",4)==0&&L16(image+pe+4)==0x1f2,"Update executable is not Xbox 360 PowerPC code.");
}
}
void ValidateExecutable(Store& s,const std::string& path){ValidateXex(s,path);}
std::string StagingTemporaryPath(const File& f){
 size_t slash=f.path.rfind('/');size_t name=slash==std::string::npos?f.path.size():f.path.size()-slash-1;
 if(name+5<=42)return "jf360-update/stage/"+f.path+".part";
 // Dedicated directory avoids colliding with another manifest file's final path.
 return "jf360-update/partial/"+f.sha256.substr(0,32)+".part";
}
void StagePackage(Store& s,const Manifest& m,Progress& p) {
 Need(s.Size("jf360-update/package.zip")==m.packageSize&&s.Checksum("jf360-update/package.zip",&p,"Checking downloaded archive")==m.packageSha256,"Downloaded update failed SHA-256 verification.");Need(s.FreeSpace()>=(unsigned long long)m.unpackedSize+16U*1024*1024,"Not enough free storage to unpack the update.");Handle archive(std::fopen(s.Full("jf360-update/package.zip").c_str(),"rb"));Need(archive.f!=NULL,"Downloaded update is missing.");std::map<std::string,Entry> entries=Catalog(archive.f,m);unsigned done=0;
 for(size_t n=0;n<m.files.size();++n){Extract(s,archive.f,entries.find(m.files[n].path)->second,m.files[n],p,done,m.unpackedSize);done+=m.files[n].size;}
 ValidateStaged(s,m,p);
}
void ValidateStaged(Store& s,const Manifest& m,Progress& p) {
 unsigned done=0;for(size_t n=0;n<m.files.size();++n){const File& f=m.files[n];std::string path="jf360-update/stage/"+f.path;Need(s.Matches(path,f,&p,"Checking "+f.path,done,m.unpackedSize),"Staged update file failed verification.");done+=f.size;if((f.path.size()>4&&f.path.substr(f.path.size()-4)==".xex")||f.path=="system/jf360-installer.bin")ValidateXex(s,path);}
 Json info=Json::Parse(s.Read("jf360-update/stage/release-info.json",4096));Need(info["product"].Text()==PRODUCT&&info["version"].Text()==m.version&&info["channel"].Text()==ChannelId(m.channel)&&info["updater_format"].Text()=="1","Compiled package does not match the selected release.");
}
void ClearStaged(Store& s,const Manifest& m){for(size_t n=0;n<m.files.size();++n){const std::string p="jf360-update/stage/"+m.files[n].path;s.Remove(StagingTemporaryPath(m.files[n]));s.Remove(p);}}
} }
