"""Exercise the production MusicWindow input handler with actual keymap actions."""
from pathlib import Path
import argparse,re,subprocess,tempfile
import xml.etree.ElementTree as E

p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-input-'))).resolve();O.mkdir(exist_ok=True,parents=True)
text=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();start=text.index('class MusicWindow:');start=text.index(' virtual bool OnAction(',start);end=text.index(' virtual bool OnMessage(',start);body=text[start:end]
keys=(S/'xbmc360/guilib/Key.h').read_text();names=set(re.findall(r'\b(?:ACTION|KEY_BUTTON)_[A-Z_]+\b',body))
defs=[]
for name in names:
    m=re.search(r'^#define\s+'+name+r'\s+(\d+)',keys,re.M);assert m,name;defs.append('#define '+name+' '+m[1])
pre=r'''
#include <cassert>
#include <string>
#include <iostream>
#include "jellyfin360/PlaybackTimeline.h"
const int WINDOW_HOME=10000;
int nextCount=0,previousCount=0,viewCount=0,shuffleCount=0,queueCount=0,stopCount=0,commitCount=0,pauseCount=0;
bool AdvanceMusic(bool automatic){assert(!automatic);nextCount++;return true;}
void PreviousMusic(){previousCount++;}void CycleMusicView(){viewCount++;}void ShuffleMusic(){shuffleCount++;}void MusicQueueDialog(){queueCount++;}void StopPlayback(){stopCount++;}
double Position(){return 40;}
struct Detail{double duration;Detail():duration(180){}}playing;
struct Windows{int activated;Windows():activated(0){}void ActivateWindow(int id){activated=id;}}g_windowManager;
struct Player{void Pause(){pauseCount++;}};
struct Application{Player player;Player* m_pPlayer;Application():m_pPlayer(&player){}}g_application;
struct CAction{int id,button;CAction(int a,int b):id(a),button(b){}int GetID()const{return id;}int GetButtonCode()const{return button;}};
struct CGUIWindow{virtual bool OnAction(const CAction&){return false;}};
#define SET_CONTROL_FOCUS(id,unused) focus=id
class MusicWindow:public CGUIWindow{public:int focus;JF360::PlaybackTimeline timeline;MusicWindow():focus(2){}int GetFocusedControlID(){return focus;}void Commit(){commitCount++;timeline.Commit();}
'''
gamepad=E.parse(S/'system/keymap.xml').find('window3705/gamepad')
mapping={'Backspace':'ACTION_BACKSPACE','ContextMenu':'ACTION_CONTEXT_MENU','Enter':'ACTION_ENTER','PreviousItem':'ACTION_PREV_ITEM','NextItem':'ACTION_NEXT_ITEM'}
buttons={'X':'KEY_BUTTON_X','Y':'KEY_BUTTON_Y','start':'KEY_BUTTON_START','leftshoulder':'KEY_BUTTON_LEFT_SHOULDER','rightshoulder':'KEY_BUTTON_RIGHT_SHOULDER'}
extra=set(mapping.values())|set(buttons.values())
for name in extra-names:
    m=re.search(r'^#define\s+'+name+r'\s+(\d+)',keys,re.M);assert m,name;defs.append('#define '+name+' '+m[1])
tests='int main(){MusicWindow window;\n'
for button,raw in buttons.items():
    action=gamepad.findtext(button);assert action in mapping,(button,action)
    tests+='assert(window.OnAction(CAction('+mapping[action]+','+raw+')));\n'
tests+=r'''
assert(nextCount==1&&previousCount==1&&viewCount==1&&shuffleCount==1&&queueCount==1&&pauseCount==0);
// Raw shoulder identity wins even if an old/custom map translates it to ContextMenu.
assert(window.OnAction(CAction(ACTION_CONTEXT_MENU,KEY_BUTTON_RIGHT_SHOULDER)));assert(nextCount==2&&viewCount==1);
assert(window.OnAction(CAction(ACTION_NAV_BACK,0)));assert(g_windowManager.activated==WINDOW_HOME&&stopCount==0);
window.focus=20;assert(window.OnAction(CAction(ACTION_MOVE_RIGHT,0)));assert(window.timeline.Position()==50);assert(window.OnAction(CAction(ACTION_SELECT_ITEM,0)));assert(commitCount==1);
window.focus=20;assert(window.OnAction(CAction(ACTION_MOVE_LEFT,0)));assert(window.OnAction(CAction(ACTION_NAV_BACK,0)));assert(window.focus==2&&stopCount==0);
assert(window.OnAction(CAction(ACTION_STOP,0)));assert(stopCount==1);
std::cout<<"Production music input passed using the shipping keymap: X shuffle, Y view, Start queue, LB/RB track skips, raw-RB conflict recovery, B background browsing, timeline edit/commit/cancel and explicit Stop.\n";
}
'''
cpp=O/'music_input_probe.cpp';cpp.write_text('\n'.join(defs)+'\n'+pre+body+'\n};\n'+tests);exe=O/'music_input_probe';subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360'),str(cpp),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
