"""Execute the rendering/navigation regressions behind the 0.19 UI changes."""
from pathlib import Path
import subprocess,tempfile,os,unittest,xml.etree.ElementTree as E
R=Path(__file__).resolve().parents[1]

def function(text,signature):
 start=text.index(signature);at=text.index('{',start);end=at+1;depth=1
 while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]

class Interface019Tests(unittest.TestCase):
 def cpp(self,text,files=()):
  with tempfile.TemporaryDirectory(prefix='jf360-019-ui-') as tmp:
   p=Path(tmp);(p/'probe.cpp').write_text(text)
   for name,data in files:(p/name).write_bytes(data)
   built=subprocess.run(['g++','-std=c++17','-O1','-fsanitize=address,undefined','-I'+str(R/'xbmc360'),str(p/'probe.cpp'),'-o',str(p/'probe')],capture_output=True,text=True)
   self.assertEqual(built.returncode,0,built.stderr)
   result=subprocess.run([str(p/'probe')],cwd=p,capture_output=True,text=True,timeout=12,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
   self.assertEqual(result.returncode,0,result.stderr)

 def test_same_text_updates_default_color_without_resetting_layout_or_inline_tags(self):
  body=function((R/'xbmc360/guilib/GUITextBox.cpp').read_text(),'void CGUITextBox::UpdateColors()')
  self.cpp(r'''
#include <vector>
#include <cassert>
using color_t=unsigned;
struct Label{color_t textColor=0xff00ffff;void UpdateColors(){}};
struct CGUIControl{void UpdateColors(){}};
struct CGUITextBox:CGUIControl{Label m_label;color_t m_textColor=0xffffffff;std::vector<color_t> m_colors;int m_scrollOffset=42;void UpdateColors();};
'''+body+r'''
int main(){CGUITextBox b;b.m_colors={0xffffffff,0xff112233};b.UpdateColors();assert(b.m_textColor==0xff00ffff&&b.m_colors[0]==0xff00ffff&&b.m_colors[1]==0xff112233&&b.m_scrollOffset==42);b.m_label.textColor=0xffffe66d;b.UpdateColors();assert(b.m_colors[0]==0xffffe66d&&b.m_scrollOffset==42);b.m_colors.clear();b.UpdateColors();}
''')

 def test_rgb_picker_all_channels_clamp_and_custom_logo_validation(self):
  self.cpp(r'''
#include "jellyfin360/CaptionAppearance.h"
#include "jellyfin360/BrandingMedia.h"
#include "jellyfin360/Artwork.h"
#include <cassert>
#include <fstream>
#include <iterator>
int main(){
 using namespace JF360;assert(CaptionColorStep("ff000000",0,16)=="ff100000");assert(CaptionColorStep("ff00ff00",1,20)=="ff00ff00");assert(CaptionColorStep("ff000000",2,-1)=="ff000000");
 for(int channel=0;channel<3;channel++)for(int n=0;n<256;n++){std::string color="ff000000";color=CaptionColorStep(color,channel,n);assert(CaptionColorChannel(color,channel)==n);}
 std::ifstream f("logo.png",std::ios::binary);std::vector<unsigned char> png((std::istreambuf_iterator<char>(f)),std::istreambuf_iterator<char>());assert(LogoPng(&png[0],png.size()));png[40]^=1;assert(!LogoPng(&png[0],png.size()));assert(!LogoPng(&png[0],32));png[40]^=1;
 assert(std::string(StartupLogo()).empty());
 {std::ofstream logo("D:\\theme\\logo.png",std::ios::binary);logo.write((const char*)&png[0],png.size());std::ofstream flag("D:\\theme\\logo.enabled");flag<<"1";}
 assert(std::string(StartupLogo())=="D:\\theme\\logo.png");
 {std::ofstream flag("D:\\theme\\logo.enabled");flag<<"0";}
 assert(std::string(StartupLogo()).empty());
 {std::ofstream server("D:\\theme\\server-logo.png",std::ios::binary);server.write((const char*)&png[0],png.size());}
 assert(std::string(StartupLogo())=="D:\\theme\\server-logo.png");
 {std::ofstream flag("D:\\theme\\logo.enabled");flag<<"3";}
 assert(std::string(StartupLogo()).empty());
 assert(IsDirectPngArtwork("http://server/Items/channel/Images/Primary?Format=Png&jf360_user=u"));assert(!IsDirectPngArtwork("http://server/Items/channel/Images/Primary?Format=PngExtra"));
 unsigned w,h;ArtworkSize(320,180,1024,720,w,h);assert(w==320&&h==180);ArtworkSize(2000,1000,1024,720,w,h);assert(w==1024&&h==512);ArtworkSize(1280,1920,1024,720,w,h);assert(w==480&&h==720);
 int maxWidth=1024,maxHeight=720;
 ApplyScreensaverArtworkBounds("https://server/Items/movie/Images/Backdrop?jf360_image=50&Format=Jpg",maxWidth,maxHeight);
 assert(maxWidth==1024&&maxHeight==720);
 ApplyScreensaverArtworkBounds("https://server/Items/movie/Images/Backdrop?jf360_image=5&Format=Jpg",maxWidth,maxHeight);
 assert(maxWidth==1920&&maxHeight==1080);
 ApplyScreensaverArtworkBounds("https://server/Items/movie/Images/Primary?Format=Jpg&jf360_image=6",maxWidth,maxHeight);
 assert(maxWidth==1280&&maxHeight==1920);
}
''',[('logo.png',(R/'media/splash.png').read_bytes())])

 def test_settings_navigation_covers_every_uniform_scroll_row(self):
  text=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();start=text.index('const int settingsOrder[]');end=text.index('\nvoid Populate(',start)
  data=text[start:end];branch=function(text,'if(m_mode=="settings")')
  self.cpp(r'''
#include <string>
#include <cassert>
#include <cstddef>
enum{ACTION_MOVE_RIGHT,ACTION_MOVE_LEFT,ACTION_MOVE_UP,ACTION_MOVE_DOWN};
'''+data+r'''
struct Home{std::string m_mode="settings";int m_pendingFocus=0,m_settingsCategory=0;void SelectSettings(int n){m_settingsCategory=n;m_pendingFocus=settingsCategoryFirst[n];}bool navigate(int focused,int id){
'''+branch+r'''
return false;}};
int main(){Home h;const int size=sizeof(settingsOrder)/sizeof(settingsOrder[0]);for(int n=0;n<size;n++){int id=settingsOrder[n];h.m_settingsCategory=SettingsCategory(id);for(int direction=0;direction<2;direction++){h.m_pendingFocus=id;int step=direction?1:-1,next=n+step;while(next>=0&&next<size&&SettingsCategory(settingsOrder[next])!=h.m_settingsCategory)next+=step;assert(h.navigate(id,direction?ACTION_MOVE_DOWN:ACTION_MOVE_UP));assert(h.m_pendingFocus==(next>=0&&next<size?settingsOrder[next]:id));}assert(h.navigate(id,ACTION_MOVE_LEFT));assert(h.m_pendingFocus==1440+SettingsCategory(id));}for(int n=0;n<6;n++){assert(h.navigate(1440+n,ACTION_MOVE_RIGHT));assert(h.m_pendingFocus==settingsCategoryFirst[n]&&h.m_settingsCategory==n);}}
''')
  xml=E.parse(R/'skins/PM3.HD/Home.xml');group=xml.find('.//control[@id="1430"]');self.assertEqual(group.get('type'),'grouplist');self.assertEqual(group.findtext('pagecontrol'),'1431')
  rows=group.findall('control/control[@type="button"]')
  ids=[int(c.get('id')) for c in rows]
  expected=[int(id) for id in data.split('{',1)[1].split('}',1)[0].split(',')]
  self.assertEqual(ids,expected)
  self.assertEqual(group.findtext('.//control[@id="1423"]/label'),'Episode automation')
  self.assertEqual(group.findtext('.//control[@id="1428"]/label'),'Custom video bitrate')
  self.assertEqual(group.findtext('.//control[@id="1429"]/label'),'$INFO[Window(Home).Property(jf.motionSetting)]')
  self.assertEqual({(c.findtext('height'),c.findtext('font')) for c in rows},{('56','fontAction')})
  self.assertGreater(sum(float(c.findtext('height')) for c in group.findall('control')),float(group.findtext('height')))

 def test_both_sticks_toggle_the_debug_overlay_once_per_press(self):
  source=(R/'xbmc360/Application.cpp').read_text()
  start=source.index('bool CApplication::ProcessGamepad(')
  chord=source[start:source.index('// Handle the gamepad button presses.',start)]
  self.cpp(r'''
#include <cassert>
typedef unsigned DWORD;
typedef unsigned short WORD;
enum {XUSER_MAX_COUNT=4,XINPUT_GAMEPAD_LEFT_THUMB=64,XINPUT_GAMEPAD_RIGHT_THUMB=128};
struct CApplication{
 struct Gamepad{bool bConnected=true;WORD wButtons=0;}m_Gamepads[XUSER_MAX_COUNT];
 bool ProcessGamepad(float);
}app;
int toggles=0;
namespace JF360{void ToggleDebugOverlay(){++toggles;}}
'''+chord+r'''
 return false;
}
int main(){
 app.m_Gamepads[0].wButtons=XINPUT_GAMEPAD_LEFT_THUMB;
 app.m_Gamepads[1].wButtons=XINPUT_GAMEPAD_RIGHT_THUMB;
 assert(!app.ProcessGamepad(0)&&toggles==0);
 app.m_Gamepads[0].wButtons|=XINPUT_GAMEPAD_RIGHT_THUMB;
 assert(app.ProcessGamepad(0)&&app.ProcessGamepad(0)&&toggles==1);
 app.m_Gamepads[0].wButtons=XINPUT_GAMEPAD_LEFT_THUMB;
 assert(!app.ProcessGamepad(0)&&toggles==1);
 app.m_Gamepads[0].wButtons|=XINPUT_GAMEPAD_RIGHT_THUMB;
 assert(app.ProcessGamepad(0)&&toggles==2);
}
''')

 def test_artwork_screensaver_opens_after_one_minute_and_consumes_wake_action(self):
  source=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
  poll=function(source,'ArtworkIdle::Mode ArtworkIdleMode()')+function(source,'void PollArtworkScreensaver()')
  wake=function(source,'bool ObserveInput(int action)')
  app=(R/'xbmc360/Application.cpp').read_text()
  idle_input=app[app.index('bool CApplication::OnAction(CAction &action)'):app.index('// Special case for switching between GUI & fullscreen mode.')]
  self.cpp(r'''
#include <cassert>
#include <string>
#include <vector>
#include "jellyfin360/TVState.h"
using DWORD=unsigned;using LONG=int;
using CStdString=std::string;
using JF360::ArtworkIdle;
DWORD timeNow=0;DWORD GetTickCount(){return timeNow;}
enum{WINDOW_INVALID=-1,WINDOW_HOME=0,ART_WINDOW=1,CONTROLS_WINDOW=2,OPTIONS_WINDOW=3};
enum{ACTION_NONE,ACTION_SELECT_ITEM,ACTION_ANALOG_MOVE,ACTION_ANALOG_FORWARD,ACTION_ANALOG_REWIND,
 ACTION_ANALOG_SEEK_FORWARD,ACTION_ANALOG_SEEK_BACK,ACTION_SCROLL_UP,ACTION_SCROLL_DOWN,
 ACTION_VOLUME_UP,ACTION_VOLUME_DOWN};
struct Detail{std::string screensaverArt,backdrop,poster;};
std::vector<Detail> showcase;
Detail playing,hero;
struct CGUIDialog{
 bool open=false;
 bool IsDialogRunning(){return open;}
 void Close(bool=false){open=false;}
 void Show(){open=true;}
};
struct ArtworkDialog:CGUIDialog{
 const Detail* shown=nullptr;
 void Start(const Detail& fallback){shown=&fallback;Show();}
};
struct Windows{
 CGUIDialog controls;
 int modal=WINDOW_INVALID,current=WINDOW_HOME;
 ArtworkDialog* art=nullptr;
 CGUIDialog* GetWindow(int which){return which==ART_WINDOW?art:which==CONTROLS_WINDOW?&controls:nullptr;}
 int GetTopMostModalDialogID(){return modal;}
 int GetActiveWindow(){return current;}
 void Add(ArtworkDialog* dialog){art=dialog;}
 ~Windows(){delete art;}
}g_windowManager;
struct CGUIWindowHome{
 CStdString mode="home";
 CStdString GetProperty(const char*) const{return mode;}
}home;
const CGUIWindowHome* HomeWindow(){return &home;}
struct CAction{
 int id;float amount=1;
 int GetID() const{return id;}
 float GetAmount(int axis) const{return axis?0:amount;}
};
struct Player{bool buffering=false;bool IsBuffering(){return buffering;}}player;
struct CApplication{
 Player* m_pPlayer=&player;bool playing=false,paused=false;
 bool IsPaused(){return paused;}
 bool IsPlaying(){return playing;}
 bool OnAction(CAction&);
}g_application;
struct Prefs{int pauseMinutes=1;}prefs;
bool active=false,busy=false,changing=false,videoStartPending=false,introRunning=false;
void* reportJob=nullptr;
ArtworkIdle artworkIdle;
'''+function(source,'const std::string& ArtworkImage(')+poll+'namespace JF360{'+wake+'}\n'+idle_input+r'''
return false;}
int main(){
 PollArtworkScreensaver();
 timeNow=60000;PollArtworkScreensaver();assert(!g_windowManager.art); // Empty library
 showcase.push_back(Detail{"high-resolution backdrop","",""});
 home.mode="browse";
 PollArtworkScreensaver();
 CAction drift{ACTION_VOLUME_DOWN,.08f};
 timeNow=119999;assert(!g_application.OnAction(drift));
 PollArtworkScreensaver();assert(!g_windowManager.art);
 timeNow=120000;PollArtworkScreensaver();assert(g_windowManager.art->open);
 assert(g_windowManager.art->shown==&hero);
 assert(!g_application.OnAction(drift)&&g_windowManager.art->open);
 assert(!JF360::ObserveInput(ACTION_NONE)&&g_windowManager.art->open);
 CAction select{ACTION_SELECT_ITEM};
 assert(g_application.OnAction(select)&&!g_windowManager.art->open);
 assert(!g_application.OnAction(select));
 timeNow=179999;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 timeNow=180000;PollArtworkScreensaver();assert(g_windowManager.art->open);
 prefs.pauseMinutes=0;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 timeNow=250000;PollArtworkScreensaver();assert(!g_windowManager.art->open);

 prefs.pauseMinutes=1;
 g_windowManager.modal=OPTIONS_WINDOW;
 PollArtworkScreensaver();timeNow=320000;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 g_windowManager.modal=WINDOW_INVALID;
 home.mode="connect";
 PollArtworkScreensaver();timeNow=390000;PollArtworkScreensaver();assert(!g_windowManager.art->open);

 active=g_application.playing=true;
 timeNow=460000;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 showcase.clear();playing.poster="current cover";
 g_application.paused=player.buffering=true;
 PollArtworkScreensaver();timeNow=530000;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 player.buffering=false;
 g_windowManager.modal=CONTROLS_WINDOW;
 g_windowManager.controls.Show();
 PollArtworkScreensaver();timeNow=589999;PollArtworkScreensaver();assert(!g_windowManager.art->open);
 timeNow=590000;PollArtworkScreensaver();assert(g_windowManager.art->open&&!g_windowManager.controls.open);
 assert(showcase.empty()&&g_windowManager.art->shown==&playing);
 g_application.paused=false;PollArtworkScreensaver();assert(!g_windowManager.art->open);

 ArtworkIdle wrap;
 assert(!wrap.Update(ArtworkIdle::Menu,0xffffffffu-100u,60000));
 assert(wrap.Update(ArtworkIdle::Menu,60000,60000));
}
''')

 def test_menu_focus_slide_retargets_continuously_and_settles(self):
  self.cpp(r'''
#include <cassert>
#include "jellyfin360/MenuMotion.h"
int main(){
 JF360::MenuFocusSlide slide;
 assert(slide.Update(172,0)==172);
 assert(slide.Update(236,20)==172);
 const float between=slide.Update(236,36);
 assert(between>172&&between<236);
 const float bounce=slide.Update(236,155);
 assert(bounce>236&&bounce<=245);
 assert(slide.Update(236,260)==236);
 assert(slide.Update(428,300)==236);
 const float moving=slide.Update(428,330);
 assert(moving>236&&moving<428);
 assert(slide.Update(172,330)==moving);
 assert(slide.Update(172,485)>=163);
 assert(slide.Update(172,580)==172);
 slide.Reset();
 assert(slide.Update(300,581)==300);
}
''')

 def test_direct_artwork_retries_after_a_transient_failure(self):
  text=(R/'xbmc360/GUILargeTextureManager.cpp').read_text();body=function(text,'bool CGUILargeTextureManager::CLargeTexture::RetryDue() const')
  self.cpp(r'''
#include "jellyfin360/Artwork.h"
#include <string>
#include <cassert>
using LONG=int;unsigned now=16000;unsigned GetTickCount(){return now;}
struct CStdString:std::string{using std::string::string;int Find(const char* p)const{auto x=find(p);return x==npos?-1:int(x);}};
struct CGUILargeTextureManager{struct CLargeTexture{std::string m_texture;unsigned m_retryAt=15000;CStdString m_path;bool RetryDue()const;};};
'''+body+r'''
int main(){CGUILargeTextureManager::CLargeTexture t;t.m_path="http://server/Items/channel/Images/Primary?Format=Png";assert(t.RetryDue());now=1000;assert(!t.RetryDue());now=16000;t.m_texture="pixels";assert(!t.RetryDue());t.m_texture.clear();t.m_path="file.png";assert(!t.RetryDue());}
''')

 def test_home_has_no_hero_actions_and_detail_sections_are_real_containers(self):
  xml=E.parse(R/'skins/PM3.HD/Home.xml')
  self.assertIsNone(xml.find('.//control[@id="1201"]'));self.assertIsNone(xml.find('.//control[@id="1202"]'))
  for id in [1336,1337]:
   c=xml.find('.//control[@id="%d"]'%id);self.assertEqual(c.get('type'),'fixedlist');self.assertIsNotNone(c.find('.//texture[@background="true"]'))
  for texture in xml.findall('.//texture'):
   for key in ['diffuse','fallback']:
    asset=texture.get(key,'')
    if asset.startswith('jf-'):self.assertTrue((R/'skins/PM3.HD/media'/asset).is_file(),asset)
  for name in ['VideoFullScreen.xml','JellyfinControls.xml']:
   logo=E.parse(R/'skins/PM3.HD'/name).find('.//control[@id="96"]');self.assertEqual(logo.find('texture').get('background'),'true');self.assertEqual(logo.findtext('aspectratio'),'keep')

 def test_live_favorites_back_does_not_stop_or_wait_for_network(self):
  text=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();text=text[text.index('class LiveFavoritesDialog:'):text.index('\nvoid LiveFavorites(){')]
  action=function(text,'virtual bool OnAction(').replace('virtual bool','bool LiveFavoritesDialog::',1).replace(':: OnAction','::OnAction')
  message=function(text,'virtual bool OnMessage(').replace('virtual bool','bool LiveFavoritesDialog::',1).replace(':: OnMessage','::OnMessage')
  deinit=function(text,'virtual void OnDeinitWindow(').replace('virtual void','void LiveFavoritesDialog::',1).replace(':: OnDeinitWindow','::OnDeinitWindow')
  self.cpp(r'''
#include <string>
#include <memory>
#include <vector>
#include <cassert>
using LONG=long;
LONG InterlockedExchange(volatile LONG* p,LONG v){LONG old=*p;*p=v;return old;}
enum{GUI_MSG_WINDOW_INIT,GUI_MSG_LABEL_BIND,GUI_MSG_CLICKED,ACTION_SELECT_ITEM,ACTION_NAV_BACK,ACTION_PREVIOUS_MENU,ACTION_MOVE_UP};
struct CAction{int id;int GetID()const{return id;}};
struct CGUIMessage{int msg,id,param;CGUIMessage(int m,int=0,int i=0,int p=0,int=0,void*=nullptr):msg(m),id(i),param(p){}int GetMessage(){return msg;}int GetSenderId(){return id;}int GetParam1(){return param;}};
struct CGUIBaseContainer{int selected=0;int GetSelectedItem(){return selected;}};
struct Item{std::string id,type,path;std::string GetPath(){return path;}std::string GetProperty(const char* p){return std::string(p)=="jf.type"?type:id;}};
using CFileItemPtr=std::shared_ptr<Item>;
struct CFileItemList{std::vector<CFileItemPtr> items;int Size(){return items.size();}void Clear(){items.clear();}CFileItemPtr Get(int n){return items[n];}};
int stopped=0,waited=0,tuned=0;std::string tuneId;struct{std::string id="current";}playing;
void StartLive(const std::string& id){tuneId=id;tuned++;}void Prop(const char*,const char*){}
struct CGUIDialog{bool closed=false;CGUIBaseContainer control;bool OnMessage(CGUIMessage&){return false;}bool OnAction(const CAction&){return false;}void Close(bool=false){closed=true;}int GetID(){return 3709;}CGUIBaseContainer* GetControl(int){return &control;}void OnDeinitWindow(int){}};
struct FetchJob{volatile LONG cancel=0;};
struct LiveFavoritesDialog:CGUIDialog{CFileItemList m_items;FetchJob* m_job=nullptr;bool m_reload=false;std::string loaded;void Load(const std::string& s){loaded=s;}bool OnAction(const CAction&);bool OnMessage(CGUIMessage&);void OnDeinitWindow(int);};
'''.replace('void*=nullptr','void* =nullptr')+action+message+deinit+r'''
int main(){LiveFavoritesDialog d;FetchJob job;d.m_job=&job;assert(d.OnAction(CAction{ACTION_NAV_BACK})&&d.closed);d.OnDeinitWindow(0);assert(job.cancel==1&&!stopped&&!waited);
 d.closed=false;d.m_job=nullptr;auto item=std::make_shared<Item>();item->type="TvChannel";item->id="favorite";item->path="jellyfin://channel/favorite/";d.m_items.items.push_back(item);CGUIMessage click(GUI_MSG_CLICKED,0,90,ACTION_SELECT_ITEM);assert(d.OnMessage(click));assert(d.closed&&tuned==1&&tuneId=="favorite"&&!stopped);
 d.closed=false;item->id="current";d.OnMessage(click);assert(d.closed&&tuned==1);
 item->type="";item->path="jellyfin://livetv/?favorites=true&start=80";d.OnMessage(click);assert(d.loaded==item->path);
 d.closed=false;assert(d.OnAction(CAction{ACTION_MOVE_UP})&&d.closed&&!stopped);
}
''')

 def test_png_loader_reports_its_actual_resized_texture_bounds(self):
  text=(R/'xbmc360/pictures/Picture.cpp').read_text();body=function(text,'LPDIRECT3DTEXTURE9 CPicture::Load(')
  self.cpp(r'''
#include "jellyfin360/Artwork.h"
#include <string>
#include <cassert>
#include <cstring>
#include <cstdlib>
#include <algorithm>
using BYTE=unsigned char;using DWORD=unsigned;using HRESULT=int;
#define D3D_OK 0
#define D3DX_FILTER_LINEAR 0
#define D3DFMT_LIN_A8R8G8B8 0
#define D3DPOOL_MANAGED 0
#define D3DLOCKED_RECT D3DLOCKED_RECT
#define XB_FMT_A8R8G8B8 0
#define READ_TRUNCATED 0
#define LOGERROR 0
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
struct CStdString:std::string{using std::string::string;bool Equals(const char* s)const{return *this==s;}};
struct URIUtils{static CStdString GetExtension(const CStdString&){return CStdString();}};
struct Texture{unsigned width,height;void Release(){delete this;}int LockRect(unsigned,void*,void*,unsigned){return -1;}void UnlockRect(unsigned){}};using LPDIRECT3DTEXTURE9=Texture*;
struct Device{void CreateTexture(unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,LPDIRECT3DTEXTURE9*,void*){assert(false);}};using LPDIRECT3DDEVICE9=Device*;
struct{Device device;Device* Get3DDevice(){return &device;}void TLock(){}void TUnlock(){}}g_graphicsContext;
struct D3DLOCKED_RECT{unsigned Pitch;void* pBits;};
struct D3DXIMAGE_INFO{unsigned Width,Height;};
unsigned srcWidth=320,srcHeight=180;int jpegFetches=0,fetches=0;
int D3DXGetImageInfoFromFileInMemory(const void*,unsigned,D3DXIMAGE_INFO* info){info->Width=srcWidth;info->Height=srcHeight;return 0;}
int D3DXCreateTextureFromFileInMemoryEx(Device*,const void*,unsigned,unsigned width,unsigned height,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,D3DXIMAGE_INFO* info,void*,Texture** out){info->Width=srcWidth;info->Height=srcHeight;*out=new Texture{width,height};return 0;}
struct CFile{bool read=false;bool Open(const CStdString&,int){fetches++;return true;}unsigned GetLength(){return 4;}unsigned Read(void* p,unsigned n){if(read)return 0;read=true;memset(p,0,std::min(n,4U));return std::min(n,4U);}void Close(){}};
struct CJpegIO{bool Open(const CStdString&,int,int){jpegFetches++;return false;}unsigned OrgWidth(){return 0;}unsigned OrgHeight(){return 0;}unsigned Width(){return 0;}unsigned Height(){return 0;}int Orientation(){return 0;}bool Decode(BYTE*,DWORD,int){return false;}};
struct ImageInfo{unsigned width,height,originalwidth,originalheight;struct{int Orientation;}exifInfo;};
struct CPicture{ImageInfo m_info;Texture* Load(const CStdString&,int,int);};
struct CLog{static void Log(int,const char*,...){}};
'''+body+r'''
int main(){CPicture picture;auto* image=picture.Load("http://server/Items/channel/Images/Primary?Format=Png",1024,720);assert(image&&image->width==320&&image->height==180);assert(picture.m_info.width==image->width&&picture.m_info.height==image->height);assert(jpegFetches==0&&fetches==1);delete image;srcWidth=2000;srcHeight=1000;image=picture.Load("http://server/Items/channel/Images/Primary?Format=Png",1024,720);assert(image->width==1024&&image->height==512);assert(picture.m_info.width==1024&&picture.m_info.height==512&&picture.m_info.originalwidth==2000);delete image;}
''')
