#pragma once
#include <string>
#include <vector>
namespace JF360 {
struct MediaSegment {
 std::string type;double start,end;
 bool followedByChapter;
 MediaSegment():start(0),end(0),followedByChapter(false){}
};
// Advance only through contiguous marked openings. A gap can contain story content.
inline double AfterSkippedOpening(const std::vector<MediaSegment>& segments,double at,
                                  double duration,bool intros,bool recaps) {
 for(size_t pass=0;pass<segments.size();++pass){
  double next=at;
  for(size_t n=0;n<segments.size();++n){
   const MediaSegment& segment=segments[n];
   bool enabled=(intros&&segment.type=="intro")||(recaps&&segment.type=="recap");
   if(enabled&&segment.start>=0&&segment.start<=at+.001&&segment.end>next&&
      segment.end<=604800&&(duration<=0||segment.end<duration))next=segment.end;
  }
  if(next==at)break;
  at=next;
 }
 return at;
}
class EpisodeAutoplay {
 std::string m_item,m_next;std::vector<MediaSegment> m_segments;double m_duration;
 bool m_cancelled,m_armed,m_fired,m_clock;unsigned int m_last,m_elapsed;
 bool EndsEpisode(const MediaSegment& segment)const {
  // Some credits markers stop before a few seconds of unmarked padding.
  const double maximumTrailingPadding=8;
  return segment.type=="outro"&&!segment.followedByChapter&&segment.start<m_duration&&
         m_duration>0&&segment.end>=m_duration-maximumTrailingPadding;
 }
public:
 EpisodeAutoplay():m_duration(0),m_cancelled(false),m_armed(false),m_fired(false),m_clock(false),m_last(0),m_elapsed(0){}
 void Begin(const std::string& item,const std::string& next,double duration,const std::vector<MediaSegment>& segments){
  if(item!=m_item){m_cancelled=false;m_armed=false;m_fired=false;m_clock=false;m_elapsed=0;}
  m_item=item;m_next=next;m_duration=duration;m_segments=segments;
 }
 void Clear(){m_item.clear();m_next.clear();m_segments.clear();m_cancelled=m_armed=m_fired=m_clock=false;m_elapsed=0;}
 double SegmentEnd(const std::string& kind,double at)const{for(size_t n=0;n<m_segments.size();++n)if(m_segments[n].type==kind&&at>=m_segments[n].start&&at<m_segments[n].end-.1)return m_segments[n].end;return -1;}
 bool TerminalOutro(double at)const {
  for(size_t n=0;n<m_segments.size();++n){
   const MediaSegment& segment=m_segments[n];
   if(EndsEpisode(segment)&&at>=segment.start&&at<m_duration)return true;
  }
  return false;
 }
 bool PreloadDue(double at,bool beforeCredits=true)const {
  if(m_next.empty()||m_duration<=0||m_cancelled)return false;
  double ending=m_duration;
  if(beforeCredits)for(size_t n=0;n<m_segments.size();++n)if(EndsEpisode(m_segments[n])&&m_segments[n].start<ending)ending=m_segments[n].start;
  return at>=ending-45&&at<m_duration;
 }
 void Cancel(){m_cancelled=true;m_armed=false;}
 bool Update(double at,bool paused,bool enabled,unsigned int now,bool immediate=false){
  unsigned int elapsed=m_clock?(unsigned int)(now-m_last):0;m_clock=true;m_last=now;
  if(!enabled||m_next.empty()){m_armed=false;m_elapsed=0;return false;}
  if(m_cancelled||m_fired)return false;
  if(!TerminalOutro(at)){m_armed=false;m_elapsed=0;return false;}
  if(immediate){
   if(paused)return false;
   m_fired=true;m_armed=false;return true;
  }
  if(!m_armed){m_armed=true;m_elapsed=0;return false;}
  if(!paused){m_elapsed+=elapsed;if(m_elapsed>=10000){m_fired=true;m_armed=false;return true;}}
  return false;
 }
 bool Counting()const{return m_armed&&!m_cancelled&&!m_fired;}
 int Remaining()const{return m_elapsed>=10000?0:(int)((10000-m_elapsed+999)/1000);}
 bool Cancelled()const{return m_cancelled;}
};
// One seek per visit to a marked range, including while a seek/reprepare is pending.
class SegmentSkipper {
 std::string m_item,m_type;double m_start,m_end;bool m_latched;
public:
 SegmentSkipper():m_start(0),m_end(0),m_latched(false){}
 void Clear(){m_item.clear();m_type.clear();m_latched=false;}
 const std::string& Kind()const{return m_type;}
 double Update(const std::string& item,const std::vector<MediaSegment>& segments,double at,bool paused,bool intros,bool recaps,bool outros){
  if(item!=m_item){Clear();m_item=item;}
  const char* priority[]={"recap","intro","outro"};
  for(int k=0;k<3;++k)for(size_t n=0;n<segments.size();++n){
   const MediaSegment& s=segments[n];
   if(s.type!=priority[k]||!(s.start>=0&&s.end>s.start)||at<s.start||at>=s.end-.1)continue;
   bool enabled=s.type=="intro"?intros:s.type=="recap"?recaps:outros;
   if(!enabled)continue;
   if(paused)return -1;
   if(m_latched&&m_type==s.type&&m_start==s.start&&m_end==s.end)return -1;
   m_type=s.type;m_start=s.start;m_end=s.end;m_latched=true;return s.end;
  }
  m_latched=false;return -1;
 }
};
}
