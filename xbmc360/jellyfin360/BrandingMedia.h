// Local optional intro media, bounded before the legacy texture/audio decoders run.
// GPL-2.0-or-later. Shared by the console and host regression probe.
#pragma once
#include <string>
#include <cstring>
#include <cstdio>
#include <vector>
namespace JF360 {
inline unsigned Png32(const unsigned char* p){return (unsigned(p[0])<<24)|(unsigned(p[1])<<16)|(unsigned(p[2])<<8)|p[3];}
inline bool LogoPng(const unsigned char* p,size_t n){
 if(n<57||n>2*1024*1024||std::memcmp(p,"\211PNG\r\n\032\n",8))return false;
 size_t at=8;bool header=false,data=false;
 while(at+12<=n){unsigned count=Png32(p+at);if(count>n-at-12)return false;
  const unsigned char* kind=p+at+4;unsigned crc=~0U;
  for(size_t x=at+4;x<at+8+count;++x){crc^=p[x];for(int bit=0;bit<8;++bit)crc=(crc>>1)^(0xedb88320U&unsigned(-(int)(crc&1)));}
  if((crc^~0U)!=Png32(p+at+8+count))return false;
  if(!header){if(count!=13||std::memcmp(kind,"IHDR",4))return false;
   unsigned w=Png32(p+at+8),h=Png32(p+at+12);if(!w||!h||w>1024||h>1024||p[at+16]!=8||(p[at+17]!=2&&p[at+17]!=6)||p[at+18]||p[at+19]||p[at+20])return false;header=true;
  }else if(!std::memcmp(kind,"IHDR",4))return false;
  if(!std::memcmp(kind,"IDAT",4))data=true;
  if(!std::memcmp(kind,"IEND",4))return !count&&data&&at+12==n;
  at+=12+count;
 }return false;
}
inline int LogoMode(){FILE* flag=std::fopen("D:\\theme\\logo.enabled","rb");if(!flag)return '2';int value=std::fgetc(flag);std::fclose(flag);return value=='1'||value=='3'?value:'2';}
inline const char* StartupLogo(){
 int mode=LogoMode();if(mode=='3')return "";
 const char* path=mode=='1'?"D:\\theme\\logo.png":"D:\\theme\\server-logo.png";
 FILE* f=std::fopen(path,"rb");if(!f)return "";
 std::fseek(f,0,SEEK_END);long size=std::ftell(f);std::rewind(f);bool ok=false;
 if(size>0&&size<=2*1024*1024){std::vector<unsigned char> bytes(size);ok=std::fread(&bytes[0],1,size,f)==(size_t)size&&LogoPng(&bytes[0],bytes.size());}
 std::fclose(f);return ok?path:"";
}
inline unsigned Media16(const unsigned char* p){return p[0]|(unsigned(p[1])<<8);}
inline unsigned Media32(const unsigned char* p){return Media16(p)|(Media16(p+2)<<16);}
inline bool SkipGifBlocks(const unsigned char* p,size_t n,size_t& at){while(at<n){unsigned count=p[at++];if(!count)return true;if(count>n-at)return false;at+=count;}return false;}
inline bool IntroGif(const unsigned char* p,size_t n,unsigned& duration){
 duration=0;if(n<14||n>4*1024*1024||(std::memcmp(p,"GIF89a",6)&&std::memcmp(p,"GIF87a",6)))return false;
 unsigned width=Media16(p+6),height=Media16(p+8);if(!width||!height||width>640||height>360)return false;
 size_t at=13;unsigned frames=0,delay=100;if(p[10]&128)at+=3*(2U<<(p[10]&7));
 while(at<n){unsigned kind=p[at++];
  if(kind==0x3b)return frames>0&&duration>0&&duration<=10000;
  if(kind==0x21){if(at>=n)return false;unsigned ext=p[at++];if(ext==0xf9){if(at+6>n||p[at]!=4||p[at+5])return false;delay=Media16(p+at+2)*10;if(delay<20)delay=100;at+=6;}else if(!SkipGifBlocks(p,n,at))return false;}
  else if(kind==0x2c){if(at+9>n)return false;unsigned x=Media16(p+at),y=Media16(p+at+2),w=Media16(p+at+4),h=Media16(p+at+6),flags=p[at+8];at+=9;
   if(!w||!h||x+w>width||y+h>height||++frames>30||frames*width*height>8000000)return false;
   duration+=delay;delay=100;if(duration>10000)return false;
   if(flags&128)at+=3*(2U<<(flags&7));if(at>=n||p[at]<2||p[at]>8)return false;at++;
   if(!SkipGifBlocks(p,n,at))return false;
  }else return false;
 }return false;
}
inline bool IntroWav(const unsigned char* p,size_t n,unsigned* duration=0){
 if(n<44||n>2*1024*1024||std::memcmp(p,"RIFF",4)||std::memcmp(p+8,"WAVE",4)||Media32(p+4)!=n-8)return false;
 size_t at=12;unsigned rate=0,bytes=0;bool format=false,data=false;
 while(at+8<=n){unsigned count=Media32(p+at+4);if(count>n-at-8)return false;
  if(!std::memcmp(p+at,"fmt ",4)){if(count<16)return false;const unsigned char* f=p+at+8;unsigned channels=Media16(f+2),bits=Media16(f+14),sample=Media32(f+4);
   if(Media16(f)!=1||(channels!=1&&channels!=2)||(bits!=8&&bits!=16)||sample<8000||sample>48000)return false;
   rate=sample*channels*(bits/8);if(Media32(f+8)!=rate||Media16(f+12)!=channels*(bits/8))return false;format=true;
  }else if(!std::memcmp(p+at,"data",4)){bytes=count;data=true;}
  at+=8+count+(count&1);if(at>n)return false;
 }bool valid=at==n&&format&&data&&bytes>0&&rate&&bytes<=rate*10;if(valid&&duration)*duration=bytes*1000/rate;return valid;
}
enum SearchShortcut { SEARCH_NONE,SEARCH_DELETE,SEARCH_SPACE,SEARCH_RESULTS };
inline SearchShortcut SearchButton(unsigned code,unsigned x,unsigned y,unsigned start){return code==x?SEARCH_DELETE:code==y?SEARCH_SPACE:code==start?SEARCH_RESULTS:SEARCH_NONE;}
}
