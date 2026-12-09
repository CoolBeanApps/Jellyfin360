"""Compile real TV metadata/return/next/EOF/input bodies with host platform adapters."""
from pathlib import Path
import argparse, shutil, subprocess, tempfile
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-series-'))).resolve();O.mkdir(parents=True,exist_ok=True)
text=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
def section(start,end):
    at=text.index(start);return text[at:text.index(end,at)]
pre=r'''
void CancelNextPreload(){}
void CancelRelatedDiscovery(){}void CancelCaptionLoad(){}void CancelLiveMetadata(){}
#include <cassert>
#include <cstdlib>
#include <cstdio>
#include <string>
#include <vector>
#include <set>
#include <map>
#include <iostream>
#include "tinyxml.h"
#include "jellyfin360/SeriesPlayback.h"
#include "jellyfin360/LiveTV.h"
#include "jellyfin360/Protocol.h"
#include "jellyfin360/PlaybackFeedback.h"
#include "jellyfin360/PlaybackTimeline.h"
bool NextPreloadReady(const std::string&){return false;}
#define _snprintf snprintf
typedef unsigned int DWORD;typedef long LONG;
volatile LONG mainVideoOwner=0,pendingLiveReturn=0;std::vector<std::string> liveChannels;std::string liveScope;unsigned int liveChannelsAt=0;
struct RenderManager{bool uploaded,drawn;RenderManager():uploaded(true),drawn(true){}bool HasVideoFrame(){return uploaded;}bool HasRenderedFrame(){return drawn;}bool HasPresentedFrame(){return drawn;}}g_renderManager;
DWORD now=1000;DWORD GetTickCount(){return now;}
LONG InterlockedExchange(volatile LONG* p,LONG v){LONG old=*p;*p=v;return old;}
LONG InterlockedCompareExchange(volatile LONG* p,LONG v,LONG expected){LONG old=*p;if(old==expected)*p=v;return old;}
struct Lock{}logLock;struct CSingleLock{CSingleLock(Lock&){} };
struct CGUIWindowHome{std::string returned;void PlaybackReturn(const std::string& id){returned=id;}}home;CGUIWindowHome* HomeWindow(){return &home;}
struct Player{bool paused;Player():paused(false){}void Pause(){paused=!paused;}bool IsBuffering(){return false;}};
struct Application{Player player;Player* m_pPlayer;double at;int stops;bool live;Application():m_pPlayer(&player),at(0),stops(0),live(true){}bool IsPlaying(){return live;}double GetTime(){return at;}bool IsPaused(){return player.paused;}void StopPlaying(){stops++;}}g_application;
struct Preferences{bool autoSkipIntro,autoSkipRecap,autoSkipOutro;bool liveFavorites;std::string quality;bool autoplayEpisodes;Preferences():autoSkipIntro(false),autoSkipRecap(false),autoSkipOutro(false),liveFavorites(false),quality("480p"),autoplayEpisodes(true){}}prefs;
bool videoStartPending=false,active=false,changing=false,busy=false,musicOpen=false,pauseControlsShown=false,focusTimeline=false,playbackRecoveryUsed=false;
double playBase=0,recoveryPosition=0,failedReplayAt=0;DWORD ratingUntil=0,lastErrorTime=0,playOpenedAt=0;
std::string playSession,lastPlayerError,playQuality="480p",failedReplayPath,pendingEpisodeItem;int playSubtitle=-1,opened=0,controls=0;double sought=-1;
volatile LONG pendingNext=0,pendingFailure=0,failedReplay=0,pendingEpisodeNext=0,pendingEpisodeReturn=0;
bool PreparedNextDetails(const std::string&,TiXmlDocument&){return false;}
const int WINDOW_HOME=10000,WINDOW_FULLSCREEN_VIDEO=12005;struct Windows{int window;Windows():window(WINDOW_FULLSCREEN_VIDEO){}int GetActiveWindow(){return window;}void ActivateWindow(int id){window=id;}}g_windowManager;
JF360::EpisodeAutoplay episodeAutoplay;JF360::SegmentSkipper segmentSkipper;volatile LONG pendingSegmentSkip=0;double pendingSegmentEnd=0;std::string pendingSegmentSession,pendingSegmentType;JF360::SeekFeedback seekFeedback;
std::map<std::string,std::string> props,xml;
void Prop(const char* k,const std::string& v){props[k]=v;}
std::string T(const TiXmlElement* e,const char* n){const TiXmlElement* v=e?e->FirstChildElement(n):NULL;return v&&v->GetText()?v->GetText():"";}
namespace JF360{
 void ReleaseLiveSession(const std::string&){}
 std::string account="fixture-user";bool IsBusy(){return busy;}bool Connection(Config& c){c.server="http://server";c.userId=account;c.token="fixture-token";return true;}void CaptureLog(int,const char*){}void NoticeUI(const std::string&,const std::string& =""){assert(false);}
 std::string Encode(const std::string& s){return s;}std::string Query(const std::string& s,const char*){size_t at=s.find("session=");return at==std::string::npos?"":s.substr(at+8);}
 bool Request(const std::string& route,TiXmlDocument& d,std::string&){if(route.find("/v1/live-channels.xml")==0){assert(xml.count("channels"));d.Parse(xml["channels"].c_str());return !d.Error();}std::string id=route.substr(route.find("id=")+3);assert(xml.count(id));d.Parse(xml[id].c_str());return !d.Error();}
}
int favoritesOpened=0;void LiveFavorites(){favoritesOpened++;}
enum{KEY_BUTTON_DPAD_DOWN=271,KEY_BUTTON_X=1,KEY_BUTTON_Y,KEY_BUTTON_LEFT_SHOULDER,KEY_BUTTON_RIGHT_SHOULDER,ACTION_PREV_ITEM,ACTION_PAUSE,ACTION_STOP,ACTION_NAV_BACK,ACTION_PREVIOUS_MENU,ACTION_SHOW_OSD,ACTION_CONTEXT_MENU,ACTION_MOVE_UP,ACTION_MOVE_DOWN,ACTION_STEP_BACK,ACTION_SMALL_STEP_BACK,ACTION_STEP_FORWARD,ACTION_BIG_STEP_BACK,ACTION_BIG_STEP_FORWARD,ACTION_ANALOG_SEEK_FORWARD,ACTION_ANALOG_SEEK_BACK,ACTION_NEXT_ITEM};
void Controls(){controls++;}void Seek(double s){sought=s;}void SeekAbsolute(double at,bool=false){sought=at;g_application.at=at-playBase;}
bool AdvanceMusic(bool){assert(false);return false;}
'''
detail=section('struct Detail {','Detail detail,playing,hero,pendingHero;')
state=r'''
Detail playing;std::map<std::string,Detail> watchedEpisodes;std::map<std::string,DWORD> watchedAt;std::map<std::string,Detail> watchedItems;std::map<std::string,DWORD> watchedItemAt;std::string watchConnection;
'''
remember=section('double Position(){','int Select(')
update=r'''
void UpdatePosition(){RememberEpisode();}
bool retainedVideo=false;
void Play(const Detail& d,double at,const std::string& quality,int,bool keepVideo=false,bool=false,bool=false){opened++;retainedVideo=keepVideo;playing=d;playBase=at;g_application.at=0;active=true;playQuality=quality;char s[32];sprintf(s,"session%d",opened);playSession=s;episodeAutoplay.Begin(d.id,d.next,d.duration,d.segments);pendingEpisodeNext=0,pendingEpisodeReturn=0;}
'''
read=section('void MergeMediaMetadata(', 'void PresentVideo(){')
next_stop=section('bool StartLive(','bool ParseList(const TiXmlElement* root,CFileItemList* list);')
buttons=section('bool PlaybackButton(int button)', 'void UpdatePlaybackUI()')
action=section('bool PlaybackAction(int action)', 'void CaptureLog(int level,')
tests=r'''
std::string episode(const char* id,const char* next){return std::string("<details><id>")+id+"</id><type>Episode</type><title>Episode title</title><seriesid>show</seriesid><seasonid>season</seasonid><next>"+next+"</next><duration>1260</duration><resume>900000000</resume><segments><segment type='intro' start='20' end='80'/><segment type='outro' start='1200' end='1260'/></segments></details>";}
std::string path(){return "http://server/Videos/episode/stream.ts?jf360_kind=video&jf360_session="+playSession;}
int main(){
 xml["movie"]="<details><id>movie</id><type>Movie</type><title>Long movie</title><duration>10800</duration><resume>36000000000</resume></details>";
 xml["book"]="<details><id>book</id><type>AudioBook</type><title>Book</title><duration>7200</duration><resume>1230000000</resume><sourceid>book-source</sourceid><chapters><chapter start='0' name='Opening'/><chapter start='100' name='Part 2'/></chapters><audios known='true'><track index='0'>English</track></audios></details>";
 Detail book;assert(ReadDetail("book",book)&&book.book&&book.type=="Audio"&&book.resume==123&&book.chapters.size()==2&&book.audioIds[0]==0);Play(book,book.resume,"audio",-1);g_application.at=77;StopPlayback();assert(home.returned=="book");assert(ReadDetail("book",book)&&book.resume==200);
 Detail movie;assert(ReadDetail("movie",movie)&&movie.resume==3600);Play(movie,3600,prefs.quality,-1);g_application.at=5400;StopPlayback();assert(home.returned=="movie");assert(ReadDetail("movie",movie)&&movie.resume==9000);
 Play(movie,movie.resume,prefs.quality,-1);assert(playBase==9000);g_application.at=300;recoveryPosition=9300;g_application.live=false;g_application.at=0;StopPlayback();g_application.live=true;assert(ReadDetail("movie",movie)&&movie.resume==9300);
 Play(movie,10798,prefs.quality,-1);recoveryPosition=10800;g_application.live=false;std::string finished=path();assert(JF360::HandleMusicPlaybackEvent(finished,true));JF360::CheckPlaybackError();g_application.live=true;assert(ReadDetail("movie",movie)&&movie.resume==0);
 JF360::account="another-user";assert(ReadDetail("movie",movie)&&movie.resume==3600);JF360::account="fixture-user";assert(ReadDetail("movie",movie)&&movie.resume==3600);g_application.stops=0;
 xml["one"]=episode("one","two");xml["two"]=episode("two","three");xml["three"]=episode("three","");
 xml["show"]="<details><id>show</id><type>Series</type><continueid>one</continueid><continueresume>900000000</continueresume></details>";
 Detail first;assert(ReadDetail("one",first)&&first.segments.size()==2&&first.seriesId=="show"&&first.seasonId=="season");Play(first,90,prefs.quality,-1);g_application.at=45;UpdatePosition();
 Next();assert(playing.id=="two"&&playBase==0);g_application.at=37;StopPlayback();assert(!active&&home.returned=="two"&&g_application.stops==1);
 Detail series;assert(ReadDetail("show",series)&&series.continueId=="two"&&series.resume==37);Detail second;assert(ReadDetail("two",second)&&second.resume==37);
 now+=60001;assert(ReadDetail("show",series)&&series.continueId=="one"); // remote-device updates can supersede short local race protection
 JF360::MediaSegment recap;recap.type="recap";recap.start=0;recap.end=20;second.segments.push_back(recap);
 Play(second,0,prefs.quality,-1);sought=-1;g_application.at=5;assert(JF360::PlaybackButton(KEY_BUTTON_X)&&sought==20);
 sought=-1;g_application.at=30;assert(JF360::PlaybackButton(KEY_BUTTON_X)&&sought==80);
 assert(JF360::PlaybackAction(ACTION_PAUSE)&&g_application.IsPaused()&&controls==1);assert(JF360::PlaybackAction(ACTION_PAUSE)&&!g_application.IsPaused());
 g_application.at=1200;episodeAutoplay.Update(1200,false,true,now);assert(JF360::PlaybackButton(KEY_BUTTON_Y)&&episodeAutoplay.Cancelled());
 recoveryPosition=1234;g_application.live=false;g_application.at=0;RememberEpisode();assert(watchedEpisodes["show"].resume==1234);g_application.live=true;
 std::string current=path();JF360::PlaybackEnded(true);assert(active);assert(JF360::HandleMusicPlaybackEvent(current,true)&&!active&&!pendingEpisodeNext);JF360::CheckPlaybackError();assert(playing.id=="two");
 episodeAutoplay.Clear();Play(first,0,prefs.quality,-1);current=path();assert(!JF360::HandleMusicPlaybackEvent("http://server/Videos/episode/stream.ts?jf360_kind=video&jf360_session=stale",true)&&active);
 JF360::PlaybackEnded(true);assert(active);assert(JF360::HandleMusicPlaybackEvent(current,true)&&pendingEpisodeNext);busy=true;JF360::CheckPlaybackError();assert(pendingEpisodeNext&&playing.id=="one");busy=false;JF360::CheckPlaybackError();assert(playing.id=="two"&&active&&playBase==0);int count=opened;
 assert(!JF360::HandleMusicPlaybackEvent(current,true));JF360::CheckPlaybackError();assert(opened==count);
 prefs.autoplayEpisodes=false;current=path();assert(JF360::HandleMusicPlaybackEvent(current,true)&&!pendingEpisodeNext);JF360::CheckPlaybackError();assert(opened==count&&g_windowManager.window==WINDOW_HOME);
 prefs.autoplayEpisodes=true;Play(first,0,prefs.quality,-1);current=path();StopPlayback();assert(JF360::HandleMusicPlaybackEvent(current,true)&&!pendingEpisodeNext);JF360::CheckPlaybackError();assert(!active);
 Play(first,0,prefs.quality,-1);g_application.at=1200;episodeAutoplay.Update(1200,false,true,now);assert(JF360::PlaybackButton(KEY_BUTTON_X)&&playing.id=="two"&&!retainedVideo);
 Play(first,0,prefs.quality,-1);g_application.at=1200;
 assert(episodeAutoplay.Update(1200,false,true,now,true));pendingEpisodeItem=playing.id;pendingEpisodeNext=1;
 JF360::CheckPlaybackError();assert(playing.id=="two"&&playBase==0&&retainedVideo);
 xml["channels"]="<channels><id>channelA</id><id>channelB</id><id>channelA</id></channels>";
 xml["channelA"]="<details><id>channelA</id><type>TvChannel</type><title>Live News</title><channelname>News Channel</channelname><channelnumber>2.1</channelnumber><channellogo>channelA.jpg</channellogo></details>";
 xml["channelB"]="<details><id>channelB</id><type>TvChannel</type><title>Sport</title><channelname>Sports Channel</channelname><channelnumber>10</channelnumber></details>";
 assert(StartLive("channelA")&&playing.type=="TvChannel"&&playBase==0&&liveChannels.size()==2);assert(playing.channelName=="News Channel"&&playing.channelNumber=="2.1"&&playing.channelLogo=="channelA.jpg");
 sought=-1;assert(JF360::PlaybackAction(ACTION_STEP_FORWARD)&&playing.id=="channelB"&&sought==-1);assert(JF360::PlaybackAction(ACTION_STEP_FORWARD)&&playing.id=="channelA");
 assert(JF360::PlaybackButton(KEY_BUTTON_DPAD_DOWN)&&favoritesOpened==1);assert(JF360::PlaybackAction(ACTION_MOVE_DOWN)&&favoritesOpened==2);assert(JF360::PlaybackAction(ACTION_PREV_ITEM)&&playing.id=="channelB");assert(JF360::PlaybackButton(KEY_BUTTON_RIGHT_SHOULDER)&&playing.id=="channelA");assert(JF360::PlaybackButton(KEY_BUTTON_LEFT_SHOULDER)&&playing.id=="channelB");
 count=opened;busy=true;assert(JF360::PlaybackAction(ACTION_NEXT_ITEM)&&opened==count);busy=false;Next();assert(playing.id=="channelA"&&playBase==0);
 assert(JF360::AdjacentLiveChannel(std::vector<std::string>(),"missing",1)==-1);std::vector<std::string> one(1,"only");assert(JF360::AdjacentLiveChannel(one,"only",1)==-1);assert(JF360::AdjacentLiveChannel(liveChannels,"missing",-1)==-1);
 current=path();g_windowManager.window=WINDOW_FULLSCREEN_VIDEO;JF360::PlaybackEnded(true);assert(active);assert(JF360::HandleMusicPlaybackEvent(current,true)&&!active&&pendingLiveReturn&&!pendingNext&&!pendingEpisodeNext);JF360::CheckPlaybackError();assert(g_windowManager.window==WINDOW_HOME&&!active);
 std::cout<<"Production TV metadata, return, Next, Stop, pause and controller bodies passed: current episode/position, short stale-XML protection, remote refresh, start-next at zero, actual skip bounds, cancel through EOF, deferred busy handoff, stale/double callbacks, autoplay Off and user Stop. Platform player/network are adapters; Xbox output not simulated.\n";
}
'''
cpp=O/'series_controls_probe.cpp';cpp.write_text(pre+detail+state+remember+update+read+next_stop+'\nnamespace JF360 {\n'+buttons+action+'\n}\n'+tests)
with tempfile.TemporaryDirectory(prefix='jf360-series-xml-') as directory:
    t=Path(directory)
    for f in (S/'xbmc360/guilib/tinyxml').iterdir():
        if f.is_file():shutil.copy2(f,t/f.name)
    f=t/'tinyxml.cpp';f.write_text(f.read_text().replace('#define USE_XBMC_FILESYSTEM','// Host adapter uses stdio'))
    exe=O/'series_controls_probe'
    subprocess.run(['g++','-std=c++03','-O2','-I'+str(t),'-I'+str(S/'xbmc360'),str(cpp),str(t/'tinyxml.cpp'),str(t/'tinyxmlparser.cpp'),str(t/'tinyxmlerror.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
exe=O/'series_playback_probe'
subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360'),str(Path(__file__).resolve().parents[1]/'native/series_playback_probe.cpp'),'-o',str(exe)],check=True)
subprocess.run([str(exe)],check=True)
