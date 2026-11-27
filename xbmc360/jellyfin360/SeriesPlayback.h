#pragma once
#include <string>
#include <vector>
namespace JF360 {
struct MediaSegment {
 std::string type;double start,end;
 MediaSegment():start(0),end(0){}
};
class EpisodeAutoplay {
 std::string m_item,m_next;std::vector<MediaSegment> m_segments;double m_duration;
 bool m_cancelled,m_armed,m_fired,m_clock;unsigned int m_last,m_elapsed;
 bool Credits(double at)const{
  bool known=false;
  for(size_t n=0;n<m_segments.size();++n)if(m_segments[n].type=="outro"){known=true;if(at>=m_segments[n].start&&at<m_segments[n].end)return true;}
  return !known&&m_duration>10&&at>=m_duration-10&&at<m_duration;
 }
public:
 EpisodeAutoplay():m_duration(0),m_cancelled(false),m_armed(false),m_fired(false),m_clock(false),m_last(0),m_elapsed(0){}
 void Begin(const std::string& item,const std::string& next,double duration,const std::vector<MediaSegment>& segments){
  if(item!=m_item){m_cancelled=false;m_armed=false;m_fired=false;m_clock=false;m_elapsed=0;}
  m_item=item;m_next=next;m_duration=duration;m_segments=segments;
 }
 void Clear(){m_item.clear();m_next.clear();m_segments.clear();m_cancelled=m_armed=m_fired=m_clock=false;m_elapsed=0;}
 double SegmentEnd(const std::string& kind,double at)const{for(size_t n=0;n<m_segments.size();++n)if(m_segments[n].type==kind&&at>=m_segments[n].start&&at<m_segments[n].end-.1)return m_segments[n].end;return -1;}
 void Cancel(){m_cancelled=true;m_armed=false;}
 bool Update(double at,bool paused,bool enabled,unsigned int now){
  unsigned int elapsed=m_clock?(unsigned int)(now-m_last):0;m_clock=true;m_last=now;
  if(!enabled||m_next.empty()){m_armed=false;m_elapsed=0;return false;}
  if(m_cancelled||m_fired)return false;
  if(!Credits(at)){m_armed=false;m_elapsed=0;return false;}
  if(!m_armed){m_armed=true;m_elapsed=0;return false;}
  if(!paused){m_elapsed+=elapsed;if(m_elapsed>=10000){m_fired=true;m_armed=false;return true;}}
  return false;
 }
 bool Counting()const{return m_armed&&!m_cancelled&&!m_fired;}
 int Remaining()const{return m_elapsed>=10000?0:(int)((10000-m_elapsed+999)/1000);}
 bool Cancelled()const{return m_cancelled;}
};
}
