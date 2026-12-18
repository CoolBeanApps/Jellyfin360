#!/usr/bin/env python3
"""Trace real music controls through button rendering, nine-slice and D3D quads.

Uses production constructors/render bodies with host allocation/device adapters.
Raster images are host previews of submitted geometry, not Xbox screenshots.
"""
from pathlib import Path
import argparse,subprocess,tempfile,os,json,math
from PIL import Image,ImageChops,ImageDraw
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-control-render-'))).resolve();O.mkdir(parents=True,exist_ok=True)
def function(file,start,end):
 t=(S/'xbmc360'/file).read_text();i=t.index(start);return t[i:t.index(end,i)]
button_ctor=function('guilib/GUIButtonControl.cpp','CGUIButtonControl::CGUIButtonControl(','CGUIButtonControl::~CGUIButtonControl(')
button_render=function('guilib/GUIButtonControl.cpp','void CGUIButtonControl::Render()','CGUILabel::COLOR CGUIButtonControl::GetTextColor()')
base_render=function('guilib/GUITexture.cpp','void CGUITextureBase::Render()','void CGUITextureBase::PreAllocResources()')
d3d_draw=function('guilib/GUITextureD3D.cpp','void CGUITextureD3D::Draw(','bool CGUITextureD3D::CaptureLoadingBackdrop()')
music=function('guilib/windows/GUIWindowHome.cpp','CTextureInfo MusicButtonTexture(','class MusicWindow:')
home=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();i=home.index(' virtual void OnWindowLoaded(){',home.index('class MusicWindow:'));j=home.index(' virtual bool OnAction(',i);onload=home[i:j]
pre=r'''
#include <cassert>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <map>
#include <cstdint>
#include "jellyfin360/MusicTransport.h"
typedef uint32_t color_t;typedef float FLOAT;const int D3DPT_TRIANGLESTRIP=1,XBFONT_CENTER_Y=4,XBFONT_CENTER_X=2,XBFONT_LEFT=0,MUSIC_WINDOW=13705;
struct CGUIInfoColor{color_t color;CGUIInfoColor(color_t c=0xffffffff):color(c){}operator color_t()const{return color;}CGUIInfoColor& operator=(color_t c){color=c;return *this;}void Parse(const std::string& s,int){color=s.find("accentText")!=std::string::npos?0xff080a0c:0xff00c8f0;}void Update(){}};
struct Border{float left=0,right=0,top=0,bottom=0;};struct CTextureInfo{std::string filename;Border border;CGUIInfoColor tint;int orientation=0;bool pixelAligned=true;CTextureInfo(const std::string& n=""):filename(n){}};
struct CPoint{float x=0,y=0;CPoint(float x=0,float y=0):x(x),y(y){}};
struct CRect{float x1=0,y1=0,x2=0,y2=0;CRect(float a=0,float b=0,float c=0,float d=0):x1(a),y1(b),x2(c),y2(d){}float Width()const{return x2-x1;}float Height()const{return y2-y1;}bool IsEmpty()const{return Width()<=0||Height()<=0;}void SetRect(float a,float b,float c,float d){x1=a;y1=b;x2=c;y2=d;}CRect& operator+=(const CPoint& p){x1+=p.x;x2+=p.x;y1+=p.y;y2+=p.y;return *this;}};
namespace MathUtils{int round_int(float x){return (int)std::floor(x+0.5f);}}
namespace JF360{color_t TintColor(color_t a,color_t b){color_t c=0;for(int n=0;n<4;n++)c|=(((a>>(8*n))&255)*((b>>(8*n))&255)/255)<<(8*n);return c;}void CaptureLog(int,const char*){}}
struct Matrix{float m[16]={};};
struct Graphics{int width=1280,height=720;Matrix matrix;float ScaleFinalXCoord(float x,float){return x*width/1280;}float ScaleFinalYCoord(float,float y){return y*height/720;}float ScaleFinalZCoord(float,float){return 0;}bool SetClipRegion(float,float,float,float){return true;}void RestoreClipRegion(){}void ClipRect(CRect&,CRect&,CRect*){}color_t MergeAlpha(color_t c){return c;}Matrix& GetFinalMatrix(){return matrix;}}g_graphicsContext;
struct Quad{int owner;std::string texture;float xy[4],uv[4],color[4];};std::vector<Quad> quads;int owner=0;std::string textureName,media;
struct D3DCUSTOMVERTEX{float x,y,z,u,v,u2,v2;};
struct Device{float color[4];void SetVertexShaderConstantF(int,FLOAT*,int){}void SetPixelShaderConstantF(int,FLOAT* c,int){std::copy(c,c+4,color);}void DrawPrimitiveUP(int,int,const void* data,unsigned stride){assert(stride==sizeof(D3DCUSTOMVERTEX));auto v=(const D3DCUSTOMVERTEX*)data;Quad q;q.owner=owner;q.texture=textureName;q.xy[0]=q.xy[2]=v[0].x;q.xy[1]=q.xy[3]=v[0].y;q.uv[0]=q.uv[2]=v[0].u;q.uv[1]=q.uv[3]=v[0].v;for(int n=1;n<4;n++){q.xy[0]=std::min(q.xy[0],v[n].x);q.xy[2]=std::max(q.xy[2],v[n].x);q.xy[1]=std::min(q.xy[1],v[n].y);q.xy[3]=std::max(q.xy[3],v[n].y);q.uv[0]=std::min(q.uv[0],v[n].u);q.uv[2]=std::max(q.uv[2],v[n].u);q.uv[1]=std::min(q.uv[1],v[n].v);q.uv[3]=std::max(q.uv[3],v[n].v);}std::copy(color,color+4,q.color);quads.push_back(q);}}device;
struct TextureData{bool m_texCoordsArePixels=false;unsigned loaded=0;unsigned size()const{return loaded;}};
class CGUITextureBase{protected:CTextureInfo m_info;float m_posX,m_posY,m_width,m_height,m_frameWidth=0,m_frameHeight=0,m_texCoordsScaleU=0,m_texCoordsScaleV=0;bool m_visible=true,m_invalid=true;TextureData m_texture,m_diffuse;float m_diffuseScaleU=1,m_diffuseScaleV=1,m_diffuseU=1,m_diffuseV=1;CPoint m_diffuseOffset;CRect m_vertex;color_t m_diffuseColor=0xffffffff;unsigned char m_alpha=255;
 void AllocateOnDemand(){if(m_texture.loaded||m_info.filename.empty())return;std::ifstream in(media+"/"+m_info.filename,std::ios::binary);unsigned char png[24];in.read((char*)png,24);assert(in.gcount()==24);m_frameWidth=(png[16]<<24)|(png[17]<<16)|(png[18]<<8)|png[19];m_frameHeight=(png[20]<<24)|(png[21]<<16)|(png[22]<<8)|png[23];m_texCoordsScaleU=1/m_frameWidth;m_texCoordsScaleV=1/m_frameHeight;m_texture.loaded=1;}
 void UpdateAnimFrame(){}
 void CalculateSize(){m_vertex.SetRect(m_posX,m_posY,m_posX+m_width,m_posY+m_height);m_invalid=false;}int GetOrientation(){return 0;}void OrientateTexture(CRect&,float,float,int){}void Begin(){textureName=m_info.filename;}void End(){}virtual void Draw(float*,float*,float*,const CRect&,const CRect&,color_t,int)=0;
public:CGUITextureBase(float x,float y,float w,float h,const CTextureInfo& i):m_info(i),m_posX(x),m_posY(y),m_width(w),m_height(h){}virtual ~CGUITextureBase(){}void Render();void Render(float,float,float,float,float,float,float,float,float,float);void SetWidth(float w){m_width=w;m_invalid=true;}void SetHeight(float h){m_height=h;m_invalid=true;}void SetPosition(float x,float y){m_posX=x;m_posY=y;m_invalid=true;}void SetFileName(const std::string& n){if(n!=m_info.filename){m_info.filename=n;m_texture.loaded=0;m_invalid=true;}}void SetVisible(bool v){m_visible=v;}void SetAlpha(unsigned char a){m_alpha=a;}
};
struct CGUITextureD3D:CGUITextureBase{Device* m_pd3dDevice=&device;CGUITextureD3D(float x,float y,float w,float h,const CTextureInfo& i):CGUITextureBase(x,y,w,h,i){}void Draw(float*,float*,float*,const CRect&,const CRect&,color_t,int);};typedef CGUITextureD3D CGUITexture;
struct CLabelInfo{void* font=NULL;int align=0;float offsetX=0;CGUIInfoColor textColor,disabledColor,focusedColor;};
struct FontManager{void* GetFont(const char*){return this;}}g_fontManager;
struct CGUILabel{enum COLOR{COLOR_TEXT,COLOR_SELECTED,COLOR_FOCUSED,COLOR_DISABLED};CGUILabel(float,float,float,float,const CLabelInfo&){}void SetText(const std::string&){}void SetMaxRect(float,float,float,float){}void SetColor(COLOR){}void Render(){}};
struct CGUIControl{int id;float m_posX,m_posY,m_width,m_height;bool m_bInvalidated=true,m_pulseOnSelect=true,focus=false;CGUIControl(int,int id,float x,float y,float w,float h):id(id),m_posX(x),m_posY(y),m_width(w),m_height(h){}virtual ~CGUIControl(){}int GetID()const{return id;}float GetXPosition()const{return m_posX;}float GetYPosition()const{return m_posY;}float GetWidth()const{return m_width;}float GetHeight()const{return m_height;}bool HasFocus(){return focus;}bool IsGroup(){return false;}void SetNavigation(int,int,int,int){}virtual void Render(){m_bInvalidated=false;}};
const int GUICONTROL_BUTTON=1;
struct CGUIButtonControl:CGUIControl{CGUITexture m_imgFocus,m_imgNoFocus;CGUILabel m_label,m_label2;bool m_bSelected;unsigned char m_alpha;unsigned m_focusCounter;int ControlType;CGUIButtonControl(int,int,float,float,float,float,const CTextureInfo&,const CTextureInfo&,const CLabelInfo&);virtual ~CGUIButtonControl(){}void Render();void RenderText(){}void SetLabel(const char*){} };
struct App{bool paused=false;bool IsPaused(){return paused;}}g_application;struct Queue{int repeat=0;bool shuffle=false;int Repeat(){return repeat;}bool Shuffled(){return shuffle;}}musicQueue;
struct CGUIWindow{protected:std::vector<CGUIControl*> m_children;public:virtual ~CGUIWindow(){for(auto c:m_children)delete c;}void AddControl(CGUIControl* c){m_children.push_back(c);}bool RemoveControl(const CGUIControl* c){auto i=std::find(m_children.begin(),m_children.end(),c);if(i==m_children.end())return false;m_children.erase(i);return true;}virtual void OnWindowLoaded(){}std::vector<CGUIControl*>& Children(){return m_children;}};
'''
state=r'''
struct MusicWindow:CGUIWindow{
'''+onload+r'''
};
void dump(const char* path){std::ofstream out(path);for(auto& q:quads){out<<q.owner<<" "<<q.texture;for(float v:q.xy)out<<" "<<v;for(float v:q.uv)out<<" "<<v;for(float v:q.color)out<<" "<<v;out<<"\n";}}
int main(int argc,char** argv){
 assert(argc==3);media=argv[1];std::string output=argv[2];MusicWindow window;
 CTextureInfo art("jf-background.png");
 CGUITexture snapped(10.25f,20.125f,128,72,art);
 snapped.Render();
 assert(quads.size()==1&&quads.back().xy[0]==9.5f&&quads.back().xy[1]==19.5f);
 art.pixelAligned=false;
 CGUITexture panning(10.25f,20.125f,128,72,art);
 panning.Render();
 assert(quads.size()==2&&quads.back().xy[0]==9.75f&&quads.back().xy[1]==19.625f);
 panning.SetPosition(10.375f,20.125f);
 panning.Render();
 assert(quads.size()==3&&quads.back().xy[0]==9.875f);
 // Reproduce a mixed old skin: offset white selectors and duplicate transport buttons.
 for(float x:{348.f,436.f,854.f})window.AddControl(new CGUIControl(MUSIC_WINDOW,0,x,550,68,60));
 window.AddControl(new CGUIControl(MUSIC_WINDOW,2,438,552,72,56));window.OnWindowLoaded();assert(window.Children().size()==8);
 for(int resolution:{720,1080})for(int repeat=0;repeat<3;repeat++)for(int shuffle=0;shuffle<2;shuffle++)for(int focus:{6,4,1,2,3,5,7,8,20}){
  g_graphicsContext.width=resolution==720?1280:1920;g_graphicsContext.height=resolution;musicQueue.repeat=repeat;musicQueue.shuffle=shuffle;g_application.paused=repeat%2;quads.clear();
  for(auto c:window.Children()){owner=c->GetID();c->focus=owner==focus;c->Render();}
  unsigned focusedQuads=0;for(auto& q:quads){assert(q.texture!="jf-control-selector.png");if(q.texture=="jf-button-focus.png"){assert(q.owner==focus);focusedQuads++;}}
  assert(focusedQuads==(focus==20?0:9));
  std::string file=output+"/row-"+std::to_string(resolution)+"-"+std::to_string(repeat)+"-"+std::to_string(shuffle)+"-"+std::to_string(focus)+".txt";dump(file.c_str());
 }
 std::cout<<"Production native music row + CGUIButtonControl::Render + CGUITextureBase nine-slice + CGUITextureD3D::Draw passed: legacy-row removal, 108 combinations of focus/repeat/shuffle at 720p and 1080p; one button-owned focus, real PNG geometry and no independent selectors. ASan/UBSan enabled.\n";
}
'''
cpp=O/'music_render_probe.cpp';cpp.write_text(pre+button_ctor+button_render+base_render+d3d_draw+music+state);exe=O/'music_render_probe'
subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(S/'xbmc360'),str(cpp),'-o',str(exe)],check=True)
env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0';subprocess.run([str(exe),str(S/'skins/PM3.HD/media'),str(O)],check=True,env=env,timeout=30)
rects={6:(84,552,120,56),4:(416,552,64,56),1:(512,552,64,56),2:(608,552,72,56),3:(704,552,64,56),5:(800,552,64,56),7:(984,552,100,56),8:(1108,552,104,56)}
for file in O.glob('row-*.txt'):
 resolution,repeat,shuffle,focus=map(int,file.stem.split('-')[1:]);scale=resolution/720
 for line in file.read_text().splitlines():
  cells=line.split();id=int(cells[0]);name=cells[1];xy=list(map(float,cells[2:6]));uv=list(map(float,cells[6:10]));x,y,w,h=rects[id]
  assert x*scale-.51<=xy[0]<=xy[2]<=(x+w)*scale+.01,(file,name,xy)
  allowance=9 if name=='jf-dot.png' else 0
  assert y*scale-.51<=xy[1]<=xy[3]<=(y+h+allowance)*scale+.01,(file,name,xy)
  assert all(-.00001<=v<=1.00001 for v in uv)
# Preview only representative 720p rows using the actual quad submissions and PNGs.
previews=[]
for focus in [6,4,1,2,3,5,7,8,20]:
 canvas=Image.new('RGBA',(1280,90),(15,15,23,255));file=O/f'row-720-2-1-{focus}.txt'
 for line in file.read_text().splitlines():
  cells=line.split();name=cells[1];x1,y1,x2,y2=map(float,cells[2:6]);u1,v1,u2,v2=map(float,cells[6:10]);color=list(map(float,cells[10:14]));src=Image.open(S/'skins/PM3.HD/media'/name).convert('RGBA');w,h=src.size
  crop=src.crop((round(u1*w),round(v1*h),round(u2*w),round(v2*h)));dest=(round(x1+.5),round(y1+.5)-536,round(x2+.5),round(y2+.5)-536)
  if crop.width and crop.height and dest[2]>dest[0] and dest[3]>dest[1]:
   crop=crop.resize((dest[2]-dest[0],dest[3]-dest[1]),Image.Resampling.BILINEAR);tint=Image.new('RGBA',crop.size,tuple(round(c*255) for c in color));crop=ImageChops.multiply(crop,tint);canvas.alpha_composite(crop,(dest[0],dest[1]))
 draw=ImageDraw.Draw(canvas);draw.text((6,2),'Focus '+str(focus),fill='white');previews.append(canvas)
sheet=Image.new('RGB',(1280,90*len(previews)),(15,15,23))
for n,preview in enumerate(previews):sheet.paste(preview,(0,n*90))
sheet.save(O/'music-focus-host-preview.png')
print('Checked every submitted quad stays within its owning button; saved a host-only geometry preview.')
