// Jellyfin360 additions. GPL-2.0-or-later.
#pragma once
#include <string>
#include <vector>
namespace JF360 {
class ArtworkIdle {
public:
 enum Mode { Inactive, Menu, Paused };
 ArtworkIdle():m_since(0),m_mode(Inactive),m_visible(false){}
 bool Update(Mode mode,unsigned int now,unsigned int delay){
  if(!delay)mode=Inactive;
  if(mode!=m_mode){m_mode=mode;m_since=now;m_visible=false;}
  if(m_mode==Inactive)return false;
  if((unsigned int)(now-m_since)>=delay)m_visible=true;
  return m_visible;
 }
 void Input(unsigned int now){m_visible=false;m_since=now;}
 bool Armed()const{return m_mode!=Inactive;}
private:
 unsigned int m_since;
 Mode m_mode;
 bool m_visible;
};
struct CaptionCue {double start,end;std::string text;CaptionCue():start(0),end(0){} };
inline std::string CaptionAt(const std::vector<CaptionCue>& cues,double at){
 std::string text;
 // Sorted cues; include overlaps, bounded to three lines on the TV.
 for(size_t n=0;n<cues.size();n++){if(cues[n].start>at)break;if(at>=cues[n].start&&at<cues[n].end){if(!text.empty())text+='\n';text+=cues[n].text;if(text.size()>600)break;}}
 return text;
}
}
