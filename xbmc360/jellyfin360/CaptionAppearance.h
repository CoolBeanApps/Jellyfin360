// Shared, controller-friendly subtitle color editing. GPL-2.0-or-later.
#pragma once
#include <string>
#include <cstdio>
#include <cstdlib>
namespace JF360 {
inline bool CaptionColorValid(const std::string& color) {
 return color.size()==8 && color.substr(0,2)=="ff" &&
  color.find_first_not_of("0123456789abcdefABCDEF")==std::string::npos;
}
inline std::string CaptionColorStep(const std::string& color,int channel,int direction) {
 if(!CaptionColorValid(color)||channel<0||channel>2)return "ffffffff";
 unsigned rgb=(unsigned)strtoul(color.c_str()+2,0,16);int shift=(2-channel)*8;
 int value=((rgb>>shift)&255)+direction;if(value<0)value=0;if(value>255)value=255;
 rgb=(rgb&~(255U<<shift))|((unsigned)value<<shift);char text[16];
 sprintf(text,"ff%06x",rgb);return text;
}
inline int CaptionColorChannel(const std::string& color,int channel) {
 return CaptionColorValid(color)&&channel>=0&&channel<3?
  ((unsigned)strtoul(color.c_str()+2,0,16)>>((2-channel)*8))&255:255;
}
}
