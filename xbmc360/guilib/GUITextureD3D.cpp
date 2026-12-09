#include "GUITextureD3D.h"
#include "GraphicContext.h"
#include "utils/log.h"

namespace D3DTextureShaders
{
// Vertex shader - passes through both texture coordinate sets
const char* g_strVertexShader =
    " float4x4 matWVP : register(c0);              "
    "                                              "
    " struct VS_IN                                 "
    " {                                            "
    "     float4 ObjPos   : POSITION;              "
    "     float2 TexCoord : TEXCOORD0;             "
    "     float2 TexCoord2 : TEXCOORD1;            "
    " };                                           "
    "                                              "
    " struct VS_OUT                                "
    " {                                            "
    "     float4 ProjPos  : POSITION;              "
    "     float2 TexCoord : TEXCOORD0;             "
    "     float2 TexCoord2 : TEXCOORD1;            "
    " };                                           "
    "                                              "
    " VS_OUT main( VS_IN In )                      "
    " {                                            "
    "     VS_OUT Out;                              "
    "     Out.ProjPos = mul( matWVP, In.ObjPos );  "
    "     Out.TexCoord = float2(clamp(In.TexCoord.x, 0.0, 1.0), clamp(In.TexCoord.y, 0.0, 1.0)); "
    "     Out.TexCoord2 = In.TexCoord2;            "
    "     return Out;                              "
    " }                                            ";

// Frozen full-screen loading backdrop, with a normalized 3x3 Gaussian kernel.
const char* g_strLoadingVertexShader =
    "struct I { float4 p:POSITION; float2 uv:TEXCOORD0; };"
    "struct O { float4 p:POSITION; float2 uv:TEXCOORD0; };"
    "O main(I v) { O o; o.p=v.p; o.uv=v.uv; return o; }";
const char* g_strLoadingPixelShader =
    "sampler2D InputTexture:register(s0);"
    "float4 BlurStep:register(c11);"
    "float4 main(float2 uv:TEXCOORD0):COLOR {"
    " float2 d=BlurStep.xy;"
    " float4 c=tex2D(InputTexture,uv)*4.0;"
    " c+=tex2D(InputTexture,uv+float2(d.x,0))*2.0;"
    " c+=tex2D(InputTexture,uv-float2(d.x,0))*2.0;"
    " c+=tex2D(InputTexture,uv+float2(0,d.y))*2.0;"
    " c+=tex2D(InputTexture,uv-float2(0,d.y))*2.0;"
    " c+=tex2D(InputTexture,uv+float2(d.x,d.y));"
    " c+=tex2D(InputTexture,uv+float2(d.x,-d.y));"
    " c+=tex2D(InputTexture,uv+float2(-d.x,d.y));"
    " c+=tex2D(InputTexture,uv-float2(d.x,d.y));"
    " return float4(c.rgb*(BlurStep.z/16.0),1.0); }";

// Pixel shader - single texture
const char* g_strPixelShader =
    " float4 InputColor : register(c10);             "
    " sampler2D InputTexture : register(S0);        "
    "                                               "
    " float4 main(float2 uv : TEXCOORD0) : COLOR    "
    " {                                             "
    "    float4 color = tex2D( InputTexture, uv.xy);"
    "    color *= InputColor;          "
    "    return color;                              "
    " }                                             ";

// Pixel shader - with diffuse texture (used for effects like mirror reflections)
const char* g_strPixelShaderDiffuse =
    " float4 InputColor : register(c10);             "
    " sampler2D InputTexture : register(S0);        "
    " sampler2D DiffuseTexture : register(S1);      "
    "                                               "
    " float4 main(float2 uv : TEXCOORD0,            "
    "             float2 uv2 : TEXCOORD1) : COLOR   "
    " {                                             "
    "    float4 color = tex2D( InputTexture, uv.xy);"
    "    float4 diff = tex2D( DiffuseTexture, uv2.xy);"
    "    color *= diff;                             "
    "    color *= InputColor;          "
    "    return color;                              "
    " }                                             ";
}

CGUITextureD3D::CGUITextureD3D(float posX, float posY, float width, float height, const CTextureInfo &texture)
: CGUITextureBase(posX, posY, width, height, texture)
{
}

// Static shared resource definitions
IDirect3DVertexDeclaration9* CGUITextureD3D::s_pVertexDecl = NULL;
IDirect3DVertexShader9*      CGUITextureD3D::s_pVertexShader = NULL;
IDirect3DPixelShader9*       CGUITextureD3D::s_pPixelShader = NULL;
IDirect3DPixelShader9*       CGUITextureD3D::s_pPixelShaderDiffuse = NULL;
bool                         CGUITextureD3D::s_bSharedAllocated = false;
IDirect3DPixelShader9*       CGUITextureD3D::s_pLastPixelShader = NULL;
bool                         CGUITextureD3D::s_bLastHadDiffuse = false;
bool                         CGUITextureD3D::s_bVertexStateSet = false;

namespace {
 IDirect3DTexture9* loadingFrame=NULL;IDirect3DTexture9* seasonFrame=NULL;unsigned int seasonWidth=0,seasonHeight=0;
 IDirect3DVertexShader9* loadingVertex=NULL;
 IDirect3DPixelShader9* loadingPixel=NULL;
 unsigned int loadingWidth=0,loadingHeight=0;
 DWORD loadingCaptured=0;
 bool loadingShaderFailed=false;
}

void CGUITextureD3D::ResetStateCache()
{
	s_pLastPixelShader = NULL;
	s_bLastHadDiffuse = false;
	s_bVertexStateSet = false;
}

void CGUITextureD3D::AllocateShared(LPDIRECT3DDEVICE9 pDevice)
{
	if (s_bSharedAllocated || !pDevice)
		return;

	// Compile vertex shader
	ID3DXBuffer* pVertexShaderCode = NULL;
	ID3DXBuffer* pVertexErrorMsg = NULL;

	D3DXCompileShader( D3DTextureShaders::g_strVertexShader,
                       ( UINT )strlen( D3DTextureShaders::g_strVertexShader ),
                       NULL, NULL, "main", "vs_2_0", 0,
                       &pVertexShaderCode, &pVertexErrorMsg, NULL );

	pDevice->CreateVertexShader( ( DWORD* )pVertexShaderCode->GetBufferPointer(), &s_pVertexShader );

	// Compile pixel shader
	ID3DXBuffer* pPixelShaderCode = NULL;
	ID3DXBuffer* pPixelErrorMsg = NULL;

	D3DXCompileShader( D3DTextureShaders::g_strPixelShader,
                       ( UINT )strlen( D3DTextureShaders::g_strPixelShader ),
                       NULL, NULL, "main", "ps_2_0", 0,
                       &pPixelShaderCode, &pPixelErrorMsg, NULL );

	pDevice->CreatePixelShader( ( DWORD* )pPixelShaderCode->GetBufferPointer(), &s_pPixelShader );

	// Compile diffuse pixel shader
	ID3DXBuffer* pPixelShaderDiffuseCode = NULL;
	ID3DXBuffer* pPixelDiffuseErrorMsg = NULL;

	D3DXCompileShader( D3DTextureShaders::g_strPixelShaderDiffuse,
                       ( UINT )strlen( D3DTextureShaders::g_strPixelShaderDiffuse ),
                       NULL, NULL, "main", "ps_2_0", 0,
                       &pPixelShaderDiffuseCode, &pPixelDiffuseErrorMsg, NULL );

	pDevice->CreatePixelShader( ( DWORD* )pPixelShaderDiffuseCode->GetBufferPointer(), &s_pPixelShaderDiffuse );

	// Create shared vertex declaration
	static const D3DVERTEXELEMENT9 VertexElements[] =
	{
		{ 0,  0, D3DDECLTYPE_FLOAT3, D3DDECLMETHOD_DEFAULT, D3DDECLUSAGE_POSITION, 0 },
		{ 0, 12, D3DDECLTYPE_FLOAT2, D3DDECLMETHOD_DEFAULT, D3DDECLUSAGE_TEXCOORD, 0 },
		{ 0, 20, D3DDECLTYPE_FLOAT2, D3DDECLMETHOD_DEFAULT, D3DDECLUSAGE_TEXCOORD, 1 },
		D3DDECL_END()
	};

	pDevice->CreateVertexDeclaration( VertexElements, &s_pVertexDecl );

	// Release compile buffers
	if (pVertexShaderCode) pVertexShaderCode->Release();
	if (pVertexErrorMsg) pVertexErrorMsg->Release();
	if (pPixelShaderCode) pPixelShaderCode->Release();
	if (pPixelErrorMsg) pPixelErrorMsg->Release();
	if (pPixelShaderDiffuseCode) pPixelShaderDiffuseCode->Release();
	if (pPixelDiffuseErrorMsg) pPixelDiffuseErrorMsg->Release();

	s_bSharedAllocated = true;
}

void CGUITextureD3D::FreeShared()
{
	if (!s_bSharedAllocated)
		return;

	if (s_pVertexShader) { s_pVertexShader->Release(); s_pVertexShader = NULL; }
	if (s_pVertexDecl) { s_pVertexDecl->Release(); s_pVertexDecl = NULL; }
	if (s_pPixelShader) { s_pPixelShader->Release(); s_pPixelShader = NULL; }
	if (s_pPixelShaderDiffuse) { s_pPixelShaderDiffuse->Release(); s_pPixelShaderDiffuse = NULL; }

    if(loadingFrame){loadingFrame->Release();loadingFrame=NULL;}
    if(seasonFrame){seasonFrame->Release();seasonFrame=NULL;}
    if(loadingVertex){loadingVertex->Release();loadingVertex=NULL;}
    if(loadingPixel){loadingPixel->Release();loadingPixel=NULL;}
    loadingCaptured=0;
    loadingShaderFailed=false;
	s_bSharedAllocated = false;
}

void CGUITextureD3D::Allocate()
{
	m_pd3dDevice = g_graphicsContext.Get3DDevice();

	if (!m_pd3dDevice)
		return;

	// Ensure shared resources are created (shaders, vertex declaration)
	AllocateShared(m_pd3dDevice);
}

void CGUITextureD3D::Free()
{
	// No per-instance GPU resources to release
}

void CGUITextureD3D::Begin()
{
	LPDIRECT3DDEVICE9 p3DDevice = g_graphicsContext.Get3DDevice();

	// Set texture
	p3DDevice->SetTexture( 0, m_texture.m_textures[m_currentFrame] );

	bool hasDiffuse = m_diffuse.size() > 0;

	if (hasDiffuse)
	{
		p3DDevice->SetTexture( 1, m_diffuse.m_textures[0] );

		// Only set diffuse sampler states if previous texture didn't have diffuse
		if (!s_bLastHadDiffuse)
		{
			p3DDevice->SetSamplerState(1, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR);
			p3DDevice->SetSamplerState(1, D3DSAMP_MINFILTER, D3DTEXF_LINEAR);
		}
	}

	// Render states and stage 0 sampler states are set once per frame
	// in CGraphicContext::ApplyStateBlock()

	// Set vertex declaration and vertex shader once per frame
	if (!s_bVertexStateSet)
	{
		p3DDevice->SetVertexDeclaration(s_pVertexDecl);
		p3DDevice->SetVertexShader(s_pVertexShader);
		s_bVertexStateSet = true;
	}

	// Only change pixel shader if it differs from last texture's shader
	IDirect3DPixelShader9* pDesiredShader = hasDiffuse ? s_pPixelShaderDiffuse : s_pPixelShader;
	if (pDesiredShader != s_pLastPixelShader)
	{
		p3DDevice->SetPixelShader(pDesiredShader);
		s_pLastPixelShader = pDesiredShader;
	}

	s_bLastHadDiffuse = hasDiffuse;
}

void CGUITextureD3D::End()
{
	LPDIRECT3DDEVICE9 p3DDevice = g_graphicsContext.Get3DDevice();

	// Unset the texture or the texture caching crashes because the runtime still has a reference
	p3DDevice->SetTexture( 0, NULL );

	if (m_diffuse.size())
		p3DDevice->SetTexture( 1, NULL );
}

void CGUITextureD3D::Draw(float *x, float *y, float *z, const CRect &texture, const CRect &diffuse, color_t color, int orientation)
{
	// D3D aligns to half pixel boundaries
	for (int i = 0; i < 4; i++)
	{
		x[i] -= 0.5f;
		y[i] -= 0.5f;
	};

	// Build texture coordinates based on orientation
	float tu[4], tv[4], tu2[4], tv2[4];

	tu[0] = texture.x1;   tv[0] = texture.y1;
	tu2[0] = diffuse.x1;  tv2[0] = diffuse.y1;

	if (orientation & 4)
	{
		tu[1] = texture.x1; tv[1] = texture.y2;
	}
	else
	{
		tu[1] = texture.x2; tv[1] = texture.y1;
	}
	if (m_info.orientation & 4)
	{
		tu2[1] = diffuse.x1; tv2[1] = diffuse.y2;
	}
	else
	{
		tu2[1] = diffuse.x2; tv2[1] = diffuse.y1;
	}

	tu[2] = texture.x2;   tv[2] = texture.y2;
	tu2[2] = diffuse.x2;  tv2[2] = diffuse.y2;

	if (orientation & 4)
	{
		tu[3] = texture.x2; tv[3] = texture.y1;
	}
	else
	{
		tu[3] = texture.x1; tv[3] = texture.y2;
	}
	if (m_info.orientation & 4)
	{
		tu2[3] = diffuse.x2; tv2[3] = diffuse.y1;
	}
	else
	{
		tu2[3] = diffuse.x1; tv2[3] = diffuse.y2;
	}

	// Build vertices directly on stack (triangle strip order: 1,0,2,3)
	D3DCUSTOMVERTEX Vertices[4] =
	{
		{x[1], y[1], z[1], tu[1], tv[1], tu2[1], tv2[1]},
		{x[0], y[0], z[0], tu[0], tv[0], tu2[0], tv2[0]},
		{x[2], y[2], z[2], tu[2], tv[2], tu2[2], tv2[2]},
		{x[3], y[3], z[3], tu[3], tv[3], tu2[3], tv2[3]},
	};

	// Set per-draw constants
	m_pd3dDevice->SetVertexShaderConstantF(0, ( FLOAT* )&g_graphicsContext.GetFinalMatrix(), 4);

    // One complete RGBA register. The previous alpha-only shader ignored RGB,
    // and uploaded four registers from a one-float stack array.
    float inputColor[4] = {
        ((color >> 16) & 255) / 255.0f,
        ((color >> 8) & 255) / 255.0f,
        (color & 255) / 255.0f,
        ((color >> 24) & 255) / 255.0f
    };
    m_pd3dDevice->SetPixelShaderConstantF(10,inputColor,1);

	// Draw directly from user pointer - no VB lock/unlock overhead
	m_pd3dDevice->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, Vertices, sizeof(D3DCUSTOMVERTEX));
}


bool CGUITextureD3D::CaptureLoadingBackdrop(){return CaptureBackdrop(false);}
bool CGUITextureD3D::CaptureSeasonBackdrop(){return CaptureBackdrop(true);}
bool CGUITextureD3D::CaptureBackdrop(bool season) {
 IDirect3DTexture9*& frame=season?seasonFrame:loadingFrame;unsigned int& width=season?seasonWidth:loadingWidth;unsigned int& height=season?seasonHeight:loadingHeight;
 LPDIRECT3DDEVICE9 device=g_graphicsContext.Get3DDevice();
 if(!device)return false;
 // Playback captures once before preparation and reuses this clean frame through stream opening.
 IDirect3DSurface9* surface=NULL;
 if(FAILED(device->GetRenderTarget(0,&surface))||!surface)return false;
 D3DSURFACE_DESC desc;HRESULT status=surface->GetDesc(&desc);surface->Release();
 if(FAILED(status)||!desc.Width||!desc.Height)return false;
 if(!frame||width!=desc.Width||height!=desc.Height){
  if(frame){frame->Release();frame=NULL;}
  if(FAILED(device->CreateTexture(desc.Width,desc.Height,1,0,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&frame,NULL)))return false;
  width=desc.Width;height=desc.Height;
 }
 device->SetTexture(0,NULL);
 D3DRECT rect={0,0,(LONG)desc.Width,(LONG)desc.Height};D3DPOINT point={0,0};
 device->Resolve(D3DRESOLVE_RENDERTARGET0,&rect,frame,&point,0,0,NULL,0,0,NULL);
 loadingCaptured=GetTickCount();return true;
}

bool CGUITextureD3D::RenderLoadingBackdrop(bool sharp){return RenderBackdrop(false,sharp);}
bool CGUITextureD3D::RenderSeasonBackdrop(){return RenderBackdrop(true);}
bool CGUITextureD3D::RenderBackdrop(bool season,bool sharp) {
 IDirect3DTexture9* frame=season?seasonFrame:loadingFrame;unsigned int width=season?seasonWidth:loadingWidth,height=season?seasonHeight:loadingHeight;
 LPDIRECT3DDEVICE9 device=g_graphicsContext.Get3DDevice();
 if(!device||!frame||loadingShaderFailed)return false;
 if(!loadingVertex||!loadingPixel){
  if(loadingVertex){loadingVertex->Release();loadingVertex=NULL;}
  if(loadingPixel){loadingPixel->Release();loadingPixel=NULL;}
  ID3DXBuffer* code=NULL;ID3DXBuffer* error=NULL;
  HRESULT status=D3DXCompileShader(D3DTextureShaders::g_strLoadingVertexShader,(UINT)strlen(D3DTextureShaders::g_strLoadingVertexShader),NULL,NULL,"main","vs_2_0",0,&code,&error,NULL);
  if(error){error->Release();error=NULL;}
  if(FAILED(status)||!code){if(code)code->Release();loadingShaderFailed=true;CLog::Log(LOGWARNING,"Jellyfin360 loading blur vertex shader unavailable: 0x%08x",status);return false;}
  status=device->CreateVertexShader((DWORD*)code->GetBufferPointer(),&loadingVertex);code->Release();code=NULL;
  if(FAILED(status)){loadingShaderFailed=true;CLog::Log(LOGWARNING,"Jellyfin360 loading blur vertex setup failed: 0x%08x",status);return false;}
  status=D3DXCompileShader(D3DTextureShaders::g_strLoadingPixelShader,(UINT)strlen(D3DTextureShaders::g_strLoadingPixelShader),NULL,NULL,"main","ps_2_0",0,&code,&error,NULL);
  if(error){error->Release();error=NULL;}
  if(FAILED(status)||!code){if(code)code->Release();loadingShaderFailed=true;CLog::Log(LOGWARNING,"Jellyfin360 loading blur pixel shader unavailable: 0x%08x",status);return false;}
  status=device->CreatePixelShader((DWORD*)code->GetBufferPointer(),&loadingPixel);code->Release();
  if(FAILED(status)){loadingShaderFailed=true;CLog::Log(LOGWARNING,"Jellyfin360 loading blur pixel setup failed: 0x%08x",status);return false;}
 }
 AllocateShared(device);
 const D3DCUSTOMVERTEX vertices[4]={
  {-1,1,0,0,0,0,0},{1,1,0,1,0,0,0},
  {-1,-1,0,0,1,0,0},{1,-1,0,1,1,0,0}
 };
 DWORD scissor=0;device->GetRenderState(D3DRS_SCISSORTESTENABLE,&scissor);
 device->SetRenderState(D3DRS_SCISSORTESTENABLE,FALSE);
 device->SetTexture(0,frame);
 device->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
 device->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
 device->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
 device->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
 device->SetVertexDeclaration(s_pVertexDecl);device->SetVertexShader(loadingVertex);device->SetPixelShader(loadingPixel);
 float radius=sharp?0.0f:season?14.0f:6.0f;
 float step[4]={radius/width,radius/height,sharp?1.0f:season?0.30f:0.52f,0};
 device->SetPixelShaderConstantF(11,step,1);
 device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,vertices,sizeof(D3DCUSTOMVERTEX));
 device->SetTexture(0,NULL);device->SetRenderState(D3DRS_SCISSORTESTENABLE,scissor);
 ResetStateCache();return true;
}
