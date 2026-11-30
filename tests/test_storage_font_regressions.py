"""Execute the production folder-browser and font-state functions with native API adapters."""
from pathlib import Path
import subprocess
import os
import tempfile
import unittest

R=Path(__file__).resolve().parents[1]


def function(path,signature):
    text=(R/path).read_text();start=text.index(signature);at=text.index('{',start);end=at+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]


class StorageFontRegressionTests(unittest.TestCase):
    def run_cpp(self,text):
        with tempfile.TemporaryDirectory(prefix='jf360-ui-regression-') as tmp:
            p=Path(tmp);(p/'probe.cpp').write_text(text)
            subprocess.run(['g++','-std=c++17','-O1','-fsanitize=address,undefined',str(p/'probe.cpp'),'-o',str(p/'probe')],check=True,capture_output=True)
            result=subprocess.run([str(p/'probe')],capture_output=True,text=True,timeout=10,env=dict(os.environ,ASAN_OPTIONS="detect_leaks=0"))
            self.assertEqual(result.returncode,0,result.stderr)

    def test_folder_refresh_and_teardown_cannot_read_stale_selection(self):
        body=function('xbmc360/guilib/dialogs/GUIDialogFileBrowser.cpp','void CGUIDialogFileBrowser::FrameMove()')
        pre=r'''
#include <cassert>
#include <string>
#include <vector>
using CStdString=std::string;
#define SET_CONTROL_LABEL(...) ((void)0)
#define CONTROL_ENABLE(...) ((void)0)
#define CONTROL_DISABLE(...) ((void)0)
struct Item{bool m_bIsFolder=true;std::string path="Usb0:\\Jellyfin360";bool IsVirtualDirectoryRoot(){return false;}std::string GetPath(){return path;}};
struct Items{std::vector<Item*> rows;int reads=0;int Size(){return rows.size();}Item* operator[](int i){assert(i>=0&&i<Size());++reads;return rows[i];}};
struct View{int selected=0;int GetSelectedItem(){return selected;}};
struct CURL{std::string path;CURL(std::string p):path(p){}std::string GetWithoutUserDetails(){return path;}};
struct CGUIDialog{int frames=0;void FrameMove(){++frames;}};
struct CGUIDialogFileBrowser:CGUIDialog{View m_viewControl;Items items;Item directory;Items* m_vecItems=&items;Item* m_Directory=&directory;int m_browsingForFolders=2;bool m_flipEnabled=false;std::string m_selectedPath;void FrameMove();};
'''
        cases=r'''
int main(){CGUIDialogFileBrowser b;Item item;b.items.rows={&item,&item};b.m_viewControl.selected=1;b.FrameMove();assert(b.frames==1&&b.items.reads>0);int before=b.items.reads;
b.items.rows.resize(1);b.FrameMove();assert(b.frames==2&&b.items.reads==before);b.items.rows.clear();b.FrameMove();assert(b.frames==3&&b.items.reads==before);
b.m_viewControl.selected=-1;b.FrameMove();assert(b.frames==4);}
'''
        self.run_cpp(pre+body+cases)

    def test_font_restores_alpha_blending_after_video_or_focus_textures(self):
        body=function('xbmc360/guilib/GUIFontTTF.cpp','void CGUIFontTTF::Begin()')
        pre=r'''
#include <cassert>
#include <map>
#include <cstddef>
using FLOAT=float;
enum{FALSE=0,TRUE=1,D3DRS_ALPHABLENDENABLE=1,D3DRS_SRCBLEND,D3DRS_DESTBLEND,D3DRS_BLENDOP,D3DRS_ALPHATESTENABLE,D3DBLEND_SRCALPHA,D3DBLEND_INVSRCALPHA,D3DBLENDOP_ADD,D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER,D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DTEXF_LINEAR,D3DTEXF_NONE,D3DTADDRESS_CLAMP,LOGERROR};
struct Device{std::map<int,int> states,samplers;void SetRenderState(int k,int v){states[k]=v;}void SetSamplerState(int,int k,int v){samplers[k]=v;}void SetVertexShaderConstantF(int,float*,int){}void SetTexture(int,void*){}void SetVertexDeclaration(void*){}void SetVertexShader(void*){}void SetPixelShader(void*){}};
struct Graphics{float matrix[16];float (&GetFinalMatrix())[16]{return matrix;}}g_graphicsContext;
struct CLog{static void Log(int,const char*){}};struct CGUITextureD3D{static void ResetStateCache(){}};
struct CGUIFontTTF{Device* m_pD3DDevice;void* m_pVertexShader=(void*)1;void* m_pPixelShader=(void*)1;void* m_pVertexDecl=(void*)1;void* m_texture=(void*)1;int m_nestedBeginCount=0,m_lastColor=0,m_batchVertexCount=0;void Begin();};
'''
        cases=r'''
int main(){Device device;CGUIFontTTF font;font.m_pD3DDevice=&device;for(int n=0;n<2;++n){device.states[D3DRS_ALPHABLENDENABLE]=FALSE;device.states[D3DRS_ALPHATESTENABLE]=TRUE;font.m_nestedBeginCount=0;font.Begin();assert(device.states[D3DRS_ALPHABLENDENABLE]==TRUE&&device.states[D3DRS_SRCBLEND]==D3DBLEND_SRCALPHA&&device.states[D3DRS_DESTBLEND]==D3DBLEND_INVSRCALPHA&&device.states[D3DRS_ALPHATESTENABLE]==FALSE);assert(device.samplers[D3DSAMP_MIPFILTER]==D3DTEXF_NONE&&device.samplers[D3DSAMP_ADDRESSU]==D3DTADDRESS_CLAMP);}}
'''
        self.run_cpp(pre+body+cases)
