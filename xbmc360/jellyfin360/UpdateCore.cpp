// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "UpdateCore.h"
#include <algorithm>
#include <cctype>
#include <set>
#include <stdexcept>

namespace JF360 { namespace Update {
namespace {
const char LEGACY_MANIFEST_ASSET[] = "Jellyfin360-Direct-Update.json";
const char LEGACY_PRODUCT[] = "jellyfin360-direct-xbox360";
std::string LegacyPackageName(const std::string& version) {return "Jellyfin360-Direct-"+version+"-Xbox360.zip";}
void Need(bool yes, const char* message) { if(!yes) throw std::runtime_error(message); }
std::vector<std::string> Split(const std::string& text, char delim) {
  std::vector<std::string> result; size_t start=0;
  for(;;) { size_t end=text.find(delim,start); result.push_back(text.substr(start,end-start)); if(end==std::string::npos) break; start=end+1; }
  return result;
}
bool Numeric(const std::string& text) {return !text.empty() && text.find_first_not_of("0123456789")==std::string::npos;}
unsigned Number(const std::string& s, unsigned maximum) {
  Need(Numeric(s),"Invalid update number."); unsigned n=0;
  for(size_t i=0;i<s.size();++i) {unsigned digit=s[i]-'0';Need(n<=maximum/10 && (n<maximum/10 || digit<=maximum%10),"Update number exceeds its limit.");n=n*10+digit;}
  return n;
}
unsigned Field(const Json& j, const char* name, unsigned limit) {
  Need(j[name].kind==Json::Number,"Update metadata is missing a number.");return Number(j[name].value,limit);
}
std::string Text(const Json& j,const char* field) {Need(j[field].kind==Json::String,"Update metadata is missing a string.");return j[field].value;}
bool Flag(const Json& j,const char* name) {Need(j[name].kind==Json::Boolean,"Update metadata is missing a flag.");return j[name].True();}
bool Identifier(const std::string& s) {return !s.empty() && s.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-")==std::string::npos;}
std::string EscapeTag(const std::string& tag) {
 const char* hex="0123456789ABCDEF";std::string out;
 for(size_t i=0;i<tag.size();++i) {unsigned char c=tag[i];if(std::isalnum(c)||c=='-'||c=='_'||c=='.'||c=='~')out+=(char)c;else{out+='%';out+=hex[c>>4];out+=hex[c&15];}}
 return out;
}
Asset ReadAsset(const Json& j,const std::string& prefix,unsigned limit) {
 Asset a;a.name=Text(j,"name");a.url=Text(j,"browser_download_url");a.size=Field(j,"size",limit);
 Need(j["state"].Text()=="uploaded" && a.size>0,"Release asset is not ready.");
 std::string digest=Text(j,"digest");Need(digest.substr(0,7)=="sha256:","Release asset has no SHA-256 digest.");a.sha256=Lower(digest.substr(7));Need(ValidHash(a.sha256),"Invalid release asset digest.");
 Need(a.url==prefix+a.name && AllowedDownload(a.url),"Release asset has an unexpected download address.");return a;
}
bool ReleaseNewer(const Release& left, const Release& right) {
 return Version::Parse(left.version).Compare(Version::Parse(right.version))>0;
}
bool SameReleaseVersion(const Release& left, const Release& right) {
 return Version::Parse(left.version).Compare(Version::Parse(right.version))==0;
}
}
const char* ChannelId(Channel c) {return c==Developer?"developer":"official";}
const char* ChannelLabel(Channel c) {return c==Developer?"Developer":"Official";}
Channel ParseChannel(const std::string& s) {Need(s=="official"||s=="developer","Unknown update channel.");return s=="developer"?Developer:Official;}
std::string Lower(const std::string& s) {std::string r=s;for(size_t i=0;i<r.size();++i)r[i]=(char)std::tolower((unsigned char)r[i]);return r;}
bool ValidHash(const std::string& s) {return s.size()==64 && s.find_first_not_of("0123456789abcdef")==std::string::npos;}
Version Version::Parse(const std::string& input) {
 Need(!input.empty() && input.size()<96,"Invalid update version.");Version v;v.text=input;std::string s=input;
 if(s[0]=='v')s.erase(0,1);
 size_t plus=s.find('+');if(plus!=std::string::npos){std::vector<std::string> build=Split(s.substr(plus+1),'.');for(size_t i=0;i<build.size();++i)Need(Identifier(build[i]),"Invalid build identifier.");s.resize(plus);}
 size_t dash=s.find('-');if(dash!=std::string::npos){v.pre=Split(s.substr(dash+1),'.');s.resize(dash);for(size_t i=0;i<v.pre.size();++i){Need(Identifier(v.pre[i]),"Invalid prerelease identifier.");Need(!Numeric(v.pre[i])||v.pre[i].size()==1||v.pre[i][0]!='0',"Invalid prerelease number.");}}
 std::vector<std::string> p=Split(s,'.');Need(p.size()==3,"Expected a three-part version.");unsigned* parts[]={&v.major,&v.minor,&v.patch};
 for(int i=0;i<3;++i){Need(!p[i].empty()&&(p[i].size()==1||p[i][0]!='0'),"Invalid version number.");*parts[i]=Number(p[i],999999);}
 return v;
}
int Version::Compare(const Version& o) const {
 const unsigned a[]={major,minor,patch},b[]={o.major,o.minor,o.patch};for(int i=0;i<3;++i)if(a[i]!=b[i])return a[i]>b[i]?1:-1;
 if(pre.empty()!=o.pre.empty())return pre.empty()?1:-1;
 for(size_t i=0;i<std::min(pre.size(),o.pre.size());++i){if(pre[i]==o.pre[i])continue;bool an=Numeric(pre[i]),bn=Numeric(o.pre[i]);if(an!=bn)return an?-1:1;if(an&&pre[i].size()!=o.pre[i].size())return pre[i].size()>o.pre[i].size()?1:-1;return pre[i]>o.pre[i]?1:-1;}
 return pre.size()==o.pre.size()?0:pre.size()>o.pre.size()?1:-1;
}
std::string PackageName(const std::string& version) {Version::Parse(version);return "Unofficial-JFin-360-"+version+"-Xbox360.zip";}
bool AllowedApi(const std::string& url) {const std::string p="https://api.github.com/repos/CoolBeanApps/Jellyfin360/releases?per_page=100&page=";if(url.compare(0,p.size(),p))return false;std::string n=url.substr(p.size());return Numeric(n)&&n.size()<=2&&Number(n,10)>0;}
bool AllowedDownload(const std::string& url) {
 const std::string p="https://github.com/CoolBeanApps/Jellyfin360/releases/download/";
 if(url.compare(0,p.size(),p))return false;
 if(url.find_first_of("\\?#\r\n\t ")!=std::string::npos || url.find("..",p.size())!=std::string::npos)return false;
 size_t slash=url.find('/',p.size());return slash!=std::string::npos && slash>p.size() && slash+1<url.size() && url.find('/',slash+1)==std::string::npos;
}
bool DeferredHelper(const std::string& p) {return p=="Jellyfin360-Updater.xex";}
bool SafeManagedPath(const std::string& path) {
 if(Lower(path)=="system/mediasources.xml")return false;
 if(path.empty()||path.size()>190||path[0]=='/'||path[path.size()-1]=='/')return false;
 std::vector<std::string> p=Split(path,'/');
 for(size_t i=0;i<p.size();++i){if(p[i].empty()||p[i]=="."||p[i]==".."||p[i].size()>42||p[i][p[i].size()-1]==' '||p[i][p[i].size()-1]=='.')return false;for(size_t n=0;n<p[i].size();++n){unsigned char c=p[i][n];if(c<32||c>126||std::string("\\:*?\"<>|%").find((char)c)!=std::string::npos)return false;}}
 if(p.size()>1)return p[0]=="skins"||p[0]=="language"||p[0]=="media"||p[0]=="diagnostics"||p[0]=="system";
 const char* root[]={"default.xex","Jellyfin360-Direct.xex","Jellyfin360-Direct-Playback-Test.xex","Jellyfin360-Updater.xex","cacert.pem","CERTIFICATES-LICENSE.txt","COPYING","README.md","VALIDATION.md","INSTALL.txt","VERIFICATION.json","build.json","release-info.json"};
 for(size_t n=0;n<sizeof(root)/sizeof(root[0]);++n)if(path==root[n])return true;return false;
}
void CollectReleases(const std::string& text, Channel channel, std::vector<Release>& releases) {
 Json list=Json::Parse(text);Need(list.kind==Json::Array && list.array.size()<=100,"GitHub returned an invalid release list.");
 for(size_t i=0;i<list.array.size();++i){const Json& r=list.array[i];try{
  if(Flag(r,"draft")||Flag(r,"prerelease")!=(channel==Developer))continue;
  std::string version=Text(r,"tag_name");if(!version.empty()&&version[0]=='v')version.erase(0,1);Version v=Version::Parse(version);
  if((!v.pre.empty())!=(channel==Developer))continue;
  Release candidate;candidate.channel=channel;candidate.version=version;candidate.id=r["id"].Text();Need(Numeric(candidate.id),"Invalid release identity.");candidate.notes=r["body"].Text();if(candidate.notes.size()>4000)candidate.notes.resize(4000);
  const Json& assets=r["assets"];Need(assets.kind==Json::Array && assets.array.size()<=100,"Invalid release assets.");
  std::string prefix="https://github.com/CoolBeanApps/Jellyfin360/releases/download/"+EscapeTag(Text(r,"tag_name"))+"/";
  Release legacy=candidate;
  const std::string currentPackage=PackageName(version),legacyPackage=LegacyPackageName(version);
  for(size_t n=0;n<assets.array.size();++n){
   const Json& a=assets.array[n];std::string name=a["name"].Text();
   Asset* target=NULL;unsigned limit=MAX_PACKAGE;
   if(name==MANIFEST_ASSET){target=&candidate.manifest;limit=MAX_MANIFEST;}
   else if(name==LEGACY_MANIFEST_ASSET){target=&legacy.manifest;limit=MAX_MANIFEST;}
   else if(name==currentPackage)target=&candidate.package;
   else if(name==legacyPackage)target=&legacy.package;
   if(target){Need(target->name.empty(),"Duplicate update asset.");*target=ReadAsset(a,prefix,limit);}
  }
  if(candidate.manifest.name.empty()||candidate.package.name.empty())candidate=legacy;
  if(!candidate.manifest.name.empty()&&!candidate.package.name.empty()){candidate.valid=true;releases.push_back(candidate);}
 }catch(const std::exception&){/* An unrelated or incomplete release cannot become an app update. */}}
 std::stable_sort(releases.begin(),releases.end(),ReleaseNewer);
 releases.erase(std::unique(releases.begin(),releases.end(),SameReleaseVersion),releases.end());
}
Release SelectRelease(const std::string& text,Channel channel,const Release& previous) {
 std::vector<Release> releases;
 CollectReleases(text,channel,releases);
 if(releases.empty()||(previous.valid&&!ReleaseNewer(releases.front(),previous)))return previous;
 return releases.front();
}
Manifest Manifest::Parse(const std::string& text,const Release* expected) {
 Need(text.size()<=MAX_MANIFEST,"Update manifest is too large.");Json j=Json::Parse(text);Need(j.kind==Json::Object,"Invalid update manifest.");
 Need(Field(j,"format",1)==1,"Unsupported update manifest format.");
 Manifest m;m.version=Text(j,"version");Version v=Version::Parse(m.version);m.channel=ParseChannel(Text(j,"channel"));Need((!v.pre.empty())==(m.channel==Developer),"Update channel does not match its version.");
 const std::string packageName=Text(j,"package_name");
 const bool rebranded=packageName==PackageName(m.version);
 Need(rebranded||packageName==LegacyPackageName(m.version),"Incorrect update package name.");
 m.product=Text(j,"product");Need(m.product==(rebranded?PRODUCT:LEGACY_PRODUCT),"This update is for another application.");
 m.archiveRoot=rebranded?"Unofficial JFin 360/":"Jellyfin360-Direct/";
 m.packageSha256=Text(j,"package_sha256");Need(ValidHash(m.packageSha256),"Invalid package checksum.");m.packageSize=Field(j,"package_size",MAX_PACKAGE);Need(m.packageSize>0,"Empty update package.");m.unpackedSize=Field(j,"unpacked_size",MAX_UNPACKED);
 Need(Field(j,"updater_format",1)==1,"This update needs a newer installer.");
 if(expected)Need(expected->valid && m.version==expected->version && m.channel==expected->channel && packageName==expected->package.name && m.packageSha256==expected->package.sha256 && m.packageSize==expected->package.size,"Update manifest does not match its GitHub release.");
 const Json& rows=j["files"];Need(rows.kind==Json::Array && rows.array.size()>=4 && rows.array.size()<=MAX_FILES,"Invalid update file list.");std::set<std::string> seen;unsigned total=0;
 for(size_t i=0;i<rows.array.size();++i){File f;f.path=Text(rows.array[i],"path");f.sha256=Text(rows.array[i],"sha256");f.size=Field(rows.array[i],"size",MAX_UNPACKED);Need(SafeManagedPath(f.path)&&ValidHash(f.sha256),"Update contains an unsupported file path or checksum.");Need(seen.insert(Lower(f.path)).second,"Update contains duplicate file paths.");Need(total<=MAX_UNPACKED-f.size,"Update expands beyond its size limit.");total+=f.size;m.files.push_back(f);}
 Need(total==m.unpackedSize,"Update expanded size does not match.");
 const char* required[]={"default.xex","Jellyfin360-Updater.xex","release-info.json","cacert.pem"};for(int n=0;n<4;++n){bool found=false;for(size_t i=0;i<m.files.size();++i)if(m.files[i].path==required[n]||(n==1&&m.files[i].path=="system/jf360-installer.bin")){found=m.files[i].size>0;break;}Need(found,"Update package is missing a required runtime file.");}
 return m;
}
Settings Settings::Parse(const std::string& text){Json j=Json::Parse(text);Need(Field(j,"format",1)==1,"Unsupported update preferences.");Settings s;s.channel=ParseChannel(Text(j,"channel"));s.autoCheck=Flag(j,"auto_check");s.autoInstall=false;s.installedVersion=j["installed_version"].Text();s.notifiedRelease=j["notified_release"].Text();return s;}
std::string Settings::Dump() const {Json j(Json::Object);j["format"]=Json::Num("1");j["channel"]=Json(ChannelId(channel));j["auto_check"]=Json::Bool(autoCheck);j["auto_install"]=Json::Bool(false);j["installed_version"]=Json(installedVersion);j["notified_release"]=Json(notifiedRelease);return j.Dump();}
bool Available(const Release& r,const std::string& installed,Channel installedChannel,bool manualSwitch){return r.valid && (Version::Parse(r.version).Compare(Version::Parse(installed))>0 || (manualSwitch && r.channel!=installedChannel));}
bool MayAutoInstall(const Release&,const std::string&,Channel,const Settings&){return false;}
unsigned RequiredSpace(const Manifest& m){return m.packageSize+m.unpackedSize+16U*1024*1024;}
} }
