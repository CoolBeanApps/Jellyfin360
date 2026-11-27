#pragma once
#include <string>
#include <vector>
#include <algorithm>

namespace JF360 {
struct MusicTrack {
 std::string id,title,artist;int sourceIndex;
 MusicTrack():sourceIndex(-1){}
};
// Platform-independent queue, also compiled by the host regression tests.
// Order is separate from tracks so duplicate playlist entries remain distinct.
class MusicQueue {
 std::vector<MusicTrack> m_tracks;std::vector<int> m_order;
 int m_cursor,m_repeat;bool m_shuffle;unsigned m_random;
 unsigned Random(){m_random=1664525U*m_random+1013904223U;return m_random;}
 void ShuffleTail(int first){for(int i=(int)m_order.size()-1;i>first;--i){int j=first+(int)(Random()%(unsigned)(i-first+1));std::swap(m_order[i],m_order[j]);}}
public:
 MusicQueue():m_cursor(-1),m_repeat(0),m_shuffle(false),m_random(1){}
 void Load(const std::vector<MusicTrack>& tracks,int selected,bool shuffle,unsigned seed){
  m_tracks=tracks;m_order.clear();m_random=seed?seed:1;m_shuffle=shuffle;
  if(tracks.empty()){m_cursor=-1;return;}if(selected<0||selected>=(int)tracks.size())selected=0;
  if(shuffle){m_order.push_back(selected);for(int n=0;n<(int)tracks.size();++n)if(n!=selected)m_order.push_back(n);m_cursor=0;ShuffleTail(1);}
  else{for(int n=0;n<(int)tracks.size();++n)m_order.push_back(n);m_cursor=selected;}
 }
 int Size()const{return (int)m_order.size();}int Cursor()const{return m_cursor;}
 bool Empty()const{return m_order.empty();}bool Shuffled()const{return m_shuffle;}
 int Repeat()const{return m_repeat;}void SetRepeat(int value){m_repeat=value>=0&&value<=2?value:0;}
 const MusicTrack* At(int order)const{return order>=0&&order<Size()?&m_tracks[m_order[order]]:0;}
 const MusicTrack* Current()const{return At(m_cursor);}
 void Select(int order){if(At(order))m_cursor=order;}
 int Next(bool automatic)const{if(Empty()||m_cursor<0)return -1;if(automatic&&m_repeat==2)return m_cursor;if(m_cursor+1<Size())return m_cursor+1;return m_repeat==1?0:-1;}
 int Previous()const{if(Empty()||m_cursor<0)return -1;if(m_cursor>0)return m_cursor-1;return m_repeat==1?Size()-1:-1;}
 void ToggleShuffle(unsigned seed){
  if(Empty()){m_shuffle=!m_shuffle;return;}m_random=seed?seed:1;m_shuffle=!m_shuffle;
  if(m_shuffle){ShuffleTail(m_cursor+1);return;}
  // Keep played history and the current track, restore upcoming library order.
  std::sort(m_order.begin()+m_cursor+1,m_order.end());
 }
 bool Add(const MusicTrack& track,bool next){
  if(track.id.empty()||m_tracks.size()>=10000)return false;
  int index=(int)m_tracks.size();m_tracks.push_back(track);
  if(next&&m_cursor>=0)m_order.insert(m_order.begin()+m_cursor+1,index);else m_order.push_back(index);
  if(m_cursor<0)m_cursor=0;return true;
 }
};
}
