// Jellyfin360 additions. GPL-2.0-or-later.
#pragma once
#include <string>
#include <vector>
namespace JF360 {
class PausedIdle {
 unsigned int m_since;bool m_paused,m_visible;
public:
 PausedIdle():m_since(0),m_paused(false),m_visible(false){}
 bool Update(bool paused,unsigned int now,unsigned int delay){
  if(!paused){m_paused=false;m_visible=false;return false;}
  if(!m_paused){m_paused=true;m_since=now;}
  if((unsigned int)(now-m_since)>=delay)m_visible=true;
  return m_visible;
 }
 bool Input(unsigned int now){bool was=m_visible;m_visible=false;m_since=now;return was;}
 bool Visible()const{return m_visible;}
};
struct CaptionCue {double start,end;std::string text;CaptionCue():start(0),end(0){} };
inline std::string CaptionAt(const std::vector<CaptionCue>& cues,double at){
 std::string text;
 // Sorted cues; include overlaps, bounded to three lines on the TV.
 for(size_t n=0;n<cues.size();n++){if(cues[n].start>at)break;if(at>=cues[n].start&&at<cues[n].end){if(!text.empty())text+='\n';text+=cues[n].text;if(text.size()>600)break;}}
 return text;
}
}
