// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "Diagnostics.h"
#include "Version.h"
#include <cctype>
#include <stdexcept>
#include <sstream>
namespace JF360 {
namespace {
const unsigned LOG_LIMIT=512*1024;
std::string Fold(const std::string& s){std::string out=s;for(size_t n=0;n<out.size();++n)out[n]=(char)std::tolower((unsigned char)out[n]);return out;}
bool Boundary(char c){return !std::isalnum((unsigned char)c)&&c!='_'&&c!='-';}
std::string Tail(Update::Store& store,const std::string& name){
  FILE* f=std::fopen(store.Full(name).c_str(),"rb");if(!f)throw std::runtime_error("Could not read a diagnostic file.");
  if(std::fseek(f,0,SEEK_END)){std::fclose(f);throw std::runtime_error("Could not read the diagnostic log size.");}
  long size=std::ftell(f);if(size<0){std::fclose(f);throw std::runtime_error("Could not measure the diagnostic log.");}
  long begin=size>(long)LOG_LIMIT?size-LOG_LIMIT:0;
  if(std::fseek(f,begin,SEEK_SET)){std::fclose(f);throw std::runtime_error("Could not read recent diagnostics.");}
  std::string data;char block[8192];size_t bytes;
  unsigned remaining=(unsigned)(size-begin);
  while(remaining){size_t request=remaining<sizeof(block)?remaining:sizeof(block);bytes=std::fread(block,1,request,f);if(!bytes)break;data.append(block,bytes);remaining-=(unsigned)bytes;}
  bool failed=std::ferror(f)!=0;std::fclose(f);if(failed)throw std::runtime_error("A diagnostic file could not be read.");
  if(begin){size_t line=data.find('\n');data=line==std::string::npos?"":data.substr(line+1);data="[Recent log excerpt; older entries omitted.]\n"+data;}
  return SanitizeDiagnostics(data);
}
void WriteNew(Update::Store& out,const std::string& path,const std::string& text,DiagnosticResult& result){
  if(out.Exists(path))throw std::runtime_error("That report folder already contains files. Choose another folder.");
  out.Write(path,text);if(out.Size(path)!=text.size())throw std::runtime_error("The storage device did not save the complete report.");
  ++result.files;result.bytes+=(unsigned)text.size();
}
}
bool DiagnosticDriveAllowed(const std::string& root){std::string name=Fold(root);while(!name.empty()&&(name[name.size()-1]=='/'||name[name.size()-1]=='\\'))name.resize(name.size()-1);const char* allowed[]={"usb0:","usb1:","usb2:","usbmu0:","usbmu1:","usbmu2:","hdd1:","memunit0:","memunit1:","onboardmu:"};for(unsigned n=0;n<sizeof(allowed)/sizeof(allowed[0]);++n)if(name==allowed[n])return true;return false;}
std::string SanitizeDiagnostics(const std::string& input){
  std::string text=input;
  const char* keys[]={"authorization","x-emby-token","x-mediabrowser-token","access_token","accesstoken","api_key","apikey","password","pairing","token","pw"};
  for(unsigned n=0;n<sizeof(keys)/sizeof(keys[0]);++n){
    std::string key=keys[n], lower=Fold(text);size_t at=0;
    while((at=lower.find(key,at))!=std::string::npos){
      size_t end=at+key.size();if((at&&!Boundary(text[at-1]))||(end<text.size()&&!Boundary(text[end]))){at=end;continue;}
      size_t p=end;if(p<text.size()&&(text[p]=='"'||text[p]=='\''))++p;
      while(p<text.size()&&std::isspace((unsigned char)text[p]))++p;
      if(p==text.size()||(text[p]!='='&&text[p]!=':')){at=end;continue;}
      ++p;while(p<text.size()&&std::isspace((unsigned char)text[p]))++p;
      size_t stop=p;
      if(key=="authorization"||key=="x-emby-token"||key=="x-mediabrowser-token"){
        stop=text.find_first_of("\r\n",p);if(stop==std::string::npos)stop=text.size();
      }else if(p<text.size()&&(text[p]=='"'||text[p]=='\'')){
        char quote=text[p++];stop=p;while(stop<text.size()){if(text[stop]=='\\'&&stop+1<text.size()){stop+=2;continue;}if(text[stop]==quote)break;++stop;}
      }else{while(stop<text.size()&&text.find_first_of("& \t\r\n,;\"'<>}",stop)!=stop)++stop;}
      text.replace(p,stop-p,"[redacted]");lower.replace(p,stop-p,"[redacted]");at=p+10;
    }
  }
  size_t at=0;std::string lower=Fold(text);
  while(at<text.size()){
    size_t a=lower.find("http://",at),b=lower.find("https://",at);
    if(a==std::string::npos||b<a)a=b;if(a==std::string::npos)break;
    size_t host=a+(lower.compare(a,8,"https://")==0?8:7),end=text.find_first_of("/?# \t\r\n\"'<>)]",host);
    if(end==std::string::npos)end=text.size();text.replace(host,end-host,"[server]");lower.replace(host,end-host,"[server]");at=host+8;
  }
  // Remove binary/control data and bound pathological single-line messages.
  std::string out;unsigned column=0;
  for(size_t n=0;n<text.size();++n){unsigned char c=(unsigned char)text[n];if(c=='\n'){out+='\n';column=0;}else if(c=='\r'){}else if((c=='\t'||c>=32)&&column++<8192)out+=(char)c;}
  return out;
}
void BeginDiagnosticSession(Update::Store& store){
  if(store.Exists("jellyfin360-session.txt"))store.Write("jellyfin360-last-session.txt",SanitizeDiagnostics(store.Read("jellyfin360-session.txt",4096)));
  store.Write("jellyfin360-session.txt","State: running\nVersion: " JF360_VERSION "\nChannel: " JF360_BUILD_CHANNEL "\nA prior running state means an unclean exit, power-off, or freeze; it does not prove a crash.\n");
}
void EndDiagnosticSession(Update::Store& store){store.Write("jellyfin360-session.txt","State: closed normally\nVersion: " JF360_VERSION "\nChannel: " JF360_BUILD_CHANNEL "\n");}
DiagnosticResult ExportDiagnostics(Update::Store& source,Update::Store& destination,const std::string& folder,const std::string& summary,Update::Progress& progress){
  if(folder.compare(0,20,"Jellyfin360-Reports-")||folder.size()>41||folder.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")!=std::string::npos)
    throw std::runtime_error("Invalid diagnostic report folder name.");
  const char* names[]={"jellyfin360.log","jellyfin360.previous.log","jellyfin360-update.log","jellyfin360-crash.log","jellyfin360-session.txt","jellyfin360-last-session.txt","xbmc.log","xbmc.old.log","build.json","VERIFICATION.json"};
  const unsigned total=sizeof(names)/sizeof(names[0]);
  if(destination.FreeSpace()<(total*LOG_LIMIT+65536ULL))throw std::runtime_error("The selected device needs at least 6 MB of free space.");
  DiagnosticResult result;
  WriteNew(destination,folder+"/report.txt",SanitizeDiagnostics(std::string("Jellyfin360 diagnostic report\nVersion: ")+JF360_VERSION+"\nChannel: "+JF360_BUILD_CHANNEL+"\n\n"+summary),result);
  for(unsigned n=0;n<total;++n){
    if(!progress.Report("Saving diagnostics",n,total))throw std::runtime_error("Diagnostic export cancelled.");
    if(!source.Exists(names[n]))continue;
    std::string text;
    try{text=Tail(source,names[n]);}catch(const std::exception&){result.omitted+=std::string(names[n])+": could not read this file.\n";continue;}
    WriteNew(destination,folder+"/"+names[n],text,result);
  }
  std::ostringstream note;note<<"This folder was exported directly from the Xbox app.\nOnly existing text logs and build information are included. Credentials, private settings, and memory dumps are excluded.\nRecent excerpts are limited to 512 KiB per file. Review the report before posting it publicly.\nA frozen console cannot export until the app is restarted. No crash dump is invented when none exists.\n\n"<<result.omitted;
  WriteNew(destination,folder+"/README.txt",note.str(),result);
  progress.Report("Diagnostics saved",total,total);return result;
}
}
