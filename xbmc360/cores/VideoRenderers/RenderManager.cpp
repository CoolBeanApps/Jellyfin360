#include "RenderManager.h"
#include "Application.h"
#include "jellyfin360/JellyfinUI.h"
#include "utils/SingleLock.h"
#include "utils\Log.h"
#include "guilib\GraphicContext.h"

CRenderManager g_renderManager;

#define MAXPRESENTDELAY 500

CRenderManager::CRenderManager()
{
	m_pRenderer = NULL;
 m_displaySerial=0;m_frameSerial=0;m_drawnFrame=0;m_presentedFrame=0;m_imageGraphicsDepth=0;
	m_bPauseDrawing = false;
	m_bIsStarted = false;
	m_dwPresentTime = 0;
}

CRenderManager::~CRenderManager()
{
	m_pRenderer = NULL;
	m_bIsStarted = false;	  
}

void CRenderManager::Update(bool bPauseDrawing)
{
	CSingleExit releaseGraphics(g_graphicsContext);
 CSingleLock frame(m_frameSection);
 CExclusiveLock lock(m_sharedSection);

	m_bPauseDrawing = bPauseDrawing;
	if (m_pRenderer)
	{
		m_pRenderer->Update(bPauseDrawing);
	}
}

void CRenderManager::RenderUpdate(bool clear,DWORD flags,DWORD alpha){
 // ApplicationRenderer already holds FrameSection before graphics/device ownership.
 CSingleLock frame(m_frameSection);
 if(!m_pRenderer||!HasVideoFrame()){if(clear)g_graphicsContext.Clear(0xff000000);return;}
 m_pRenderer->RenderUpdate(clear,flags,alpha);
}

bool CRenderManager::PreInit()
{
	CSingleExit releaseGraphics(g_graphicsContext);
 CSingleLock frame(m_frameSection);
 CExclusiveLock lock(m_sharedSection);

	m_bIsStarted = false;
	m_bPauseDrawing = false;

	if (!m_pRenderer)
	{ 
		// No renderer
		
		// ONLY HAVE THE RGB Renderer ATM
		//m_rendermethod = g_guiSettings.GetInt("videoplayer.rendermethod");

		if (/*m_rendermethod == RENDER_HQ_RGB_SHADER*/1)
		{
			CLog::Log(LOGDEBUG, __FUNCTION__" - Selected RGB-Renderer");
			m_pRenderer = (CBaseRenderer*) new CRGBRenderer(g_graphicsContext.Get3DDevice());
		}
	}

	return m_pRenderer->PreInit();
}

bool CRenderManager::Configure(int width, int height, int d_width, int d_height, unsigned flags)
{
	CSingleExit releaseGraphics(g_graphicsContext);
 CSingleLock frame(m_frameSection);
 CExclusiveLock lock(m_sharedSection);

	if(!m_pRenderer) 
	{
		CLog::Log(LOGERROR, "%s called without a valid Renderer object", __FUNCTION__);
		return false;
	}

	InterlockedExchange(&m_displaySerial,0);InterlockedExchange(&m_frameSerial,0);InterlockedExchange(&m_drawnFrame,0);InterlockedExchange(&m_presentedFrame,0);m_frameRate.Reset();
 bool result = m_pRenderer->Configure(width, height, d_width, d_height);
	if(result)
	{
		if(flags & CONF_FLAGS_FULLSCREEN)
		{
//			lock.Leave();
			g_application.getApplicationMessenger().SwitchToFullscreen();
//			lock.Enter();
		}
//		m_pRenderer->Update(false);
		m_bIsStarted = true;
	}
  

	return result;
}

bool CRenderManager::IsConfigured()
{
	if(!m_pRenderer)
		return false;

	return m_pRenderer->IsConfigured();
}

int CRenderManager::GetImage(YV12Image* image){
 DWORD depth=ExitCriticalSection(g_graphicsContext);EnterCriticalSection(m_frameSection);
 if(!m_pRenderer||!m_pRenderer->GetImage(image)){LeaveCriticalSection(m_frameSection);RestoreCriticalSection(g_graphicsContext,depth);return -1;}
 m_imageGraphicsDepth=depth;return 0;
}
void CRenderManager::ReleaseImage(){
 if(m_pRenderer)m_pRenderer->ReleaseImage();
 if(InterlockedIncrement(&m_frameSerial)==1)CLog::Log(LOGNOTICE,"Jellyfin360 first video frame uploaded");
 DWORD depth=m_imageGraphicsDepth;m_imageGraphicsDepth=0;LeaveCriticalSection(m_frameSection);RestoreCriticalSection(g_graphicsContext,depth);
}
void CRenderManager::ResetVideoFrame(){
 CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);InterlockedExchange(&m_displaySerial,0);InterlockedExchange(&m_frameSerial,0);InterlockedExchange(&m_drawnFrame,0);InterlockedExchange(&m_presentedFrame,0);m_frameRate.Reset();
}

void CRenderManager::PrepareDisplay()
{
 if(JF360::MainThreadVideo())return;
 CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);
 CSharedLock lock(m_sharedSection);

//	if (m_bPauseDrawing) return;

    if (m_pRenderer)
		m_pRenderer->PrepareDisplay();
}

void CRenderManager::FlipPage(DWORD delay /* = 0LL*/, int source /*= -1*/, EFIELDSYNC sync /*= FS_NONE*/)
{
	DWORD timestamp = 0;

	if(delay > MAXPRESENTDELAY) delay = MAXPRESENTDELAY;

	if(delay > 0)
		timestamp = GetTickCount() + delay;


	if(!m_pRenderer) 
	{
		CLog::Log(LOGERROR, "%s called without a valid Renderer object", __FUNCTION__);
		return;
	}

	while(timestamp > GetTickCount()/* && !CThread::m_bStop*/)
		Sleep(1);

	CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);
 if(m_pRenderer){m_pRenderer->FlipPage();InterlockedExchange(&m_displaySerial,m_frameSerial);}
}

void CRenderManager::UnInit()
{
 CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);InterlockedExchange(&m_displaySerial,0);InterlockedExchange(&m_frameSerial,0);InterlockedExchange(&m_drawnFrame,0);InterlockedExchange(&m_presentedFrame,0);m_frameRate.Reset();
	m_bIsStarted = false;

	if (m_pRenderer)
	{
		m_pRenderer->UnInit();
		delete m_pRenderer; 
		m_pRenderer = NULL; 
	}
}

void CRenderManager::SetViewMode(int iViewMode)
{
 CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);
	CSharedLock lock(m_sharedSection);
	if (m_pRenderer)
		m_pRenderer->SetViewMode(iViewMode);
}

double CRenderManager::PresentedFPS(){CSingleExit releaseGraphics(g_graphicsContext);CSingleLock frame(m_frameSection);return m_frameRate.FPS(GetTickCount());}
