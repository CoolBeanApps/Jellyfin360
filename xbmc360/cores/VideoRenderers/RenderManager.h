#ifndef CRENDERMANAGER_H
#define CRENDERMANAGER_H

#include "BaseRenderer.h"
#include "RGBRenderer.h"
#include "jellyfin360/VideoMetrics.h"

#include "utils\SharedSection.h"
#include "utils/CriticalSection.h"

#define CONF_FLAGS_FULLSCREEN    0x10

enum EFIELDSYNC
{
	FS_NONE,
	FS_ODD,
	FS_EVEN,
	FS_BOTH
};

class CRenderManager
{
public:
	CRenderManager();
	~CRenderManager();

	void Update(bool bPauseDrawing);
	void RenderUpdate(bool clear, DWORD flags = 0, DWORD alpha = 255);
	bool PreInit();
	bool Configure(int width, int height, int d_width, int d_height, unsigned flags);
	bool IsConfigured();
	int GetImage(YV12Image *image);
 void ResetVideoFrame();
 bool HasVideoFrame()const{return m_frameSerial!=0;}
 bool HasRenderedFrame()const{return m_drawnFrame!=0;}
 bool HasPresentedFrame()const{return m_presentedFrame!=0;}
 void VideoFramePresented(){if(HasRenderedFrame()){m_frameRate.Presented((unsigned)m_drawnFrame,GetTickCount());InterlockedExchange(&m_presentedFrame,1);}}
 double PresentedFPS();
 void VideoFrameDrawn(){InterlockedExchange(&m_drawnFrame,m_displaySerial);}
 CCriticalSection& FrameSection(){return m_frameSection;}
	void ReleaseImage();
	void PrepareDisplay();
	void FlipPage(DWORD timestamp = 0L, int source = -1, EFIELDSYNC sync = FS_NONE);

	void SetViewMode(int iViewMode);

	void UnInit();
	float GetMaximumFPS() { return 60.0; };
	inline bool IsStarted() { return m_bIsStarted; }

protected:
	CBaseRenderer* m_pRenderer; // Current Renderer

	bool m_bPauseDrawing; // True if we should pause rendering
	DWORD m_dwPresentTime;
	bool m_bIsStarted;
	CSharedSection m_sharedSection;
 CCriticalSection m_frameSection;
 volatile LONG m_displaySerial;
 volatile LONG m_frameSerial,m_drawnFrame,m_presentedFrame;DWORD m_imageGraphicsDepth;
 JF360::PresentedFrameRate m_frameRate;
};

extern CRenderManager g_renderManager;

#endif //CRENDERMANAGER_H
