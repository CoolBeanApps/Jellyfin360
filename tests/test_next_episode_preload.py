"""Run the production next-episode worker/coordinator with real host threads.

The network and video buffer are adapters here. REST/session integration and the
actual HTTP connection handoff have separate tests. This does not emulate an Xbox.
"""
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('JF360_SOURCE_ROOT', ROOT / 'work/native'))

PREAMBLE = r'''
#include <thread>
#include <atomic>
#include <chrono>
#include <string>
#include <vector>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <cassert>
#include <iostream>
#include "guilib/tinyxml/tinyxml.h"
#include "jellyfin360/Protocol.h"
#include "jellyfin360/SeriesPlayback.h"
typedef unsigned DWORD;typedef long LONG;typedef void* LPVOID;typedef std::thread* HANDLE;
#define WINAPI
#define _snprintf snprintf
#define INFINITE 0xffffffff
const int THREAD_PRIORITY_BELOW_NORMAL=0;
std::atomic<DWORD> clockNow(1000);DWORD GetTickCount(){return clockNow.load();}
LONG InterlockedExchange(volatile LONG* p,LONG v){return __sync_lock_test_and_set(p,v);}
LONG InterlockedCompareExchange(volatile LONG* p,LONG a,LONG b){return __sync_val_compare_and_swap(p,b,a);}
HANDLE CreateThread(void*,unsigned,DWORD (*f)(LPVOID),LPVOID p,unsigned,void*){return new std::thread([=]{f(p);});}
void WaitForSingleObject(HANDLE p,unsigned){if(p->joinable())p->join();}
void CloseHandle(HANDLE p){delete p;}void SetThreadPriority(HANDLE,int){}
void Sleep(unsigned){std::this_thread::sleep_for(std::chrono::milliseconds(1));}
std::atomic<bool> fetchEntered(false),releaseFetch(true),failFetch(false),bufferEntered(false),releaseBuffer(true),failBuffer(false);
std::atomic<int> fetchCount(0),bufferCount(0),discardCount(0),releaseCount(0);
namespace JF360 {
Config current;bool Connection(Config& c){c=current;return true;}
std::string Encode(const std::string& s){return s;}
std::string Query(const std::string& s,const char*){size_t p=s.find("jf360_session=");return p==std::string::npos?"":s.substr(p+14);}
bool SameServer(const std::string& server,const std::string& url){return url.find(server+"/")==0;}
void CaptureLog(int,const char*){}
void DiscardNextPreparation(const Config&,const std::string& s){if(!s.empty())releaseCount++;}
bool openingSkip=false,skipRequested=true;
bool DirectFetch(const Config&,const std::string& route,std::string& body,std::string&,long&,long,volatile long* cancel){
 fetchCount++;fetchEntered=true;
 while(!releaseFetch.load()&&!*cancel)Sleep(1);
 if(*cancel||failFetch)return false;
 assert(route==std::string("/v1/preload.xml?id=two&quality=480p&bitrate=1800000")+(skipRequested?"&skipintro=true&skiprecap=true":""));
 body=std::string("<next><start>")+(openingSkip?"42.125":"0.000")+
      "</start><details><id>two</id><type>Episode</type></details><playback><session>warm2</session><url>http://fixture/Videos/two/stream.ts?jf360_session=warm2</url></playback></next>";return true;
}
}
namespace XFILE {struct CCurlFile {
 static bool Preload(const std::string&,volatile long* cancel){bufferEntered=true;bufferCount++;while(!releaseBuffer.load()&&!*cancel)Sleep(1);return !*cancel&&!failBuffer;}
 static void DiscardPreload(const std::string& s){if(!s.empty())discardCount++;}
};}
struct Detail{std::string id="one",next="two",type="Episode";}playing;
struct Preferences{std::string quality="480p";bool preloadEpisodes=true,skipSections=true,autoplayEpisodes=true;int bitrate=1800000;int VideoBitrate(const std::string&)const{return bitrate;}}prefs;
bool active=true,changing=false,busy=false,videoStartPending=false;std::string playSession="old",pendingEpisodeItem;
volatile LONG pendingEpisodeNext=0;double position=1155;double Position(){return position;}
struct Player{bool buffering=false;bool IsBuffering(){return buffering;}}player;
struct App{bool paused=false;Player* m_pPlayer=&player;bool IsPaused(){return paused;}}g_application;
struct Renderer{bool presented=true;bool HasPresentedFrame(){return presented;}}g_renderManager;
JF360::EpisodeAutoplay episodeAutoplay;
std::string T(const TiXmlElement* e,const char* n){auto c=e?e->FirstChildElement(n):nullptr;return c&&c->GetText()?c->GetText():"";}
std::string Clock(double at){return std::to_string(at);}
'''

CASES = r'''
void Wait(const std::atomic<bool>& flag){for(int i=0;i<3000&&!flag.load();++i)Sleep(1);assert(flag);}
void Ready(){for(int i=0;i<3000&&nextPreloadJob&&!nextPreloadJob->done;++i)Sleep(1);assert(nextPreloadJob&&nextPreloadJob->done);}
void Finished(){for(int i=0;i<3000&&nextPreloadJob&&!nextPreloadJob->finished;++i)Sleep(1);assert(nextPreloadJob&&nextPreloadJob->finished);}
int main(int argc,char** argv){assert(argc==2);std::string mode=argv[1];
 JF360::current.server="http://fixture";JF360::current.userId="fixture-user";JF360::current.token="fixture-token";
 JF360::MediaSegment outro;outro.type="outro";outro.start=1200;outro.end=1260;
 std::vector<JF360::MediaSegment> segments(1,outro);episodeAutoplay.Begin("one","two",1260,segments);
 if(mode=="gates"){
  position=1154;PollNextPreload();assert(!nextPreloadJob);position=1155;
  videoStartPending=true;PollNextPreload();assert(!nextPreloadJob);videoStartPending=false;
  g_application.paused=true;PollNextPreload();assert(!nextPreloadJob);g_application.paused=false;
  player.buffering=true;PollNextPreload();assert(!nextPreloadJob);player.buffering=false;
  g_renderManager.presented=false;PollNextPreload();assert(!nextPreloadJob);g_renderManager.presented=true;
  prefs.preloadEpisodes=false;PollNextPreload();assert(!nextPreloadJob);prefs.preloadEpisodes=true;
  prefs.autoplayEpisodes=false;PollNextPreload();assert(!nextPreloadJob);prefs.autoplayEpisodes=true;
  prefs.skipSections=false;JF360::skipRequested=false;PollNextPreload();assert(!nextPreloadJob);position=1215;
 }
 if(mode=="cancel-fetch")releaseFetch=false;
 if(mode=="cancel-buffer")releaseBuffer=false;
 if(mode=="failure")failFetch=true;
 if(mode=="buffer-failure")failBuffer=true;
 if(mode=="opening"){JF360::openingSkip=true;prefs.skipSections=true;}
 auto start=std::chrono::steady_clock::now();PollNextPreload();
 assert(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-start).count()<100);
 assert(nextPreloadJob);Wait(fetchEntered);
 if(mode=="cancel-fetch"||mode=="cancel-buffer"){
  assert(NextPreloadPending("two"));
  if(mode=="cancel-buffer")Wait(bufferEntered);
  position=100;PollNextPreload();Finished();ShutdownNextPreload();
  assert(active&&releaseCount==(mode=="cancel-buffer"?1:0));return 0;
 }
 Ready();TiXmlDocument details,playback;
 if(mode=="failure"||mode=="buffer-failure"){
  Finished();assert(!PreparedNextDetails("two",details)&&!TakeNextPreparation("two","480p",0,-1,-1,playback));
  assert(active&&releaseCount==(mode=="buffer-failure"?1:0));ShutdownNextPreload();return 0;
 }
 assert(NextPreloadReady("two")&&bufferCount==1&&fetchCount==1);
 if(mode=="ready"||mode=="gates"||mode=="handoff"||mode=="eof"||mode=="opening"){
  if(mode=="handoff"){
   position=1200;assert(episodeAutoplay.Update(position,false,true,GetTickCount(),true));
   pendingEpisodeNext=1;pendingEpisodeItem=playing.id;PollNextPreload();
  }else if(mode=="eof"){
   active=false;position=0;pendingEpisodeNext=1;pendingEpisodeItem=playing.id;PollNextPreload();
  }
  assert(PreparedNextDetails("two",details)&&T(details.RootElement(),"id")=="two");
  assert(!TakeNextPreparation("two","480p",1,-1,-1,playback));
  assert(!TakeNextPreparation("two","720p",0,-1,-1,playback));
  assert(!TakeNextPreparation("two","480p",0,2,-1,playback));
  assert(!TakeNextPreparation("two","480p",0,-1,3,playback));
  assert(!NextPreloadReady("wrong"));
  if(mode=="opening")assert(!TakeNextPreparation("two","480p",0,-1,-1,playback));
  assert(TakeNextPreparation("two","480p",mode=="opening"?42.125:0,-1,-1,playback));Finished();assert(releaseCount==0&&T(playback.RootElement(),"session")=="warm2");
  PollNextPreload();assert(!nextPreloadJob&&discardCount==0);FinishNextPreparation(T(playback.RootElement(),"url"));assert(discardCount==1);
 }else{
  if(mode=="account")JF360::current.token="different-fixture-token";
  else if(mode=="quality")prefs.quality="720p";
  else if(mode=="session")playSession="new-session";
  else if(mode=="stop")active=false;
  else if(mode=="timeout")clockNow+=60001;
  else if(mode=="seek")position=100;
  else if(mode=="settings")prefs.skipSections=false;
  else assert(false);
  clockNow+=1001;PollNextPreload();Finished();assert(!NextPreloadReady("two")&&releaseCount==1);
 }
 ShutdownNextPreload();assert(!nextPreloadJob&&active==(mode!="stop"&&mode!="eof"));return 0;
}
'''


class NextEpisodePreloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source=(SOURCE/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        worker=source[source.index('struct NextPreloadJob {'):source.index('FetchJob* liveMetadataJob=')]
        out=ROOT/'work/next-preload-tests';out.mkdir(parents=True,exist_ok=True)
        cpp=out/'preload.cpp';cpp.write_text(PREAMBLE+worker+CASES)
        cls.exe=out/'preload'
        tiny=SOURCE/'xbmc360/guilib/tinyxml'
        local=out/'tinyxml.cpp';local.write_text((tiny/'tinyxml.cpp').read_text().replace('#define USE_XBMC_FILESYSTEM','// host stdio'))
        subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined','-pthread',
            '-I'+str(SOURCE/'xbmc360'),'-I'+str(tiny),str(cpp),str(local),
            str(tiny/'tinyxmlparser.cpp'),str(tiny/'tinyxmlerror.cpp'),'-o',str(cls.exe)],check=True)

    def test_production_worker_lifecycle(self):
        for case in ['ready','gates','handoff','eof','opening','cancel-fetch','cancel-buffer','failure','buffer-failure',
                     'account','quality','session','stop','timeout','seek','settings']:
            with self.subTest(case=case):
                r=subprocess.run([str(self.exe),case],capture_output=True,text=True,timeout=10,
                                 env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)


if __name__=='__main__':unittest.main()
