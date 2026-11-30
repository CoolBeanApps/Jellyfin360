from pathlib import Path
import subprocess,argparse,tempfile
R=Path(__file__).resolve().parents[1];parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('--output',type=Path);args=parser.parse_args();SRC=args.source.resolve();OUT=(args.output or Path(tempfile.mkdtemp(prefix='jf360-host-'))).resolve();OUT.mkdir(parents=True,exist_ok=True);s=(SRC/'xbmc360/guilib/GUIImage.cpp').read_text()
a=s.index('void CGUIImage::Render()');b=s.index('bool CGUIImage::OnAction(',a);body=s[a:b]
pre=r'''
#include "jellyfin360/Artwork.h"
#include <cassert>
#include <string>
#include <vector>
#include <iostream>
using namespace std;
class CStdString:public string{public:CStdString(const char* p=""):string(p){}CStdString(const string& p):string(p){}int Find(const char* p)const{size_t at=find(p);return at==npos?-1:(int)at;}bool Equals(const CStdString& v)const{return *this==v;}bool IsEmpty()const{return empty();}};
int placeholders=0,covers=0;unsigned frame=100;
struct CTimeUtils{static unsigned GetFrameTime(){return frame;}};
struct CGUIInfoLabel{static CStdString GetLabel(const CStdString& s,int,bool){return s;}};
struct Info{CStdString fallback;CStdString GetFallback(){return fallback;}};
struct CGUIControl{void Render(){}};
class CGUITexture{public:CStdString filename;bool ready,failed;CGUITexture(const char* p=""):filename(p),ready(false),failed(false){}bool FailedToAlloc(){return failed;}const CStdString& GetFileName(){return filename;}void SetFileName(const CStdString& p){filename=p;ready=filename.Find("/v1/")<0&&!JF360::IsDirectArtwork(filename.c_str())&&!p.IsEmpty();failed=false;}void AllocResources(){}bool ReadyToRender(){return ready;}void SetAlpha(unsigned char){}void SetDiffuseColor(unsigned){}void Render(){if(ready){if(filename.Find("/v1/")>=0||JF360::IsDirectArtwork(filename.c_str()))covers++;else placeholders++;}}};
class CGUIImage:public CGUIControl{public:
 struct CFadingTexture{CGUITexture* m_texture;unsigned m_fadeTime;CFadingTexture(const CGUITexture& t,unsigned f):m_texture(new CGUITexture(t)),m_fadeTime(f){}~CFadingTexture(){delete m_texture;}};
 int m_parentID;unsigned m_crossFadeTime,m_currentFadeTime,m_lastRenderTime,m_diffuseColor;Info m_info;CGUITexture m_texture;CStdString m_currentTexture;vector<CFadingTexture*> m_fadingTextures;
 CGUIImage(const char* p,const char* f):m_parentID(0),m_crossFadeTime(1),m_currentFadeTime(0),m_lastRenderTime(0),m_diffuseColor(0xffffffff),m_texture(p),m_currentTexture(p){m_info.fallback=f;}
 ~CGUIImage(){for(size_t i=0;i<m_fadingTextures.size();i++)delete m_fadingTextures[i];}
 bool IsVisible(){return true;}unsigned char GetFadeLevel(unsigned ms){return ms>=m_crossFadeTime?255:0;}void Render();bool RenderFading(CFadingTexture*,unsigned);
};
'''
tests=r'''
int main(){
 const char* url="http://bridge:8098/v1/image/movie.jpg?key=fixture";
 {CGUIImage image(url,"jf-poster-fallback.png");image.m_texture.failed=true;image.Render();assert(image.m_texture.GetFileName()==url&&image.m_fadingTextures.size()==1&&placeholders>0);
  for(int i=0;i<60;i++){frame+=250;image.Render();assert(image.m_texture.GetFileName()==url);} // source survives a 15-second failure
  image.m_texture.ready=true;image.m_texture.failed=false;frame+=16;image.Render();frame+=16;image.Render();assert(covers>0&&image.m_fadingTextures.empty());}
 {CGUIImage local("missing.png","jf-poster-fallback.png");local.m_texture.failed=true;local.Render();assert(local.m_texture.GetFileName()=="jf-poster-fallback.png");}
 {CGUIImage background("http://bridge:8098/v1/branding.jpg?key=fixture","");background.m_texture.failed=true;background.Render();assert(background.m_texture.GetFileName()==background.m_currentTexture&&background.m_fadingTextures.empty());}
 {const char* direct="http://jellyfin:8096/Items/movie/Images/Primary?Format=Jpg&jf360_user=user";CGUIImage image(direct,"jf-poster-fallback.png");image.m_texture.failed=true;int before=covers;image.Render();assert(image.m_texture.GetFileName()==direct&&image.m_fadingTextures.size()==1);image.m_texture.ready=true;image.m_texture.failed=false;frame+=200;image.Render();frame+=200;image.Render();assert(covers>before&&image.m_texture.GetFileName()==direct);}
 std::cout<<"Production CGUIImage::Render keeps the remote cover during failure, shows its placeholder across retry delay, displays recovered art, preserves branding requests without a placeholder and retains ordinary local-file fallback. Native GPU/network not simulated.\n";
}
'''
p=OUT/'native_artwork_probe.cpp';p.write_text(pre+body+tests);exe=p.with_suffix('')
subprocess.run(['g++','-std=c++03','-O2','-I'+str(SRC/'xbmc360'),str(p),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
