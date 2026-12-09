// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include <xtl.h>
#include <winsockx.h>
#include "UpdateNative.h"
#include "UpdateHttp.h"
#include "UpdateEngine.h"
#include "Version.h"
#include "Application.h"
#include "utils/CriticalSection.h"
#include "utils/SingleLock.h"
#include <stdexcept>
namespace JF360 {
namespace {
using namespace Update;
Store storage("D:\\");CCriticalSection stateLock;UpdateView view;Release release;
std::vector<Release> releaseCatalog;
HANDLE thread=NULL;volatile LONG cancel=0;bool initialized=false,automaticChecked=false,automaticInstallAttempted=false;
DWORD initializedAt=0;
void LogUpdate(const char* error);
bool IsPreviousRelease(const Release& candidate) {
  // Older releases predate the repaired TLS updater needed to install a later build again.
  const Version version = Version::Parse(candidate.version);
  return candidate.channel == view.settings.channel &&
         version.Compare(Version::Parse("0.18.0-dev.1")) >= 0 &&
         version.Compare(Version::Parse(JF360_VERSION)) < 0;
}
struct Worker:Progress {
 bool download;Release selected;Settings settings;DWORD lastReport,phaseAt;unsigned phaseDone;std::string phase;
 Worker(bool d,const Release& r,const Settings& s):download(d),selected(r),settings(s),lastReport(0),phaseAt(0),phaseDone(0){}
 bool Report(const std::string& status,unsigned done,unsigned total){
  if(InterlockedCompareExchange(&cancel,0,0))return false;DWORD now=GetTickCount();if(lastReport&&(DWORD)(now-lastReport)<100&&done!=total)return true;lastReport=now;
  std::string label=status;if(status=="Downloading update"){
   if(phase!=status||done<phaseDone){phase=status;phaseAt=now;phaseDone=done;}
   std::ostringstream line;line.setf(std::ios::fixed);line.precision(1);line<<"Downloading: "<<done/1048576.0<<" / "<<total/1048576.0<<" MB";DWORD elapsed=now-phaseAt;if(elapsed>=1000)line<<"  ("<<(done-phaseDone)*1000.0/elapsed/1048576.0<<" MB/s)";label=line.str();
  }else phase.clear();
  CSingleLock lock(stateLock);view.status=label;view.percent=total?(int)((double)done*100/total):0;if(view.percent>100)view.percent=100;return true;
 }
 void Run(){try{
  Http http(storage,*this);
  if(!download){
   std::vector<Release> catalog;
   for(unsigned page=1;page<=10;++page){
    std::string text=http.Catalog(page);
    CollectReleases(text,settings.channel,catalog);
    if(Json::Parse(text).array.size()<100)break;
    if(page==10)throw std::runtime_error("Too many GitHub releases. No update was selected.");
   }
   CSingleLock lock(stateLock);
   if(InterlockedCompareExchange(&cancel,0,0))throw std::runtime_error("Update check cancelled.");
   releaseCatalog.swap(catalog);
   const Release best=releaseCatalog.empty()?Release():releaseCatalog.front();
   release=best;view.available=Available(best,JF360_VERSION,ParseChannel(JF360_BUILD_CHANNEL),true);view.version=best.version;view.notes=best.notes;view.percent=0;
   view.status=!best.valid?std::string("No ")+ChannelLabel(settings.channel)+" update packages have been published yet.":view.available?std::string("Available: ")+best.version:"You have the latest version in this channel.";
  }else{
   std::string text=http.Metadata(selected.manifest);Manifest manifest=Manifest::Parse(text,&selected);
   BeginStaging(storage);
   if(storage.FreeSpace()<RequiredSpace(manifest))throw std::runtime_error("Not enough free storage to download and stage this update.");
   if(!storage.Exists("system/jf360-installer.bin")&&!storage.Exists("Jellyfin360-Updater.xex"))throw std::runtime_error("The installer payload is missing. Copy the complete install folder first.");
   http.Download(selected.package);if(InterlockedCompareExchange(&cancel,0,0))throw std::runtime_error("Update cancelled.");
   unsigned char random[32];if(XNetRandom(random,sizeof(random))!=0)throw std::runtime_error("Could not create an update transaction.");const char* hex="0123456789abcdef";std::string nonce;for(int n=0;n<32;++n){nonce+=hex[random[n]>>4];nonce+=hex[random[n]&15];}QueuePackage(storage,manifest,text,nonce);
   CSingleLock lock(stateLock);if(InterlockedCompareExchange(&cancel,0,0))throw std::runtime_error("Update cancelled.");view.ready=true;view.percent=100;view.status="Download complete. Restarting to unpack, verify and install. Keep the console on.";
  }
 }catch(const std::exception& e){LogUpdate(e.what());CSingleLock lock(stateLock);view.status=e.what();view.ready=false;view.percent=0;if(download){try{storage.Remove("jf360-update/ready.json");storage.Remove("jf360-update/ready.json.bak");storage.Remove("jf360-update/ready.json.tmp");}catch(const std::exception&){}}}
  CSingleLock lock(stateLock);view.busy=false;
 }
 static DWORD WINAPI Entry(LPVOID p){Worker* w=(Worker*)p;w->Run();delete w;return 0;}
};
void Reap(){if(thread&&WaitForSingleObject(thread,0)==WAIT_OBJECT_0){CloseHandle(thread);thread=NULL;}}
bool Start(bool download,std::string& error,const Release* previous=NULL) {
  Reap();
  if(thread||view.busy||view.ready){error="An update operation is already in progress.";return false;}
  if(download&&!previous&&!view.available){error="Check for an update in this channel first.";return false;}
  if(download)automaticInstallAttempted=true;
  InterlockedExchange(&cancel,0);
  Worker* worker=new Worker(download,previous?*previous:release,view.settings);
  view.busy=true;view.percent=0;
  view.status=previous?std::string("Preparing ")+previous->version:download?"Preparing update":"Checking GitHub releases";
  if(!download){
    automaticInstallAttempted=false;view.available=false;view.version.clear();view.notes.clear();
    release=Release();releaseCatalog.clear();
  }
  thread=CreateThread(NULL,512*1024,Worker::Entry,worker,0,NULL);
  if(!thread){delete worker;view.busy=false;error="Could not start the update worker.";view.status=error;return false;}
  return true;
}
void LogUpdate(const char* error){FILE* f=std::fopen("D:\\jellyfin360-update.log","ab");if(f){std::fprintf(f,"Jellyfin360 " JF360_VERSION " %lu: %s\n",GetTickCount(),error);std::fclose(f);}}
}
void UpdateBootRecovery(){try{
 if(Update::HasTransaction(storage)){
  if(Update::NeedsRecovery(storage)){if(!storage.Exists("Jellyfin360-Updater.xex"))PrepareInstaller(storage);XLaunchNewImage("D:\\Jellyfin360-Updater.xex",0);}
  Update::FinalizeHelper(storage);
 }
 // A confirmed update interrupted before handoff resumes in the installer.
 if(Update::HasReady(storage)&&!Update::HasTransaction(storage)){PrepareInstaller(storage);XLaunchNewImage("D:\\Jellyfin360-Updater.xex",0);}
 // Installer only runs while the app is unloaded; remove its temporary launcher after a successful boot.
 if(storage.Exists("system/jf360-installer.bin")){storage.Remove("Jellyfin360-Updater.xex");storage.Remove("Jellyfin360-Updater.xex.tmp");}
 const char* aliases[]={"Jellyfin360-Direct.xex","Jellyfin360-Direct-Playback-Test.xex"};
 for(unsigned n=0;n<2;n++)if(storage.Exists(aliases[n])){try{ValidateExecutable(storage,aliases[n]);storage.Remove(aliases[n]);}catch(const std::exception& e){LogUpdate(e.what());}}

 }catch(const std::exception& e){LogUpdate(e.what());try{if(!storage.Exists("Jellyfin360-Updater.xex"))PrepareInstaller(storage);XLaunchNewImage("D:\\Jellyfin360-Updater.xex",0);}catch(const std::exception& next){LogUpdate(next.what());}XLaunchNewImage(XLAUNCH_KEYWORD_DEFAULT_APP,0);}}
void InitializeUpdates(){if(initialized)return;initialized=true;initializedAt=GetTickCount();CSingleLock lock(stateLock);view.settings=Update::LoadSettings(storage);view.settings.autoInstall=false;view.status="Updates have not been checked yet.";
 if(view.settings.installedVersion!=JF360_VERSION){view.settings.channel=Update::ParseChannel(JF360_BUILD_CHANNEL);view.settings.installedVersion=JF360_VERSION;try{Update::SaveSettings(storage,view.settings);}catch(const std::exception& e){view.status=e.what();}}}
UpdateView GetUpdateView(){CSingleLock lock(stateLock);return view;}
bool SetUpdateChannel(Update::Channel channel,std::string& error){CSingleLock lock(stateLock);Reap();if(view.busy||thread||view.ready){error="Cancel the current update operation before changing channels.";return false;}if(channel==view.settings.channel)return true;Update::Settings next=view.settings;next.channel=channel;next.autoInstall=false;try{Update::SaveSettings(storage,next);}catch(const std::exception& e){error=e.what();return false;}view.settings=next;view.available=false;view.version.clear();view.notes.clear();release=Update::Release();releaseCatalog.clear();view.status=std::string("Channel: ")+Update::ChannelLabel(channel)+". Check for updates to continue.";return true;}
bool SetUpdateOptions(bool check,bool install,std::string& error){if(install){error="Update downloads always require your confirmation.";return false;}CSingleLock lock(stateLock);Update::Settings next=view.settings;next.autoCheck=check;next.autoInstall=false;try{Update::SaveSettings(storage,next);}catch(const std::exception& e){error=e.what();return false;}view.settings=next;return true;}
bool CheckUpdates(std::string& error){CSingleLock lock(stateLock);return Start(false,error);}
bool InstallUpdate(std::string& error){CSingleLock lock(stateLock);return Start(true,error);}
std::vector<std::string> PreviousUpdateVersions() {
  CSingleLock lock(stateLock);
  std::vector<std::string> versions;
  for(size_t i=0;i<releaseCatalog.size();++i)
    if(IsPreviousRelease(releaseCatalog[i]))versions.push_back(releaseCatalog[i].version);
  return versions;
}
bool InstallPreviousUpdate(const std::string& version,std::string& error) {
  CSingleLock lock(stateLock);
  for(size_t i=0;i<releaseCatalog.size();++i)
    if(releaseCatalog[i].version==version&&IsPreviousRelease(releaseCatalog[i]))
      return Start(true,error,&releaseCatalog[i]);
  error="That previous version is unavailable. Check for updates and try again.";
  return false;
}
std::string TakeUpdateNotice(){CSingleLock lock(stateLock);if(!view.available||view.busy)return "";std::string key=std::string(Update::ChannelId(view.settings.channel))+":"+view.version;if(key==view.settings.notifiedRelease)return "";view.settings.notifiedRelease=key;try{Update::SaveSettings(storage,view.settings);}catch(const std::exception& e){view.status=e.what();}return view.version;}
void CancelUpdate(){InterlockedExchange(&cancel,1);CSingleLock lock(stateLock);automaticInstallAttempted=true;if(view.ready){view.ready=false;view.status="Update installation cancelled.";try{storage.Remove("jf360-update/ready.json");storage.Remove("jf360-update/ready.json.bak");storage.Remove("jf360-update/ready.json.tmp");}catch(const std::exception& e){view.status=e.what();}}}
void StopUpdates(){InterlockedExchange(&cancel,1);if(thread){WaitForSingleObject(thread,INFINITE);CloseHandle(thread);thread=NULL;}}
void PollUpdates(bool idle){if(!initialized)return;Reap();bool launch=false;{CSingleLock lock(stateLock);if(view.ready&&idle&&!view.busy&&!thread){view.ready=false;launch=true;}else if(!thread&&!view.busy&&!view.ready){std::string error;if(!automaticChecked&&(DWORD)(GetTickCount()-initializedAt)>=8000){automaticChecked=true;if(view.settings.autoCheck)Start(false,error);}}}
 if(launch){try{PrepareInstaller(storage);}catch(const std::exception& e){CSingleLock lock(stateLock);view.status=e.what();view.ready=false;return;}g_application.Stop();XLaunchNewImage("D:\\Jellyfin360-Updater.xex",0);}
}
}
