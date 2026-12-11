#include "jellyfin360/SeriesPlayback.h"
#include <cassert>
#include <iostream>
using namespace JF360;
MediaSegment marker(const char* type,double start,double end){MediaSegment s;s.type=type;s.start=start;s.end=end;return s;}
int main(){
 std::vector<MediaSegment> segments;segments.push_back(marker("intro",30,85));segments.push_back(marker("outro",1200,1260));
 EpisodeAutoplay p;p.Begin("one","two",1260,segments);
 assert(p.SegmentEnd("intro",29)==-1&&p.SegmentEnd("intro",30)==85&&p.SegmentEnd("intro",85)==-1);
 assert(!p.Update(1199,false,true,100)&&!p.Counting());
 assert(!p.Update(1200,false,true,200)&&p.Counting()&&p.Remaining()==10);
 assert(!p.Update(1204,false,true,4200)&&p.Remaining()==6);
 assert(!p.Update(1204,true,true,24200)&&p.Remaining()==6); // pause/buffering freeze
 assert(!p.Update(1209,false,true,29200)&&p.Remaining()==1);
 assert(p.Update(1210,false,true,30200)&&!p.Counting());
 assert(!p.Update(1212,false,true,32200)); // exactly one transition
 p.Clear();p.Begin("one","two",1260,segments);p.Update(1200,false,true,100);p.Cancel();
 p.Begin("one","two",1260,segments);assert(p.Cancelled()&&!p.Update(1215,false,true,20000)); // seek/quality restart
 p.Begin("two","three",1260,segments);assert(!p.Cancelled());p.Update(1200,false,true,20100);assert(p.Counting());
 assert(!p.Update(300,false,true,21100)&&!p.Counting());p.Update(1200,false,true,22100);assert(p.Remaining()==10);
 assert(!p.Update(1201,false,false,23100)&&!p.Counting());p.Update(1202,false,true,24100);assert(p.Remaining()==10);
 p.Clear();p.Begin("final","",1260,segments);assert(!p.Update(1210,false,true,0)&&!p.Counting());
 p.Clear();p.Begin("unknown","next",100,std::vector<MediaSegment>());assert(!p.Update(89,false,true,0));p.Update(90,false,true,1);assert(!p.Counting()&&!p.Update(99,false,true,10001));
 p.Clear();p.Begin("known","next",1260,segments);assert(!p.Update(1250,false,true,0));assert(p.Counting());assert(!p.Update(1260,false,true,10000)&&!p.Counting());
 p.Clear();p.Begin("wrap","next",1260,segments);p.Update(1200,false,true,0xfffff000u);assert(p.Update(1210,false,true,(unsigned int)(0xfffff000u+10000u)));
 assert(p.PreloadDue(1155)&&!p.PreloadDue(1154));p.Cancel();assert(!p.PreloadDue(1200));
 p.Clear();p.Begin("immediate","next",1260,segments);
 assert(!p.Update(1199,false,true,100,true));
 assert(!p.Update(1200,true,true,200,true)&&!p.Counting());
 assert(p.Update(1200,false,true,300,true)&&!p.Counting());
 assert(!p.Update(1201,false,true,400,true)); // queue the handoff once, without a countdown
 segments.back().end=1255;
 p.Clear();p.Begin("padded","next",1260,segments);
 assert(!p.PreloadDue(1154)&&p.PreloadDue(1155));
 assert(p.TerminalOutro(1256)&&p.Update(1200,false,true,300,true));
 segments.back().followedByChapter=true;
 p.Clear();p.Begin("short-stinger","next",1260,segments);
 assert(!p.TerminalOutro(1200)&&!p.PreloadDue(1155)&&p.PreloadDue(1215));
 segments.back().followedByChapter=false;
 segments.back().end=1260;
 p.Clear();p.Begin("unknown","next",100,std::vector<MediaSegment>());assert(!p.PreloadDue(54)&&p.PreloadDue(55)&&!p.PreloadDue(100));
 segments.insert(segments.begin(),marker("recap",0,30));
 SegmentSkipper skip;
 assert(skip.Update("one",segments,5,false,false,false,false)==-1); // all automatic switches off
 assert(skip.Update("one",segments,5,true,true,true,true)==-1); // pause/buffering
 assert(skip.Update("one",segments,5,false,false,true,false)==30&&skip.Kind()=="recap");
 assert(skip.Update("one",segments,6,false,false,true,false)==-1); // do not reissue pending seek
 assert(skip.Update("one",segments,30,false,true,true,false)==85&&skip.Kind()=="intro");
 assert(skip.Update("one",segments,31,false,true,true,false)==-1);
 assert(skip.Update("one",segments,90,false,true,true,false)==-1);
 assert(skip.Update("one",segments,35,false,true,false,false)==85); // seek back re-arms a visited range
 assert(skip.Update("two",segments,5,false,false,true,false)==30); // new episode resets
 assert(skip.Update("two",segments,1201,false,false,false,false)==-1);
 assert(skip.Update("two",segments,1201,false,false,false,true)==1260&&skip.Kind()=="outro");
 segments.back().end=1230;p.Clear();p.Begin("stinger","next",1260,segments);assert(!p.TerminalOutro(1201));
 assert(!p.Update(1201,false,true,0,true)&&!p.Counting()); // retain post-credit story scenes
 assert(!p.PreloadDue(1214)&&p.PreloadDue(1215)); // prepare for EOF after the stinger
 segments.push_back(marker("outro",1250,1260));p.Begin("stinger","next",1260,segments);
 assert(!p.PreloadDue(1204)&&p.PreloadDue(1205)&&p.TerminalOutro(1250));
 segments.push_back(marker("recap",25,40));skip.Clear();
 assert(skip.Update("overlap",segments,32,false,true,false,false)==85&&skip.Kind()=="intro");
 std::cout<<"Production segment policy passed: independent skips, immediate and countdown handoffs, pause/buffering, cancellation, post-credit scenes, preload timing and clock wrap.\n";
}
