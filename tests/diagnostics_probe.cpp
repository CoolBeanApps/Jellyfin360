#include "jellyfin360/Diagnostics.h"
#include "jellyfin360/Artwork.h"
#include "jellyfin360/PlaybackQuality.h"
#include "jellyfin360/VideoMetrics.h"
#include <iostream>
#include <sstream>
#include <cassert>
#include <cmath>
#include <cstring>
static bool failClose=false;static unsigned closes=0;
extern "C" int __real_fclose(FILE*);
extern "C" int __wrap_fclose(FILE* f){int result=__real_fclose(f);if(failClose){++closes;return EOF;}return result;}
struct FaultStore:JF360::Update::Store {
 bool fail;FaultStore(const std::string& root,bool fault):Store(root),fail(fault){}
 void Event(const char* event,const std::string&){if(fail&&std::strcmp(event,"write")==0)throw std::runtime_error("Fixture: USB device disconnected.");}
};
int main(int argc,char** argv){try{
 assert(argc>=2);std::string mode=argv[1];
 if(mode=="sanitize"){std::ostringstream in;in<<std::cin.rdbuf();std::cout<<JF360::SanitizeDiagnostics(in.str());}
 else if(mode=="session"){assert(argc==4);JF360::Update::Store s(argv[2]);if(std::string(argv[3])=="start")JF360::BeginDiagnosticSession(s);else JF360::EndDiagnosticSession(s);}
 else if(mode=="close-failure"){
   assert(argc==3);JF360::Update::Store store(argv[2]);failClose=true;bool caught=false;
   try{store.Write("close-test.txt","complete report bytes");}catch(const std::exception&){caught=true;}
   failClose=false;assert(caught&&closes==1);std::cout<<"failed close released once\n";
 }
 else if(mode=="export"||mode=="disconnect"){assert(argc==5);JF360::Update::Store s(argv[2]);FaultStore out(argv[3],mode=="disconnect");JF360::Update::NoProgress p;JF360::DiagnosticResult result=JF360::ExportDiagnostics(s,out,argv[4],"quality=720p\npassword=report-secret\n",p);std::cout<<result.files<<" "<<result.bytes<<"\n";}
 else if(mode=="artwork"){
   assert(JF360::DiagnosticDriveAllowed("Usb0:\\"));assert(JF360::DiagnosticDriveAllowed("Hdd1:"));assert(!JF360::DiagnosticDriveAllowed("Flash:"));assert(!JF360::DiagnosticDriveAllowed("HddX:"));assert(!JF360::DiagnosticDriveAllowed("http://server/"));
   assert(JF360::IsDirectArtwork("http://server:8096/Items/abc/Images/Primary?Format=Jpg&jf360_user=user"));
   assert(JF360::IsDirectArtwork("https://server/jellyfin/Items/abc/Images/Backdrop/0?MaxWidth=960"));
   assert(JF360::IsDirectArtwork("https://server/jellyfin/Items/abc/Images/Backdrop/1?MaxWidth=960"));
   assert(!JF360::IsDirectArtwork("https://server/jellyfin/Items/abc/Images/Backdrop/1/other"));
   assert(!JF360::IsDirectArtwork("http://server/Videos/abc/stream.ts"));
   assert(!JF360::IsDirectArtwork("http://server/Items/abc/Images/PrimaryNotAnImage"));
   assert(!JF360::IsDirectArtwork("ftp://server/Items/abc/Images/Primary"));
   assert(!JF360::IsDirectArtwork("http://server/?redirect=/Items/abc/Images/Primary"));
   std::cout<<"extensionless image classification passed\n";
 }else if(mode=="quality"){
   unsigned n;const JF360::QualityPreset* all=JF360::VideoQualities(n);assert(n==4);
   int last=10000;for(unsigned k=0;k<n;++k){assert(all[k].height<last);last=all[k].height;assert(JF360::FindVideoQuality(all[k].id)==all+k);}
   assert(all[0].width==1920&&all[0].height==1080&&all[1].width==1280&&all[1].height==720);
   assert(!JF360::FindVideoQuality("2160p")&&!JF360::FindVideoQuality("original"));
   std::cout<<"descending conversion presets passed\n";
 }else if(mode=="fps"){
   const double targets[]={23.976,24,25,29.97,30,59.94};
   for(unsigned n=0;n<6;++n){JF360::PresentedFrameRate meter;for(unsigned t=1;t<7000;t+=8)meter.Presented(1+(unsigned)(t*targets[n]/1000),t);assert(std::fabs(meter.FPS(6999)-targets[n])<1.2);assert(meter.FPS(10001)==0);}
   JF360::PresentedFrameRate held;for(unsigned t=1;t<6000;t+=16)held.Presented(1,t);assert(held.FPS(6000)==0);
   JF360::PresentedFrameRate slow;for(unsigned t=1;t<7000;t+=16)slow.Presented(1+t/100,t);assert(std::fabs(slow.FPS(7000)-10)<1);
   assert(std::fabs(JF360::DecodedFrameRate("D(h264)\nP(fr:23.976, bitrate: 3500)")-23.976)<.001);
   assert(JF360::DecodedFrameRate("not supplied")==0);assert(JF360::DecodedFrameRate("fr:9000")==0);
   std::cout<<"unique presented frames measured independently of GUI redraws\n";
 }else assert(false);
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
