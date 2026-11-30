#include <xtl.h>
#include "jellyfin360/UpdateNative.h"
#include "jellyfin360/UpdateHttp.h"
#include "Application.h"
#include "jellyfin360/Version.h"
#include <iostream>
#include <atomic>
#include <fstream>
#include <cassert>
#include <cstring>
#include <cstdlib>
std::atomic<unsigned> testTicks(1000);
std::atomic<int> launchCount(0),metadataCalls(0);
std::atomic<bool> nonceWaiting(false),nonceContinue(false);
Application g_application;
DWORD GetTickCount(){return testTicks.load();}
int XNetRandom(unsigned char* p,unsigned n){if(std::getenv("JF360_BLOCK_NONCE")){nonceWaiting=true;while(!nonceContinue)Sleep(1);}std::memset(p,0x41,n);return 0;}
void XLaunchNewImage(const char*,DWORD){launchCount++;}
namespace JF360 { namespace Update {
std::string Http::Catalog(unsigned){for(unsigned n=0;n<(std::getenv("JF360_BLOCK_CATALOG")?5000U:1U);++n){if(!progress.Report("Fixture GitHub check",0,1))throw std::runtime_error("Update cancelled.");Sleep(1);}return store.Read("test-releases.json");}
std::string Http::Metadata(const Asset&){metadataCalls++;if(std::getenv("JF360_FAIL_METADATA"))throw std::runtime_error("Fixture download failure.");return store.Read("test-manifest.json");}
void Http::Download(const Asset&){store.Copy("test-package.zip","jf360-update/package.zip");}
} }
void WaitIdle(){for(int n=0;n<10000;++n){JF360::PollUpdates(false);if(!JF360::GetUpdateView().busy){Sleep(2);JF360::PollUpdates(false);return;}Sleep(1);}throw std::runtime_error("Manager worker did not finish.");}
int main(int argc,char** argv){try{assert(argc==2);std::string test=argv[1],error;JF360::InitializeUpdates();
 if(test=="channels"){
  assert(JF360::GetUpdateView().settings.channel==JF360::Update::ParseChannel(JF360_BUILD_CHANNEL));
  assert(JF360::SetUpdateChannel(JF360::Update::Developer,error));
  assert(!JF360::GetUpdateView().settings.autoInstall);
  assert(JF360::CheckUpdates(error));assert(!JF360::SetUpdateChannel(JF360::Update::Official,error));JF360::CancelUpdate();WaitIdle();assert(!JF360::GetUpdateView().available);assert(JF360::SetUpdateChannel(JF360::Update::Official,error));
 }else if(test=="retry"){
  assert(!JF360::SetUpdateOptions(true,true,error));assert(!JF360::GetUpdateView().settings.autoInstall);testTicks=10000;JF360::PollUpdates(false);WaitIdle();assert(JF360::GetUpdateView().available);
  for(int n=0;n<100;++n){JF360::PollUpdates(true);Sleep(1);}assert(metadataCalls==0);assert(!JF360::GetUpdateView().busy);
  assert(JF360::InstallUpdate(error));WaitIdle();assert(metadataCalls==1);for(int n=0;n<100;++n)JF360::PollUpdates(true);assert(metadataCalls==1);assert(JF360::InstallUpdate(error));WaitIdle();assert(metadataCalls==2);
 }else if(test=="notice"){
  assert(JF360::GetUpdateView().settings.channel==JF360::Update::ParseChannel(JF360_BUILD_CHANNEL));assert(!JF360::GetUpdateView().settings.autoInstall);assert(JF360::CheckUpdates(error));WaitIdle();assert(!JF360::TakeUpdateNotice().empty());assert(JF360::TakeUpdateNotice().empty());assert(JF360::CheckUpdates(error));WaitIdle();assert(JF360::TakeUpdateNotice().empty());assert(metadataCalls==0);
 }else if(test=="cancel-ready"){
  assert(JF360::SetUpdateChannel(JF360::Update::Developer,error));assert(JF360::CheckUpdates(error));WaitIdle();assert(JF360::GetUpdateView().available);assert(JF360::InstallUpdate(error));
  for(int n=0;n<10000&&!nonceWaiting;++n)Sleep(1);assert(nonceWaiting);JF360::CancelUpdate();nonceContinue=true;WaitIdle();JF360::PollUpdates(true);assert(launchCount==0&&!JF360::GetUpdateView().ready);JF360::Update::Store s(".");assert(!s.Exists("jf360-update/ready.json"));
 }else if(test=="idle-handoff"){
  assert(JF360::SetUpdateChannel(JF360::Update::Developer,error));assert(JF360::CheckUpdates(error));WaitIdle();assert(JF360::InstallUpdate(error));WaitIdle();assert(JF360::GetUpdateView().ready);for(int n=0;n<10;++n)JF360::PollUpdates(false);assert(launchCount==0);JF360::PollUpdates(true);assert(launchCount==1&&g_application.stops==1);
 }else assert(false);
 JF360::StopUpdates();std::cout<<test<<" passed\n";return 0;
}catch(const std::exception& e){JF360::StopUpdates();std::cerr<<e.what()<<"\n";return 1;}}
