#!/usr/bin/env python3
"""Execute production video presentation/buffer bodies with host D3D/thread adapters.

These checks exercise ordering, failure results and exclusion, not Xbox GPU output.
"""
from pathlib import Path
import argparse, subprocess, tempfile
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
S=a.source.resolve()/'xbmc360';O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-render-'))).resolve();O.mkdir(parents=True,exist_ok=True)
def body(path,signature):
    text=(S/path).read_text();start=text.index(signature);at=text.index('{',start);level=1;end=at+1
    while level:
        level+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]+'\n'
def run(name,text):
    f=O/(name+'.cpp');f.write_text('#include "jellyfin360/Version.h"\n'+text);exe=O/name
    subprocess.run(['g++','-std=c++17','-O2','-pthread','-I'+str(S),str(f),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=20)
locks=r'''
#include <cassert>
#include <atomic>
#include <thread>
#include <chrono>
#include <mutex>
#include <map>
#include <vector>
#include <string>
#include <iostream>
#include <cstring>
#include <cstdarg>
typedef unsigned int DWORD;typedef long LONG;
LONG InterlockedIncrement(volatile LONG* p){return ++*p;}LONG InterlockedExchange(volatile LONG* p,LONG v){LONG old=*p;*p=v;return old;}
struct CCriticalSection{std::recursive_mutex mutex;unsigned deviceDepth=0;};
thread_local std::map<CCriticalSection*,unsigned> depths;
void EnterCriticalSection(CCriticalSection& s){s.mutex.lock();depths[&s]++;}
void LeaveCriticalSection(CCriticalSection& s){assert(depths[&s]);depths[&s]--;s.mutex.unlock();}
unsigned ExitCriticalSection(CCriticalSection& s){assert(!s.deviceDepth);unsigned n=depths[&s];while(depths[&s])LeaveCriticalSection(s);return n;}
bool OwningCriticalSection(CCriticalSection& s){return depths[&s]!=0;}
void RestoreCriticalSection(CCriticalSection& s,unsigned n){while(n--)EnterCriticalSection(s);}
struct CSingleLock{CCriticalSection& s;CSingleLock(CCriticalSection& s):s(s){EnterCriticalSection(s);}~CSingleLock(){LeaveCriticalSection(s);}};
struct CSingleExit{CCriticalSection& s;unsigned n;CSingleExit(CCriticalSection& s):s(s),n(ExitCriticalSection(s)){}~CSingleExit(){RestoreCriticalSection(s,n);}};
const int LOGNOTICE=2,LOGERROR=4;struct CLog{static void Log(int,const char*,...){} };
'''
rm=locks+r'''
#include "jellyfin360/VideoMetrics.h"
struct Graphics:CCriticalSection{int cleared=0;void Clear(DWORD color){assert(color==0xff000000);cleared++;}}g_graphicsContext;
struct YV12Image{unsigned char* plane[3];};
struct Renderer{bool fail=false;int rendered=0,released=0;unsigned char pixel=0;bool GetImage(YV12Image* i){CSingleLock g(g_graphicsContext);if(fail)return false;i->plane[0]=&pixel;return true;}void ReleaseImage(){released++;}void RenderUpdate(bool,DWORD,DWORD){CSingleLock g(g_graphicsContext);assert(pixel==42);rendered++;}};
struct CRenderManager{Renderer* m_pRenderer=NULL;CCriticalSection m_frameSection;volatile LONG m_displaySerial=0,m_frameSerial=0,m_drawnFrame=0,m_presentedFrame=0;DWORD m_imageGraphicsDepth=0;JF360::PresentedFrameRate m_frameRate;
 int GetImage(YV12Image*);void ReleaseImage();void ResetVideoFrame();void RenderUpdate(bool,DWORD=0,DWORD=255);bool HasVideoFrame(){return m_frameSerial!=0;}};
'''
for name in ['int CRenderManager::GetImage(','void CRenderManager::ReleaseImage()','void CRenderManager::ResetVideoFrame()','void CRenderManager::RenderUpdate(']:rm+=body('cores/VideoRenderers/RenderManager.cpp',name)
rm+=r'''
int main(){
 CRenderManager r;YV12Image image={};assert(r.GetImage(&image)==-1&&depths[&r.m_frameSection]==0);r.RenderUpdate(true);assert(g_graphicsContext.cleared==1);
 Renderer renderer;r.m_pRenderer=&renderer;renderer.fail=true;EnterCriticalSection(g_graphicsContext);EnterCriticalSection(g_graphicsContext);
 assert(r.GetImage(&image)==-1&&depths[&g_graphicsContext]==2&&depths[&r.m_frameSection]==0&&!r.HasVideoFrame());renderer.fail=false;
 assert(r.GetImage(&image)==0&&depths[&g_graphicsContext]==0&&depths[&r.m_frameSection]==1);*image.plane[0]=42;r.ReleaseImage();assert(r.HasVideoFrame()&&depths[&g_graphicsContext]==2&&depths[&r.m_frameSection]==0);
 LeaveCriticalSection(g_graphicsContext);LeaveCriticalSection(g_graphicsContext);
 r.RenderUpdate(false);assert(renderer.rendered==1);r.ResetVideoFrame();assert(!r.HasVideoFrame());r.RenderUpdate(true);assert(renderer.rendered==1&&g_graphicsContext.cleared==2);
 std::atomic<bool> copying(false),done(false);std::thread uploader([&]{YV12Image i;assert(r.GetImage(&i)==0);copying=true;std::this_thread::sleep_for(std::chrono::milliseconds(80));*i.plane[0]=42;done=true;r.ReleaseImage();});
 while(!copying)std::this_thread::yield();EnterCriticalSection(g_graphicsContext);{CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(r.m_frameSection);CSingleLock graphics(g_graphicsContext);r.RenderUpdate(false);assert(done&&renderer.rendered==2);}assert(depths[&g_graphicsContext]==1);LeaveCriticalSection(g_graphicsContext);uploader.join();
 std::cout<<"Production RenderManager passed: -1 upload failures, black before first frame, recursive lock restoration and concurrent copy/draw exclusion.\n";
}
''';run('render_buffer_probe',rm)
app=locks+r'''
std::vector<std::string> events;void event(const char* s){events.push_back(s);}const int WINDOW_FULLSCREEN_VIDEO=12005,WINDOW_HOME=10000,HDTV_720p=1;typedef int RESOLUTION;
bool SUCCEEDED(int hr){return hr>=0;}bool FAILED(int hr){return hr<0;}typedef int HRESULT;void RenderJellyfinBuildLabel();
struct Device{void BeginScene(){event("begin");}void EndScene(){event("end");}int presentResult=0;int Present(void*,void*,void*,void*){event("present");return presentResult;}}device;
struct Graphics:CCriticalSection{bool full=false;void Lock(){EnterCriticalSection(*this);}void Unlock(){LeaveCriticalSection(*this);}void TLock(){Lock();deviceDepth++;}void TUnlock(){assert(deviceDepth);deviceDepth--;Unlock();}void ApplyStateBlock(){event("gui state");}int GetWidth(){return 1280;}int GetHeight(){return 720;}RESOLUTION GetVideoResolution(){return 1;}void SetFullScreenViewWindow(RESOLUTION&){event("video bounds");}void SetRenderingResolution(RESOLUTION,bool){event("matrix");}bool IsFullScreenVideo(){return full;}}g_graphicsContext;
typedef std::vector<unsigned> vecText;const int XBFONT_RIGHT=1;std::string buildLabel;
struct CGUIFont{void DrawText(float,float,unsigned,unsigned,const vecText& text,int,float){buildLabel.clear();for(unsigned c:text)buildLabel+=(char)c;}}font;struct FontManager{CGUIFont* GetFont(const char*){return &font;}}g_fontManager;
struct CGUIWindowFullScreen{void RenderFullScreen(){event("hud");}}screen;
struct Windows{int current=WINDOW_HOME;int GetActiveWindow(){return current;}void UpdateModelessVisibility(){event("visibility");}void Render(){event("home");}void RenderDialogs(){event("dialogs");}void* GetWindow(int){return &screen;}}g_windowManager;
struct RenderManager{int commits=0;void VideoFramePresented(){commits++;}CCriticalSection frame;CCriticalSection& FrameSection(){return frame;}void RenderUpdate(bool clear){assert(clear&&depths[&frame]&&depths[&g_graphicsContext]);event("video");}}g_renderManager;
struct LARGE_INTEGER{long long QuadPart;};
bool QueryPerformanceFrequency(LARGE_INTEGER* v){v->QuadPart=1000;return true;}
bool QueryPerformanceCounter(LARGE_INTEGER* v){static long long ticks=0;v->QuadPart=ticks+=4;return true;}
namespace JF360{bool mainVideo=false,opaqueArt=false,debug=false;double draw=-1;void RecordUIFrame(double ms){draw=ms;}bool DebugOverlayVisible(){return debug;}bool SearchPageActive(){return false;}bool MainThreadVideo(){return mainVideo;}bool OpaqueArtworkScreensaver(){return opaqueArt;}}
void Sleep(int){event("sleep");}struct Info{void ResetCache(){event("cache");}}g_infoManager;
struct CApplication{Device* m_pd3dDevice=&device;bool video=true,paused=false;bool IsPlayingVideo(){return video;}bool IsPlaying(){return true;}bool IsPaused(){return paused;}void ResetScreenSaver(){event("screensaver");}void RenderMemoryStatus(){}void DoRender();void Render();void DoRenderFullScreen(){event("legacy overlay");}}g_application;
namespace CTimeUtils{int timeGetTime(){return 0;}};
#define SAFE_RELEASE(x) ((void)0)
struct CApplicationRenderer{int m_time=0,m_lpSurface=0;void Disable(){}void Enable(){}void UpdateBusyCount(){}void Render(bool bFullscreen=false);}g_ApplicationRenderer;
'''
app+=body('Application.cpp','void RenderJellyfinBuildLabel()')+body('ApplicationRenderer.cpp','void CApplicationRenderer::Render(')+body('Application.cpp','void CApplication::DoRender()')+body('Application.cpp','void CApplication::Render()')
app+=r'''
int count(const char* s){int n=0;for(const auto& e:events)n+=e==s;return n;}
int index(const char* s){for(unsigned n=0;n<events.size();n++)if(events[n]==s)return n;return -1;}
int main(){
 JF360::mainVideo=true;g_windowManager.current=WINDOW_FULLSCREEN_VIDEO;g_graphicsContext.full=true;
 for(int pause=0;pause<2;pause++){events.clear();g_application.paused=pause;g_application.Render();assert(count("home")==0&&count("video")==1&&count("present")==1&&count("hud")==1&&index("video")<index("hud")&&index("hud")<index("dialogs")&&index("dialogs")<index("end")&&index("end")<index("present")&&count("sleep")==0);}
 events.clear();JF360::opaqueArt=true;int framesBeforeArt=g_renderManager.commits;g_application.Render();
 assert(count("home")==0&&count("video")==0&&count("hud")==0&&count("dialogs")==1&&count("present")==1&&g_renderManager.commits==framesBeforeArt);
 events.clear();JF360::opaqueArt=false;g_application.Render();assert(count("video")==1&&count("hud")==1&&count("present")==1);
 events.clear();{CSingleLock frame(g_renderManager.frame);g_graphicsContext.TLock();g_ApplicationRenderer.Render(true);assert(g_graphicsContext.deviceDepth==1);g_graphicsContext.TUnlock();}assert(count("legacy overlay")==1);
 events.clear();g_windowManager.current=WINDOW_HOME;g_application.Render();assert(count("home")==0&&count("video")==1&&count("present")==1&&count("hud")==0);
 events.clear();g_windowManager.current=11000;g_application.Render();assert(count("home")==1&&count("video")==0&&count("present")==1);
 events.clear();g_windowManager.current=WINDOW_HOME;g_graphicsContext.full=false;JF360::mainVideo=false;g_application.video=false;g_application.Render();assert(count("home")==1&&count("video")==0&&count("present")==1);
 JF360::debug=true;g_application.Render();assert(JF360::draw==4.0);JF360::debug=false;
 events.clear();JF360::mainVideo=true;g_application.video=true;device.presentResult=-1;int committed=g_renderManager.commits;g_application.Render();assert(g_renderManager.commits==committed);device.presentResult=0;
 assert(buildLabel==JF360_APP_NAME " " JF360_VERSION);
 events.clear();g_application.m_pd3dDevice=NULL;g_application.Render();assert(count("present")==0);
 std::cout<<"Production Application/ApplicationRenderer passed: one GUI-thread frame for video, HUD and dialogs; no Home draw under active video; paused/playing/menu/audio paths.\n";
}
''';run('presentation_probe',app)
display=(S/'Application.cpp').read_text()
display=display[display.index('// Transfer the resolution information to our graphics context'):display.index('\n\tm_splash = new CSplash')]
mode=r'''
#include <cassert>
#include <cstring>
typedef int HRESULT;
enum {HDTV_720p,HDTV_1080p,D3DDEVTYPE_HAL,D3DCREATE_HARDWARE_VERTEXPROCESSING,LOGWARNING,LOGFATAL};
struct XVIDEO_MODE{int dwDisplayWidth,dwDisplayHeight;bool fIsWideScreen,fIsInterlaced;}output;
void XGetVideoMode(XVIDEO_MODE* mode){*mode=output;}
bool FAILED(HRESULT hr){return hr<0;}
void Sleep(int){assert(false);}
const int INFINITE=-1;
#define TRUE true
struct Settings{struct {char strMode[32];}m_ResInfo[2];}g_settings;
struct GUI{int m_LookAndFeelResolution=HDTV_720p;}g_guiSettings;
struct Params{int resolution=-1;bool depth=false;}m_d3dpp;
struct Device{}device;
Device* m_pd3dDevice=nullptr;
struct Direct3D{
 bool reject1080=false;
 int attempts=0;
 HRESULT CreateDevice(int,int,void*,int,Params* params,Device** result){
  ++attempts;
  if(params->resolution==HDTV_1080p){assert(!params->depth);if(reject1080)return -1;}
  else assert(params->depth);
  *result=&device;return 0;
 }
}direct3D;
Direct3D* m_pD3D=&direct3D;
struct Graphics{
 bool cleared=false;
 void SetD3DParameters(Params* params){assert(params==&m_d3dpp);}
 void SetVideoResolution(int& resolution,bool depth,bool forceClear=false){
  if(forceClear)assert(depth);m_d3dpp.resolution=resolution;m_d3dpp.depth=depth;
 }
 void SetD3DDevice(Device* selected){assert(selected==&device);}
 void Clear(unsigned){cleared=true;}
}g_graphicsContext;
struct CGUITextureD3D{static void AllocateShared(Device* selected){assert(selected==&device);}};
struct CLog{static void Log(int,const char*,...){}};
void init(){
'''+display+r'''
}
int main(){
 output={1920,1080,true,false};init();
 assert(m_d3dpp.resolution==HDTV_1080p&&!m_d3dpp.depth&&g_graphicsContext.cleared);
 assert(std::strcmp(g_settings.m_ResInfo[HDTV_1080p].strMode,"1080p 16:9")==0);
 direct3D.reject1080=true;g_graphicsContext.cleared=false;init();
 assert(m_d3dpp.resolution==HDTV_720p&&m_d3dpp.depth&&!g_graphicsContext.cleared&&direct3D.attempts==3);
 output={1920,1080,true,true};g_guiSettings.m_LookAndFeelResolution=HDTV_720p;direct3D.reject1080=false;init();
 assert(m_d3dpp.resolution==HDTV_720p&&direct3D.attempts==4);
}
'''
run('native_display_mode_probe',mode)
rgb=locks+r'''
typedef int HRESULT;const int S_OK=0,E_FAIL=-1;bool FAILED(HRESULT h){return h<0;}bool SUCCEEDED(HRESULT h){return h>=0;}
struct YV12Image{unsigned char* plane[3];unsigned stride[3],width,height;};struct D3DLOCKED_RECT{int Pitch;void* pBits;};
const int D3DFMT_LIN_L8=1,D3DPOOL_MANAGED=1,D3DCLEAR_TARGET=1;
struct Texture{int width;bool fail=false,bad=false;int locks=0,unlocks=0;unsigned char pixel[2048];Texture(int width):width(width){}HRESULT LockRect(int,D3DLOCKED_RECT* r,void*,int){if(fail)return E_FAIL;locks++;r->Pitch=width;r->pBits=bad?NULL:pixel;return S_OK;}void UnlockRect(int){assert(locks>unlocks);unlocks++;}void Release(){delete this;}};
typedef Texture IDirect3DTexture9;
struct Device{bool failAll=false,failExact=false,rejectNonPow2=false;int allocations=0,presents=0,clears=0;std::vector<int> widths;HRESULT CreateTexture(int w,int h,int,int,int,int,Texture** out,void*){allocations++;widths.push_back(w);if(failAll||(failExact&&w==640)||(rejectNonPow2&&((w&(w-1))||(h&(h-1)))))return E_FAIL;*out=new Texture(w);return S_OK;}void SetTexture(int,void*){}void Clear(int,void*,int,DWORD,float,int){clears++;}bool IsBusy(){return false;}void Present(void*,void*,void*,void*){presents++;}}device;
struct Graphics:CCriticalSection{bool full=true;void TLock(){EnterCriticalSection(*this);}void TUnlock(){LeaveCriticalSection(*this);}bool IsFullScreenVideo(){return full;}}g_graphicsContext;
struct Settings{struct Video{int m_ViewMode=0;}m_currentVideoSettings;}g_settings;
namespace JF360{bool mainVideo=true;bool MainThreadVideo(){return mainVideo;}}
struct Player{bool IsPaused(){return false;}}player;struct App{Player* m_pPlayer=&player;bool NeedRenderFullScreen(){return false;}bool IsPaused(){return false;}void RenderFullScreen(){}void RenderMemoryStatus(){}}g_application;
void Sleep(int){}
struct CRGBRenderer{Device* m_pd3dDevice=&device;Texture *m_pFrameY=NULL,*m_pFrameU=NULL,*m_pFrameV=NULL,*m_upload[3]={NULL,NULL,NULL};bool m_frontReady=false,m_uploadReady=false;bool m_bConfigured=false,m_bInitialized=true,m_bPrepared=false,m_loggedDraw=false;int m_iSourceWidth=0,m_iSourceHeight=0,m_textureWidth=0,m_textureHeight=0,m_iActiveWidth=0;int draws=0;
 bool Configure(int,int,int,int);bool GetImage(YV12Image*);void ReleaseImage();void RenderUpdate(bool,DWORD=0,DWORD=255);void PrepareDisplay();void FlipPage();
 void ManageDisplay(){}void CalculateFrameAspectRatio(int,int){}void SetViewMode(int){}void Render(){draws++;}
 void clear(){if(m_pFrameY)m_pFrameY->Release();if(m_pFrameU)m_pFrameU->Release();if(m_pFrameV)m_pFrameV->Release();m_pFrameY=m_pFrameU=m_pFrameV=NULL;for(int n=0;n<3;n++){if(m_upload[n])m_upload[n]->Release();m_upload[n]=NULL;}m_frontReady=m_uploadReady=false;}
};
'''
for name in ['bool CRGBRenderer::Configure(','bool CRGBRenderer::GetImage(','void CRGBRenderer::ReleaseImage()','void CRGBRenderer::RenderUpdate(','void CRGBRenderer::PrepareDisplay()','void CRGBRenderer::FlipPage()']:rgb+=body('cores/VideoRenderers/RGBRenderer.cpp',name)
rgb+=r'''
int main(){
 CRGBRenderer r;YV12Image image;memset(&image,0xff,sizeof image);assert(!r.GetImage(&image)&&image.plane[0]==NULL);r.RenderUpdate(true);assert(device.clears==1&&r.draws==0);
 device.failExact=true;assert(r.Configure(640,360,640,360)&&r.m_textureWidth==1024&&r.m_textureHeight==512&&device.allocations==7);
 assert(r.GetImage(&image)&&image.width==640&&image.height==360&&image.stride[0]==1024&&image.stride[1]==512);r.ReleaseImage();assert(r.m_upload[0]->unlocks==1&&r.m_upload[2]->unlocks==1);
 r.m_upload[1]->fail=true;assert(!r.GetImage(&image)&&image.plane[0]==NULL&&r.m_upload[0]->unlocks==2&&r.m_upload[2]->unlocks==1);r.m_upload[1]->fail=false;
 r.m_upload[2]->bad=true;assert(!r.GetImage(&image)&&r.m_upload[0]->locks==r.m_upload[0]->unlocks&&r.m_upload[1]->locks==r.m_upload[1]->unlocks&&r.m_upload[2]->locks==r.m_upload[2]->unlocks);r.m_upload[2]->bad=false;
 assert(r.GetImage(&image));r.ReleaseImage();r.RenderUpdate(true);assert(r.draws==0&&device.clears==2);r.FlipPage();r.RenderUpdate(false);assert(r.draws==1);
 Texture* front=r.m_pFrameY;assert(r.GetImage(&image));*image.plane[0]=99;r.ReleaseImage();assert(r.m_pFrameY==front);r.RenderUpdate(false);assert(r.m_pFrameY==front);r.FlipPage();assert(r.m_pFrameY!=front&&r.m_pFrameY->pixel[0]==99);Texture* published=r.m_pFrameY;r.FlipPage();assert(r.m_pFrameY==published);
 int draws=r.draws,clears=device.clears;r.PrepareDisplay();r.FlipPage();assert(r.draws==draws&&device.clears==clears&&device.presents==0);
 JF360::mainVideo=false;r.FlipPage();assert(r.draws==draws+1&&device.presents==1);r.clear();device.failAll=true;assert(!r.Configure(1280,720,1280,720)&&!r.m_bConfigured&&!r.GetImage(&image));r.RenderUpdate(true);assert(r.draws==draws+1);
 assert(!r.Configure(0,720,1280,720));
 device.failAll=device.failExact=false;JF360::mainVideo=true;
 int sizes[][2]={{640,360},{854,462},{1280,692},{1280,720},{1920,1038},{1920,1040},{1920,1080}};
 for(int mode=0;mode<2;mode++)for(int n=0;n<7;n++){
  r.clear();device.rejectNonPow2=mode!=0;int w=sizes[n][0],h=sizes[n][1];
  assert(r.Configure(w,h,w,h));assert(r.GetImage(&image));
  assert(image.width==w&&image.height==h&&image.stride[0]>=w&&image.stride[1]>=w/2&&image.stride[2]>=w/2);
  assert(r.m_textureWidth>=w&&r.m_textureHeight>=h);
  if(mode)assert(!(r.m_textureWidth&(r.m_textureWidth-1))&&!(r.m_textureHeight&(r.m_textureHeight-1)));
  r.ReleaseImage();r.FlipPage();int before=r.draws;r.RenderUpdate(true);assert(r.draws==before+1);
 }r.clear();
 std::cout<<"Production RGB renderer passed: allocation fallback, failed plane-lock unwind, valid pitches, clear without a frame, and no decoder-thread draw/Present for bridge video.\n";
 std::cout<<"Production RGB configuration/upload passed 14 exact/padded texture cases from 360p through 1080p, including the logged 854x462 and 1920x1040 dimensions. Host device adapters, not Xbox rasterization.\n";
}
''';run('rgb_upload_probe',rgb)
