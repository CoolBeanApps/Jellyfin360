"""Exercise the real subtitle worker/coordinator with host thread/network adapters."""
import os
from pathlib import Path
import subprocess
import unittest

R = Path(__file__).resolve().parents[1]
S = Path(os.environ.get('JF360_SOURCE_ROOT', R / 'work/native')).resolve()

PREAMBLE = r'''
#include <cstdint>
#include <thread>
#include <atomic>
#include <chrono>
#include <vector>
#include <string>
#include <map>
#include <cassert>
#include <iostream>
#include <cstdio>
#include "guilib/tinyxml/tinyxml.h"
using DWORD=unsigned;using LONG=int32_t;using LPVOID=void*;
#define WINAPI
#define INFINITE 0xffffffff
#define _snprintf snprintf
using HANDLE=std::thread*;
DWORD clockNow=1000;DWORD GetTickCount(){return clockNow;}
LONG InterlockedExchange(volatile LONG* p,LONG v){return __sync_lock_test_and_set(p,v);}
LONG InterlockedCompareExchange(volatile LONG* p,LONG a,LONG b){return __sync_val_compare_and_swap(p,b,a);}
HANDLE CreateThread(void*,unsigned,DWORD (*fn)(LPVOID),LPVOID p,unsigned,void*){return new std::thread([=]{fn(p);});}
void WaitForSingleObject(HANDLE p,unsigned){if(p->joinable())p->join();}
void CloseHandle(HANDLE p){delete p;}
namespace JF360 {
struct CaptionCue{double start,end;std::string text;};
struct Config{std::string server="http://fixture",userId="user",token="token";};Config current;
bool IsBusy(){return false;}
bool Connection(Config& c){c=current;return true;}
std::string Encode(const std::string& s){return s;}
std::string Redact(const std::string& s){return s;}
void CaptureLog(int,const char*){}
}
std::map<std::string,std::string> props;
void Prop(const char* key,const std::string& value){props[key]=value;}
struct Detail{std::string id,sourceId,type="Movie";int preferredSubtitle=-1;std::vector<int> subIds;std::vector<bool> subText;};
Detail playing;bool active=true,changing=false,videoStartPending=false;int playSubtitle=2;std::vector<JF360::CaptionCue> captions;std::string captionItem;int captionTrack=-1;
struct FetchJob{std::string url,response,failure;bool ok=false;long timeout=0;volatile LONG cancel=0;};
std::atomic<int> fetches(0);std::atomic<bool> entered(false),releaseFetch(false),failFetch(false);
DWORD Fetch(LPVOID data){FetchJob* job=(FetchJob*)data;fetches++;entered=true;
 while(!releaseFetch.load())std::this_thread::yield();
 job->ok=!failFetch;job->failure=job->ok?"":"Fixture subtitle extraction failed";
 std::string text=job->url.find("index=3")!=std::string::npos?"new track":"old track";
 job->response="<captions><cue start=\"1\" end=\"4\">"+text+"</cue></captions>";
 return 0;
}
'''

CASES = r'''
void Pump(){for(int n=0;n<10000;++n){PollCaptions();if(!captionJob&&!captionPending)return;std::this_thread::sleep_for(std::chrono::microseconds(100));}assert(false);}
void WaitEntered(){for(int n=0;n<10000&&!entered;++n)std::this_thread::sleep_for(std::chrono::microseconds(100));assert(entered);}
int main(int argc,char** argv){assert(argc==2);std::string mode=argv[1];playing.id="movie";playing.subIds={-1,2,3};playing.subText={false,true,true};

 if(mode.find("warm")==0){
  playSubtitle=-1;playing.preferredSubtitle=3;WarmCaptions(playing);PollCaptions();assert(!captionJob&&fetches==0&&captions.empty());
  clockNow+=1500;videoStartPending=true;PollCaptions();assert(!captionJob&&fetches==0);videoStartPending=false;
  PollCaptions();WaitEntered();assert(captionJob&&fetches==1&&captions.empty()&&props["jf.captionstatus"].empty());
  if(mode=="warm-adopt"){playSubtitle=3;BeginCaptionLoad(playing,3);assert(fetches==1&&captionJob&&!captionJob->request.cancel);}
  if(mode=="warm-fail")failFetch=true;
  releaseFetch=true;Pump();assert(fetches==1&&active);
  if(mode=="warm-fail"){assert(captions.empty()&&props["jf.captionstatus"].empty()&&captionCache.empty());}
  else if(mode=="warm-adopt"){assert(captions.size()==1&&captions[0].text=="new track");}
  else{assert(captions.empty()&&captionCache.size()==1);playSubtitle=3;BeginCaptionLoad(playing,3);assert(!captionJob&&fetches==1&&captions.size()==1&&captions[0].text=="new track");playSubtitle=-1;BeginCaptionLoad(playing,-1);assert(captions.empty());}
  CancelCaptionLoad();std::cout<<mode<<" passed\\n";return 0;
 }
 auto before=std::chrono::steady_clock::now();BeginCaptionLoad(playing,2);
 assert(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-before).count()<100);
 WaitEntered();assert(captions.empty()&&active&&props["jf.captionstatus"]=="Loading subtitles...");
 if(mode=="cache"){
  releaseFetch=true;Pump();assert(captions.size()==1&&captions[0].text=="old track");int calls=fetches;
  BeginCaptionLoad(playing,2);assert(!captionJob&&!captionPending&&fetches==calls&&captions[0].text=="old track");
 }else if(mode=="switch"){
  playSubtitle=3;BeginCaptionLoad(playing,3);releaseFetch=true;Pump();assert(captions.size()==1&&captions[0].text=="new track"&&fetches==2);
 }else if(mode=="off"){
  playSubtitle=-1;BeginCaptionLoad(playing,-1);releaseFetch=true;Pump();assert(captions.empty()&&props["jf.captionstatus"].empty()&&active);
 }else if(mode=="failure"){
  failFetch=true;releaseFetch=true;Pump();assert(active&&playSubtitle==2&&captions.empty());assert(props["jf.captionstatus"].find("retry")!=std::string::npos);
 }else if(mode=="item"){
  playing.id="other";releaseFetch=true;Pump();assert(captions.empty());
 }else if(mode=="account"){
  JF360::current.token="new-token";releaseFetch=true;Pump();assert(captions.empty());BeginCaptionLoad(playing,2);Pump();assert(captions.size()==1&&fetches==2);
 }else assert(false);
 CancelCaptionLoad();assert(!captionJob);std::cout<<mode<<" passed\n";
}
'''


class SubtitleWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = R / 'work/subtitle-worker-tests'
        out.mkdir(parents=True, exist_ok=True)
        source = (R / 'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        start = source.index('bool NativeTrack(')
        body = source[start:source.index('class WaitDialog:', start)]
        probe = out / 'probe.cpp'
        probe.write_text(PREAMBLE + body + CASES)
        cls.exe = out / 'probe'
        xml = S / 'xbmc360/guilib/tinyxml'
        host_xml = out / 'tinyxml-host.cpp'
        host_xml.write_text((xml / 'tinyxml.cpp').read_text().replace('#define USE_XBMC_FILESYSTEM', '// Host FILE adapter; parser code unchanged.').replace('bool TiXmlBase::condenseWhiteSpace = true;', 'bool TiXmlBase::condenseWhiteSpace = false;'))
        result = subprocess.run(['g++', '-std=c++17', '-O1', '-g',
                                 '-fsanitize=address,undefined', '-DTIXML_USE_STL',
                                 '-I' + str(S / 'xbmc360'), '-I' + str(xml), str(probe),
                                 *map(str, [host_xml, xml / 'tinyxmlparser.cpp',
                                            xml / 'tinyxmlerror.cpp']),
                                 '-pthread', '-o', str(cls.exe)], text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(result.stderr)

    def case(self, name):
        result = subprocess.run([str(self.exe), name], capture_output=True, text=True,
                                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'), timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('runtime error:', result.stderr)

    def test_loading_is_async_and_repeated_track_uses_cache(self): self.case('cache')
    def test_switching_tracks_discards_late_previous_result(self): self.case('switch')
    def test_turning_subtitles_off_cancels_pending_display(self): self.case('off')
    def test_failed_extraction_keeps_video_playing(self): self.case('failure')
    def test_switching_movies_does_not_apply_old_subtitles(self): self.case('item')
    def test_account_changes_do_not_reuse_old_subtitle_cache(self): self.case('account')

    def test_preload_waits_for_first_frame_and_stays_hidden_until_selected(self): self.case("warm-cache")
    def test_selecting_inflight_preload_does_not_start_duplicate_download(self): self.case("warm-adopt")
    def test_preload_failure_is_quiet_and_does_not_affect_video(self): self.case("warm-fail")
