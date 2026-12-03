"""Exercise production chapter/audio controls and this release's screen contracts."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as E
from test_019_ui import function
import test_019_ui as ui
R=Path(__file__).resolve().parents[1]

class Media021Tests(unittest.TestCase):
 def test_audio_switch_preserves_position_pause_quality_and_subtitles(self):
  source=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
  body=function(source,'void AudioTracks()')
  ui.Interface019Tests().cpp(r'''
#include <vector>
#include <string>
#include <cassert>
struct Detail{std::string id="movie";std::vector<int> audioIds{0,3};std::vector<std::string> audioLabels{"English","Spanish"};}playing;
bool active=true;int playAudio=3,playSubtitle=2,choice=0,initial=-1,opens=0,notices=0;std::string playQuality="1080p";
struct{bool paused=true;bool IsPaused(){return paused;}}g_application;
namespace JF360{void NoticeUI(const char*){notices++;}}
double Position(){return 9000;}
int CompactSelect(const char*,const std::vector<std::string>& labels,int selected){assert(labels.size()==2);initial=selected;return choice;}
void Play(const Detail& d,double at,const std::string& quality,int sub,bool keep,bool recovery,bool paused,int audio){assert(d.id=="movie"&&at==9000&&quality=="1080p"&&sub==2&&keep&&!recovery&&paused&&audio==0);opens++;}
'''+body+r'''
int main(){AudioTracks();assert(opens==1&&initial==1);choice=1;AudioTracks();assert(opens==1);choice=-1;AudioTracks();assert(opens==1);choice=3;AudioTracks();assert(opens==1);playing.audioIds.resize(1);AudioTracks();assert(opens==1&&notices==1);}
''')

 def test_chapters_seek_in_video_and_audiobooks_and_explain_missing_metadata(self):
  source=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();body=function(source,'void ChooseChapter()')
  ui.Interface019Tests().cpp(r'''
#include <vector>
#include <string>
#include <cassert>
struct Detail{std::string type="Movie";bool book=false;std::vector<double> chapters{0,3600,7200};std::vector<std::string> chapterNames{"One","Two","Three"};}playing;
bool active=true;int notices=0,choice=2,selected=-1;double sought=-1;
namespace JF360{void NoticeUI(const char*){notices++;}}
double Position(){return 5400;}std::string Clock(double at){return std::to_string((int)at);}
int CompactSelect(const char*,const std::vector<std::string>& labels,int initial){assert(labels.size()==3&&labels[1]=="3600  Two");selected=initial;return choice;}
void SeekAbsolute(double at){sought=at;}
'''+body+r'''
int main(){ChooseChapter();assert(selected==1&&sought==7200);sought=-1;choice=-1;ChooseChapter();assert(sought==-1);choice=0;playing.type="Audio";ChooseChapter();assert(sought==-1);playing.book=true;ChooseChapter();assert(sought==0);playing.chapters.clear();ChooseChapter();assert(notices==1);playing.type="TvChannel";ChooseChapter();assert(notices==1);}
''')

 def test_episode_browser_is_an_overlay_without_scrollbars_or_instruction_footer(self):
  xml=E.parse(R/'skins/PM3.HD/Home.xml');g=xml.find('.//control[@id="1900"]')
  self.assertFalse(g.findall('.//pagecontrol'));self.assertFalse(g.findall('.//control[@type="scrollbar"]'))
  self.assertNotIn('A: episode details',E.tostring(g,encoding='unicode'))
  self.assertTrue(all('seasons' in c.findtext('visible','') for c in [c for c in xml.getroot().findall('controls/control') if c.findtext('texture') in ['jf-hero-shade.png', '$INFO[Window(Home).Property(jf.backdrop)]', '$INFO[Window(Home).Property(jf.themebackground)]']]))
  source=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();browse=function(source,'void CGUIWindowHome::Browse(')
  self.assertLess(browse.index('CaptureSeasonBackdrop'),browse.index('JF360::Request'))
  self.assertIn('RenderSeasonBackdrop()',function(source,'void CGUIWindowHome::Render('))

 def test_detail_sections_are_inline_and_settings_show_only_selected_category(self):
  xml=E.parse(R/'skins/PM3.HD/Home.xml')
  for id in [1322,1333,1334,1335]:self.assertIsNone(xml.find('.//control[@id="%s"]'%id))
  detail=xml.find('.//control[@id="1340"]');self.assertEqual(detail.get('type'),'grouplist')
  for id in [1301,1336,1337]:self.assertIsNotNone(detail.find('.//control[@id="%s"]'%id))
  settings=xml.find('.//control[@id="1400"]');self.assertFalse(settings.findall('control[@type="label"]'))
  groups=settings.findall('control[@id="1430"]/control');self.assertEqual(len(groups),20)
  self.assertTrue(all('jf.settingscategory' in g.findtext('visible','') for g in groups))
  self.assertNotEqual(settings.findtext('control[@id="1440"]/font'),settings.findtext('.//control[@id="1401"]/font'))

 def test_alphabet_chapters_audio_and_custom_logo_controls_are_present(self):
  xml=E.parse(R/'skins/PM3.HD/Home.xml');bar=xml.find('.//control[@id="2000"]')
  self.assertEqual([c.findtext('label') for c in bar.findall('control')],['All','#']+list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
  player=E.parse(R/'skins/PM3.HD/JellyfinControls.xml')
  self.assertIsNone(player.find('.//control[@id="7"]'));self.assertEqual(player.findtext('.//control[@id="9"]/label'),'')
  native=(R/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();self.assertNotIn('Use Jellyfin logo',native)
  for name in ['Home.xml','JellyfinControls.xml','JellyfinArtwork.xml','JellyfinLiveFavorites.xml','JellyfinIntro.xml']:
   self.assertNotIn('jf-mark.png',(R/'skins/PM3.HD'/name).read_text())
