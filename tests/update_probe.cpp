#include "jellyfin360/UpdateEngine.h"
#include <iostream>
#include <cstdlib>
#include <stdexcept>
using namespace JF360;
using namespace JF360::Update;
struct Cut {};
struct TestStore:Store {
 int count,cut,fail;
 TestStore(const std::string& root):Store(root),count(0),cut(0),fail(0){const char* c=std::getenv("JF360_CUT_AT");const char* f=std::getenv("JF360_FAIL_AT");if(c)cut=std::atoi(c);if(f)fail=std::atoi(f);}
 virtual void Event(const char* op,const std::string& path){if(std::getenv("JF360_TRACE_EVENTS"))std::cerr<<op<<" "<<path<<"\n";++count;if(count==cut)throw Cut();if(count==fail){fail=0;throw std::runtime_error("Injected filesystem failure.");}}
 virtual unsigned long long FreeSpace() const {return std::getenv("JF360_NO_SPACE")?0:Store::FreeSpace();}
};
struct TestProgress:Progress {int count,stop;TestProgress():count(0),stop(0){const char* c=std::getenv("JF360_CANCEL_AT");if(c)stop=std::atoi(c);}bool Report(const std::string& status,unsigned done,unsigned total){if(std::getenv("JF360_TRACE_PROGRESS"))std::cerr<<status<<" | "<<done<<" / "<<total<<"\n";return ++count!=stop;}};
std::string Input(){std::string s,line;while(std::getline(std::cin,line))s+=line+'\n';return s;}
int main(int argc,char** argv){try{
 if(argc<2)throw std::runtime_error("Missing probe command.");std::string cmd=argv[1];
 if(cmd=="compare"){if(argc!=4)return 2;std::cout<<Version::Parse(argv[2]).Compare(Version::Parse(argv[3]));}
 else if(cmd=="storage-path"){Store store(".");std::cout<<store.Full(argv[2]);}
 else if(cmd=="path"){std::cout<<(SafeManagedPath(argv[2])?"yes":"no");}
 else if(cmd=="select"){Release r=SelectRelease(Input(),ParseChannel(argv[2]));Json j(Json::Object);j["valid"]=Json::Bool(r.valid);j["version"]=Json(r.version);j["channel"]=Json(ChannelId(r.channel));std::cout<<j.Dump();}
 else if(cmd=="catalog"){
  Channel channel=ParseChannel(argv[2]);
  Json pages=Json::Parse(Input());
  std::vector<Release> releases;
  for(size_t i=0;i<pages.array.size();++i)CollectReleases(pages.array[i].Dump(),channel,releases);
  Json rows(Json::Array);
  for(size_t i=0;i<releases.size();++i){
   Json row(Json::Object);
   row["version"]=Json(releases[i].version);
   row["package"]=Json(releases[i].package.name);
   rows.array.push_back(row);
  }
  std::cout<<rows.Dump();
 }
 else if(cmd=="policy"){Json p=Json::Parse(Input());Settings s=Settings::Parse(p["settings"].Dump());Release r=SelectRelease(p["releases"].Dump(),s.channel);Json out(Json::Object);out["available"]=Json::Bool(Available(r,p["installed"].Text(),ParseChannel(p["installed_channel"].Text()),p["manual"].True()));out["automatic"]=Json::Bool(MayAutoInstall(r,p["installed"].Text(),ParseChannel(p["installed_channel"].Text()),s));std::cout<<out.Dump();}
 else if(cmd=="manifest"){Manifest m=Manifest::Parse(Input());std::cout<<m.version;}
 else if(cmd=="settings"){Settings s=Settings::Parse(Input());std::cout<<s.Dump();}
 else {if(argc!=3)return 2;TestStore store(argv[2]);TestProgress p;
  if(cmd=="prepare-installer")PrepareInstaller(store);
  else if(cmd=="stage"){Manifest m=Manifest::Parse(store.Read("jf360-update/manifest.json"));StagePackage(store,m,p);}
  else if(cmd=="clear-staged"){Manifest m=Manifest::Parse(store.Read("jf360-update/manifest.json"));ClearStaged(store,m);}
  else if(cmd=="ready"){std::string text=store.Read("jf360-update/manifest.json");MakeReady(store,Manifest::Parse(text),text,std::string(64,'a'));}
  else if(cmd=="queue"){std::string text=store.Read("jf360-update/manifest.json");QueuePackage(store,Manifest::Parse(text),text,std::string(64,'b'));}
  else if(cmd=="checksum")std::cout<<store.Checksum("jf360-update/hash-test.bin",&p,"Checking Textures.xpr");
  else if(cmd=="install")InstallReady(store,p);
  else if(cmd=="recover")Recover(store,p);
  else if(cmd=="finalize")FinalizeHelper(store);
  else if(cmd=="begin")BeginStaging(store);
  else if(cmd=="pending")std::cout<<(NeedsRecovery(store)?"yes":"no");
  else if(cmd=="save-settings")SaveSettings(store,Settings::Parse(Input()));
  else if(cmd=="load-settings")std::cout<<LoadSettings(store).Dump();
  else throw std::runtime_error("Unknown probe command.");
  std::cerr<<"events="<<store.count<<"\n";
 }
 std::cout<<"\n";return 0;
}catch(const Cut&){std::cerr<<"Simulated power interruption\n";return 99;}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
