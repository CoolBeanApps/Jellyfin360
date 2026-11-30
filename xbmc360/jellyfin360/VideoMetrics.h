// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>
#include <cstdlib>
namespace JF360 {
class PresentedFrameRate {
  unsigned serial,started,count,last;
  double fps;
public:
  PresentedFrameRate(){Reset();}
  void Reset(){serial=started=count=last=0;fps=0;}
  void Presented(unsigned frame,unsigned now){
    if(!frame)return;
    if(!started){started=now?now:1;serial=frame;last=now;return;}
    if(frame!=serial){++count;serial=frame;}
    last=now;
    unsigned elapsed=now-started;
    if(elapsed>=1500){fps=count*1000.0/elapsed;count=0;started=now?now:1;}
  }
  double FPS(unsigned now)const{return !last||now-last>2000?0:fps;}
};
// DVDPlayer reports its decoded stream's nominal framerate as fr:23.976.
inline double DecodedFrameRate(const std::string& info){
  size_t at=info.find("fr:");if(at==std::string::npos)return 0;
  double fps=std::strtod(info.c_str()+at+3,NULL);return fps>0&&fps<=240?fps:0;
}
inline double DecoderOutputRate(const std::string& info){size_t at=info.find("output:");if(at==std::string::npos)return 0;double fps=std::strtod(info.c_str()+at+7,NULL);return fps>=0&&fps<=240?fps:0;}
inline unsigned DroppedVideoFrames(const std::string& info){size_t at=info.find("drop:");return at==std::string::npos?0:(unsigned)std::strtoul(info.c_str()+at+5,NULL,10);}
}
