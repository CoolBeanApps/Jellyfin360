// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>
namespace JF360 {
struct QualityPreset {const char* id;const char* label;int width,height,bitrate;const char* level;const char* codecLevel;};
inline const QualityPreset* VideoQualities(unsigned& count) {
  static const QualityPreset values[]={
    {"2160p","4K (2160p) - experimental",3840,2160,16000000,"5.2","52"},
    {"1080p","1080p - about 6.2 Mbps",1920,1080,6000000,"4.2","42"},
    {"720p","720p - about 3.7 Mbps",1280,720,3500000,"3.2","32"},
    {"480p","480p - about 2 Mbps",854,480,1800000,"3.1","31"},
    {"360p","360p - about 1.1 Mbps",640,360,900000,"3.1","31"}
  };
  count=sizeof(values)/sizeof(values[0]);return values;
}
inline const QualityPreset* FindVideoQuality(const std::string& id) {
  unsigned count;const QualityPreset* all=VideoQualities(count);
  for(unsigned n=0;n<count;++n)if(id==all[n].id)return all+n;
  return NULL;
}
}
