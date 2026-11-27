#pragma once
namespace JF360 {
struct MusicTransportControl {int id;float x,y,w,h;int left,right;const char* label;const char* icon;};
inline const MusicTransportControl* MusicTransport(int& count){
 static const MusicTransportControl controls[]={
  {6,84,552,120,56,8,4,"Queue",""},
  {4,416,552,64,56,6,1,"","jf-icon-shuffle.png"},
  {1,512,552,64,56,4,2,"","jf-icon-previous.png"},
  {2,608,552,72,56,1,3,"","jf-icon-pause.png"},
  {3,704,552,64,56,2,5,"","jf-icon-next.png"},
  {5,800,552,64,56,3,7,"","jf-icon-repeat.png"},
  {7,984,552,100,56,5,8,"View","jf-pad-y.png"},
  {8,1108,552,104,56,7,6,"Browse",""}
 };count=sizeof(controls)/sizeof(controls[0]);return controls;
}
}
