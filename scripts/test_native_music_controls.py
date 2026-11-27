#!/usr/bin/env python3
"""Compile native music navigation geometry and the executable's actual XML."""
from pathlib import Path
import argparse,subprocess,tempfile,xml.etree.ElementTree as E
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-music-controls-'))).resolve();O.mkdir(parents=True,exist_ok=True)
cpp=r'''
#include <cassert>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <iostream>
#include "jellyfin360/MusicTransport.h"
#include "jellyfin360/EmbeddedSkin.h"
int main(int argc,char** argv){int count=0;const JF360::MusicTransportControl* controls=JF360::MusicTransport(count);assert(count==8);std::map<int,const JF360::MusicTransportControl*> ids;for(int i=0;i<count;i++){const JF360::MusicTransportControl& c=controls[i];assert(c.x>=64&&c.x+c.w<=1216&&c.y==552&&c.h==56&&!ids.count(c.id));ids[c.id]=&c;}assert(ids.count(1)&&ids.count(2)&&ids.count(3)&&ids.count(4)&&ids.count(5)&&ids.count(6)&&ids.count(7)&&ids.count(8));for(int direction=0;direction<2;direction++){int id=2;std::set<int> seen;for(int n=0;n<count;n++){assert(ids.count(id)&&!seen.count(id));seen.insert(id);id=direction?ids[id]->right:ids[id]->left;}assert(id==2);}const char* names[]={"JellyfinMusic.xml","JellyfinControls.xml","VideoFullScreen.xml"};for(int n=0;n<3;n++){std::string xml;assert(JF360::EmbeddedSkin(names[n],xml));std::ofstream out((std::string(argv[1])+"/"+names[n]).c_str());out<<xml;}std::cout<<"Native C++03 transport passed: all eight controls, bounded geometry and both navigation cycles; executable XML extracted.\n";}
'''
f=O/'music_controls_probe.cpp';f.write_text(cpp);exe=O/'music_controls_probe';subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360'),str(f),'-o',str(exe)],check=True);subprocess.run([str(exe),str(O)],check=True)
for name in ['JellyfinMusic.xml','JellyfinControls.xml','VideoFullScreen.xml']:
 assert (O/name).read_bytes()==(S/'skins/PM3.HD'/name).read_bytes();E.parse(O/name)
assert not E.parse(O/'JellyfinMusic.xml').findall('.//control[texture="jf-control-selector.png"]')
print('Compiled layouts exactly match shipped XML; music transport has no loose row decorations.')
