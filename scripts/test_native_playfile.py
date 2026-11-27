#!/usr/bin/env python3
"""Execute the complete production CApplication::PlayFile and stop callback.

The player/device are host collaborators. This tests success at first Present,
not only a bridge Play wrapper that assumes the player succeeded.
"""
from pathlib import Path
import argparse,subprocess,tempfile,os
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);p.add_argument('--app-source',type=Path);a=p.parse_args()
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-playfile-'))).resolve();O.mkdir(parents=True,exist_ok=True)
t=(a.app_source or S/'xbmc360/Application.cpp').read_text()
def section(start,end):i=t.index(start);return t[i:t.index(end,i)]
play=section('bool CApplication::PlayFile(const CFileItem&','bool CApplication::IsPlaying() const')
stop=section('void CApplication::OnPlayBackStopped()','bool CApplication::PlayFile(const CFileItem&')
pre=r'''
#include <cassert>
#include <string>
#include <vector>
#include <iostream>
#include <thread>
#include <future>
#include <mutex>
typedef unsigned DWORD;const int LOGERROR=4,LOGDEBUG=0,LOGNOTICE=2;
DWORD now=1000;DWORD GetTickCount(){return now;}void Sleep(unsigned n){now+=n;}
struct CCriticalSection{std::recursive_mutex mutex;};thread_local unsigned graphicsDepth=0;
CCriticalSection g_graphicsContext;
void lock(){g_graphicsContext.mutex.lock();graphicsDepth++;}void unlock(){assert(graphicsDepth);graphicsDepth--;g_graphicsContext.mutex.unlock();}
struct CSingleExit{unsigned n;CSingleExit(CCriticalSection&):n(graphicsDepth){while(graphicsDepth)unlock();}~CSingleExit(){for(unsigned i=0;i<n;i++)lock();}};
struct CLog{static void Log(int,const char*,...){} };
namespace CTimeUtils{void UpdateFrameTime(){}}
struct StreamDetails{double GetVideoDuration(){return 10;}};
struct CVideoInfoTag{StreamDetails m_streamDetails;bool HasStreamDetails(){return true;}};
struct CFileItem{std::string path,mime;long m_lStartOffset=0;CVideoInfoTag tag;bool IsVideo()const{return mime!="audio/mpeg";}const std::string& GetPath()const{return path;}const std::string& GetMimeType()const{return mime;}CVideoInfoTag* GetVideoInfoTag(){return &tag;}};
struct CBookmark{double timeInSeconds=17;std::string playerState;};
const int STARTOFFSET_RESUME=-1;struct CVideoDatabase{void Open(){}void Close(){}bool GetResumeBookMark(const std::string&,CBookmark&){return true;}};
struct CPlayerOptions{double starttime=0;std::string state;bool fullscreen=false;};
struct RenderManager{bool presented=false;bool HasPresentedFrame(){return presented;}bool IsStarted(){return true;}}g_renderManager;
const int WINDOW_HOME=10000,WINDOW_FULLSCREEN_VIDEO=12005,WINDOW_VISUALISATION=12006,GUI_MSG_PLAYBACK_STOPPED=1;
struct CGUIMessage{CGUIMessage(int,int,int){}void SetStringParam(const std::string&){} };
struct Windows{int current=WINDOW_HOME,renders=0,presentAfter=3,notifications=0;bool failedPresent=false;int GetActiveWindow(){return current;}void ActivateWindow(int w){current=w;}void ProcessRenderLoop(bool only){assert(only&&graphicsDepth==0);renders++;if(presentAfter>=0&&renders>=presentAfter&&!failedPresent)g_renderManager.presented=true;}void SendThreadMessage(CGUIMessage&){notifications++;}}g_windowManager;
struct Audio{void Enable(bool){}}g_audioManager;struct Python{void OnPlayBackStopped(){}}g_pythonParser;
namespace JF360{bool mainVideo=true;bool MainThreadVideo(){return mainVideo;}void PlaybackEnded(bool){}}
struct CApplication;
struct Player{CApplication* app;bool playing=false,openOK=true,prepared=false,failBeforeFrame=false;int closes=0,opens=0;CPlayerOptions options;
 Player(CApplication* app):app(app){}bool OpenFile(const CFileItem&,const CPlayerOptions&);void CloseFile();bool IsPlaying(){return playing;}bool GetStreamDetails(StreamDetails&){return true;}};
typedef int PLAYERCOREID;const int EPC_NONE=0,EPC_DVDPLAYER=1,EPC_PAPLAYER=2;
struct CApplication{bool m_bPlaybackStarting=false;CFileItem current;CFileItem* m_itemCurrentFile=&current;int m_iPlaySpeed=1,m_nextPlaylistItem=-1,m_eCurrentPlayer=EPC_DVDPLAYER,started=0,ended=0;Player* m_pPlayer;
 CApplication():m_pPlayer(new Player(this)){}~CApplication(){delete m_pPlayer;}bool PlayFile(const CFileItem&,bool=false);void OnPlayBackStopped();bool IsPlayingAudio(){return m_pPlayer->playing&&current.mime=="audio/mpeg";}bool IsPlayingVideo(){return m_pPlayer->playing&&current.mime!="audio/mpeg";}bool IsPlaying(){return m_pPlayer&&m_pPlayer->playing;}void SetPlaySpeed(int s){m_iPlaySpeed=s;}void SwitchToFullScreen(){g_windowManager.current=WINDOW_FULLSCREEN_VIDEO;}void OnPlayBackStarted(){assert(!JF360::mainVideo||current.mime=="audio/mpeg"||g_renderManager.presented);started++;}void OnPlayBackEnded(){ended++;}void SaveFileState(){}
};
struct CPlayerCoreFactory{static int GetDefaultPlayer(const CFileItem&){return EPC_DVDPLAYER;}static Player* CreatePlayer(int,CApplication& a){return new Player(&a);}};
bool Player::OpenFile(const CFileItem&,const CPlayerOptions& o){
 opens++;options=o;if(!openOK)return false;
 // Cold initialization really needs graphics from a different thread.
 auto work=std::async(std::launch::async,[&]{g_graphicsContext.mutex.lock();prepared=true;g_graphicsContext.mutex.unlock();});
 assert(work.wait_for(std::chrono::seconds(1))==std::future_status::ready);work.get();
 playing=!failBeforeFrame;return true;
}
void Player::CloseFile(){assert(app->m_bPlaybackStarting);playing=false;closes++;app->OnPlayBackStopped();}
'''
tests=r'''
void reset(){assert(graphicsDepth==0);now=1000;g_renderManager.presented=false;g_windowManager=Windows();JF360::mainVideo=true;}
CFileItem movie(long offset=0){CFileItem f;f.path="http://bridge/v1/stream/fresh.ts?session=test";f.mime="video/mp2t";f.m_lStartOffset=offset;return f;}
int main(){
 for(unsigned depth=0;depth<=2;depth+=2){reset();CApplication app;for(unsigned i=0;i<depth;i++)lock();assert(app.PlayFile(movie()));assert(graphicsDepth==depth&&g_windowManager.renders==3&&app.started==1&&g_renderManager.presented&&app.m_pPlayer->options.starttime==0&&app.m_pPlayer->prepared);for(unsigned i=0;i<depth;i++)unlock();}
 reset();{CApplication app;assert(app.PlayFile(movie(75*72)));assert(app.m_pPlayer->options.starttime==72&&g_renderManager.presented&&app.started==1);}
 reset();{CApplication app;g_windowManager.presentAfter=-1;assert(!app.PlayFile(movie()));assert(now==31000&&app.m_pPlayer->closes==1&&app.started==0&&!app.m_bPlaybackStarting&&g_windowManager.notifications==0&&!app.IsPlaying());}
 reset();{CApplication app;g_windowManager.failedPresent=true;assert(!app.PlayFile(movie()));assert(app.started==0&&app.m_pPlayer->closes==1&&g_windowManager.notifications==0);}
 reset();{CApplication app;app.m_pPlayer->failBeforeFrame=true;assert(!app.PlayFile(movie()));assert(app.m_pPlayer->closes==1&&g_windowManager.renders==0&&g_windowManager.notifications==0);}
 reset();{CApplication app;app.m_pPlayer->openOK=false;assert(!app.PlayFile(movie()));assert(g_windowManager.renders==0&&app.started==0);}
 reset();{CApplication app;CFileItem audio=movie();audio.mime="audio/mpeg";assert(app.PlayFile(audio));assert(g_windowManager.renders==0&&app.started==1);}
 reset();{CApplication app;JF360::mainVideo=false;assert(app.PlayFile(movie()));assert(g_windowManager.renders==0&&app.started==1);}
 std::cout<<"Complete production PlayFile passed: cold worker graphics initialization under recursive caller locks; fresh Play and Resume wait for successful Present; no-frame, failed-Present and decoder-stop rejection; failed-session callback suppression; music separation.\n";
}
'''
f=O/'native_playfile_probe.cpp';f.write_text(pre+stop+play+tests);exe=O/'native_playfile_probe'
subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-pthread',str(f),'-o',str(exe)],check=True)
env=os.environ.copy();env["ASAN_OPTIONS"]="detect_leaks=0"
subprocess.run([str(exe)],check=True,timeout=20,env=env)
