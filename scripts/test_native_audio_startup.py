#!/usr/bin/env python3
"""Exercise production audio startup-volume gating without stopping its clock."""
from pathlib import Path
import argparse,subprocess,tempfile,os
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-audio-gate-'))).resolve();O.mkdir(parents=True,exist_ok=True)
t=(S/'xbmc360/cores/AudioRenderers/XAudio2.cpp').read_text()
def fn(start,end):i=t.index(start);return t[i:t.index(end,i)]
pre=r'''
#include <cassert>
#include <iostream>
#include <vector>
typedef int HRESULT;typedef long LONG;typedef unsigned DWORD;const int MAX_BUFFERS=16;
struct VoiceState{unsigned BuffersQueued=2;};typedef VoiceState XAUDIO2_VOICE_STATE;
struct Voice{std::vector<float> volumes;int SetVolume(float v){volumes.push_back(v);return 0;}void GetState(VoiceState* s){s->BuffersQueued=2;}};
struct Audio{float MilliBelsToVolume(long n){return n==-6000?0:n==0?1:.5f;}}g_audioContext;
namespace JF360{bool video=true;bool MainThreadVideo(){return video;}}
struct Renderer{bool presented=false;bool HasPresentedFrame(){return presented;}}g_renderManager;
struct CXAudio2{bool m_waitingForVideo=true,m_bInitialized=true;long m_nCurrentVolume=-1000;Voice* m_pSourceVoice;CXAudio2(Voice* v):m_pSourceVoice(v){}void UpdateStartupVolume();void Mute(bool);HRESULT SetCurrentVolume(long);DWORD GetSpace();};
'''
code=fn('void CXAudio2::UpdateStartupVolume()','void CXAudio2::Mute(')+fn('void CXAudio2::Mute(','//***********************************************************************************************')+fn('HRESULT CXAudio2::SetCurrentVolume(','//***********************************************************************************************')+fn('DWORD CXAudio2::GetSpace()','//***********************************************************************************************')
tests=r'''
int main(){Voice voice;CXAudio2 audio(&voice);audio.SetCurrentVolume(-1000);assert(voice.volumes.back()==0);audio.Mute(false);assert(voice.volumes.back()==0);audio.GetSpace();assert(audio.m_waitingForVideo&&voice.volumes.back()==0);g_renderManager.presented=true;audio.GetSpace();assert(!audio.m_waitingForVideo&&voice.volumes.back()==.5f);unsigned n=voice.volumes.size();audio.GetSpace();assert(voice.volumes.size()==n);audio.Mute(true);assert(voice.volumes.back()==0);audio.Mute(false);assert(voice.volumes.back()==.5f);
 audio.m_waitingForVideo=true;g_renderManager.presented=false;audio.SetCurrentVolume(-6000);g_renderManager.presented=true;audio.UpdateStartupVolume();assert(voice.volumes.back()==0); // user's mute remains
 audio.m_waitingForVideo=true;g_renderManager.presented=false;JF360::video=false;audio.SetCurrentVolume(0);audio.GetSpace();assert(!audio.m_waitingForVideo&&voice.volumes.back()==1); // replacement music can play
 audio.m_pSourceVoice=NULL;audio.m_bInitialized=false;assert(audio.GetSpace()==0);
 std::cout<<"Production audio startup methods passed: silent until video Present, unchanged volume/mute preference, no clock pause, exactly one unmute and music replacement. ASan/UBSan enabled.\n";
}
'''
assert 'm_waitingForVideo=JF360::MainThreadVideo()&&!g_renderManager.HasPresentedFrame();' in t
for signature in ['DWORD CXAudio2::AddPackets(','float CXAudio2::GetDelay()']:
 i=t.index(signature);assert 'UpdateStartupVolume();' in t[i:t.index('XAUDIO2_VOICE_STATE state;',i)]
f=O/'audio_startup_probe.cpp';f.write_text(pre+code+tests);exe=O/'audio_startup_probe'
subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined',str(f),'-o',str(exe)],check=True);env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0';subprocess.run([str(exe)],check=True,env=env)
