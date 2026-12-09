"""Check new controls and execute the production address-shortcut handler."""
from pathlib import Path
import subprocess
import unittest
import xml.etree.ElementTree as E
from PIL import Image

R = Path(__file__).resolve().parents[1]


class RevisionUITests(unittest.TestCase):
    def test_address_shortcuts_are_on_screen_and_navigate_to_each_other(self):
        root = E.parse(R / 'skins/PM3.HD/DialogKeyboard.xml').getroot()
        shortcuts = [root.find('.//control[@id="' + str(i) + '"]') for i in range(320, 327)]
        self.assertEqual([c.findtext('label') for c in shortcuts], ['http://', 'https://', '.', '/', ':', ':8096', ':8920'])
        for c in shortcuts:
            x, y, w, h = [float(c.findtext(k)) for k in ['posx', 'posy', 'width', 'height']]
            self.assertLessEqual(x + w, 1280); self.assertLessEqual(y + h, 720)
            self.assertIn(c.findtext('onleft'), [str(i) for i in range(320, 327)])
            self.assertIn('jf.urlkeyboard', c.findtext('visible'))

    def test_no_automatic_install_control_and_export_uses_storage_chooser(self):
        root = E.parse(R / 'skins/PM3.HD/Home.xml').getroot()
        self.assertFalse(any('jf.updateauto' in label.text for label in root.findall('.//label') if label.text))
        self.assertIn('jf.reportsetting', root.find('.//control[@id="1404"]/label').text)
        source = (R / 'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        body = source[source.index('void SaveReport()'):source.index('class UpdateNoticeDialog:')]
        self.assertIn('ShowAndGetDirectory', body)
        self.assertIn('CreateThread', body)

    def test_previous_versions_navigation_and_install_confirmation(self):
        root = E.parse(R / 'skins/PM3.HD/Home.xml').getroot()
        previous = root.find('.//control[@id="1805"]')
        self.assertEqual(previous.findtext('label'), 'Previous versions')
        self.assertEqual(previous.findtext('onup'), '1804')
        self.assertEqual(previous.findtext('ondown'), '1806')
        self.assertEqual(root.findtext('.//control[@id="1804"]/ondown'), '1805')
        self.assertEqual(root.findtext('.//control[@id="1806"]/onup'), '1805')

        source = (R / 'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        self.assertIn('if(id==1805)SelectPreviousUpdate(u);', source)
        handler = source[source.index('void SelectPreviousUpdate('):source.index('void UpdateSeekFeedback(')]
        stubs = r'''
#include <cassert>
#include <string>
#include <vector>
bool active=false;
struct Application { bool IsPlaying() const { return false; } } g_application;
namespace JF360 {
struct UpdateView { bool busy,ready; UpdateView():busy(false),ready(false){} };
std::vector<std::string> versions;
std::string notice,installed;
void NoticeUI(const std::string& message,const std::string& detail="") { notice=message+" "+detail; }
std::vector<std::string> PreviousUpdateVersions() { return versions; }
bool InstallPreviousUpdate(const std::string& version,std::string&) { installed=version;return true; }
}
int row=1,confirm=0;
int Select(const char* heading,const std::vector<std::string>& choices){
 if(std::string(heading)=="Previous versions"){assert(choices.size()==2);return row;}
 assert(std::string(heading)=="Install older version 0.22.0-dev.2?");
 assert(choices.size()==2&&choices[0]=="Cancel");
 return confirm;
}
'''
        checks = r'''
int main(){
 JF360::UpdateView update;
 SelectPreviousUpdate(update);
 assert(JF360::notice.find("Check for updates")!=std::string::npos);
 JF360::versions.push_back("0.23.0-dev.3");
 JF360::versions.push_back("0.22.0-dev.2");
 SelectPreviousUpdate(update);
 assert(JF360::installed.empty());
 confirm=1;
 active=true;
 SelectPreviousUpdate(update);
 assert(JF360::installed.empty());
 active=false;
 update.busy=true;
 SelectPreviousUpdate(update);
 assert(JF360::installed.empty());
 update.busy=false;
 SelectPreviousUpdate(update);
 assert(JF360::installed=="0.22.0-dev.2");
}
'''
        out = R / 'work/previous-versions-tests'
        out.mkdir(parents=True, exist_ok=True)
        probe = out / 'probe.cpp'
        probe.write_text(stubs + handler + checks)
        result = subprocess.run(['g++', '-std=c++03', str(probe), '-o', str(out / 'probe')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        subprocess.run([str(out / 'probe')], check=True, capture_output=True)

    def test_chapter_label_sits_between_time_labels_above_timeline(self):
        root = E.parse(R / 'skins/PM3.HD/JellyfinControls.xml').getroot()
        label = next(c for c in root.findall('.//control') if c.findtext('label') == '$INFO[Window(Home).Property(jf.chapter)]')
        self.assertEqual(label.findtext('posy'), '517')
        self.assertEqual(label.findtext('align'), 'center')
        self.assertNotIn('HasFocus', label.findtext('visible'))

    def test_selector_strokes_are_at_least_half_thinner(self):
        for name, maximum in [('jf-selector.png', 5), ('jf-control-selector.png', 2), ('jf-music-row-focus.png', 5)]:
            im = Image.open(R / 'skins/PM3.HD/media' / name).convert('RGBA')
            count = sum(im.getpixel((x, im.height // 2))[3] > 127 for x in range(im.width // 2))
            self.assertLessEqual(count, maximum, name)
            self.assertGreater(count, 0, name)

    def test_live_tv_header_has_logo_left_title_center_and_number_right(self):
        for name in ['JellyfinControls.xml', 'VideoFullScreen.xml']:
            root = E.parse(R / 'skins/PM3.HD' / name).getroot()
            def control(field):
                value = '$INFO[Window(Home).Property(jf.' + field + ')]'
                return next(c for c in root.findall('.//control') if c.findtext('texture' if field == 'channellogo' else 'label') == value)
            logo, title, number = control('channellogo'), control('playtitle'), control('channelnumber')
            # The normal title also exists in the controls dialog, so select the centered live title.
            title = next(c for c in root.findall('.//control') if c.findtext('label') == '$INFO[Window(Home).Property(jf.playtitle)]' and c.findtext('align') == 'center')
            bounds = lambda c: (float(c.findtext('posx')), float(c.findtext('width')))
            lx, lw = bounds(logo); tx, tw = bounds(title); nx, nw = bounds(number)
            self.assertLess(lx + lw, tx); self.assertLess(tx + tw, nx)
            self.assertLessEqual(nx + nw, 1280)
            self.assertEqual(logo.findtext('aspectratio'), 'keep')
            self.assertEqual(number.findtext('align'), 'right')
            self.assertEqual(title.findtext('scroll'), 'true')
            groups = [g for g in root.findall('.//control[@type="group"]') if logo in list(g)]
            self.assertEqual(len(groups), 1)
            self.assertIn('jf.live', groups[0].findtext('visible'))

    def test_url_shortcut_clicks_insert_text_without_closing_or_leaving_symbols(self):
        source = (R / 'xbmc360/guilib/dialogs/GUIDialogKeyboard.cpp').read_text()
        body = source[source.index('bool CGUIDialogKeyboard::OnMessage('):source.index('void CGUIDialogKeyboard::SetText(')]
        defines = source[source.index('#define CTL_BUTTON_DONE'):source.index('#define SEARCH_DELAY')]
        pre = r'''
#include <string>
#include <cassert>
#include <iostream>
typedef wchar_t WCHAR;
const int GUI_MSG_CLICKED=1,LOWER=0,CAPS=1;
struct CGUIMessage{int id;int GetMessage(){return GUI_MSG_CLICKED;}int GetSenderId(){return id;}};
struct CGUIDialog{bool OnMessage(CGUIMessage&){return true;}};
struct CGUIDialogKeyboard:CGUIDialog{bool m_urlMode=true,closed=false,symbols=true;int m_keyType=LOWER,m_lastRemoteKeyClicked=0;std::wstring text;
 bool OnMessage(CGUIMessage&);void Character(WCHAR c){text+=c;}void OnOK(){closed=true;}void Close(){closed=true;}void OnShift(){}void UpdateButtons(){}void OnSymbols(){symbols=!symbols;}void MoveCursor(int){}void OnIPAddress(){}void OnClickButton(int){assert(false);}};
'''
        cases = r'''
int main(){CGUIDialogKeyboard k;int ids[]={320,322,323,324,325};for(int id:ids){CGUIMessage m{id};k.OnMessage(m);}assert(k.text==L"http://./::8096"&&!k.closed&&k.symbols);k.m_urlMode=false;CGUIMessage m{321};k.OnMessage(m);assert(k.text==L"http://./::8096");std::cout<<"URL shortcut handler passed\n";}
'''
        out = R / 'work/url-keyboard-tests'; out.mkdir(parents=True, exist_ok=True)
        probe = out / 'probe.cpp'; probe.write_text(pre + defines + body + cases)
        result = subprocess.run(['g++', '-std=c++17', str(probe), '-o', str(out / 'probe')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        subprocess.run([str(out / 'probe')], check=True, capture_output=True)
