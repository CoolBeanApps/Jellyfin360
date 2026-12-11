"""Run the production Play/PlaybackEnded/CheckPlaybackError bodies with host adapters.

This exercises the actual new retry control flow, not Xbox A/V or rendering.
"""
from pathlib import Path
import subprocess,argparse,tempfile
R=Path(__file__).resolve().parents[1];parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--home-source',type=Path);args=parser.parse_args();SRC=args.source.resolve();OUT=(args.output or Path(tempfile.mkdtemp(prefix='jf360-host-'))).resolve();OUT.mkdir(parents=True,exist_ok=True);source=(args.home_source or SRC/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
def function(start,end):return source[source.index(start):source.index(end,source.index(start))]
detail=function('struct Detail {','Detail detail,playing,hero,pendingHero;')
present=function('void PresentVideo(){','void Play(const Detail&') if 'void PresentVideo(){' in source else 'void PresentVideo(){}\n'
play=function('void Play(const Detail&','void SeekAbsolute(')
ui=function('void UpdatePlaybackUI(){',' if(prefs.debugOverlay)')+'}\n'
ended=function('void PlaybackEnded(bool ended)','void CheckPlaybackError()')
check=function('void CheckPlaybackError(){','void CaptureLog(int level,')
# This occurrence is the definition (the only direct definition in the source).
stubs=r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <map>
#include <iostream>
#include "jellyfin360/PlaybackTimeline.h"
#include "jellyfin360/SeriesPlayback.h"
#define _snprintf snprintf
typedef unsigned int DWORD;typedef long LONG;
volatile LONG mainVideoOwner=0;
struct RenderManager{bool uploaded,drawn;RenderManager():uploaded(true),drawn(true){}bool HasVideoFrame(){return uploaded;}bool HasRenderedFrame(){return drawn;}bool HasPresentedFrame(){return drawn;}}g_renderManager;
DWORD clockNow=1000;DWORD GetTickCount(){return clockNow;}
LONG InterlockedExchange(volatile LONG* p,LONG v){LONG old=*p;*p=v;return old;}
LONG InterlockedCompareExchange(volatile LONG* p,LONG v,LONG expected){LONG old=*p;if(old==expected)*p=v;return old;}
struct CCriticalSection{};struct CSingleLock{CSingleLock(CCriticalSection&){} };CCriticalSection logLock;
struct TiXmlElement{const TiXmlElement* FirstChildElement(const char*)const{return NULL;}std::map<std::string,std::string> fields;};struct TiXmlDocument{TiXmlElement root;const TiXmlElement* RootElement()const{return &root;}};
std::string T(const TiXmlElement* e,const char* key){std::map<std::string,std::string>::const_iterator it=e->fields.find(key);return it==e->fields.end()?"":it->second;}
struct CGUIWindowHome{std::map<std::string,bool> flags;void SetProperty(const char* key,bool value){flags[key]=value;} } home;
CGUIWindowHome* HomeWindow(){return &home;}
struct CGUITextureD3D{static bool CaptureLoadingBackdrop(){return true;} };
const int WINDOW_FULLSCREEN_VIDEO=12005;
struct CGUIDialog{bool running;CGUIDialog():running(false){}bool IsDialogRunning(){return running;}}dialog;
struct WindowManager{int current,activations;WindowManager():current(10000),activations(0){}int GetActiveWindow(){return current;}void ActivateWindow(int id){current=id;activations++;}void* GetWindow(int){return &dialog;}}g_windowManager;
const int CONTROLS_WINDOW=13700;int controlOpens=0;void Controls(){controlOpens++;dialog.running=true;}
const int WINDOW_HOME=10000;
struct VideoTag{std::string m_strTitle,m_strPlot,m_strStatus;};struct MusicTag{void SetTitle(const char*){}void SetArtist(const char*){}void SetAlbum(const char*){}void SetDuration(int){}void SetLoaded(){}};
struct CFileItem{std::string title,path,mime,thumb;bool m_bIsFolder;long m_lStartOffset;VideoTag video;MusicTag music;
 CFileItem(const char* t):title(t),m_bIsFolder(false),m_lStartOffset(0){}void SetPath(const char* p){path=p;}void SetProperty(const char*,bool){}void SetMimeType(const char* m){mime=m;}void SetThumbnailImage(const char* t){thumb=t;}VideoTag* GetVideoInfoTag(){return &video;}MusicTag* GetMusicInfoTag(){return &music;}};
struct FakePlayer{bool paused,buffering;FakePlayer():paused(false),buffering(false){}bool IsBuffering(){return buffering;}void Pause(){paused=!paused;}};
bool quietEpisodeHandoff=false,heldEpisodeFrame=false;DWORD episodeHandoffAt=0;
int quietOpens=0;
struct Application{FakePlayer player;FakePlayer* m_pPlayer;std::vector<int> answers;std::vector<CFileItem> opened;int stops;bool video;Application():m_pPlayer(&player),stops(0),video(true){}bool IsPlayingVideo(){return video;}
 bool IsPaused(){return player.paused;}bool PlayFile(const CFileItem& f){if(quietEpisodeHandoff){assert(heldEpisodeFrame&&episodeHandoffAt==clockNow);quietOpens++;}player.paused=false;opened.push_back(f);size_t i=opened.size()-1;return i<answers.size()?answers[i]!=0:true;}void StopPlaying(){stops++;}}g_application;
bool busy=false,videoTransition=false,active=false,changing=false,musicGoingBack=false,musicOpen=false,videoStartPending=false,pauseControlsShown=false;
bool playbackRecoveryUsed=false;DWORD playOpenedAt=0,ratingUntil=0;double recoveryPosition=0,playBase=0,sourceFrameRate=0;
std::string playQuality="480p",playSession,captionItem,failedReplayPath,lastPlayerError;int playAudio=-1,playSubtitle=-1,playBurnSubtitle=-1,captionTrack=-1;DWORD lastErrorTime=0;
volatile LONG pendingFailure=0,pendingNext=0,failedReplay=0,pendingLiveReturn=0;DWORD liveHeaderUntil=0;double failedReplayAt=0;
namespace JF360{
 std::vector<std::string> releasedLive;void ReleaseLiveSession(const std::string& session){releasedLive.push_back(session);}
 struct CaptionCue{};
 std::vector<std::string> requests,notices;bool requestFailure=false;
 bool IsBusy(){return busy;}bool Connection(Config& c){c.server="http://server:8096";return true;}
 std::string Encode(const std::string& v){return v;}std::string Query(const std::string&,const char*){return "";}
 void CaptureLog(int,const char*){}void Busy(bool b,const char* ="",int=0){busy=b;}
 void NoticeUI(const std::string& a,const std::string& b=""){notices.push_back(a);}
 bool Request(const std::string& route,TiXmlDocument& d,std::string& e){requests.push_back(route);if(requestFailure){e="fixture bridge failure";return false;}if(route.find("/v1/session.xml")==0){d.root.fields["error"]="fixture decoder failure";return true;}d.root.fields["url"]="http://server:8096/Videos/movie/stream.ts?jf360_kind=video&jf360_session="+route;d.root.fields["session"]="session";return true;}
}
std::vector<JF360::CaptionCue> captions;
std::string Clock(double seconds){char b[40];snprintf(b,sizeof b,"%.0f",seconds);return b;}
std::map<std::string,std::string> properties;void Prop(const char* key,const std::string& value){properties[key]=value;}
void RememberEpisode(bool=false){}void ReturnToEpisode(){}
JF360::EpisodeAutoplay episodeAutoplay;volatile LONG pendingEpisodeNext=0,pendingEpisodeReturn=0;std::string pendingEpisodeItem;
JF360::SegmentSkipper segmentSkipper;volatile LONG pendingSegmentSkip=0;double pendingSegmentEnd=0;std::string pendingSegmentSession,pendingSegmentType;
struct Preferences{bool autoplayEpisodes,autoSkipIntro,autoSkipRecap,autoSkipOutro;Preferences():autoplayEpisodes(true),autoSkipIntro(false),autoSkipRecap(false),autoSkipOutro(false){}}prefs;
void StopPlayback(){active=false;videoStartPending=false;g_application.StopPlaying();mainVideoOwner=0;}
double Position(){return playBase;}
double sought=-1;int autoSeeks=0,automaticHandoffs=0;
void UpdatePosition(){}void Next(bool autoplay){if(autoplay)automaticHandoffs++;}bool AdvanceMusic(bool){return false;}void SeekAbsolute(double at,bool=false){sought=at;autoSeeks++;}
'''
adapters=r'''
void MergeMediaMetadata(const TiXmlElement*,Detail&){}void WarmCaptions(const Detail&){}
bool preparedReady=false,preloadPending=false;int preparedFinished=0;
bool NextPreloadPending(const std::string&){return preloadPending;}
void CancelNextPreload(){}void PollNextPreload(){}void FinishNextPreparation(const std::string&){preparedFinished++;}
bool TakeNextPreparation(const std::string&,const std::string&,double,int,int,TiXmlDocument& doc){if(!preparedReady)return false;preparedReady=false;doc.root.fields["url"]="http://server:8096/Videos/next/stream.ts?jf360_kind=video&jf360_session=prepared";doc.root.fields["session"]="prepared";return true;}
void CancelRelatedDiscovery(){}void CancelCaptionLoad(){}void CancelLiveMetadata(){}void PollLiveMetadata(){}void BeginCaptionLoad(const Detail&,int){}void PollCaptions(){}void PollUpdateNotice(){}
bool NativeTrack(const Detail&,int){return false;}bool LoadCaptions(const Detail&,int,std::vector<JF360::CaptionCue>&){return false;}
std::vector<Detail> musicHistory;Detail playing;
'''
tests=r'''
void reset(){preparedReady=false;preparedFinished=0;sought=-1;autoSeeks=0;pendingSegmentSkip=0;segmentSkipper.Clear();prefs.autoSkipIntro=prefs.autoSkipRecap=prefs.autoSkipOutro=false;mainVideoOwner=0;g_renderManager.uploaded=g_renderManager.drawn=true;videoStartPending=false;pauseControlsShown=false;controlOpens=0;dialog.running=false;g_windowManager.current=WINDOW_HOME;g_windowManager.activations=0;g_application.video=true;g_application.player.buffering=false;g_application.opened.clear();g_application.answers.clear();g_application.stops=0;g_application.player.paused=false;JF360::requests.clear();JF360::releasedLive.clear();JF360::notices.clear();JF360::requestFailure=false;active=false;busy=false;changing=false;playbackRecoveryUsed=false;pendingFailure=0;pendingNext=0;lastErrorTime=0;lastPlayerError.clear();playing=Detail();clockNow=1000;}
Detail movie(){Detail d;d.id="movie";d.type="Movie";d.title="A movie";d.plot="Its plot";d.duration=7200;return d;}
int main(){
 Detail d=movie();
 reset();Play(d,0,"480p",-1);assert(active&&g_windowManager.current==WINDOW_FULLSCREEN_VIDEO&&!videoStartPending&&playBase==0&&g_application.opened[0].m_lStartOffset==0);assert(JF360::requests[0].find("start=0&subtitle=-1")!=std::string::npos);
 reset();g_application.video=false;Play(d,0,"480p",-1);assert(active&&videoStartPending&&g_windowManager.current==WINDOW_HOME);g_application.player.buffering=true;g_application.player.paused=true;JF360::UpdatePlaybackUI();assert(controlOpens==0&&videoStartPending);g_application.video=true;JF360::UpdatePlaybackUI();assert(g_windowManager.current==WINDOW_FULLSCREEN_VIDEO&&!videoStartPending&&controlOpens==0);g_application.player.buffering=false;JF360::UpdatePlaybackUI();assert(controlOpens==1);g_application.player.paused=false;JF360::UpdatePlaybackUI();g_application.player.paused=true;dialog.running=false;JF360::UpdatePlaybackUI();assert(controlOpens==2);g_windowManager.current=WINDOW_HOME;JF360::UpdatePlaybackUI();assert(g_windowManager.current==WINDOW_FULLSCREEN_VIDEO);
 reset();g_renderManager.uploaded=false;g_renderManager.drawn=false;Play(d,0,"480p",-1);assert(videoStartPending&&g_windowManager.current==WINDOW_FULLSCREEN_VIDEO&&mainVideoOwner==1);clockNow+=29999;JF360::CheckPlaybackError();assert(g_application.opened.size()==1);clockNow++;JF360::CheckPlaybackError();assert(g_application.opened.size()==2&&playbackRecoveryUsed&&playQuality=="360p");clockNow+=30000;JF360::CheckPlaybackError();assert(g_application.opened.size()==2&&!active&&g_application.stops==1&&JF360::notices.size()==1);g_renderManager.uploaded=g_renderManager.drawn=true;
 reset();Play(d,0,"480p",-1);clockNow+=60000;JF360::CheckPlaybackError();assert(active&&g_application.opened.size()==1);
 reset();d.type="Episode";Play(d,0,"720p",-1);assert(active&&g_windowManager.current==WINDOW_FULLSCREEN_VIDEO&&playBase==0);d.type="Movie";

 reset();g_application.answers.push_back(0);g_application.answers.push_back(1);Play(d,600,"480p",-1);
 assert(g_application.opened.size()==2&&active&&playbackRecoveryUsed&&playQuality=="360p"&&playBase==600&&g_application.stops==0);
 assert(g_application.opened[0].video.m_strTitle==d.title&&g_application.opened[0].mime.empty());
 assert(JF360::requests[0].find("quality=480p&start=6000000000")!=std::string::npos&&JF360::requests[1].find("quality=360p&start=6000000000")!=std::string::npos);
 reset();g_application.answers.push_back(0);g_application.answers.push_back(0);Play(d,0,"720p",-1);
 assert(g_application.opened.size()==2&&!active&&JF360::notices.size()==1&&JF360::notices[0]=="fixture decoder failure");
 reset();g_application.answers.push_back(0);Play(d,0,"360p",-1);assert(g_application.opened.size()==1&&!active&&JF360::notices.size()==1);
 reset();d.type="Audio";g_application.answers.push_back(0);Play(d,30,"480p",-1);assert(g_application.opened.size()==1&&g_application.opened[0].mime=="audio/mpeg"&&playQuality=="audio");d.type="Movie";
 reset();Play(d,600,"original",-1);assert(active);clockNow+=100;lastErrorTime=clockNow;lastPlayerError="decoder error";JF360::PlaybackEnded(false);JF360::CheckPlaybackError();
 assert(g_application.opened.size()==2&&playQuality=="480p"&&playBase==600&&active);
 clockNow+=100;lastErrorTime=clockNow;lastPlayerError="second error";JF360::PlaybackEnded(false);JF360::CheckPlaybackError();assert(g_application.opened.size()==2&&!active&&JF360::notices.size()==1);
 reset();Play(d,0,"480p",-1);active=false;JF360::PlaybackEnded(false);JF360::CheckPlaybackError();assert(g_application.opened.size()==1); // intentional stop is not retried
 reset();active=true;g_application.player.paused=true;g_application.answers.push_back(0);g_application.answers.push_back(1);Play(d,300,"720p",-1,true);assert(active&&g_application.opened.size()==2&&playBase==300&&g_application.player.paused);
 reset();JF360::requestFailure=true;Play(d,0,"480p",-1);assert(g_application.opened.empty()&&!changing&&!busy&&JF360::notices.size()==1);
 reset();d.type="TvChannel";d.duration=0;g_application.answers.push_back(0);g_application.answers.push_back(1);Play(d,500,"720p",-1);assert(active&&playBase==0&&playQuality=="360p"&&JF360::releasedLive.size()==1&&liveHeaderUntil>clockNow);assert(g_application.opened[0].video.m_strStatus=="livetv"&&g_application.opened[1].video.m_strStatus=="livetv");assert(JF360::requests[0].find("start=0&subtitle=-1")!=std::string::npos);
 reset();d.type="TvChannel";d.duration=0;Play(d,0,"480p",-1);JF360::requestFailure=true;Play(d,0,"480p",-1,true);assert(!active&&g_application.stops==1&&!mainVideoOwner&&JF360::releasedLive.size()==1);
 reset();d=movie();preparedReady=true;Play(d,0,"480p",-1);assert(active&&JF360::requests.empty()&&playSession=="prepared"&&preparedFinished==1);
 reset();d=movie();JF360::MediaSegment recap;recap.type="recap";recap.start=0;recap.end=20;d.segments.push_back(recap);Play(d,0,"480p",-1);
 JF360::UpdatePlaybackUI();JF360::CheckPlaybackError();assert(autoSeeks==0&&home.flags["jf.skipvisible"]&&properties["jf.skiplabel"]=="Skip recap"); // manual by default
 prefs.autoSkipRecap=true;g_application.player.paused=true;JF360::UpdatePlaybackUI();assert(!pendingSegmentSkip);g_application.player.paused=false;
 g_application.player.buffering=true;JF360::UpdatePlaybackUI();assert(!pendingSegmentSkip);g_application.player.buffering=false;
 JF360::UpdatePlaybackUI();assert(pendingSegmentSkip&&autoSeeks==0);g_application.player.buffering=true;JF360::CheckPlaybackError();assert(pendingSegmentSkip&&autoSeeks==0);g_application.player.buffering=false;g_application.player.paused=true;JF360::CheckPlaybackError();assert(pendingSegmentSkip&&autoSeeks==0);g_application.player.paused=false;JF360::CheckPlaybackError();assert(sought==20&&autoSeeks==1);
 JF360::UpdatePlaybackUI();JF360::CheckPlaybackError();assert(autoSeeks==1); // exactly one deferred seek while the player catches up
 reset();Play(d,0,"480p",-1);prefs.autoSkipRecap=true;JF360::UpdatePlaybackUI();assert(pendingSegmentSkip);playSession="replacement";JF360::CheckPlaybackError();assert(autoSeeks==0);
 reset();d.type="Episode";d.id="next";JF360::MediaSegment intro;intro.type="intro";intro.start=20;intro.end=50;d.segments.push_back(intro);
 prefs.autoSkipIntro=prefs.autoSkipRecap=true;
 g_windowManager.current=WINDOW_FULLSCREEN_VIDEO;preparedReady=true;Play(d,0,"480p",-1,true);
 JF360::UpdatePlaybackUI();JF360::CheckPlaybackError();
 assert(g_application.opened.size()==1&&playBase==50&&autoSeeks==0&&JF360::requests.empty()&&preparedFinished==1&&quietOpens==1);
 assert(!quietEpisodeHandoff&&!heldEpisodeFrame);
 reset();d.id="episode";d.type="Episode";d.next="next";d.duration=1260;d.segments.clear();
 JF360::MediaSegment outro;outro.type="outro";outro.start=1200;outro.end=1255;d.segments.push_back(outro);
 prefs.autoSkipIntro=prefs.autoSkipRecap=prefs.autoSkipOutro=true;Play(d,1199,"480p",-1);
 JF360::UpdatePlaybackUI();assert(!pendingEpisodeNext&&automaticHandoffs==0);
 playBase=1200;g_application.player.buffering=true;JF360::UpdatePlaybackUI();assert(!pendingEpisodeNext);
 g_application.player.buffering=false;preloadPending=true;JF360::UpdatePlaybackUI();assert(!pendingEpisodeNext&&!pendingSegmentSkip);
 preloadPending=false;JF360::UpdatePlaybackUI();assert(pendingEpisodeNext&&!pendingSegmentSkip&&!home.flags["jf.autoplayvisible"]);
 JF360::CheckPlaybackError();JF360::UpdatePlaybackUI();JF360::CheckPlaybackError();assert(automaticHandoffs==1&&autoSeeks==0);
 reset();d.segments.back().followedByChapter=true;
 prefs.autoSkipIntro=prefs.autoSkipRecap=prefs.autoSkipOutro=true;Play(d,1200,"480p",-1);
 JF360::UpdatePlaybackUI();assert(!pendingEpisodeNext&&pendingSegmentSkip);
 JF360::CheckPlaybackError();assert(automaticHandoffs==1&&autoSeeks==1&&sought==1255);
 std::cout<<"Production cold start/fullscreen/pause/Play/PlaybackEnded/CheckPlaybackError passed: bounded retry, same resume point, video/audio separation, original fallback, decoder failure, intentional stop, metadata failure and existing no-StopPlaying handoff. Xbox decoder/output not simulated.\n";
}
'''
# Keep namespace placement and source bodies exact; only platform collaborators are adapters.
cpp=OUT/'native_handoff_probe.cpp';cpp.write_text(stubs+detail+adapters+present+play+'\nnamespace JF360 {\n'+ui+ended+check+'\n}\n'+tests)
exe=OUT/'native_handoff_probe'
subprocess.run(['g++','-std=c++03','-O2','-I'+str(SRC/'xbmc360'),str(cpp),str(SRC/'xbmc360/jellyfin360/DirectClient.cpp'),'-o',str(exe)],check=True)
subprocess.run([str(exe)],check=True)
