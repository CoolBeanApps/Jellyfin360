// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include <xtl.h>
#include <d3dx9.h>
#include "UpdateEngine.h"
#include <vector>
#include <cctype>
#include <cstring>
#include <stdexcept>
namespace {
using namespace JF360::Update;
struct Vertex {float x,y,z,r,g,b,a;};
class Screen:public Progress {
 IDirect3D9* api;IDirect3DDevice9* device;IDirect3DVertexDeclaration9* declaration;IDirect3DVertexShader9* vertex;IDirect3DPixelShader9* pixel;
 std::vector<Vertex> vertices;DWORD last;
 void Rect(float x,float y,float w,float h,float r,float g,float b){Vertex a={x/640-1,1-y/360,0,r,g,b,1},c={(x+w)/640-1,1-(y+h)/360,0,r,g,b,1},p=a,q=a;p.x=c.x;q.y=c.y;vertices.push_back(a);vertices.push_back(p);vertices.push_back(c);vertices.push_back(a);vertices.push_back(c);vertices.push_back(q);}
 const char* Glyph(char c){
  // Compact 5x7 lettering keeps this installer independent of app skin/fonts.
  static const char* rows[]={
   "01110100011000111111100011000110001","11110100011000111110100011000111110","01111100001000010000100001000001111","11110100011000110001100011000111110","11111100001000011110100001000011111","11111100001000011110100001000010000","01111100001000010111100011000101111","10001100011000111111100011000110001","11111001000010000100001000010011111","00111000100001000010000101001001100","10001100101010011000101001001010001","10000100001000010000100001000011111","10001110111010110101100011000110001","10001110011010110011100011000110001","01110100011000110001100011000101110","11110100011000111110100001000010000","01110100011000110001101011001001101","11110100011000111110101001001010001","01111100001000001110000010000111110","11111001000010000100001000010000100","10001100011000110001100011000101110","10001100011000110001100010101000100","10001100011000110101101011101110001","10001100010101000100010101000110001","10001100010101000100001000010000100","11111000010001000100010001000011111",
   "01110100011001110101110011000101110","00100011000010000100001000010001110","01110100010000100010001000100011111","11110000010000101110000010000111110","00010001100101010010111110001000010","11111100001000011110000010000111110","01110100001000011110100011000101110","11111000010001000100010000100001000","01110100011000101110100011000101110","01110100011000101111000010000101110"};
  if(c>='A'&&c<='Z')return rows[c-'A'];if(c>='0'&&c<='9')return rows[26+c-'0'];if(c=='.')return "00000000000000000000000000011000110";if(c=='-')return "00000000000000011111000000000000000";if(c==':')return "00000001000010000000001000010000000";if(c=='/')return "00001000100001000100010000100010000";return "00000000000000000000000000000000000";
 }
 void Text(const std::string& text,float x,float y,int scale,unsigned maximum){float start=x;unsigned columns=0;for(size_t n=0;n<text.size();++n){char c=(char)std::toupper((unsigned char)text[n]);if(c=='\n'||columns==maximum){y+=9*scale;x=start;columns=0;if(c=='\n')continue;}if(y>630)break;const char* shape=Glyph(c);for(int row=0;row<7;++row)for(int col=0;col<5;++col)if(shape[row*5+col]=='1')Rect(x+col*scale,y+row*scale,(float)scale,(float)scale,.92f,.94f,.98f);x+=6*scale;++columns;}}
public:
 Screen():api(NULL),device(NULL),declaration(NULL),vertex(NULL),pixel(NULL),last(0){
  api=Direct3DCreate9(D3D_SDK_VERSION);if(!api)return;D3DPRESENT_PARAMETERS p;std::memset(&p,0,sizeof(p));p.BackBufferWidth=1280;p.BackBufferHeight=720;p.BackBufferFormat=D3DFMT_X8R8G8B8;p.BackBufferCount=1;p.SwapEffect=D3DSWAPEFFECT_DISCARD;p.PresentationInterval=D3DPRESENT_INTERVAL_ONE;
  if(FAILED(api->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,NULL,D3DCREATE_HARDWARE_VERTEXPROCESSING,&p,&device)))return;
  D3DVERTEXELEMENT9 elements[]={{0,0,D3DDECLTYPE_FLOAT3,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_POSITION,0},{0,12,D3DDECLTYPE_FLOAT4,D3DDECLMETHOD_DEFAULT,D3DDECLUSAGE_COLOR,0},D3DDECL_END()};device->CreateVertexDeclaration(elements,&declaration);
  const char* vs="struct I{float3 p:POSITION;float4 c:COLOR0;};struct O{float4 p:POSITION;float4 c:COLOR0;};O main(I i){O o;o.p=float4(i.p,1);o.c=i.c;return o;}";
  const char* ps="float4 main(float4 c:COLOR0):COLOR{return c;}";ID3DXBuffer* code=NULL;ID3DXBuffer* errors=NULL;
  if(SUCCEEDED(D3DXCompileShader(vs,(UINT)std::strlen(vs),NULL,NULL,"main","vs_2_0",0,&code,&errors,NULL))){device->CreateVertexShader((DWORD*)code->GetBufferPointer(),&vertex);code->Release();code=NULL;}if(errors){errors->Release();errors=NULL;}
  if(SUCCEEDED(D3DXCompileShader(ps,(UINT)std::strlen(ps),NULL,NULL,"main","ps_2_0",0,&code,&errors,NULL))){device->CreatePixelShader((DWORD*)code->GetBufferPointer(),&pixel);code->Release();}if(errors)errors->Release();
 }
 ~Screen(){if(pixel)pixel->Release();if(vertex)vertex->Release();if(declaration)declaration->Release();if(device)device->Release();if(api)api->Release();}
 void Draw(const std::string& title,const std::string& detail,unsigned percent){if(!device||!vertex||!pixel||!declaration)return;vertices.clear();Text("JELLYFIN360",96,90,6,28);Text(title,96,210,4,44);Text(detail,96,280,3,58);Rect(96,600,1088,12,.13f,.15f,.2f);Rect(96,600,1088*(percent>100?100:percent)/100,12,0,.7f,.91f);device->Clear(0,NULL,D3DCLEAR_TARGET,D3DCOLOR_XRGB(12,14,20),1,0);device->SetRenderState(D3DRS_ZENABLE,FALSE);device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);device->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);device->SetVertexDeclaration(declaration);device->SetVertexShader(vertex);device->SetPixelShader(pixel);if(!vertices.empty())device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,(UINT)vertices.size()/3,&vertices[0],sizeof(Vertex));device->Present(NULL,NULL,NULL,NULL);}
 bool Report(const std::string& status,unsigned done,unsigned total){DWORD now=GetTickCount();if(last&&(DWORD)(now-last)<80)return true;last=now;Draw("INSTALLING UPDATE",status,total?(unsigned)((double)done*100/total):0);return true;}
};
void Log(const char* text){FILE* f=std::fopen("D:\\jellyfin360-update.log","ab");if(f){std::fprintf(f,"%s\n",text);std::fclose(f);}}
}
void __cdecl main(){Store storage("D:\\");Screen screen;try{
 if(HasTransaction(storage)){if(NeedsRecovery(storage)){screen.Draw("RECOVERING PREVIOUS VERSION","PLEASE KEEP THE CONSOLE ON",0);Recover(storage,screen);screen.Draw("PREVIOUS VERSION RESTORED","RESTARTING JELLYFIN360",100);}else{screen.Draw("UPDATE ALREADY INSTALLED","RESTARTING JELLYFIN360",100);}}
 else{screen.Draw("PREPARING UPDATE","PLEASE KEEP THE CONSOLE ON",0);InstallReady(storage,screen);screen.Draw("UPDATE INSTALLED","RESTARTING JELLYFIN360",100);}
 Sleep(1000);XLaunchNewImage("D:\\default.xex",0);
 }catch(const std::exception& e){Log(e.what());for(;;){screen.Draw("UPDATE COULD NOT FINISH",std::string(e.what())+"\nPRESS B TO RETURN TO YOUR DASHBOARD. KEEP THE UPDATE LOG.",0);XINPUT_STATE input;std::memset(&input,0,sizeof(input));if(XInputGetState(0,&input)==ERROR_SUCCESS&&(input.Gamepad.wButtons&XINPUT_GAMEPAD_B))XLaunchNewImage(XLAUNCH_KEYWORD_DEFAULT_APP,0);Sleep(100);}}
}
