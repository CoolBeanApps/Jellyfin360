// Jellyfin360 additions. GPL-2.0-or-later.
#pragma once
#include <deque>
#include <vector>
#include <cstddef>
namespace JF360 {
// Encoded packets, not decoded pictures. Owned by the demux thread only.
// Replaying never rewinds the network connection or the server encoder.
struct ReplayPacket {
 std::vector<unsigned char> bytes;
 int stream,group,kind; bool key;
 double pts,dts,duration,time;
 ReplayPacket():stream(-1),group(0),kind(0),key(false),pts(0),dts(0),duration(0),time(0){}
};
class PacketReplayCache {
 std::deque<ReplayPacket> m_packets;
 size_t m_bytes,m_limit,m_cursor;double m_window;bool m_replaying;
public:
 PacketReplayCache(size_t limit=12*1024*1024,double window=45):m_bytes(0),m_limit(limit),m_cursor(0),m_window(window),m_replaying(false){}
 void Clear(){m_packets.clear();m_bytes=0;m_cursor=0;m_replaying=false;}
 size_t Bytes()const{return m_bytes;}
 size_t Count()const{return m_packets.size();}
 void Push(const ReplayPacket& p){
  if(p.bytes.empty()||p.bytes.size()>m_limit||!(p.time>=0))return;
  if(!m_packets.empty()&&p.time+2<m_packets.back().time){Clear();}
  m_packets.push_back(p);m_bytes+=p.bytes.size();
  while(!m_packets.empty()&&(m_bytes>m_limit||m_packets.size()>8192||p.time-m_packets.front().time>m_window)){
   m_bytes-=m_packets.front().bytes.size();m_packets.pop_front();
  }
 }
 bool Range(double& begin,double& end)const{
  bool video=false,audio=false,key=false;double v=-1,a=-1;
  for(size_t i=0;i<m_packets.size();++i){const ReplayPacket& p=m_packets[i];
   if(p.kind==1){video=true;if(p.time>v)v=p.time;if(p.key&&!key){begin=p.time;key=true;}}
   if(p.kind==2){audio=true;if(p.time>a)a=p.time;}
  }
  if(!video||!key)return false;end=audio?(v<a?v:a):v;
  return end>begin;
 }
 bool Seek(double target){
  double begin=0,end=0;if(!Range(begin,end)||target<begin||target>end)return false;
  size_t index=m_packets.size();
  for(size_t i=0;i<m_packets.size();++i){const ReplayPacket& p=m_packets[i];if(p.kind==1&&p.key&&p.time<=target)index=i;}
  if(index==m_packets.size())return false;
  m_cursor=index;m_replaying=true;return true;
 }
 const ReplayPacket* Next(){
  if(!m_replaying)return 0;
  if(m_cursor>=m_packets.size()){m_replaying=false;return 0;}
  return &m_packets[m_cursor++];
 }
};
}
