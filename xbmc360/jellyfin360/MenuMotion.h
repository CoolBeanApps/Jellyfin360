// Jellyfin360 additions. GPL-2.0-or-later.
#pragma once

namespace JF360 {
class MenuFocusSlide {
public:
 MenuFocusSlide():m_start(0),m_target(0),m_startedAt(0),m_tracking(false){}

 void Reset(){m_tracking=false;}

 float Update(float target,unsigned int now){
  if(!m_tracking){
   m_tracking=true;
   m_start=m_target=target;
   m_startedAt=now;
  }else if(target!=m_target){
   // Pick up from the current position even if a repeat arrives mid-slide.
   m_start=Position(now);
   m_target=target;
   m_startedAt=now;
  }
  return Position(now);
 }

private:
 float Position(unsigned int now)const{
  const unsigned int elapsed=now-m_startedAt;
  if(!elapsed)return m_start;
  if(elapsed>=240)return m_target;
  const float t=elapsed/240.0f-1.0f;
  const float offset=(m_target-m_start)*t*t*(2.6f*t+1.6f);
  // A wrap from the last rail item to the first gets the same small bounce.
  if(offset>9.0f&&m_target>m_start)return m_target+9.0f;
  if(offset<-9.0f&&m_target<m_start)return m_target-9.0f;
  return m_target+offset;
 }

 float m_start,m_target;
 unsigned int m_startedAt;
 bool m_tracking;
};
}
