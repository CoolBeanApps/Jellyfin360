"""Run actual queue transition and EOF handoff bodies with Linux player adapters."""
from pathlib import Path
import argparse
import subprocess
import tempfile

p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-music-'))).resolve();O.mkdir(parents=True,exist_ok=True)
source=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
def section(begin,end):
    at=source.index(begin);return source[at:source.index(end,at)]
helpers=section('bool PlayMusicAt(', 'bool StartMusic(')+section('bool AdvanceMusic(', 'void MusicQueueDialog(')
callbacks=section('void PlaybackEnded(bool ended)', 'void CaptureLog(int level,')
pre=r'''
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
#include <iostream>
#include "jellyfin360/MusicQueue.h"
#include "jellyfin360/SeriesPlayback.h"
#include "jellyfin360/Protocol.h"
typedef unsigned int DWORD;typedef long LONG;
volatile LONG mainVideoOwner=0,pendingLiveReturn=0;
struct RenderManager{bool uploaded,drawn;RenderManager():uploaded(true),drawn(true){}bool HasVideoFrame(){return uploaded;}bool HasRenderedFrame(){return drawn;}bool HasPresentedFrame(){return drawn;}}g_renderManager;
LONG InterlockedExchange(volatile LONG* p,LONG n){LONG old=*p;*p=n;return old;}
LONG InterlockedCompareExchange(volatile LONG* p,LONG n,LONG expected){LONG old=*p;if(old==expected)*p=n;return old;}
DWORD now=1000;DWORD GetTickCount(){return now++;}
struct Lock{}logLock;struct CSingleLock{CSingleLock(Lock&){} };
struct Detail{std::string id,type,title,next;bool book;double resume;Detail():book(false),resume(0){}};Detail playing;
JF360::MusicQueue musicQueue;
const int MUSIC_WINDOW=13705,WINDOW_HOME=10000,WINDOW_FULLSCREEN_VIDEO=12005;
struct Windows{int window;Windows():window(MUSIC_WINDOW){}int GetActiveWindow(){return window;}void ActivateWindow(int id){window=id;}}g_windowManager;
bool active=false,changing=false,videoStartPending=false,musicOpen=false,busy=false,playbackRecoveryUsed=false,readFail=false,openFail=false;
DWORD lastErrorTime=0,playOpenedAt=0;double recoveryPosition=0,failedReplayAt=0,playBase=0,position=0,lastSeek=-1;
std::string playSession,playQuality="audio",lastPlayerError,failedReplayPath;
int playSubtitle=-1,opened=0,sequence=0,notices=0;
volatile LONG pendingNext=0,pendingFailure=0,failedReplay=0;
struct Preferences{bool autoSkipIntro,autoSkipRecap,autoSkipOutro;bool musicShuffle,autoplayEpisodes;int musicRepeat,saves;Preferences():autoSkipIntro(false),autoSkipRecap(false),autoSkipOutro(false),musicShuffle(false),autoplayEpisodes(true),musicRepeat(0),saves(0){}void Save(){saves++;}}prefs;
void StopPlayback(){}void RememberEpisode(bool=false){}void ReturnToEpisode(){}void Next(bool){}
struct Player{bool IsBuffering(){return false;}}player;struct Application{Player* m_pPlayer;Application():m_pPlayer(&player){}bool IsPaused(){return false;}}g_application;
JF360::EpisodeAutoplay episodeAutoplay;volatile LONG pendingSegmentSkip=0;double pendingSegmentEnd=0;std::string pendingSegmentSession,pendingSegmentType;volatile LONG pendingEpisodeNext=0,pendingEpisodeReturn=0;std::string pendingEpisodeItem;
void UpdatePosition(){}
double Position(){return position;}
void SeekAbsolute(double target,bool=false){lastSeek=target;}
bool ReadDetail(const std::string& id,Detail& d){if(readFail)return false;d.id=id;d.title=id;d.type="Audio";return true;}
void Play(const Detail& d,double at,const std::string& quality,int subtitle,bool=false,bool=false,bool=false){
 assert(at==0&&quality=="audio"&&subtitle==-1);opened++;active=!openFail;if(active){playing=d;musicOpen=true;g_windowManager.window=WINDOW_HOME;char session[24];sprintf(session,"session%d",++sequence);playSession=session;}
}
namespace JF360{
 void ReleaseLiveSession(const std::string&){}
 bool IsBusy(){return busy;}
 void CaptureLog(int,const char*){}void NoticeUI(const std::string&,const std::string& =""){notices++;}
 std::string Query(const std::string& path,const std::string& key){size_t at=path.find(key+"=");if(at==std::string::npos)return "";std::string value=path.substr(at+key.size()+1);return value.substr(0,value.find('&'));}
}
'''
tests=r'''
std::string path(){return "http://jellyfin/Audio/"+playing.id+"/stream.mp3?jf360_kind=audio&jf360_session="+playSession;}
void load(int count=3,int selected=0){
 std::vector<JF360::MusicTrack> tracks;for(int n=0;n<count;n++){JF360::MusicTrack t;t.id=std::string(1,'A'+n);t.title=t.id;tracks.push_back(t);}musicQueue.Load(tracks,selected,false,99);musicQueue.SetRepeat(0);active=false;changing=false;readFail=false;openFail=false;pendingNext=pendingFailure=failedReplay=0;opened=0;position=0;lastSeek=-1;lastErrorTime=0;lastPlayerError.clear();notices=0;g_windowManager.window=MUSIC_WINDOW;assert(PlayMusicAt(selected,true));g_windowManager.window=MUSIC_WINDOW;
}
void finish(){std::string event=path();int before=opened;JF360::PlaybackEnded(true);assert(active&&opened==before);assert(JF360::HandleMusicPlaybackEvent(event,true));assert(!active&&pendingNext==1&&opened==before);JF360::CheckPlaybackError();assert(pendingNext==0);}
int main(){
 load();finish();assert(active&&playing.id=="B"&&musicQueue.Cursor()==1&&opened==2);JF360::CheckPlaybackError();assert(opened==2);
 std::string stale="http://jellyfin/Audio/A/stream.mp3?jf360_kind=audio&jf360_session=old";assert(!JF360::HandleMusicPlaybackEvent(stale,true)&&active&&pendingNext==0);
 load();musicQueue.SetRepeat(2);std::string old=path();finish();assert(active&&playing.id=="A"&&musicQueue.Cursor()==0&&opened==2&&path()!=old);assert(!JF360::HandleMusicPlaybackEvent(old,true)&&pendingNext==0);
 assert(AdvanceMusic(false)&&playing.id=="B");
 load(3,2);finish();assert(!active&&musicQueue.Cursor()==2&&opened==1);assert(JF360::HandleMusicPlaybackEvent(path(),true));JF360::CheckPlaybackError();assert(opened==1);
 load(3,2);musicQueue.SetRepeat(1);finish();assert(active&&playing.id=="A"&&musicQueue.Cursor()==0);
 load();std::string stopped=path();JF360::PlaybackEnded(false);assert(active);assert(!JF360::HandleMusicPlaybackEvent(stopped,false));JF360::CheckPlaybackError();assert(!active&&opened==1&&pendingNext==0);
 load();active=false;assert(JF360::HandleMusicPlaybackEvent(path(),true));JF360::CheckPlaybackError();assert(opened==1); // user Stop cancels a delayed EOF
 load();g_windowManager.window=WINDOW_HOME;finish();assert(active&&playing.id=="B"&&!musicOpen); // background browsing stays in the browser
 load();readFail=true;finish();assert(!active&&musicQueue.Cursor()==0&&opened==1&&pendingNext==0);
 load();openFail=true;finish();assert(!active&&musicQueue.Cursor()==0&&opened==2);JF360::CheckPlaybackError();assert(opened==2);
 load(3,1);position=8;PreviousMusic();assert(lastSeek==0&&musicQueue.Cursor()==1&&opened==1);position=1;PreviousMusic();assert(playing.id=="A"&&musicQueue.Cursor()==0&&opened==2);
 load();RepeatMusic();assert(musicQueue.Repeat()==1&&prefs.musicRepeat==1);RepeatMusic();assert(musicQueue.Repeat()==2);RepeatMusic();assert(musicQueue.Repeat()==0);ShuffleMusic();assert(musicQueue.Shuffled()&&prefs.musicShuffle);
 load();lastPlayerError="Network stream failed";lastErrorTime=now;assert(JF360::HandleMusicPlaybackEvent(path(),true));assert(pendingNext==0&&pendingFailure==1);JF360::CheckPlaybackError();assert(opened==1&&!active&&notices==1);
 load();changing=true;assert(!JF360::HandleMusicPlaybackEvent(path(),true)&&active&&pendingNext==0);
 std::cout<<"Production music transition/EOF bodies passed: automatic next, one/all repeat, explicit skip, queue end, stale/double callbacks, user stop, background playback, read/open failure, previous/restart and persisted shuffle/repeat. Platform player/network are adapters; hardware audio is not simulated.\n";
}
'''
cpp=O/'music_handoff_probe.cpp';cpp.write_text(pre+helpers+'\nnamespace JF360 {\n'+callbacks+'\n}\n'+tests)
exe=O/'music_handoff_probe'
subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360'),str(cpp),'-o',str(exe)],check=True)
subprocess.run([str(exe)],check=True)
queue_probe=Path(__file__).resolve().parents[1]/'tests/music_queue_probe.cpp'
queue_exe=O/'music_queue_probe'
subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360/jellyfin360'),str(queue_probe),'-o',str(queue_exe)],check=True)
subprocess.run([str(queue_exe)],check=True)
