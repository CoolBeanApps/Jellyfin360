// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "UpdateFiles.h"
#include <cerrno>
#include <climits>
#include <stdexcept>
#ifdef _XBOX
#include <xtl.h>
#else
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#endif
namespace JF360 { namespace Update {
namespace {
void Require(bool b,const char* text){if(!b)throw std::runtime_error(text);}
class Handle {
  Handle(const Handle&);Handle& operator=(const Handle&);
public:FILE* f;explicit Handle(FILE* p):f(p){}~Handle(){if(f)std::fclose(f);}
};
}
Hash::Hash(){mbedtls_sha256_init(&context);Require(mbedtls_sha256_starts_ret(&context,0)==0,"Could not start checksum verification.");}
Hash::~Hash(){mbedtls_sha256_free(&context);}
void Hash::Add(const void* p,size_t n){Require(mbedtls_sha256_update_ret(&context,(const unsigned char*)p,n)==0,"Checksum verification failed.");}
std::string Hash::Finish(){unsigned char bytes[32];Require(mbedtls_sha256_finish_ret(&context,bytes)==0,"Checksum verification failed.");const char* hex="0123456789abcdef";std::string r;for(int n=0;n<32;++n){r+=hex[bytes[n]>>4];r+=hex[bytes[n]&15];}return r;}
std::string Store::Full(const std::string& rel) const {
 Require(!rel.empty()&&rel[0]!='/'&&rel.find_first_of("\\:\r\n") ==std::string::npos,"Invalid installer storage path.");
 size_t at=0;while(at<rel.size()){size_t e=rel.find('/',at);std::string part=rel.substr(at,e-at);Require(!part.empty()&&part!="."&&part!="..","Invalid installer storage path.");if(part.size()>42)throw std::runtime_error("Update filename exceeds the Xbox storage limit: "+part);if(e==std::string::npos)break;at=e+1;}
 std::string out=root;if(!out.empty()&&out[out.size()-1]!='/'&&out[out.size()-1]!='\\')out+='/';out+=rel;
#ifdef _XBOX
 for(size_t n=0;n<out.size();++n)if(out[n]=='/')out[n]='\\';
#else
 // Update archives cannot escape through a pre-existing host symlink either.
 std::string current=root;at=0;while(at<rel.size()){size_t e=rel.find('/',at);current+='/'+rel.substr(at,e-at);struct stat st;if(lstat(current.c_str(),&st)==0)Require(!S_ISLNK(st.st_mode),"Installer storage contains a symbolic link.");if(e==std::string::npos)break;at=e+1;}
#endif
 Require(out.size()<250,"The application folder path is too long for the updater.");return out;
}
bool Store::Exists(const std::string& p) const {
#ifdef _XBOX
 DWORD a=GetFileAttributesA(Full(p).c_str());return a!=((DWORD)0xffffffff)&&!(a&FILE_ATTRIBUTE_DIRECTORY);
#else
 struct stat s;return stat(Full(p).c_str(),&s)==0&&S_ISREG(s.st_mode);
#endif
}
unsigned Store::Size(const std::string& p) const {
 Handle h(std::fopen(Full(p).c_str(),"rb"));Require(h.f!=NULL,"Could not open an update file.");Require(std::fseek(h.f,0,SEEK_END)==0,"Could not measure an update file.");long n=std::ftell(h.f);Require(n>=0&&(unsigned long)n<=MAX_UNPACKED,"Update file exceeds the size limit.");return (unsigned)n;
}
unsigned long long Store::FreeSpace() const {
#ifdef _XBOX
 ULARGE_INTEGER available,total,freeBytes;Require(GetDiskFreeSpaceExA(root.c_str(),&available,&total,&freeBytes)!=0,"Could not check available storage.");return available.QuadPart;
#else
 struct statvfs s;Require(statvfs(root.c_str(),&s)==0,"Could not check available storage.");return (unsigned long long)s.f_bavail*s.f_frsize;
#endif
}
void Store::Parents(const std::string& path){size_t slash=0;while((slash=path.find('/',slash))!=std::string::npos){std::string dir=Full(path.substr(0,slash));
#ifdef _XBOX
 if(!CreateDirectoryA(dir.c_str(),NULL)){DWORD a=GetFileAttributesA(dir.c_str());Require(a!=((DWORD)0xffffffff)&&(a&FILE_ATTRIBUTE_DIRECTORY),"Could not create an update folder.");}
#else
 Require(mkdir(dir.c_str(),0700)==0||errno==EEXIST,"Could not create an update folder.");
#endif
 ++slash;}}
void Store::Remove(const std::string& path){if(!Exists(path))return;
#ifdef _XBOX
 Require(DeleteFileA(Full(path).c_str())!=0,"Could not remove an old update file.");
#else
 Require(std::remove(Full(path).c_str())==0,"Could not remove an old update file.");
#endif
 Event("remove",path);}
void Store::Rename(const std::string& from,const std::string& to){Require(!Exists(to),"Installer destination already exists.");Parents(to);
#ifdef _XBOX
 Require(MoveFileExA(Full(from).c_str(),Full(to).c_str(),0)!=0,"Could not move an update file.");
#else
 Require(std::rename(Full(from).c_str(),Full(to).c_str())==0,"Could not move an update file.");
#endif
 Event("rename",from+" -> "+to);}
void Store::Copy(const std::string& from,const std::string& to,unsigned limit){Require(Size(from)<=limit,"Update file is too large.");Parents(to);Handle in(std::fopen(Full(from).c_str(),"rb")),out(std::fopen(Full(to).c_str(),"wb"));Require(in.f&&out.f,"Could not copy an update file.");char b[32768];unsigned total=0;for(;;){size_t n=std::fread(b,1,sizeof(b),in.f);if(!n)break;Require(n<=limit&&total<=limit-n,"Update file is too large.");total+=(unsigned)n;Require(std::fwrite(b,1,n,out.f)==n,"Not enough storage to copy the update.");}Require(!std::ferror(in.f)&&std::fflush(out.f)==0,"Could not finish writing an update file.");int closed=std::fclose(out.f);out.f=NULL;Require(closed==0,"Could not close an update file.");Event("copy",to);}
std::string Store::Read(const std::string& path,unsigned limit) const {Require(Size(path)<=limit,"Update metadata exceeds the size limit.");Handle h(std::fopen(Full(path).c_str(),"rb"));Require(h.f!=NULL,"Could not open update metadata.");std::string s;char b[8192];for(;;){size_t n=std::fread(b,1,sizeof(b),h.f);if(!n)break;Require(n<=limit&&s.size()<=limit-n,"Update metadata exceeds the size limit.");s.append(b,n);}Require(!std::ferror(h.f),"Could not read update metadata.");return s;}
void Store::Write(const std::string& path,const std::string& data){Parents(path);Handle h(std::fopen(Full(path).c_str(),"wb"));Require(h.f!=NULL,"Could not write update metadata.");Require(std::fwrite(data.data(),1,data.size(),h.f)==data.size()&&std::fflush(h.f)==0,"Could not finish writing update metadata.");int closed=std::fclose(h.f);h.f=NULL;Require(closed==0,"Could not close update metadata.");Event("write",path);}
void Store::Atomic(const std::string& path,const std::string& data){Write(path+".tmp",data);Remove(path+".bak");if(Exists(path))Rename(path,path+".bak");try{Rename(path+".tmp",path);}catch(const std::exception&){if(!Exists(path)&&Exists(path+".bak"))Rename(path+".bak",path);throw;}}
std::string Store::Checksum(const std::string& path,Progress* progress,const std::string& status,unsigned base,unsigned total) const {
 Handle h(std::fopen(Full(path).c_str(),"rb"));Require(h.f!=NULL,"Could not open a file for verification.");Hash hash;std::vector<unsigned char> buffer(65536);unsigned read=0,size=Size(path);if(!total)total=size;
 do{size_t n=std::fread(&buffer[0],1,buffer.size(),h.f);if(n){hash.Add(&buffer[0],n);read+=(unsigned)n;}
  if(progress){std::ostringstream label;label<<status<<"  "<<read/1024<<" / "<<size/1024<<" KB";Require(progress->Report(label.str(),base+read,total),"Update cancelled.");}
  if(!n)break;
 }while(true);
 Require(!std::ferror(h.f)&&read==size,"Could not read a file for verification.");return hash.Finish();
}
bool Store::Matches(const std::string& p,const File& f,Progress* progress,const std::string& status,unsigned base,unsigned total) const {return Exists(p)&&Size(p)==f.size&&Checksum(p,progress,status,base,total)==f.sha256;}
Settings LoadSettings(Store& s){const char* names[]={"jellyfin360-updates.json","jellyfin360-updates.json.bak"};for(int n=0;n<2;++n){try{if(s.Exists(names[n]))return Settings::Parse(s.Read(names[n],4096));}catch(const std::exception&){}}return Settings();}
void SaveSettings(Store& s,const Settings& settings){
 const std::string name="jellyfin360-updates.json";bool valid=false;
 try{if(s.Exists(name)){Settings::Parse(s.Read(name,4096));valid=true;}}catch(const std::exception&){}
 if(!valid&&s.Exists(name+".bak")){bool backup=false;try{Settings::Parse(s.Read(name+".bak",4096));backup=true;}catch(const std::exception&){}if(backup){s.Copy(name+".bak",name+".recover",4096);s.Remove(name);s.Rename(name+".recover",name);}}
 s.Atomic(name,settings.Dump());
}
} }
