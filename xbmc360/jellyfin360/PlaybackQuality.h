// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>
#include <cstdlib>
namespace JF360 {
struct QualityPreset {const char* id;const char* label;int width,height,bitrate;const char* level;const char* codecLevel;};
inline const QualityPreset* VideoQualities(unsigned& count) {
  static const QualityPreset values[]={
    {"1080p","1080p",1920,1080,6000000,"4.2","42"},
    {"720p","720p",1280,720,3500000,"3.2","32"},
    {"480p","480p",854,480,1800000,"3.1","31"},
    {"360p","360p",640,360,900000,"3.1","31"}
  };
  count=sizeof(values)/sizeof(values[0]);return values;
}
inline const QualityPreset* FindVideoQuality(const std::string& id) {
  unsigned count;const QualityPreset* all=VideoQualities(count);
  for(unsigned n=0;n<count;++n)if(id==all[n].id)return all+n;
  return NULL;
}
inline int ValidVideoBitrate(const std::string& value) {
  if (value.empty() || value.size()>8 || value.find_first_not_of("0123456789")!=std::string::npos) return 0;
  const int bps=std::atoi(value.c_str());
  return bps>=250000 && bps<=20000000 ? bps : 0;
}
inline int VideoBitrateFromMbps(const std::string& value) {
  if (value.empty() || value.size()>10 || value.find_first_not_of("0123456789.")!=std::string::npos) return 0;
  char* end=NULL;
  const double mbps=std::strtod(value.c_str(),&end);
  return *end=='\0' && mbps>=0.25 && mbps<=20.0 ? static_cast<int>(mbps*1000000.0+0.5) : 0;
}
}
