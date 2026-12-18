"""Host adapters for the real preferences, label parser and progress renderer."""
from pathlib import Path
import argparse, shutil, subprocess, tempfile

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('source',type=Path);p.add_argument('--output',type=Path)
a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-feedback-'))).resolve();O.mkdir(parents=True,exist_ok=True)
home=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
prefs=home[home.index('struct Preferences {'):home.index('} prefs;')]+ '};\n'
factory=(S/'xbmc360/guilib/GUIControlFactory.cpp').read_text()
labels=factory[factory.index('bool CGUIControlFactory::GetInfoLabelFromElement('):factory.index('void CGUIControlFactory::GetInfoLabels(')]
utils=(S/'xbmc360/utils/StringUtils.cpp').read_text()
natural=utils[utils.index('bool CStringUtils::IsNaturalNumber('):utils.index('bool CStringUtils::IsInteger(')]
progress=(S/'xbmc360/guilib/GUIProgressControl.cpp').read_text()
render=progress[progress.index('void CGUIProgressControl::Render()'):progress.index('bool CGUIProgressControl::CanFocus()')]
pre=r'''
#include "jellyfin360/PlaybackQuality.h"
#include "jellyfin360/CaptionAppearance.h"
#include "jellyfin360/BrandingMedia.h"
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <fstream>
#include <map>
#include <string>
#include <iostream>
#include "tinyxml.h"
#include "jellyfin360/PlaybackFeedback.h"
#include "jellyfin360/Version.h"
#define _snprintf snprintf
std::map<std::string,std::string> properties;
void Prop(const char* k,const std::string& v){properties[k]=v;}
namespace JF360 {void NoticeUI(const std::string&,const std::string&){assert(false);}}
namespace XFILE {struct CFile {static bool Exists(const char*){return false;}};}
std::string T(const TiXmlElement* e,const char* n){const TiXmlElement* v=e?e->FirstChildElement(n):NULL;return v&&v->GetText()?v->GetText():"";}
class CStdString:public std::string {public:using std::string::operator=;CStdString(const char* p=""):std::string(p?p:""){}CStdString(const std::string& p):std::string(p){}operator const char*()const{return c_str();}bool IsEmpty()const{return empty();}};
struct CStringUtils{static bool IsNaturalNumber(const CStdString&);};
struct Localizer{int calls;Localizer():calls(0){}CStdString Get(int){calls++;return "LOCALIZED MENU WORD";}}g_localizeStrings;
struct Charset{void unknownToUTF8(CStdString&){}}g_charsetConverter;
struct CGUIInfoLabel {CStdString text;void SetLabel(const CStdString& s,const CStdString&,int){text=s;}};
struct CGUIControlFactory{static bool GetInfoLabelFromElement(const TiXmlElement*,CGUIInfoLabel&,int);};
struct CGUIControl{void Render(){}};
struct InfoManager{int GetInt(int){return 0;}}g_infoManager;
struct Graphics{void SetClipRegion(float,float,float,float){}void RestoreClipRegion(){}}g_graphicsContext;
struct Texture {
 float x,y,w,h,tw,th;CStdString file;
 Texture(float source=0):x(74),y(565),w(0),h(0),tw(source),th(source),file(source?"fixture.png":""){}
 float GetTextureWidth()const{return tw;}float GetTextureHeight()const{return th;}
 float GetXPosition()const{return x;}float GetYPosition()const{return y;}const CStdString& GetFileName()const{return file;}
 void SetWidth(float v){w=v;}void SetHeight(float v){h=v;}void SetPosition(float a,float b){x=a;y=b;}void Render(){}
};
struct CGUIProgressControl:CGUIControl {
 float m_fPercent,m_width,m_height;int m_iInfoCode;bool m_bReveal;
 Texture m_guiBackground,m_guiLeft,m_guiMid,m_guiRight,m_guiOverlay;
 CGUIProgressControl(int source):m_fPercent(50),m_width(1132),m_height(6),m_iInfoCode(0),m_bReveal(false),m_guiBackground(source),m_guiMid(4){}
 bool IsDisabled(){return false;}void Render();
};
'''
tests=r'''
void write(const char* path,const std::string& text){std::ofstream f(path);f<<text;assert(f.good());}
int main(){
 assert(JF360::SelectorColor("")=="ffffffff");assert(JF360::SelectorColor("bad")=="ffffffff");assert(JF360::SelectorColor("ffZ00000")=="ffffffff");
 write("D:\\jellyfin360-settings.xml","<settings><accent>ffe50914</accent><quality>720p</quality><musicView>backdrop</musicView><savedBridge>http://bridge.invalid:8098</savedBridge><savedName>Fixture &amp; Server</savedName><savedArtwork>http://bridge.invalid/cover</savedArtwork><captionSize>large</captionSize><captionStyle>box</captionStyle><pauseMinutes>10</pauseMinutes><introEnabled>false</introEnabled></settings>");
 Preferences first;first.Load();assert(first.stickDeadzone==55&&first.autoplayEpisodes);assert(first.selector=="ffffffff"&&first.accent=="ffe50914");
 assert(!first.skipSections&&first.preloadEpisodes);
 first.skipSections=true;first.videoBitrates["720p"]=2750000;first.menuMotion=false;first.preloadEpisodes=false;first.selector="ffaa5cc3";first.musicRepeat=2;first.musicShuffle=true;first.stickDeadzone=75;first.autoplayEpisodes=false;first.Save();Preferences second;second.Load();
 assert(second.skipSections&&!second.preloadEpisodes&&!second.menuMotion&&second.VideoBitrate("720p")==2750000&&second.VideoBitrate("1080p")==6000000);
 assert(second.selector=="ffaa5cc3"&&second.accent=="ffe50914"&&second.quality=="720p"&&second.musicView=="backdrop"&&second.musicRepeat==2&&second.musicShuffle&&second.stickDeadzone==75&&!second.autoplayEpisodes);
 assert(second.savedBridge==first.savedBridge&&second.savedName==first.savedName&&second.savedArtwork==first.savedArtwork&&second.captionSize=="large"&&second.captionStyle=="box"&&second.pauseMinutes==10&&!second.introEnabled);
 second.accent="ff43d69a";second.Save();Preferences third;third.Load();assert(third.selector=="ffaa5cc3"&&properties["jf.selector"]==third.selector);
 assert(JF360::VideoBitrateFromMbps("2.75")==2750000);
 assert(!JF360::VideoBitrateFromMbps("25")&&!JF360::VideoBitrateFromMbps("1.2.3"));
 assert(!JF360::FindVideoQuality("2160p"));
 TiXmlDocument skin;assert(skin.LoadFile("HOME_XML"));
 for(int n=0;n<10;n++){
  char key[24];snprintf(key,sizeof(key),"jf.key%d",n);assert(properties[key]==std::string(1,"1234567890"[n]));
  const TiXmlElement* button=skin.RootElement()->FirstChildElement("controls");
  // Test labels provided by Python as a separate flat fixture, through the production factory.
 }
 TiXmlDocument digits;assert(digits.LoadFile("DIGITS_XML"));int count=0;
 for(const TiXmlElement* e=digits.RootElement()->FirstChildElement("label");e;e=e->NextSiblingElement("label")){
  CGUIInfoLabel info;int old=g_localizeStrings.calls;assert(CGUIControlFactory::GetInfoLabelFromElement(e,info,0));assert(g_localizeStrings.calls==old);assert(info.text.find("$INFO[")==0);count++;
 }
 assert(count==10);TiXmlDocument legacy;legacy.Parse("<label>1</label>");CGUIInfoLabel oldLabel;assert(CGUIControlFactory::GetInfoLabelFromElement(legacy.RootElement(),oldLabel,0));assert(g_localizeStrings.calls==1&&oldLabel.text=="LOCALIZED MENU WORD");
 JF360::SeekFeedback hint;assert(!hint.Visible(0));hint.Show(-1,100);assert(hint.Visible(599)&&hint.Direction()==-1);assert(!hint.Visible(600)&&hint.RenderNeeded(749)&&!hint.RenderNeeded(750));
 hint.Show(1,0xfffffff0u);assert(hint.Visible(0x100u)&&hint.Direction()==1);assert(!hint.Visible(0x200u));hint.Show(-1,1000);hint.Show(1,1400);assert(hint.Visible(1899)&&hint.Direction()==1);hint.Clear();assert(!hint.Visible(1400));
 CGUIProgressControl before(2);before.Render();assert(before.m_guiMid.y==568&&before.m_guiMid.h==12);
 for(int percent=1;percent<=100;percent+=11){CGUIProgressControl after(4);after.m_fPercent=percent;after.Render();assert(after.m_guiMid.y==565&&after.m_guiMid.h==6);assert(fabs(after.m_guiMid.w-1132*percent*.01f)<.01);}
 std::remove("D:\\jellyfin360-settings.xml");
 std::cout<<"Production preferences preserve pairing/music/captions and separate selector from accent; production label factory reproduces old translated-digit failure and accepts new digit properties; 500ms seek feedback handles repeats and clock wrap; production progress renderer reproduces the old 3px offset/12px fill and now keeps the 6px tracks aligned. Host adapters, no native GPU.\n";
}
'''
tests=tests.replace('HOME_XML',str(S/'skins/PM3.HD/Home.xml')).replace('DIGITS_XML',str(O/'digits.xml'))
import xml.etree.ElementTree as E
skin=E.parse(S/'skins/PM3.HD/Home.xml');digits=E.Element('digits')
for n in range(10):digits.append(E.fromstring(E.tostring(skin.find('.//control[@id="%d"]/label'%(1600+n)))))
E.ElementTree(digits).write(O/'digits.xml')
cpp=O/'feedback_probe.cpp';cpp.write_text(pre+prefs+natural+labels+render+tests)
with tempfile.TemporaryDirectory(prefix='jf360-xml-') as d:
 t=Path(d)
 for f in (S/'xbmc360/guilib/tinyxml').iterdir():
  if f.is_file():shutil.copy2(f,t/f.name)
 f=t/'tinyxml.cpp';f.write_text(f.read_text().replace('#define USE_XBMC_FILESYSTEM','// Host adapter uses stdio'))
 exe=O/'feedback_probe'
 subprocess.run(['g++','-std=c++03','-O2','-I'+str(t),'-I'+str(S/'xbmc360'),str(cpp),str(t/'tinyxml.cpp'),str(t/'tinyxmlparser.cpp'),str(t/'tinyxmlerror.cpp'),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],cwd=O,check=True)
