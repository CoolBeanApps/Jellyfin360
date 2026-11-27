"""Exercise the native probe budgets with a real audio-first TS and production startup guards."""
from pathlib import Path
import argparse, json, re, subprocess, tempfile

p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-cold-'))).resolve();O.mkdir(parents=True,exist_ok=True)
demux=(S/'xbmc360/cores/DVDPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp').read_text()
match=re.search(r'if\(m_jellyfinReplay\)\{m_pFormatContext->max_analyze_duration=(\d+);m_pFormatContext->probesize=(\d+);\}',demux);assert match
duration,size=map(int,match.groups());fixture=O/'audio-first.ts'
subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=8','-itsoffset','2','-f','lavfi','-i','color=c=blue:s=640x360:r=25:d=6','-map','0:a','-map','1:v','-c:a','aac','-b:a','128k','-c:v','libx264','-preset','ultrafast','-profile:v','baseline','-pix_fmt','yuv420p','-g','50','-f','mpegts',str(fixture)],check=True)
def probe(time,bytes):
    result=subprocess.run(['ffprobe','-v','warning','-analyzeduration',str(time),'-probesize',str(bytes),'-show_streams','-of','json',str(fixture)],check=True,capture_output=True,text=True)
    return next(s for s in json.loads(result.stdout)['streams'] if s['codec_type']=='video')
old=probe(750000,131072);new=probe(duration,size)
assert old.get('width',0)==0 and old.get('height',0)==0,old
assert (new['width'],new['height'],new['codec_name'])==(640,360,'h264'),new
frame=subprocess.run(['ffmpeg','-hide_banner','-v','error','-analyzeduration',str(duration),'-probesize',str(size),'-i',str(fixture),'-map','0:v:0','-frames:v','1','-f','framemd5','-'],check=True,capture_output=True,text=True)
assert any(line and not line.startswith('#') for line in frame.stdout.splitlines())
player=(S/'xbmc360/cores/DVDPlayer/DVDPlayer.cpp').read_text();start=player.index(' // A video request must not silently succeed');end=player.index('\n\t// look for any EDL files',start);guard=player[start:end]
curl=(S/'xbmc360/filesystem/CurlFile.cpp').read_text();wait=next(line.strip() for line in curl.splitlines() if 'curl_easy_setopt(h, CURLOPT_LOW_SPEED_TIME,' in line)
pre=r'''
#include <cassert>
#include <string>
#include <iostream>
#include "jellyfin360/Protocol.h"
std::string m_filename;bool m_HasVideo=false,m_bAbortRequest=false;int errors=0;
enum { LOGERROR=1,CURLOPT_LOW_SPEED_TIME=2 };
struct CLog { static void Log(int,const char*){errors++;} };
struct Url:std::string {Url(const char* s):std::string(s){}int Find(const char* s){size_t n=find(s);return n==npos?-1:(int)n;}};
struct Curl{long wait;}curl;Curl* h=&curl;
void curl_easy_setopt(Curl* c,int,long value){c->wait=value;}
'''
tests=r'''
void check(const char* path,bool video,bool abort){m_filename=path;m_HasVideo=video;m_bAbortRequest=false;Guard();assert(m_bAbortRequest==abort);}
int main(){
 check("http://server/Videos/new/stream.ts?jf360_session=zero&jf360_kind=video",false,true);
 check("http://server/Videos/new/stream.ts?jf360_session=zero&jf360_kind=video",true,false);
 check("http://server/Videos/original/stream?jf360_session=zero&jf360_kind=video",false,true);
 check("http://server/Audio/song/stream.mp3?jf360_session=audio&jf360_kind=audio",false,false);
 check("http://other/video.ts",false,false);assert(errors==2);
 assert(Wait("http://server/Videos/new/stream.ts?jf360_session=zero&jf360_kind=video")==45);
 assert(Wait("http://server/Audio/song/stream.mp3?jf360_session=audio&jf360_kind=audio")==45);
 assert(Wait("http://server/System/Info")==20);
 assert(Wait("http://other/video.ts")==20);
 std::cout<<"Production startup stream guard rejects missing video for TS/original, accepts valid video and audio, and gives bridge streams a bounded cold-transcode wait.\n";
}
'''
cpp=O/'cold_start_probe.cpp';cpp.write_text(pre+'void Guard(){\n'+guard+'\n}\nlong Wait(const char* url){Url m_url(url);'+wait+'return curl.wait;}\n'+tests)
exe=O/'cold_start_probe';subprocess.run(['g++','-std=c++03','-O2','-I'+str(S/'xbmc360'),str(cpp),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
print('Real host FFmpeg fixture reproduces missing video dimensions with the 0.13.0 probe; production probe limits identify 640x360 H.264 and decode a video frame. Xbox decoder/output not simulated.')
