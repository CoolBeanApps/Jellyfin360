"""Exercise the production saved-connection functions with host filesystem adapters."""
from pathlib import Path
import argparse,subprocess,tempfile,shutil
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-connection-'))).resolve();O.mkdir(parents=True,exist_ok=True)
s=(S/'xbmc360/jellyfin360/JellyfinDirectory.cpp').read_text();functions=s[s.index('bool ReadConnectionFile('):s.index('void Open(',s.index('bool ReadConnectionFile('))]
pre=r'''
#include <string>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <cassert>
#include <iostream>
#include "jellyfin360/Protocol.h"
#include "tinyxml.h"
const int FALSE=0,LOGNOTICE=2,MOVEFILE_REPLACE_EXISTING=1;
bool failMove=false;
bool CopyFileA(const char* from,const char* to,int failIfExists){std::ifstream in(from,std::ios::binary);if(!in)return false;if(failIfExists){std::ifstream exists(to);if(exists)return false;}std::ofstream out(to,std::ios::binary);out<<in.rdbuf();return out.good();}
bool MoveFileExA(const char* from,const char* to,int){if(failMove){failMove=false;return false;}return std::rename(from,to)==0;}
void DeleteFileA(const char* p){std::remove(p);}
struct CLog {static void Log(int,const char*){} };
'''
tests=r'''
void write(const char* p,const std::string& text){std::ofstream f(p);f<<text;assert(f.good());}
void reset(){std::remove("D:\\jellyfin360.xml");std::remove("D:\\jellyfin360-connection-backup.xml");std::remove("D:\\jellyfin360-settings.xml");}
int main(int argc,char** argv){assert(argc==2);reset();JF360::Config c;c.bridge="http://192.168.1.77:8098";c.key="fixture-pair-key-123456789";c.username="Name & Unicode";JF360::Config loaded;
 std::string mode=argv[1];
 if(mode=="backup"){
  assert(SaveConnection(c));assert(LoadConnection(loaded));assert(loaded.key==c.key);
  write("D:\\jellyfin360.xml","<jellyfin360><bridge>http://127.0.0.1:8098</bridge><key>CHANGE_ME</key></jellyfin360>");
  assert(LoadConnection(loaded)&&loaded.bridge==c.bridge&&loaded.key==c.key);assert(ReadConnectionFile("D:\\jellyfin360.xml",loaded)&&loaded.key==c.key);
 }else if(mode=="preferences"){
  write("D:\\jellyfin360-settings.xml","<settings><savedBridge>"+c.bridge+"</savedBridge><savedArtwork>"+c.bridge+"/v1/image/movie.jpg?key="+c.key+"&amp;shape=backdrop</savedArtwork><musicView>cover</musicView></settings>");
  assert(LoadConnection(loaded)&&loaded.key==c.key&&loaded.bridge==c.bridge);assert(ReadConnectionFile("D:\\jellyfin360.xml",loaded));assert(ReadConnectionFile("D:\\jellyfin360-connection-backup.xml",loaded));
 }else if(mode=="unpaired"){
  assert(!LoadConnection(loaded));
  write("D:\\jellyfin360-settings.xml","<settings><savedBridge>"+c.bridge+"</savedBridge><savedArtwork>http://other.invalid/v1/image/a.jpg?key="+c.key+"</savedArtwork></settings>");assert(!LoadConnection(loaded));
 }else if(mode=="atomic"){
  assert(SaveConnection(c));JF360::Config replacement=c;replacement.key="different-fixture-key-12345";failMove=true;assert(!SaveConnection(replacement));assert(ReadConnectionFile("D:\\jellyfin360.xml",loaded)&&loaded.key==c.key);std::ifstream temp("D:\\jellyfin360-connection.tmp");assert(!temp);
 }else assert(false);
 reset();std::cout<<mode<<" passed\n";
}
'''
# C++ receives Windows path separators as literals; Linux permits those filenames.
tests=tests.replace('D:'+chr(92)*4,'D:'+chr(92)*2)
cpp=O/'connection_probe.cpp';cpp.write_text(pre+functions+tests)
with tempfile.TemporaryDirectory(prefix='jf360-xml-') as d:
 t=Path(d)
 for q in (S/'xbmc360/guilib/tinyxml').iterdir():
  if q.is_file():shutil.copy2(q,t/q.name)
 q=t/'tinyxml.cpp';q.write_text(q.read_text().replace('#define USE_XBMC_FILESYSTEM','// Host adapter uses stdio'))
 exe=O/'connection_probe';subprocess.run(['g++','-std=c++03','-O2','-I'+str(t),'-I'+str(S/'xbmc360'),str(cpp),str(S/'xbmc360/jellyfin360/Protocol.cpp'),str(t/'tinyxml.cpp'),str(t/'tinyxmlparser.cpp'),str(t/'tinyxmlerror.cpp'),'-o',str(exe)],check=True)
 for case in ['backup','preferences','unpaired','atomic']:subprocess.run([str(exe),case],cwd=O,check=True)
print('Production connection parser/save/load recovered overwritten configuration and retained atomic saves; host file adapters only.')
