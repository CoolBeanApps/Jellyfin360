"""Compile and run the production StartMusic XML/page loader with host adapters."""
from pathlib import Path
import argparse
import shutil
import subprocess
import tempfile

p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-music-load-'))).resolve();O.mkdir(parents=True,exist_ok=True)
home=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();at=home.index('bool StartMusic(');body=home[at:home.index('bool AdvanceMusic(',at)]
pre=r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <sstream>
#include <iostream>
#include "tinyxml.h"
#include "jellyfin360/MusicQueue.h"
#define _snprintf snprintf
unsigned clockNow=170;unsigned GetTickCount(){return clockNow++;}
JF360::MusicQueue musicQueue;std::string musicQueueTitle;
struct Detail{bool book;Detail():book(false){}std::string id,type,title,artist;};
bool ReadDetail(const std::string& id,Detail& song){song.id=id;song.type="Audio";song.title="Fallback selected";return true;}
struct Prefs{int musicRepeat,saves;bool musicShuffle;Prefs():musicRepeat(0),saves(0),musicShuffle(false){}void Save(){saves++;}}prefs;
std::string T(const TiXmlElement* e,const char* n){const TiXmlElement* c=e?e->FirstChildElement(n):0;return c&&c->GetText()?c->GetText():"";}
std::vector<JF360::MusicTrack> library;std::vector<int> offsets;
bool pageFail=false,badRoot=false,badNext=false,openFail=false;int notices=0,opened=-1;
bool PlayMusicAt(int index,bool show){assert(show);opened=index;return !openFail;}
namespace JF360{
 std::string Encode(const std::string& value){return value;}
 void NoticeUI(const std::string&,const std::string& =""){notices++;}
 bool Request(const std::string& route,TiXmlDocument& doc,std::string& error){
  int start=atoi(route.substr(route.find("&start=")+7).c_str());offsets.push_back(start);
  if(pageFail&&start){error="Transient metadata failure";return false;}
  if(badRoot){doc.Parse("<details/>");return true;}
  std::ostringstream xml;xml<<"<queue title='Fixture queue' next='";
  int end=start+500;if(end>(int)library.size())end=library.size();
  if(badNext)xml<<start;else if(end<(int)library.size())xml<<end;
  xml<<"'>";
  for(int n=start;n<end;n++)xml<<"<track id='"<<library[n].id<<"' index='"<<n<<"'><title>"<<library[n].title<<"</title><artist>Artist</artist></track>";
  xml<<"</queue>";doc.Parse(xml.str().c_str());assert(!doc.Error());return true;
 }
}
'''
tests=r'''
void setup(int count){library.clear();offsets.clear();pageFail=badRoot=badNext=openFail=false;opened=-1;notices=0;prefs.saves=0;for(int n=0;n<count;n++){JF360::MusicTrack track;char id[32];sprintf(id,"track%d",n);track.id=id;track.title=id;track.sourceIndex=n;library.push_back(track);}}
int main(){
 setup(1103);assert(StartMusic("track700","jellyfin://playlist/list/?start=660",false,700));assert(musicQueue.Size()==1103&&musicQueue.Cursor()==700&&musicQueue.Current()->id=="track700");assert(offsets.size()==3&&offsets[0]==0&&offsets[1]==500&&offsets[2]==1000);
 setup(8);library[1].id=library[5].id="duplicate";assert(StartMusic("duplicate","jellyfin://playlist/list/",false,5));assert(musicQueue.Cursor()==5&&musicQueue.Size()==8);
 setup(9);assert(StartMusic("track7","jellyfin://songs/music/?start=7",false,-3));assert(musicQueue.Cursor()==0&&musicQueue.Current()->id=="track0");
 setup(20);prefs.musicRepeat=2;assert(StartMusic("track7","",true));assert(musicQueue.Current()->id=="track7"&&musicQueue.Cursor()==0&&musicQueue.Shuffled()&&musicQueue.Repeat()==2&&prefs.musicShuffle);
 setup(7);assert(StartMusic("absent","",false));assert(musicQueue.Size()==8&&musicQueue.Current()->id=="absent");
 setup(10003);assert(StartMusic("track10002","",false,10002));assert(musicQueue.Size()==10000&&musicQueue.Current()->id=="track10002"&&notices==1);
 std::string previous=musicQueue.Current()->id,previousTitle=musicQueueTitle;int count=musicQueue.Size();
 setup(1000);pageFail=true;assert(!StartMusic("track0","",false)&&musicQueue.Size()==count&&musicQueue.Current()->id==previous&&prefs.saves==0);
 setup(3);openFail=true;assert(!StartMusic("track0","",false)&&musicQueue.Size()==count&&musicQueue.Current()->id==previous&&musicQueueTitle==previousTitle&&prefs.saves==0);
 setup(3);badRoot=true;assert(!StartMusic("track0","",false)&&musicQueue.Size()==count);
 setup(3);badNext=true;assert(!StartMusic("track0","",false)&&musicQueue.Size()==count);
 setup(0);assert(!StartMusic("track0","",false)&&musicQueue.Size()==count&&opened==-1);
 std::cout<<"Production StartMusic passed: 1103-track paging, exact duplicate-entry selection, Play All ignores browser page, selected-first shuffle, repeat persistence, untagged selection recovery, 10000-track cap, atomic rollback on metadata/open failure, malformed page/root and empty queue.\n";
}
'''
cpp=O/'music_loader_probe.cpp';cpp.write_text(pre+body+tests)
with tempfile.TemporaryDirectory(prefix='jf360-music-xml-') as tmp:
    T=Path(tmp)
    for f in (S/'xbmc360/guilib/tinyxml').iterdir():
        if f.is_file():shutil.copy2(f,T/f.name)
    f=T/'tinyxml.cpp';f.write_text(f.read_text().replace('#define USE_XBMC_FILESYSTEM','// Host adapter uses stdio'))
    exe=O/'music_loader_probe';subprocess.run(['g++','-std=c++03','-O2','-I'+str(T),'-I'+str(S/'xbmc360'),str(cpp),str(T/'tinyxml.cpp'),str(T/'tinyxmlparser.cpp'),str(T/'tinyxmlerror.cpp'),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
