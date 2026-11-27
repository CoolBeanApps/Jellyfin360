#pragma once
// Shared by the Xbox input path and the host regression probe. No platform types.
namespace JF360 {
inline unsigned int TintColor(unsigned int base,unsigned int tint) {
 unsigned int result=0;
 for(int shift=0;shift<32;shift+=8)result|=((((base>>shift)&255)*((tint>>shift)&255)/255)<<shift);
 return result;
}
class StickNavigation {
 int direction,lastEntry; unsigned int next;
public:
 StickNavigation():direction(0),lastEntry(0),next(0){}
 // Settings supplies the entry threshold. Recenter before changing direction.
 int Update(int x,int y,unsigned int now,int entry=14090) {
  if(entry<11468)entry=11468;if(entry>24575)entry=24575;
  if(entry!=lastEntry){direction=0;next=0;lastEntry=entry;}
  int release=entry*7/10;if(release<9830)release=9830;
  int ax=x<0?-x:x,ay=y<0?-y:y;
  if(ax<release&&ay<release){direction=0;return 0;}
  if(!direction){
   if(ax<entry&&ay<entry)return 0;
   direction=ax>ay?(x<0?3:4):(y<0?2:1);next=now+500;return direction;
  }
  // Keep the selected axis/direction until centered. Ignore diagonal chatter.
  if((direction==1&&y<release)||(direction==2&&y>-release)||(direction==3&&x>-release)||(direction==4&&x<release))return 0;
  if((int)(now-next)<0)return 0;
  next=now+180;return direction;
 }
};
}
