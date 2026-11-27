#include "jellyfin360/Protocol.h"
#pragma once
#include <string>
// Pure controller timeline state, shared by the console and host regression probe.
namespace JF360 {
inline bool StalePlaybackEvent(const std::string& eventPath,const std::string& currentPath) {
 return JF360::IsMediaPath(eventPath)&&eventPath!=currentPath;
}
inline double ClampPlaybackTime(double value,double duration) {
 if(!(value>=0))return 0;
 if(duration>0&&value>duration-1)return duration>1?duration-1:0;
 return value;
}
class PlaybackTimeline {
 double m_position,m_duration;bool m_editing,m_jumpPrimed;unsigned int m_nextJump;
public:
 PlaybackTimeline():m_position(0),m_duration(0),m_editing(false),m_jumpPrimed(false),m_nextJump(0){}
 void Begin(double current,double duration){m_duration=duration;m_position=ClampPlaybackTime(current,duration);m_editing=true;m_jumpPrimed=false;}
 void Move(double seconds){if(m_editing)m_position=ClampPlaybackTime(m_position+seconds,m_duration);}
 bool Jump(double seconds,unsigned int now){if(!m_editing||(m_jumpPrimed&&(int)(now-m_nextJump)<0))return false;Move(seconds);m_nextJump=now+250;m_jumpPrimed=true;return true;}
 void Cancel(){m_editing=false;}
 double Commit(){m_editing=false;return m_position;}
 bool Editing()const{return m_editing;}
 double Position()const{return m_position;}
};
}
