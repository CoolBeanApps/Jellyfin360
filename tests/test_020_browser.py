"""Exercise production season loading/navigation with deterministic platform adapters."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as E
from test_019_ui import function

R = Path(__file__).resolve().parents[1]
S = Path(os.environ.get('JF360_SOURCE_ROOT', R / 'work/native')).resolve()

PREAMBLE = r'''
#include <cassert>
#include <string>
#include <map>
#include <vector>
#include <memory>
#include "tinyxml.h"
using DWORD=unsigned;using LONG=long;using HANDLE=int;
struct Detail{std::string id,type="Episode";double resume=37;};struct{std::string quality="720p";}prefs;int plays=0;double playedAt=-1;std::string playedId;bool ReadDetail(const std::string& id,Detail& d){d.id=id;return true;}void Play(const Detail& d,double at,const std::string&,int){plays++;playedId=d.id;playedAt=at;}
const int INFINITE=-1,ACTION_MOVE_RIGHT=1,ACTION_MOVE_LEFT=2,ACTION_SELECT_ITEM=3;
unsigned now=1000;unsigned GetTickCount(){return now;}
LONG InterlockedExchange(volatile LONG* p,LONG v){LONG old=*p;*p=v;return old;}
LONG InterlockedCompareExchange(volatile LONG* p,LONG n,LONG old){LONG v=*p;if(v==old)*p=n;return v;}
int waited=0,started=0;void WaitForSingleObject(HANDLE,int){waited++;}void CloseHandle(HANDLE){}
struct CStdString:std::string{using std::string::string;CStdString(){}CStdString(const std::string& s):std::string(s){}bool IsEmpty()const{return empty();}};
struct CFileItem{CStdString path,label;std::map<std::string,CStdString> props;CFileItem(const char* s):label(s){}CStdString GetPath(){return path;}CStdString GetProperty(const char* n){return props[n];}void SetPath(const char* p){path=p;}void SetProperty(const char* n,const char* v){props[n]=v;}};
using CFileItemPtr=std::shared_ptr<CFileItem>;
struct CFileItemList{std::vector<CFileItemPtr> items;void Clear(){items.clear();}int Size(){return items.size();}CFileItemPtr Get(int n){return items.at(n);}void Add(CFileItemPtr p){items.push_back(p);}};
struct CGUIBaseContainer{int selected=0;int GetSelectedItem(){return selected;}};
struct FetchJob{std::string url,response,account;int timeout=0;volatile LONG done=0,cancel=0;bool ok=false;};
FetchJob* episodeJob=nullptr;HANDLE episodeThread=0;DWORD Fetch(void*){assert(false);return 0;}
HANDLE CreateThread(void*,unsigned,DWORD (*)(void*),void*,unsigned,void*){return ++started;}
bool ParseList(const TiXmlElement* root,CFileItemList* list){list->Clear();for(auto* n=root->FirstChildElement("item");n;n=n->NextSiblingElement("item")){CFileItemPtr p(new CFileItem(n->Attribute("label")?n->Attribute("label"):""));p->SetProperty("jf.id",n->Attribute("id")?n->Attribute("id"):"");p->SetProperty("jf.type",n->Attribute("type")?n->Attribute("type"):"");p->SetPath(n->Attribute("path")?n->Attribute("path"):"");list->Add(p);}return true;}
namespace JF360{struct Config{std::string server="http://fixture",userId="user";};Config current;bool Connection(Config& c){c=current;return true;}std::string Encode(const std::string& s){return s;}std::string Query(const std::string& s,const char* key){std::string needle=std::string(key)+"=";auto a=s.find(needle);if(a==s.npos)return "";a+=needle.size();return s.substr(a,s.find('&',a)-a);}std::string ListingUrl(const Config& c,const std::string& p){return c.server+"/v1/list.xml?path="+p;}}
struct CGUIWindowHome{
 std::string m_mode,m_path,m_seriesId,m_seasonId,m_seasonPage,m_episodePath,m_episodeSent,m_focusPath,m_pendingBackdrop,m_playbackReturn;
 unsigned long m_episodeDue=0,m_backdropDue=0;int m_pendingFocus=0,focus=1910,homes=0,details=0;
 CFileItemList seasons,browser;CFileItemList* m_seasons=&seasons;CFileItemList* m_browser=&browser;std::map<std::string,int> m_selection;std::map<std::string,CStdString> props;CGUIBaseContainer left,right;std::string browsed,detailId;
 void SetProperty(const char* k,const char* v){props[k]=v;}void SetProperty(const char* k,bool v){props[k]=v?"1":"";}CStdString GetProperty(const char* k){return props[k];}
 int GetFocusedControlID(){return focus;}CGUIBaseContainer* GetControl(int id){return id==1910?&left:&right;}
 void Bind(int id,CFileItemList* list){int n=m_selection[m_path];GetControl(id)->selected=n<list->Size()?n:0;}
 void Browse(const std::string& p,bool=true){browsed=p;}void Home(){homes++;}void Details(const std::string& id){details++;detailId=id;}
 void PlayEpisode(int);void Seasons(const std::string&,const std::string&,const TiXmlElement*,const std::string&="",const std::string&="");void QueueEpisodes(const std::string&);void SelectSeason(bool=false);void PollEpisodes();void Mode(const char*,int);void PlaybackReturn(const std::string&);void RefreshPlaybackReturn();
 bool Navigate(int focused,int id);
};
'''.replace('std::string&=""', 'std::string& =""')

CASES = r'''
void Complete(const char* season,const char* id="episode"){
 assert(episodeJob);episodeJob->account="http://fixture|user";episodeJob->ok=true;episodeJob->response=std::string("<directory seriesid='series' seasonid='")+season+"'><item type='Episode' id='"+id+"' label='Episode title' path='jellyfin://detail/"+id+"/'/></directory>";episodeJob->done=1;
}
int main(){
 CGUIWindowHome h;TiXmlDocument seasons;seasons.Parse("<directory title='Series'><item type='Season' id='s1' label='Season 1' path='jellyfin://folder/s1/'/><item type='Season' id='s2' label='Season 2' path='jellyfin://folder/s2/'/></directory>");
 h.Seasons("series","",seasons.RootElement());assert(h.m_mode=="seasons"&&h.m_seasonId=="s1"&&h.m_pendingFocus==1910);h.PollEpisodes();assert(!episodeJob&&!waited);now+=181;h.PollEpisodes();assert(episodeJob&&started==1&&!waited);
 h.left.selected=1;h.PollEpisodes();assert(episodeJob->cancel&&h.m_seasonId=="s2"&&!h.browser.Size()&&!waited);Complete("s1","stale");h.PollEpisodes();assert(!episodeJob&&!h.browser.Size());now+=181;h.PollEpisodes();assert(episodeJob&&started==2);Complete("s2","correct");h.PollEpisodes();assert(!episodeJob&&h.browser.Size()==1&&h.browser.Get(0)->GetProperty("jf.id")=="correct");
 assert(h.Navigate(1910,ACTION_MOVE_RIGHT)&&h.m_pendingFocus==1911);assert(h.Navigate(1911,ACTION_MOVE_LEFT)&&h.m_pendingFocus==1910);
 h.m_selection[h.m_path]=0;std::string returned=h.m_path;h.Seasons("series","s2",seasons.RootElement());assert(h.left.selected==1&&h.m_path==returned);
 now+=181;h.PollEpisodes();Complete("s2");JF360::current.userId="other";h.PollEpisodes();assert(!h.browser.Size());JF360::current.userId="user";
 h.SetProperty("jf.episodeloading",false);h.SelectSeason(true);now+=181;h.PollEpisodes();assert(episodeJob);Complete("s2");h.Mode("detail",1301);h.PollEpisodes();assert(!episodeJob&&!h.browser.Size());
 h.PlaybackReturn("movie");h.RefreshPlaybackReturn();assert(h.details==1&&h.detailId=="movie"&&h.m_playbackReturn.empty());h.RefreshPlaybackReturn();assert(h.details==1);
 h.Mode("home",601);h.PlaybackReturn("movie");h.RefreshPlaybackReturn();assert(h.homes==1);
 h.Mode("seasons",1910);h.PlaybackReturn("episode");h.RefreshPlaybackReturn();assert(h.GetProperty("jf.episodeloading")=="1"&&h.details==1);
 // The original page and episode position survive a detail/back round trip.
 h.Seasons("series","s2",seasons.RootElement(),"0","80");assert(h.m_episodePath=="jellyfin://folder/s2/?start=80");assert(h.m_path.find("episode_start=80")!=std::string::npos);
 now+=181;h.PollEpisodes();assert(episodeJob);Complete("s2");h.PollEpisodes();assert(h.browser.Size()==1);assert(started==5);
 int details=h.details;h.PlayEpisode(0);assert(plays==1&&playedAt==37&&playedId=="episode"&&h.details==details&&h.m_mode=="seasons");h.PlayEpisode(-1);h.PlayEpisode(99);assert(plays==1);
}
'''


class Browser020Tests(unittest.TestCase):
 def test_production_loading_debounce_late_results_navigation_and_resume_refresh(self):
  source=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
  methods='\n'.join(function(source,'void CGUIWindowHome::'+name+'(') for name in ['Seasons','QueueEpisodes','SelectSeason','PollEpisodes','Mode','PlaybackReturn','RefreshPlaybackReturn','PlayEpisode'])
  branch=function(source,'if(m_mode=="seasons"){')
  code=PREAMBLE+methods+'\nbool CGUIWindowHome::Navigate(int focused,int id){'+branch+'return false;}\n'+CASES
  with tempfile.TemporaryDirectory(prefix='jf360-020-browser-') as d:
   out=Path(d);cpp=out/'probe.cpp';cpp.write_text(code);xml=S/'xbmc360/guilib/tinyxml';host=out/'tinyxml.cpp';host.write_text((xml/'tinyxml.cpp').read_text().replace('#define USE_XBMC_FILESYSTEM','// Host stdio adapter'))
   result=subprocess.run(['g++','-std=c++17','-O1','-fsanitize=address,undefined','-I'+str(xml),str(cpp),str(host),str(xml/'tinyxmlparser.cpp'),str(xml/'tinyxmlerror.cpp'),'-o',str(out/'probe')],capture_output=True,text=True)
   self.assertEqual(result.returncode,0,result.stderr)
   result=subprocess.run([str(out/'probe')],capture_output=True,text=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'),timeout=12)
   self.assertEqual(result.returncode,0,result.stderr)

 def test_layout_has_text_seasons_and_vertical_episode_rows_with_real_synopsis(self):
  root=E.parse(R/'skins/PM3.HD/Home.xml');group=root.find('.//control[@id="1900"]');self.assertIn('seasons',group.findtext('visible'))
  left=group.find('control[@id="1910"]');right=group.find('control[@id="1911"]');self.assertEqual(left.get('type'),'list');self.assertEqual(right.get('type'),'list');self.assertLess(float(left.findtext('posx'))+float(left.findtext('width')),float(right.findtext('posx')))
  for kind in ['itemlayout','focusedlayout']:
   self.assertIsNone(left.find(kind+'/control[@type="image"]/texture[@background="true"]'))
   row=right.find(kind);image=next(c for c in row.findall('control') if c.findtext('texture')=='$INFO[ListItem.Thumb]');title=next(c for c in row.findall('control') if c.findtext('label')=='$INFO[ListItem.Label]');plot=row.find('control[@type="textbox"]')
   self.assertLess(float(image.findtext('posx'))+float(image.findtext('width')),float(title.findtext('posx')));self.assertGreater(float(plot.findtext('posy')),float(title.findtext('posy'))+float(title.findtext('height')));self.assertEqual(plot.findtext('label'),'$INFO[ListItem.Property(jf.plot)]')
   self.assertLessEqual(float(plot.findtext('posy'))+float(plot.findtext('height')),float(row.get('height')))

