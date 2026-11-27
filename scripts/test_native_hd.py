#!/usr/bin/env python3
"""Check production H264 codec setup and execute the delivered PowerPC guard."""
from pathlib import Path
import argparse,struct,subprocess,sys,tempfile,json
from patch_hd134 import unpack,ORIGIN,CAVE,OLD_HIGH,OLD_SKIP

p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('baseline',type=Path);p.add_argument('patched',type=Path);p.add_argument('--python-tools',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
if a.python_tools:sys.path.insert(0,str(a.python_tools.resolve()))
from capstone import Cs,CS_ARCH_PPC,CS_MODE_32,CS_MODE_BIG_ENDIAN
from unicorn import Uc,UC_ARCH_PPC,UC_MODE_32,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.ppc_const import UC_PPC_REG_CR,UC_PPC_REG_30,UC_PPC_REG_11,UC_PPC_REG_LR,UC_PPC_REG_1,UC_PPC_REG_3
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf-hd-'))).resolve();O.mkdir(exist_ok=True,parents=True)
def section(t,start,end):i=t.index(start);return t[i:t.index(end,i)]
factory=section((S/'xbmc360/cores/DVDPlayer/DVDCodecs/DVDFactoryCodec.cpp').read_text(),'CDVDVideoCodec* CDVDFactoryCodec::CreateVideoCodec','CDVDAudioCodec* CDVDFactoryCodec::CreateAudioCodec')
check=section((S/'libraries/ffmpeg/libavcodec/utils.c').read_text(),'    if (avctx->codec->max_lowres < avctx->lowres','\n    if (av_codec_is_encoder')
pre=r'''
#include <cassert>
#include <string>
#include <vector>
#include <cstdlib>
#include <iostream>
#include <cerrno>
const int LOGINFO=1,AV_LOG_ERROR=16,AV_CODEC_ID_H264=28,AV_CODEC_ID_MPEG2VIDEO=2;
struct CLog{static void Log(int,const char*,...){}};void av_log(void*,int,const char*,...){}
#define AVERROR(x) (-(x))
struct AVCodec{int max_lowres;};struct AVCodecContext{AVCodec* codec;int lowres;};
int Check(AVCodecContext* avctx){int ret=0;
'''+check+r'''
return 0;free_and_end:return ret;}
struct CDVDStreamInfo{int codec,type,fpsscale,fpsrate,height,width;};
struct CDVDCodecOption{std::string m_name,m_value;CDVDCodecOption(const char* n,const char* v):m_name(n),m_value(v){}};
struct CDVDCodecOptions{std::vector<CDVDCodecOption> m_keys;};
struct CDVDVideoCodec{virtual ~CDVDVideoCodec(){}};struct CDVDVideoCodecFFmpeg:CDVDVideoCodec{};
int selectedLowres=0;
CDVDVideoCodec* OpenCodec(CDVDVideoCodec* decoder,CDVDStreamInfo& hints,CDVDCodecOptions& options){
 AVCodec codec;codec.max_lowres=hints.codec==AV_CODEC_ID_H264?0:2;AVCodecContext ctx;ctx.codec=&codec;ctx.lowres=0;
 for(size_t n=0;n<options.m_keys.size();n++)if(options.m_keys[n].m_name=="lowres")ctx.lowres=atoi(options.m_keys[n].m_value.c_str());
 selectedLowres=ctx.lowres;if(Check(&ctx)<0){delete decoder;return NULL;}return decoder;
}
struct CDVDFactoryCodec{static CDVDVideoCodec* CreateVideoCodec(CDVDStreamInfo&);};
'''
tests=r'''
int main(){int cases=0;int sizes[][2]={{640,360},{854,462},{1280,692},{1280,720},{1920,1038},{1920,1040},{1920,1080}};int fps[][2]={{24000,1001},{30,1},{60,1},{0,0}};
 for(int c=0;c<2;c++)for(int n=0;n<7;n++)for(int f=0;f<4;f++){
  CDVDStreamInfo h;h.codec=c?AV_CODEC_ID_MPEG2VIDEO:AV_CODEC_ID_H264;h.width=sizes[n][0];h.height=sizes[n][1];h.fpsrate=fps[f][0];h.fpsscale=fps[f][1];
  CDVDVideoCodec* codec=CDVDFactoryCodec::CreateVideoCodec(h);assert(codec);delete codec;
  if(!c)assert(selectedLowres==0);
  else {float rate=(float)h.width*h.height*h.fpsrate/h.fpsscale;assert(selectedLowres==(rate>1400.0f*720*30?1:0));}
  cases++;
 }
 std::cout<<"Production codec factory and bundled FFmpeg lowres check passed "<<cases<<" resolution/frame-rate/codec cases: H264 never requests unsupported halfres; other codecs preserve prior behavior.\n";
}
'''
cpp=O/'hd_factory.cpp';cpp.write_text(pre+factory+tests);exe=O/'hd_factory'
subprocess.run(['g++','-std=c++03','-O2',str(cpp),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)

images=[]
for f in [a.baseline,a.patched]:
 image,_,base,sections,_,_=unpack(f.read_bytes());images.append((image,base))
md=Cs(CS_ARCH_PPC,CS_MODE_32|CS_MODE_BIG_ENDIAN)
text=[]
for ins in md.disasm(bytes(images[1][0][CAVE-base:CAVE-base+24]),CAVE):text.append('%08x %s %s'%(ins.address,ins.mnemonic,ins.op_str))
assert len(text)==6
(O/'powerpc-guard-disassembly.txt').write_text('\n'.join(text)+'\n')
count=0
for patched,(image,base) in enumerate(images):
 mu=Uc(UC_ARCH_PPC,UC_MODE_32|UC_MODE_BIG_ENDIAN)
 origin_page=ORIGIN&~4095;cave_page=CAVE&~4095
 for page in [origin_page,cave_page]:mu.mem_map(page,4096);mu.mem_write(page,bytes(image[page-base:page-base+4096]))
 mu.mem_map(0x100000,4096)
 state={'end':0}
 def hook(uc,address,size,unused):
  if address in [OLD_HIGH,OLD_SKIP]:state['end']=address;uc.emu_stop()
 mu.hook_add(UC_HOOK_CODE,hook)
 for codec in range(256):
  for cr6 in range(16):
   state['end']=0;mu.mem_write(0x100000,struct.pack('>I',codec));mu.reg_write(UC_PPC_REG_30,0x100000)
   cr=(0x12345678&~0xf0)|(cr6<<4);mu.reg_write(UC_PPC_REG_CR,cr)
   mu.reg_write(UC_PPC_REG_11,0x44444444);mu.reg_write(UC_PPC_REG_LR,0x12345678);mu.reg_write(UC_PPC_REG_1,0x201000);mu.reg_write(UC_PPC_REG_3,0x76543210)
   mu.emu_start(ORIGIN,0,count=20)
   high=bool(cr6&4)
   expected=OLD_HIGH if high and (not patched or codec!=28) else OLD_SKIP
   assert state['end']==expected,(patched,codec,cr6,hex(state['end']),hex(expected))
   assert mu.reg_read(UC_PPC_REG_LR)==0x12345678 and mu.reg_read(UC_PPC_REG_1)==0x201000 and mu.reg_read(UC_PPC_REG_3)==0x76543210
   assert mu.reg_read(UC_PPC_REG_30)==0x100000
   assert (mu.reg_read(UC_PPC_REG_CR)&~0xf0)==(cr&~0xf0)
   count+=1
print('Delivered PowerPC guard passed %d emulated paths: all 256 codec IDs and 16 condition-register states, baseline and patch; stack/LR/arguments and non-H264 behavior preserved.'%count)
report={'production_factory_cases':56,'powerpc_emulated_paths':count,'h264_halfres_removed':True,'other_codec_behavior_preserved':True,'actual_xbox_av_tested':False,'full_xex_emulated':False}
(O/'hd-results.json').write_text(json.dumps(report,indent=2)+'\n')
