#include <xtl.h>
extern "C" DWORD __stdcall XexGetModuleHandle(const char* name,HANDLE* module);
#include <winsockx.h>
#define CURL CURL_HANDLE
#include <curl/curl.h>
#undef CURL
#include "GUIWindowHome.h"
#include "jellyfin360/JellyfinUI.h"
#include "jellyfin360/DirectNative.h"
#include "jellyfin360/UpdateNative.h"
#include "jellyfin360/Version.h"
#include "jellyfin360/Diagnostics.h"
#include "jellyfin360/BugReport.h"
#include "jellyfin360/PlaybackQuality.h"
#include "jellyfin360/VideoMetrics.h"
#include "jellyfin360/PlaybackTimeline.h"
#include "jellyfin360/TVState.h"
#include "jellyfin360/LiveTV.h"
#include "jellyfin360/PlaybackFeedback.h"
#include "jellyfin360/BrandingMedia.h"
#include "jellyfin360/CaptionAppearance.h"
#include "jellyfin360/MusicQueue.h"
#include "jellyfin360/MusicTransport.h"
#include "guilib/GUIButtonControl.h"
#include "guilib/GUIFontManager.h"
#include "jellyfin360/SeriesPlayback.h"
#include "guilib/GUITextBox.h"
#include "guilib/GUIInfoManager.h"
#include "guilib/GUISound.h"
#include "guilib/dialogs/GUIDialogFileBrowser.h"
#include "MediaManager.h"
#include "music/tags/MusicInfoTag.h"
#include "jellyfin360/JellyfinDirectory.h"
#include "filesystem/CurlSessionPool.h"
#include "filesystem/CurlFile.h"
#include "filesystem/File.h"
#include "URL.h"
#include "Application.h"
#include "xbox/XBKernalExports.h"
#include "guilib/GUIWindowManager.h"
#include "guilib/GUIBaseContainer.h"
#include "guilib/GUIProgressControl.h"
#include "guilib/GUIImage.h"
#include "guilib/GUILabelControl.h"
#include "cores/VideoRenderers/RenderManager.h"
#include "guilib/GUITextureD3D.h"
#include "utils/TimeUtils.h"
#include "guilib/GUIDialog.h"
#include "guilib/dialogs/GUIDialogSelect.h"
#include "guilib/dialogs/GUIDialogKeyboard.h"
#include "guilib/dialogs/GUIDialogOK.h"
#include "guilib/tinyxml/tinyxml.h"
#include "FileItem.h"
#include "video/VideoInfoTag.h"
#include "utils/XEXUtils.h"
#include "utils/SingleLock.h"
#include "utils/CriticalSection.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <set>

namespace {
extern "C" int xbmc_curl_sockopt_cb(void*,curl_socket_t,curlsocktype);
const int WAIT_WINDOW=13701,CONTROLS_WINDOW=13700,OPTIONS_WINDOW=13702,ART_WINDOW=13703,STYLE_WINDOW=13704,MUSIC_WINDOW=13705,INTRO_WINDOW=13706,DEBUG_WINDOW=13707,UPDATE_NOTICE_WINDOW=13708,LIVE_FAVORITES_WINDOW=13709,CAPTION_COLOR_WINDOW=13710;
bool busy=false,videoTransition=false,focusTimeline=false;
bool quietEpisodeHandoff=false,heldEpisodeFrame=false;
DWORD episodeHandoffAt=0;
CCriticalSection logLock;
std::vector<std::string> debugLines;DWORD ratingUntil=0;bool musicOpen=false,introRunning=false;volatile LONG pendingNext=0;
JF360::SeekFeedback seekFeedback;
std::string lastPlayerError; DWORD lastErrorTime=0; volatile LONG pendingFailure=0;
std::string T(const TiXmlElement* e,const char* name) {const TiXmlElement* v=e?e->FirstChildElement(name):NULL;return v&&v->GetText()?v->GetText():"";}
CGUIWindowHome* HomeWindow(){return (CGUIWindowHome*)g_windowManager.GetWindow(WINDOW_HOME);}
void Prop(const char* key,const std::string& value){CGUIWindowHome* w=HomeWindow();if(w)w->SetProperty(key,value.c_str());}
struct Preferences {
 std::string quality,accent,selector,captionSize,captionStyle,captionColor,captionFont,musicView,savedBridge,savedName,savedArtwork;
 std::map<std::string,int> videoBitrates;
 int pauseMinutes,musicRepeat,stickDeadzone;
 bool menuMotion,introEnabled,musicShuffle,autoplayEpisodes,liveFavorites,skipSections,preloadEpisodes;
 int VideoBitrate(const std::string& preset) const{
  const JF360::QualityPreset* quality=JF360::FindVideoQuality(preset);
  if(!quality)return 0;
  std::map<std::string,int>::const_iterator configured=videoBitrates.find(preset);
  return configured==videoBitrates.end()?quality->bitrate:configured->second;
 }
 Preferences():quality("480p"),accent("ff00b4e8"),selector("ffffffff"),captionSize("medium"),captionStyle("shadow"),captionColor("ffffffff"),captionFont("regular"),musicView("cover"),pauseMinutes(1),musicRepeat(0),stickDeadzone(55),menuMotion(true),introEnabled(true),musicShuffle(false),autoplayEpisodes(true),liveFavorites(false),skipSections(false),preloadEpisodes(true){}
 void Load(){TiXmlDocument d;if(d.LoadFile("D:\\jellyfin360-settings.xml")){const TiXmlElement* r=d.RootElement();quality=T(r,"quality");accent=T(r,"accent");selector=JF360::SelectorColor(T(r,"selector"));
  if(!T(r,"captionSize").empty())captionSize=T(r,"captionSize");if(!T(r,"captionStyle").empty())captionStyle=T(r,"captionStyle");if(!T(r,"pauseMinutes").empty())pauseMinutes=atoi(T(r,"pauseMinutes").c_str());
  if(!T(r,"musicView").empty())musicView=T(r,"musicView");
  liveFavorites=T(r,"liveFavorites")=="true";
  const std::string skip=T(r,"skipSections");
  // A partially enabled legacy setup should never start skipping more segments on upgrade.
  skipSections=skip.empty()?(T(r,"autoSkipIntro")=="true"&&T(r,"autoSkipRecap")=="true"&&T(r,"autoSkipOutro")=="true"):skip=="true";
  preloadEpisodes=T(r,"preloadEpisodes")!="false";
  menuMotion=T(r,"menuMotion")!="false";
  unsigned count;
  const JF360::QualityPreset* presets=JF360::VideoQualities(count);
  for(unsigned i=0;i<count;++i){
   const std::string key=std::string("videoBitrate")+presets[i].id;
   const int bps=JF360::ValidVideoBitrate(T(r,key.c_str()));
   if(bps)videoBitrates[presets[i].id]=bps;
  }
  if(!T(r,"captionColor").empty())captionColor=T(r,"captionColor");else if(captionStyle=="yellow")captionColor="ffffe66d";
  if(!T(r,"captionFont").empty())captionFont=T(r,"captionFont");
  musicRepeat=atoi(T(r,"musicRepeat").c_str());musicShuffle=T(r,"musicShuffle")=="true";if(!T(r,"stickDeadzone").empty())stickDeadzone=atoi(T(r,"stickDeadzone").c_str());autoplayEpisodes=T(r,"autoplayEpisodes")!="false";
  introEnabled=T(r,"introEnabled")!="false";savedBridge=T(r,"savedBridge");savedName=T(r,"savedName");savedArtwork=T(r,"savedArtwork");
 }
  if(quality=="2160p")quality="1080p";
  if(!JF360::FindVideoQuality(quality))quality="480p";
  if(accent.size()!=8||accent.find_first_not_of("0123456789abcdefABCDEF")!=std::string::npos)accent="ff00b4e8";
  if(accent=="ffeb526b")accent="ffe50914";
  if(captionSize!="small"&&captionSize!="medium"&&captionSize!="large")captionSize="medium";
  if(captionStyle=="yellow")captionStyle="shadow";
  if(captionStyle!="shadow"&&captionStyle!="box"&&captionStyle!="plain")captionStyle="shadow";
  if(!JF360::CaptionColorValid(captionColor))captionColor="ffffffff";
  if(captionFont!="regular"&&captionFont!="bold"&&captionFont!="mono")captionFont="regular";
  if(musicView!="split"&&musicView!="cover"&&musicView!="backdrop")musicView="cover";
  if(musicRepeat<0||musicRepeat>2)musicRepeat=0;if(stickDeadzone!=35&&stickDeadzone!=45&&stickDeadzone!=55&&stickDeadzone!=65&&stickDeadzone!=75)stickDeadzone=55;
  if(pauseMinutes!=0&&pauseMinutes!=1&&pauseMinutes!=5&&pauseMinutes!=10)pauseMinutes=1;Apply();
 }
 void Apply(){
  Prop("jf.menuMotion",menuMotion?"1":"0");
  Prop("jf.motionSetting",menuMotion?"Menu motion  On":"Menu motion  Off");
  Prop("jf.buildlabel",JF360_VERSION "  |  Xbox 360");
  Prop("jf.tvfavorites",liveFavorites?"Favorites only: On":"Favorites only: Off");
  char zone[80];_snprintf(zone,sizeof(zone),"Left stick dead zone: %d%%",stickDeadzone);Prop("jf.deadzoneSetting",zone);
  char pause[80];
  if(pauseMinutes)_snprintf(pause,sizeof(pause),"Artwork screensaver  %d min",pauseMinutes);
  Prop("jf.pauseArtworkSetting",pauseMinutes?pause:"Artwork screensaver  Off");
  Prop("jf.musicView",musicView);Prop("jf.musicViewLabel",musicView=="split"?"Split view":musicView=="backdrop"?"Backdrop view":"Cover view");unsigned rgb=strtoul(accent.c_str()+2,NULL,16);unsigned luma=(((rgb>>16)&255)*2126+((rgb>>8)&255)*7152+(rgb&255)*722)/10000;Prop("jf.accentText",luma>135?"ff101014":"ffffffff");Prop("jf.accent",accent);Prop("jf.selector",selector);const char* selectorName=selector=="ffffffff"?"White":selector=="ff00b4e8"?"Jellyfin blue":selector=="ffaa5cc3"?"Purple":selector=="ff43d69a"?"Green":selector=="ffffa640"?"Orange":selector=="ffe50914"?"Netflix red":"Custom";Prop("jf.selectorName",selectorName);for(int key=0;key<10;key++){char property[24];_snprintf(property,sizeof(property),"jf.key%d",key);Prop(property,std::string(1,"1234567890"[key]));}Prop("jf.quality",quality);Prop("jf.captionSize",captionSize);Prop("jf.captionStyle",captionStyle);Prop("jf.captionColor",captionColor);Prop("jf.captionFont",captionFont);Prop("jf.captionShadow",captionStyle=="shadow"?"ff000000":"00000000");Prop("jf.logosetting",std::string("App logo: ")+(JF360::LogoMode()=='1'?"Custom PNG":JF360::LogoMode()=='3'?"Hidden":"Server"));Prop("jf.applogo",JF360::StartupLogo());Prop("jf.saverSetting",pauseMinutes==0?"Off":pauseMinutes==10?"After 10 minutes paused":"After 5 minutes paused");
  Prop("jf.introSetting",introEnabled?"Custom intro: On":"Custom intro: Off");
  const char* files[]={"background.png","fallback-wide.png","fallback-poster.png"};const char* properties[]={"jf.themebackground","jf.fallbackwide","jf.fallbackposter"};const char* defaults[]={"jf-background.png","jf-wide-fallback.png","jf-poster-fallback.png"};for(int i=0;i<3;i++){std::string path=std::string("D:\\theme\\")+files[i];Prop(properties[i],XFILE::CFile::Exists(path.c_str())?path:defaults[i]);}
 }
 void Save(){TiXmlDocument d;TiXmlElement* r=new TiXmlElement("settings");d.LinkEndChild(r);char minutes[8];_snprintf(minutes,sizeof(minutes),"%d",pauseMinutes);
  const char* names[]={"quality","accent","captionSize","captionStyle","pauseMinutes","menuMotion","introEnabled","savedBridge","savedName","savedArtwork","musicView","selector","musicRepeat","musicShuffle","stickDeadzone","autoplayEpisodes","liveFavorites","captionColor","captionFont","skipSections","preloadEpisodes"};
  std::string values[]={quality,accent,captionSize,captionStyle,minutes,menuMotion?"true":"false",introEnabled?"true":"false",savedBridge,savedName,savedArtwork,musicView,selector,musicRepeat==2?"2":musicRepeat==1?"1":"0",musicShuffle?"true":"false",stickDeadzone==35?"35":stickDeadzone==45?"45":stickDeadzone==65?"65":stickDeadzone==75?"75":"55",autoplayEpisodes?"true":"false",liveFavorites?"true":"false",captionColor,captionFont,skipSections?"true":"false",preloadEpisodes?"true":"false"};
  for(size_t i=0;i<sizeof(names)/sizeof(names[0]);i++){TiXmlElement* e=new TiXmlElement(names[i]);e->LinkEndChild(new TiXmlText(values[i].c_str()));r->LinkEndChild(e);}
  for(std::map<std::string,int>::const_iterator i=videoBitrates.begin();i!=videoBitrates.end();++i){
   const std::string key="videoBitrate"+i->first;
   char bitrate[16];_snprintf(bitrate,sizeof(bitrate),"%d",i->second);
   TiXmlElement* e=new TiXmlElement(key.c_str());
   e->LinkEndChild(new TiXmlText(bitrate));r->LinkEndChild(e);
  }
  if(!d.SaveFile("D:\\jellyfin360-settings.xml"))JF360::NoticeUI("Could not save preferences.","Check that the app folder is writable.");Apply();}
} prefs;
const int BUG_REPORT_WINDOW = 13711;
const char BUG_REPORT_QR[] = "D:\\jfin360-report-qr.png";

class BugReportDialog : public CGUIDialog {
  struct Job {
    JF360::BugReport::Operation operation;
    JF360::BugReport::Report report;
    std::string text;
    JF360::BugReport::Response response;
    volatile LONG cancel, done;
    Job(JF360::BugReport::Operation type, const JF360::BugReport::Report& report)
      :operation(type),report(report),cancel(0),done(0){}
    static DWORD WINAPI Run(LPVOID opaque) {
      Job& job = *static_cast<Job*>(opaque);
      try { job.response=JF360::BugReport::Request(job.operation,job.report,job.text,&job.cancel); }
      catch (const std::exception&) { job.response.error="Could not complete the bug report request."; }
      InterlockedExchange(&job.done,1);
      return 0;
    }
  };

  Job* m_job;
  HANDLE m_thread;
  JF360::BugReport::Report m_report;
  std::string m_text;
  DWORD m_pollAt, m_retryAt;
  bool m_summary, m_excerpt, m_closing, m_blocked, m_phoneSaved, m_txtSaved;

  bool CanSend() const {
    return !m_report.id.empty() && !m_txtSaved && !m_blocked && !m_closing && !m_retryAt;
  }
  void RefreshControls() {
    const bool uploading=m_job && m_job->operation==JF360::BugReport::UploadDiagnostics;
    const bool canEdit=CanSend() && m_text.empty();
    const int controls[]={11,12,13,14};
    const bool enabled[]={canEdit,canEdit,CanSend()&&!m_job,!uploading&&!m_closing};
    for (size_t n=0; n<sizeof(controls)/sizeof(controls[0]); ++n) {
      CGUIControl* control=const_cast<CGUIControl*>(GetControl(controls[n]));
      if (control) control->SetEnabled(enabled[n]);
    }
    Prop("jf.bugsummary",m_summary?"Technical summary: On":"Technical summary: Off");
    Prop("jf.bugexcerpt",m_excerpt?"Recent diagnostic events: On":"Recent diagnostic events: Off");
    Prop("jf.bugsend",m_text.empty()?"Send Xbox diagnostics":"Retry Xbox upload");
    Prop("jf.bugclose",m_txtSaved?"Done":"Close");
    Prop("jf.bugphone",m_phoneSaved?"Phone description saved":"Phone description awaiting submission");
    Prop("jf.bugxbox",m_txtSaved?"Xbox diagnostics saved":"Xbox diagnostics ready to send");
  }
  void ClearQr() {
    Prop("jf.bugqr","");
    Prop("jf.bugcode","");
    DeleteFileA(BUG_REPORT_QR);
  }
  bool ShowQr() {
    try {
      const std::string png=JF360::BugReport::QrPng(m_report);
      if (png.empty()) return false;
      FILE* file=std::fopen(BUG_REPORT_QR,"wb");
      if (!file) return false;
      bool saved=std::fwrite(png.data(),1,png.size(),file)==png.size();
      if (std::fclose(file)!=0) saved=false;
      if (!saved) { DeleteFileA(BUG_REPORT_QR); return false; }
      Prop("jf.bugcode",m_report.id);
      Prop("jf.bugqr",BUG_REPORT_QR);
      return true;
    }catch(const std::exception&) {
      DeleteFileA(BUG_REPORT_QR);
      return false;
    }
  }
  std::string DiagnosticText() const {
    std::string text="Unofficial JFin 360 diagnostic report\n\n";
    text+="App version: " JF360_VERSION "\n";
    text+="Report date (UTC): "+m_report.date+"\n";
    if (m_summary) {
      text+="Configured quality: "+prefs.quality+"\n";
      text+=std::string("Update channel: ")+JF360::Update::ChannelId(JF360::GetUpdateView().settings.channel)+"\n";
      text+="Previous session: "+JF360::BugReport::PreviousSessionState("D:\\jellyfin360-last-session.txt")+"\n";
    }
    if (m_excerpt) {
      const std::string events=JF360::BugReport::SafeLogExcerpt("D:\\jellyfin360.log");
      text+="\nRecent diagnostic events\n";
      text+=events.empty()?"No matching diagnostic events.\n":events;
    }
    return text;
  }
  void Start(JF360::BugReport::Operation operation) {
    if (m_job) return;
    m_job=new Job(operation,m_report);
    if (operation==JF360::BugReport::UploadDiagnostics) {
      if (m_text.empty()) m_text=DiagnosticText();
      m_job->text=m_text;  // Retry the same ID, date, and bytes.
      Prop("jf.bugstatus","Sending Xbox diagnostics...");
    }
    m_thread=CreateThread(NULL,128*1024,Job::Run,m_job,0,NULL);
    if (!m_thread) {
      delete m_job;
      m_job=NULL;
      m_pollAt=GetTickCount()+5000;
      Prop("jf.bugstatus","Could not start the report request.");
    }
    RefreshControls();
  }
  void Complete() {
    WaitForSingleObject(m_thread,INFINITE);
    CloseHandle(m_thread);
    m_thread=NULL;
    const bool upload=m_job->operation==JF360::BugReport::UploadDiagnostics;
    const JF360::BugReport::Response response=m_job->response;
    delete m_job;
    m_job=NULL;
    if (m_closing) { Close(); return; }

    const DWORD now=GetTickCount();
    const DWORD delay=response.httpStatus==429?(response.retryAfterSeconds?response.retryAfterSeconds:10)*1000:5000;
    m_pollAt=now+delay;
    if (response.httpStatus==410) {
      m_blocked=true;
      m_report=JF360::BugReport::Report();
      ClearQr();
      Prop("jf.bugstatus",response.error);
    }else if (response.error.empty()) {
      const bool firstUpload=!m_txtSaved && response.txtSaved;
      m_phoneSaved=response.detailsSaved;
      m_txtSaved=response.txtSaved;
      if (m_phoneSaved && m_txtSaved)
        Prop("jf.bugstatus","Your written report and Xbox diagnostics were saved together.");
      else if (firstUpload)
        Prop("jf.bugstatus","Xbox diagnostics received. You can still scan to add your written report.");
      if (firstUpload) {
        SET_CONTROL_FOCUS(14,0);
      }
    }else if (upload) {
      if (response.httpStatus==429) m_retryAt=now+delay;
      if (response.httpStatus==409) m_blocked=true;
      Prop("jf.bugstatus",response.error);
    }
    RefreshControls();
  }
public:
  BugReportDialog():CGUIDialog(BUG_REPORT_WINDOW,"JellyfinBugReport.xml"),m_job(NULL),m_thread(NULL),
    m_pollAt(0),m_retryAt(0),m_summary(true),m_excerpt(false),m_closing(false),m_blocked(false),
    m_phoneSaved(false),m_txtSaved(false){}
  ~BugReportDialog() {
    if (m_thread) {
      InterlockedExchange(&m_job->cancel,1);
      WaitForSingleObject(m_thread,INFINITE);
      CloseHandle(m_thread);
      delete m_job;
    }
  }
  virtual bool OnBack(int) {
    if (m_job) {
      if (m_job->operation==JF360::BugReport::UploadDiagnostics) return true;
      m_closing=true;
      InterlockedExchange(&m_job->cancel,1);
      Prop("jf.bugstatus","Closing report...");
      RefreshControls();
    }else {
      m_closing=true;
      Close();
    }
    return true;
  }
  virtual bool OnMessage(CGUIMessage& message) {
    if (message.GetMessage()==GUI_MSG_WINDOW_INIT) {
      const bool handled=CGUIDialog::OnMessage(message);
      if (!GetControl(14)) return handled;
      m_closing=m_excerpt=m_blocked=m_phoneSaved=m_txtSaved=false;
      m_summary=true;
      m_text.clear();
      m_retryAt=0;
      ClearQr();
      m_report=JF360::BugReport::NewReport();
      if (!m_report.id.empty() && ShowQr()) {
        Prop("jf.bugstatus","Scan the QR code to add your written report.");
      }else {
        m_report=JF360::BugReport::Report();
        Prop("jf.bugstatus","Could not create a report QR code. Check that app storage is writable.");
      }
      m_pollAt=GetTickCount()+5000;
      RefreshControls();
      return handled;
    }
    if (message.GetMessage()==GUI_MSG_WINDOW_DEINIT) ClearQr();
    if (message.GetMessage()==GUI_MSG_CLICKED) {
      const int id=message.GetSenderId();
      if (id==14) return OnBack(0);
      if (CanSend()) {
        if (id==11 && m_text.empty()) m_summary=!m_summary;
        if (id==12 && m_text.empty()) m_excerpt=!m_excerpt;
        if (id==13 && !m_job) Start(JF360::BugReport::UploadDiagnostics);
        RefreshControls();
      }
      return true;
    }
    return CGUIDialog::OnMessage(message);
  }
  virtual void FrameMove() {
    CGUIDialog::FrameMove();
    if (m_job && InterlockedCompareExchange(&m_job->done,0,0)) Complete();
    const DWORD now=GetTickCount();
    if (m_retryAt && (LONG)(now-m_retryAt)>=0) {
      m_retryAt=0;
      RefreshControls();
    }
    if (!m_job && !m_report.id.empty() && !m_closing && !(m_phoneSaved&&m_txtSaved) &&
        (LONG)(now-m_pollAt)>=0) Start(JF360::BugReport::CheckReport);
  }
};

void OpenBugReport() {
  if (!g_windowManager.GetWindow(BUG_REPORT_WINDOW)) g_windowManager.Add(new BugReportDialog());
  ((CGUIDialog*)g_windowManager.GetWindow(BUG_REPORT_WINDOW))->DoModal();
}

std::string liveSearch,liveView="channels";
std::string LivePath(){return std::string("jellyfin://livetv/?favorites=")+(prefs.liveFavorites?"true":"false")+"&view="+liveView+"&term="+JF360::Encode(liveSearch);}

struct Detail {
 std::string id,type,title,plot,poster,backdrop,logo,detailArt,screensaverArt,next,meta,credits,rating,series,episodeHeader,path,artist,album,seriesId,seasonId,continueId,continueTitle,channelName,channelNumber,channelLogo;
 std::vector<JF360::MediaSegment> segments;
 double duration,resume;
 std::string sourceId;bool book;int preferredSubtitle;std::vector<int> audioIds;std::vector<std::string> audioLabels;
 std::vector<int> subIds;std::vector<std::string> subLabels;std::vector<bool> subText;
 std::vector<double> chapters;std::vector<std::string> chapterNames;
 Detail():book(false),preferredSubtitle(-1),duration(0),resume(0){}
};
Detail detail,playing,hero,pendingHero;
std::vector<std::string> liveChannels;std::string liveScope;DWORD liveHeaderUntil=0,liveChannelsAt=0;volatile LONG pendingLiveReturn=0;
JF360::MusicQueue musicQueue;std::string musicQueueTitle;
JF360::EpisodeAutoplay episodeAutoplay;JF360::SegmentSkipper segmentSkipper;volatile LONG pendingSegmentSkip=0;double pendingSegmentEnd=0;std::string pendingSegmentSession,pendingSegmentType;std::map<std::string,Detail> watchedEpisodes;std::map<std::string,DWORD> watchedAt;std::map<std::string,Detail> watchedItems;std::map<std::string,DWORD> watchedItemAt;std::string watchConnection;volatile LONG pendingEpisodeNext=0,pendingEpisodeReturn=0;std::string pendingEpisodeItem;bool pauseControlsShown=false;DWORD episodeOverlayUntil=0;
std::vector<Detail> showcase;
JF360::ArtworkIdle artworkIdle;
std::vector<JF360::CaptionCue> captions;
std::string captionItem,captionFailedItem;int captionTrack=-1,playBurnSubtitle=-1,captionFailedTrack=-1;DWORD captionFailedAt=0;
std::string failedReplayPath;double failedReplayAt=0;volatile LONG failedReplay=0;
std::string searchText,searchSent,searchForced;DWORD searchDue=0;

std::string playQuality="480p",playSession;
int playSubtitle=-1,playAudio=-1;
double playBase=0,sourceFrameRate=0;
int playVideoBitrate=0;
bool active=false,changing=false,videoStartPending=false;volatile LONG mainVideoOwner=0;
bool localVideoTestPending=false;bool playbackRecoveryUsed=false;DWORD playOpenedAt=0;double recoveryPosition=0;
std::string Clock(double seconds){int t=(int)(seconds<0?0:seconds);char b[48];if(t>=3600)_snprintf(b,sizeof(b),"%d:%02d:%02d",t/3600,t/60%60,t%60);else _snprintf(b,sizeof(b),"%d:%02d",t/60,t%60);return b;}
double Position(){return active?playBase+g_application.GetTime():0;}
// Local snapshots cover the short race between stopping and Jellyfin saving UserData.
// Scope them to the signed-in account, including credentials changed on the same server.
void WatchScope(){JF360::Config c;if(!JF360::Connection(c))return;std::string scope=c.server+"|"+c.userId+"|"+c.token;if(scope!=watchConnection){watchConnection=scope;watchedEpisodes.clear();watchedAt.clear();watchedItems.clear();watchedItemAt.clear();}}
void RememberEpisode(bool ended=false){
 if(!active||playing.id.empty()||(playing.type=="Audio"&&!playing.book)||playing.type=="TvChannel")return;
 WatchScope();Detail latest=playing;latest.resume=JF360::ClampPlaybackTime(g_application.IsPlaying()?Position():recoveryPosition,latest.duration);
 if(ended&&latest.duration>0&&latest.resume>=latest.duration-3)latest.resume=latest.duration;
 watchedItems[latest.id]=latest;watchedItemAt[latest.id]=GetTickCount();
 if(watchedItems.size()>256){watchedItemAt.erase(watchedItems.begin()->first);watchedItems.erase(watchedItems.begin());}
 if(latest.type!="Episode"||latest.seriesId.empty())return;
 watchedEpisodes[latest.seriesId]=latest;watchedAt[latest.seriesId]=GetTickCount();
 if(watchedEpisodes.size()>256){watchedAt.erase(watchedEpisodes.begin()->first);watchedEpisodes.erase(watchedEpisodes.begin());}
}
void ReturnToEpisode(){if(!playing.id.empty()&&(playing.type!="Audio"||playing.book)&&playing.type!="TvChannel"){CGUIWindowHome* home=HomeWindow();if(home)home->PlaybackReturn(playing.id);}}

int Select(const char* heading,const std::vector<std::string>& labels){CGUIDialogSelect* d=(CGUIDialogSelect*)g_windowManager.GetWindow(WINDOW_DIALOG_SELECT);if(!d)return -1;d->Reset();d->SetHeading(std::string(heading));for(size_t i=0;i<labels.size();i++)d->Add(labels[i].c_str());d->DoModal();return d->GetSelectedLabel();}
void SelectPreviousUpdate(const JF360::UpdateView& update){
 if(update.busy||update.ready)return;
 if(active||g_application.IsPlaying()){
  JF360::NoticeUI("Stop playback before installing an older version.");
  return;
 }
 const std::vector<std::string> versions=JF360::PreviousUpdateVersions();
 if(versions.empty()){
  JF360::NoticeUI("No previous versions are listed for this channel.","Choose Check for updates to refresh the list.");
  return;
 }
 int row=Select("Previous versions",versions);
 if(row<0||(size_t)row>=versions.size())return;

 const std::string heading="Install older version "+versions[row]+"?";
 std::vector<std::string> choices;
 choices.push_back("Cancel");
 choices.push_back("Download, install and restart");
 if(Select(heading.c_str(),choices)!=1)return;
 std::string error;
 if(!JF360::InstallPreviousUpdate(versions[row],error))JF360::NoticeUI(error);
}
void UpdateSeekFeedback(){CGUIWindowHome* w=HomeWindow();if(!w)return;bool visible=active&&playing.type!="Audio"&&seekFeedback.Visible(GetTickCount());w->SetProperty("jf.seekback",visible&&seekFeedback.Direction()<0);w->SetProperty("jf.seekforward",visible&&seekFeedback.Direction()>0);}
std::string ChapterAt(double seconds){std::string label;for(size_t i=0;i<playing.chapters.size();i++)if(playing.chapters[i]<=seconds)label=playing.chapterNames[i];return label;}
void UpdatePosition(){
 UpdateSeekFeedback();
 // Avoid copying episode metadata and rebuilding dozens of unchanged properties every GUI draw.
 static DWORD updated=0,remembered=0;static std::string session;static bool paused=false;
 DWORD now=GetTickCount();bool hold=g_application.IsPaused();
 if(active&&playing.type!="Audio"&&!changing&&session==playSession&&paused==hold&&(DWORD)(now-updated)<50)return;
 updated=now;session=playSession;paused=hold;
 if((DWORD)(now-remembered)>=500){RememberEpisode();remembered=now;}
 Prop("jf.playtitle",playing.series.empty()?playing.title:playing.series);Prop("jf.playepisode",playing.type=="Episode"?playing.title:"");Prop("jf.playlogo",playing.logo);Prop("jf.playrating",playing.rating);CGUIWindowHome* w=HomeWindow();if(!w)return;
 w->SetProperty("jf.haschapters",active&&playing.type!="TvChannel");w->SetProperty("jf.chapterdata",!playing.chapters.empty());w->SetProperty("jf.multiaudio",active&&playing.type!="Audio"&&playing.audioIds.size()>1);w->SetProperty("jf.audiobook",active&&playing.book);
 bool live=active&&playing.type=="TvChannel";w->SetProperty("jf.livetv",live);w->SetProperty("jf.liveheader",live&&(LONG)(liveHeaderUntil-GetTickCount())>0);Prop("jf.channelname",live?playing.channelName:"");Prop("jf.channelnumber",live?playing.channelNumber:"");Prop("jf.channellogo",live?playing.channelLogo:"");
 double at=Position(),begin=0,end=0;bool range=active&&g_application.m_pPlayer&&g_application.m_pPlayer->GetReplayRange(begin,end);
 if(active)recoveryPosition=at;
 bool buffering=active&&g_application.m_pPlayer&&g_application.m_pPlayer->IsBuffering();
 w->SetProperty("jf.videoload",videoTransition);w->SetProperty("jf.hasnext",playing.type=="Audio"?musicQueue.Next(false)>=0:!playing.next.empty());w->SetProperty("jf.playback",active||changing);
 w->SetProperty("jf.paused",active&&g_application.IsPaused()&&!buffering);w->SetProperty("jf.bufferknown",range);
 w->SetProperty("jf.buffering",buffering&&!busy);Prop("jf.position",Clock(at)+" / "+Clock(playing.duration));Prop("jf.chapter",ChapterAt(at));
 // Packet history has absolute media timestamps. It is a reusable seek range, not a one-second decoder queue estimate.
 Prop("jf.bufferstatus",range?std::string("Available locally: ")+Clock(playBase+begin)+" - "+Clock(playBase+end):"");
 w->SetProperty("jf.playpercent",playing.duration>0?(int)(at*100/playing.duration):0);
 w->SetProperty("jf.bufferpercent",range&&playing.duration>0?(int)(min(playing.duration,playBase+end)*100/playing.duration):0);
 Prop("jf.caption",active?JF360::CaptionAt(captions,at):"");Prop("jf.currenttime",Clock(at));Prop("jf.totaltime",live?"LIVE":Clock(playing.duration));
 w->SetProperty("jf.music",active&&playing.type=="Audio");w->SetProperty("jf.ratingVisible",active&&playing.type!="Audio"&&!playing.rating.empty()&&(LONG)(ratingUntil-GetTickCount())>0);
 Prop("jf.musictitle",playing.title);Prop("jf.musicartist",playing.artist);Prop("jf.musicalbum",playing.album);Prop("jf.musiccover",playing.poster);
 w->SetProperty("jf.musicshuffle",musicQueue.Shuffled());Prop("jf.musicshufflelabel",musicQueue.Shuffled()?"Shuffle: On":"Shuffle: Off");
 Prop("jf.musicrepeat",musicQueue.Repeat()==2?"one":musicQueue.Repeat()==1?"all":"off");Prop("jf.musicrepeatlabel",musicQueue.Repeat()==2?"Repeat: One":musicQueue.Repeat()==1?"Repeat: All":"Repeat: Off");
 char queueInfo[80];_snprintf(queueInfo,sizeof(queueInfo),"%d / %d",musicQueue.Empty()?0:musicQueue.Cursor()+1,musicQueue.Size());Prop("jf.musicqueue",std::string(queueInfo)+"  "+musicQueueTitle);
 const JF360::MusicTrack* upcoming=musicQueue.At(musicQueue.Next(true));Prop("jf.musicnext",upcoming?std::string("Up next: ")+upcoming->title:"End of queue");
}
void CancelSearch();
void ExitApp(){CancelSearch();g_application.getApplicationMessenger().Quit();}
struct FetchJob {std::string url,response,account;long status;volatile LONG done,percent,cancel;bool ok;long timeout;CURLcode result;std::string failure;DWORD elapsed;FetchJob():status(0),done(0),percent(0),cancel(0),ok(false),timeout(45),result(CURLE_FAILED_INIT),elapsed(0){}};
FetchJob* searchJob=NULL;HANDLE searchThread=NULL;FetchJob* brandingJob=NULL;HANDLE brandingThread=NULL;int brandingStage=0;
FetchJob* logoJob=NULL;HANDLE logoThread=NULL;
FetchJob* episodeJob=NULL;HANDLE episodeThread=NULL;
FetchJob* relatedJob=NULL;HANDLE relatedThread=NULL;std::string relatedItem;
void CancelRelatedDiscovery(){if(relatedJob)InterlockedExchange(&relatedJob->cancel,1);}
size_t Receive(char* data,size_t a,size_t b,void* context){FetchJob* job=(FetchJob*)context;if(a&&b>2097152/a)return 0;size_t n=a*b;if(job->response.size()+n>2097152)return 0;job->response.append(data,n);return n;}
int Progress(void* context,double total,double now,double,double){FetchJob* job=(FetchJob*)context;if(total>0)InterlockedExchange(&job->percent,(LONG)(now*100/total));return job->cancel?1:0;}
DWORD WINAPI Fetch(LPVOID context){
 FetchJob* j=(FetchJob*)context;DWORD started=GetTickCount();
 JF360::Config config;
 if(!JF360::Connection(config)||!JF360::SameServer(config.server,j->url)){
  j->failure="The request does not belong to the signed-in Jellyfin server.";j->status=400;InterlockedExchange(&j->done,1);return 0;
 }
 j->account=config.server+"|"+config.userId;
 // Existing XML view requests are resolved inside this XEX. No /v1 request
 // reaches the network and there is no HTTP bridge running on the console.
 if(j->url.compare(config.server.size(),4,"/v1/")==0){
  j->ok=JF360::DirectFetch(config,j->url.substr(config.server.size()),j->response,j->failure,j->status,j->timeout,&j->cancel);
  j->result=CURLE_OK;j->elapsed=GetTickCount()-started;InterlockedExchange(&j->done,1);return 0;
 }

 CURL_HANDLE* easy=g_curlSessionPool.CreateIndependent();
 if(easy){
  char error[CURL_ERROR_SIZE]={0};
  curl_easy_setopt(easy,CURLOPT_URL,j->url.c_str());
  curl_easy_setopt(easy,CURLOPT_PROTOCOLS,(long)(CURLPROTO_HTTP|CURLPROTO_HTTPS));
  curl_easy_setopt(easy,CURLOPT_SSL_VERIFYPEER,1L);curl_easy_setopt(easy,CURLOPT_SSL_VERIFYHOST,2L);curl_easy_setopt(easy,CURLOPT_CAINFO,"D:\\cacert.pem");
  curl_slist* headers=NULL;headers=curl_slist_append(headers,("Authorization: "+JF360::DirectAuthorization(config)).c_str());curl_easy_setopt(easy,CURLOPT_HTTPHEADER,headers);
  curl_easy_setopt(easy,CURLOPT_FOLLOWLOCATION,0L);
  curl_easy_setopt(easy,CURLOPT_CONNECTTIMEOUT,8L);
  curl_easy_setopt(easy,CURLOPT_TIMEOUT,j->timeout);
  curl_easy_setopt(easy,CURLOPT_NOSIGNAL,1L);
  curl_easy_setopt(easy,CURLOPT_ERRORBUFFER,error);
  curl_easy_setopt(easy,CURLOPT_WRITEFUNCTION,Receive);
  curl_easy_setopt(easy,CURLOPT_WRITEDATA,j);
  curl_easy_setopt(easy,CURLOPT_NOPROGRESS,0L);
  curl_easy_setopt(easy,CURLOPT_PROGRESSFUNCTION,Progress);
  curl_easy_setopt(easy,CURLOPT_PROGRESSDATA,j);
  curl_easy_setopt(easy,CURLOPT_SOCKOPTFUNCTION,xbmc_curl_sockopt_cb);
  j->result=curl_easy_perform(easy);
  curl_easy_getinfo(easy,CURLINFO_RESPONSE_CODE,&j->status);
  j->failure=error[0]?error:curl_easy_strerror(j->result);
  j->ok=j->result==CURLE_OK&&j->status==200&&!j->response.empty();
  curl_easy_cleanup(easy);curl_slist_free_all(headers);
 }
 j->elapsed=GetTickCount()-started;InterlockedExchange(&j->done,1);return 0;
}
void CancelSearch(){if(searchThread){InterlockedExchange(&searchJob->cancel,1);WaitForSingleObject(searchThread,INFINITE);CloseHandle(searchThread);searchThread=NULL;delete searchJob;searchJob=NULL;}}
struct NextPreloadJob {
 JF360::Config config;
 std::string owner,ownerSession,id,quality,details,playback,stream,session;
 volatile LONG cancel,done,finished,claimed;
 bool ok,skipSections;
 int bitrate;
 double start;
 DWORD readyAt,scopeAt;
 NextPreloadJob():cancel(0),done(0),finished(0),claimed(0),ok(false),skipSections(false),bitrate(0),start(0),readyAt(0),scopeAt(0){}
};
NextPreloadJob* nextPreloadJob=NULL;HANDLE nextPreloadThread=NULL;std::string preloadAttemptSession;
DWORD WINAPI PrepareNextEpisode(LPVOID context){
 NextPreloadJob* job=(NextPreloadJob*)context;std::string response,error;long status=0;
 try {
  std::string route="/v1/preload.xml?id="+JF360::Encode(job->id)+"&quality="+JF360::Encode(job->quality);
  char bps[16];_snprintf(bps,sizeof(bps),"%d",job->bitrate);
  route+=std::string("&bitrate=")+bps;
  if(job->skipSections)route+="&skipintro=true&skiprecap=true";
  bool ok=JF360::DirectFetch(job->config,route,response,error,status,20,&job->cancel);
  TiXmlDocument doc;
  if(ok&&response.find("<!DOCTYPE")==std::string::npos&&response.find("<!ENTITY")==std::string::npos){
   doc.Parse(response.c_str());const TiXmlElement* root=doc.RootElement();
   const TiXmlElement* details=root?root->FirstChildElement("details"):NULL;
   const TiXmlElement* playback=root?root->FirstChildElement("playback"):NULL;
   const std::string start=T(root,"start");char* end=NULL;
   job->start=std::strtod(start.c_str(),&end);
   if(playback){job->session=T(playback,"session");job->stream=T(playback,"url");}
   if(!doc.Error()&&root&&std::string(root->Value())=="next"&&details&&playback&&T(details,"id")==job->id&&T(details,"type")=="Episode"&&
      end!=start.c_str()&&!*end&&job->start>=0&&job->start<=604800&&
      !job->session.empty()&&JF360::Query(job->stream,"jf360_session")==job->session&&JF360::SameServer(job->config.server,job->stream)&&JF360::IsMediaPath(job->stream)&&!job->cancel){
    TiXmlPrinter d,p;details->Accept(&d);playback->Accept(&p);job->details=d.CStr();job->playback=p.CStr();
    job->ok=XFILE::CCurlFile::Preload(job->stream,&job->cancel);
   }
  }
 }catch(const std::exception& e){error=e.what();}
 job->readyAt=GetTickCount();InterlockedExchange(&job->done,1);
 if(job->ok)JF360::CaptureLog(2,("Next episode buffered at "+Clock(job->start)).c_str());
 else if(!job->cancel)JF360::CaptureLog(3,"Next-episode preload unavailable; normal playback remains available");
 while(job->ok&&!job->cancel&&!job->claimed&&(DWORD)(GetTickCount()-job->readyAt)<60000)Sleep(25);
 if(!job->claimed){XFILE::CCurlFile::DiscardPreload(job->stream);JF360::DiscardNextPreparation(job->config,job->session);}
 InterlockedExchange(&job->finished,1);return 0;
}
void CancelNextPreload(){if(nextPreloadJob&&!nextPreloadJob->claimed)InterlockedExchange(&nextPreloadJob->cancel,1);}
void ShutdownNextPreload(){
 CancelNextPreload();if(!nextPreloadJob)return;
 WaitForSingleObject(nextPreloadThread,INFINITE);CloseHandle(nextPreloadThread);
 XFILE::CCurlFile::DiscardPreload(nextPreloadJob->stream);
 delete nextPreloadJob;nextPreloadJob=NULL;nextPreloadThread=NULL;
}
bool MatchesNextPreparation(const std::string& id){
 NextPreloadJob* job=nextPreloadJob;
 return job&&!job->cancel&&!job->claimed&&!job->finished&&job->id==id&&
        job->owner==playing.id&&job->ownerSession==playSession&&job->quality==prefs.quality&&
        job->skipSections==prefs.skipSections&&job->bitrate==prefs.VideoBitrate(job->quality)&&prefs.preloadEpisodes;
}
bool NextPreloadPending(const std::string& id){
 return MatchesNextPreparation(id)&&!InterlockedCompareExchange(&nextPreloadJob->done,0,0);
}
bool NextPreloadReady(const std::string& id){
 NextPreloadJob* job=nextPreloadJob;
 if(!MatchesNextPreparation(id)||!InterlockedCompareExchange(&job->done,0,0)||!job->ok||
    (DWORD)(GetTickCount()-job->readyAt)>=60000)return false;
 JF360::Config c;return JF360::Connection(c)&&c.server==job->config.server&&c.userId==job->config.userId&&c.token==job->config.token&&c.deviceId==job->config.deviceId;
}
bool PreparedNextDetails(const std::string& id,TiXmlDocument& doc){
 if(!NextPreloadReady(id))return false;doc.Parse(nextPreloadJob->details.c_str());return !doc.Error();
}
bool TakeNextPreparation(const std::string& id,const std::string& quality,double at,int subtitle,int audio,TiXmlDocument& doc){
 if(subtitle!=-1||audio!=-1||quality!=prefs.quality||!NextPreloadReady(id)||
    std::fabs(at-nextPreloadJob->start)>.001)return false;
 doc.Parse(nextPreloadJob->playback.c_str());if(doc.Error())return false;
 InterlockedExchange(&nextPreloadJob->claimed,1);return true;
}
void FinishNextPreparation(const std::string& stream){XFILE::CCurlFile::DiscardPreload(stream);}
void PollNextPreload(){
 if(nextPreloadJob&&InterlockedCompareExchange(&nextPreloadJob->finished,0,0)){
  WaitForSingleObject(nextPreloadThread,INFINITE);CloseHandle(nextPreloadThread);
  delete nextPreloadJob;nextPreloadJob=NULL;nextPreloadThread=NULL;
 }
 if(nextPreloadJob&&(DWORD)(GetTickCount()-nextPreloadJob->scopeAt)>=1000){
  nextPreloadJob->scopeAt=GetTickCount();JF360::Config c;
  if(!JF360::Connection(c)||c.server!=nextPreloadJob->config.server||c.userId!=nextPreloadJob->config.userId||c.token!=nextPreloadJob->config.token||c.deviceId!=nextPreloadJob->config.deviceId)CancelNextPreload();
 }
 bool handingOff=pendingEpisodeNext&&pendingEpisodeItem==playing.id;
 bool due=!changing&&playing.type=="Episode"&&prefs.preloadEpisodes&&prefs.autoplayEpisodes&&
          (handingOff||(active&&episodeAutoplay.PreloadDue(Position(),prefs.skipSections)));
 if(nextPreloadJob&&(!due||!MatchesNextPreparation(playing.next)))CancelNextPreload();
 if(!due){preloadAttemptSession.clear();return;}
 if(nextPreloadJob||!active||busy||videoStartPending||g_application.IsPaused()||!g_renderManager.HasPresentedFrame()||
    (g_application.m_pPlayer&&g_application.m_pPlayer->IsBuffering())||preloadAttemptSession==playSession)return;
 JF360::Config config;if(!JF360::Connection(config))return;
 nextPreloadJob=new NextPreloadJob();nextPreloadJob->config=config;nextPreloadJob->owner=playing.id;
 nextPreloadJob->ownerSession=playSession;nextPreloadJob->id=playing.next;nextPreloadJob->quality=prefs.quality;preloadAttemptSession=playSession;
 nextPreloadJob->skipSections=prefs.skipSections;nextPreloadJob->bitrate=prefs.VideoBitrate(nextPreloadJob->quality);
 nextPreloadThread=CreateThread(NULL,0,PrepareNextEpisode,nextPreloadJob,0,NULL);
 if(!nextPreloadThread){delete nextPreloadJob;nextPreloadJob=NULL;}
 else SetThreadPriority(nextPreloadThread,THREAD_PRIORITY_BELOW_NORMAL);
}
FetchJob* liveMetadataJob=NULL;HANDLE liveMetadataThread=NULL;std::string liveMetadataSession;DWORD liveMetadataDue=0;
void CancelLiveMetadata(){if(liveMetadataJob)InterlockedExchange(&liveMetadataJob->cancel,1);liveMetadataDue=GetTickCount()+60000;}
void PollLiveMetadata(){
 if(liveMetadataJob&&InterlockedCompareExchange(&liveMetadataJob->done,0,0)){
  WaitForSingleObject(liveMetadataThread,INFINITE);CloseHandle(liveMetadataThread);liveMetadataThread=NULL;
  if(active&&playing.type=="TvChannel"&&playSession==liveMetadataSession&&!changing&&liveMetadataJob->ok&&!liveMetadataJob->cancel){
   TiXmlDocument doc;doc.Parse(liveMetadataJob->response.c_str());const TiXmlElement* r=doc.RootElement();
   if(!doc.Error()&&r&&T(r,"id")==playing.id){playing.title=T(r,"title");playing.plot=T(r,"plot");playing.channelName=T(r,"channelname");playing.channelNumber=T(r,"channelnumber");playing.channelLogo=T(r,"channellogo");}
  }
  delete liveMetadataJob;liveMetadataJob=NULL;liveMetadataDue=GetTickCount()+60000;
 }
 if(liveMetadataJob||!active||changing||busy||playing.type!="TvChannel"||(LONG)(GetTickCount()-liveMetadataDue)<0)return;
 JF360::Config c;if(!JF360::Connection(c))return;liveMetadataJob=new FetchJob();liveMetadataJob->timeout=12;liveMetadataJob->url=c.server+"/v1/channel.xml?id="+JF360::Encode(playing.id);liveMetadataSession=playSession;
 liveMetadataThread=CreateThread(NULL,0,Fetch,liveMetadataJob,0,NULL);if(!liveMetadataThread){delete liveMetadataJob;liveMetadataJob=NULL;liveMetadataDue=GetTickCount()+60000;}
}

void QueueServerLogo(const std::string& url){
 if(logoJob)InterlockedExchange(&logoJob->cancel,1);
 if(url.empty()){DeleteFileA("D:\\theme\\server-logo.png");prefs.Apply();return;}
 if(logoJob)return;
 JF360::Config c;if(!JF360::Connection(c)||!JF360::SameServer(c.server,url))return;
 logoJob=new FetchJob();logoJob->url=url;logoJob->timeout=12;
 logoThread=CreateThread(NULL,0,Fetch,logoJob,0,NULL);if(!logoThread){delete logoJob;logoJob=NULL;}
}
void PollServerLogo(){
 if(!logoJob||!logoJob->done)return;
 JF360::Config c;bool valid=JF360::Connection(c)&&logoJob->account==c.server+"|"+c.userId&&JF360::SameServer(c.server,logoJob->url)&&!logoJob->cancel;
 const std::string& bytes=logoJob->response;
 if(valid&&logoJob->ok&&JF360::LogoPng((const unsigned char*)bytes.data(),bytes.size())){
  CreateDirectoryA("D:\\theme",NULL);const char* temp="D:\\theme\\server-logo.png.tmp";FILE* f=fopen(temp,"wb");bool ok=false;
  if(f){ok=fwrite(bytes.data(),1,bytes.size(),f)==bytes.size();if(fflush(f))ok=false;if(fclose(f))ok=false;}
  if(!ok||!MoveFileExA(temp,"D:\\theme\\server-logo.png",MOVEFILE_REPLACE_EXISTING))DeleteFileA(temp);
 }
 CloseHandle(logoThread);logoThread=NULL;delete logoJob;logoJob=NULL;prefs.Apply();
}
void SetHero(const Detail& value){hero=value;Prop("jf.herotitle",hero.title);Prop("jf.herologo",hero.logo);Prop("jf.heroplot",hero.plot);Prop("jf.herometa",hero.meta);Prop("jf.heroplay",hero.type=="Series"?"Browse series":hero.type=="CollectionFolder"||hero.id.empty()?"Open library":hero.resume>0?"Resume":"Play");Prop("jf.backdrop",hero.backdrop);}
Detail Feature(const TiXmlElement* r){Detail v;v.id=T(r,"id");v.path=T(r,"path");v.type=T(r,"type");v.book=v.type=="AudioBook"||T(r,"audiobook")=="true";if(v.book)v.type="Audio";v.title=T(r,"label");if(v.title.empty())v.title=T(r,"title");if(v.type=="Episode"&&!T(r,"series").empty())v.title=T(r,"series");v.plot=T(r,"plot");v.backdrop=T(r,"backdrop");v.logo=T(r,"logo");v.detailArt=T(r,"detailart");v.screensaverArt=T(r,"screensaverart");v.poster=T(r,"thumb");v.rating=T(r,"rating");v.credits=T(r,"credits");v.artist=T(r,"artist");v.album=T(r,"album");v.rating=T(r,"rating");v.series=T(r,"series");v.seriesId=T(r,"seriesid");v.seasonId=T(r,"seasonid");v.continueId=T(r,"continueid");v.continueTitle=T(r,"continuetitle");if(v.type=="Series"&&!v.continueId.empty())v.resume=atof(T(r,"continueresume").c_str())/10000000.0;v.episodeHeader=v.type=="Episode"?std::string("S")+T(r,"season")+" : E"+T(r,"episode")+"  "+T(r,"episodetitle"):"";v.meta=T(r,"year")+"   "+v.rating+"   "+T(r,"genres");v.resume=atof(T(r,"resume").c_str())/10000000.0;return v;}
const std::string& ArtworkImage(const Detail& slide){
 return slide.screensaverArt.empty()
  ? (slide.backdrop.empty()?slide.poster:slide.backdrop) : slide.screensaverArt;
}

class ArtworkDialog:public CGUIDialog {
 DWORD m_due;size_t m_index;int m_slot;
 std::vector<Detail> m_slides;
 void Advance(){
  if(m_slides.empty())return;
  const Detail& slide=m_slides[m_index%m_slides.size()];
  std::string prefix=m_slot?"jf.artB":"jf.artA";
  Prop((prefix+"image").c_str(),ArtworkImage(slide));Prop((prefix+"title").c_str(),slide.title);
  Prop((prefix+"logo").c_str(),slide.logo);Prop((prefix+"plot").c_str(),slide.plot);
  Prop((prefix+"meta").c_str(),slide.meta);Prop((prefix+"credits").c_str(),slide.credits);
  Prop("jf.artslot",m_slot?"B":"A");
  m_index++;m_slot=1-m_slot;m_due=GetTickCount()+14000;
 }
public:ArtworkDialog():CGUIDialog(ART_WINDOW,"JellyfinArtwork.xml"),m_due(0),m_index(0),m_slot(0){m_enableSound=false;}
 void Start(const Detail& fallback){
  m_slides.clear();
  for(size_t i=0;i<showcase.size();++i)
   if(!ArtworkImage(showcase[i]).empty())m_slides.push_back(showcase[i]);
  if(m_slides.empty()&&!ArtworkImage(fallback).empty())m_slides.push_back(fallback);
  if(!m_slides.empty())Show();
 }
 virtual bool OnMessage(CGUIMessage& msg){if(msg.GetMessage()==GUI_MSG_WINDOW_INIT){CGUIDialog::OnMessage(msg);m_slot=0;m_due=0;Advance();return true;}return CGUIDialog::OnMessage(msg);}
 virtual void FrameMove(){CGUIDialog::FrameMove();if((LONG)(GetTickCount()-m_due)>=0)Advance();}
 bool CoversPlayback(){
  return IsDialogRunning() && HasRendered() &&
    !IsAnimating(ANIM_TYPE_WINDOW_OPEN) && !IsAnimating(ANIM_TYPE_WINDOW_CLOSE);
 }
};
class CaptionColorDialog:public CGUIDialog {
 std::string m_original;
 void Refresh(){for(int n=0;n<3;n++){char key[40],value[64];_snprintf(key,sizeof(key),"jf.captionrgb%d",n);_snprintf(value,sizeof(value),"%s: %d",n==0?"Red":n==1?"Green":"Blue",JF360::CaptionColorChannel(prefs.captionColor,n));Prop(key,value);}Prop("jf.captionhex",std::string("#")+prefs.captionColor.substr(2));prefs.Apply();}
public:CaptionColorDialog():CGUIDialog(CAPTION_COLOR_WINDOW,"JellyfinCaptionColor.xml"){}
 virtual bool OnMessage(CGUIMessage& m){
  if(m.GetMessage()==GUI_MSG_WINDOW_INIT){m_original=prefs.captionColor;Refresh();return CGUIDialog::OnMessage(m);}
  if(m.GetMessage()==GUI_MSG_CLICKED){int id=m.GetSenderId();if(id==4){prefs.Save();Close();return true;}if(id==5){prefs.captionColor=m_original;prefs.Apply();Close();return true;}
   if(id>=6&&id<=11){const char* colors[]={"ffffffff","ffffe66d","ff00ffff","ff7dff8a","ffffa0e8","ff000000"};prefs.captionColor=colors[id-6];Refresh();return true;}}
  return CGUIDialog::OnMessage(m);
 }
 virtual bool OnAction(const CAction& a){int id=a.GetID(),focus=GetFocusedControlID();
  if(focus>=1&&focus<=3&&(id==ACTION_MOVE_LEFT||id==ACTION_MOVE_RIGHT||a.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER||a.GetButtonCode()==KEY_BUTTON_RIGHT_SHOULDER)){
   int direction=id==ACTION_MOVE_LEFT||a.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER?-1:1;
   int step=a.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER||a.GetButtonCode()==KEY_BUTTON_RIGHT_SHOULDER?16:1;
   prefs.captionColor=JF360::CaptionColorStep(prefs.captionColor,focus-1,direction*step);Refresh();return true;}
  if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){prefs.captionColor=m_original;prefs.Apply();Close();return true;}
  return CGUIDialog::OnAction(a);
 }
};
class CaptionStyleDialog:public CGUIDialog {
public:CaptionStyleDialog():CGUIDialog(STYLE_WINDOW,"JellyfinCaptionStyle.xml"){}
 virtual bool OnMessage(CGUIMessage& msg){if(msg.GetMessage()==GUI_MSG_CLICKED){int id=msg.GetSenderId();
  if(id>=1&&id<=3){const char* sizes[]={"small","medium","large"};prefs.captionSize=sizes[id-1];prefs.Save();return true;}
  if(id>=4&&id<=6){const char* styles[]={"shadow","box","plain"};prefs.captionStyle=styles[id-4];prefs.Save();return true;}
  if(id==8){if(!g_windowManager.GetWindow(CAPTION_COLOR_WINDOW))g_windowManager.Add(new CaptionColorDialog());((CGUIDialog*)g_windowManager.GetWindow(CAPTION_COLOR_WINDOW))->DoModal();return true;}
  if(id==9){std::vector<std::string> labels;labels.push_back("Regular");labels.push_back("Bold");labels.push_back("Monospace");int n=Select("Subtitle font",labels);if(n>=0&&n<3){const char* fonts[]={"regular","bold","mono"};prefs.captionFont=fonts[n];prefs.Save();}return true;}
  if(id==7){Close();return true;}}return CGUIDialog::OnMessage(msg);}
};
void CaptionStyle(){if(!g_windowManager.GetWindow(STYLE_WINDOW))g_windowManager.Add(new CaptionStyleDialog());((CGUIDialog*)g_windowManager.GetWindow(STYLE_WINDOW))->DoModal();}

bool NativeTrack(const Detail& d,int id){for(size_t n=0;n<d.subIds.size();n++)if(d.subIds[n]==id)return n<d.subText.size()&&d.subText[n];return false;}
struct CaptionJob {
 FetchJob request;std::string item,key,error;int track;unsigned generation;volatile LONG done;std::vector<JF360::CaptionCue> cues;
 CaptionJob():track(-1),generation(0),done(0){}
 static DWORD WINAPI Entry(LPVOID data){CaptionJob* job=(CaptionJob*)data;try{Fetch(&job->request);
  if(job->request.ok){TiXmlDocument doc;doc.Parse(job->request.response.c_str());const TiXmlElement* root=doc.RootElement();if(doc.Error()||!root||std::string(root->Value())!="captions")job->error="Jellyfin returned invalid subtitles.";
   else for(const TiXmlElement* e=root->FirstChildElement("cue");e&&job->cues.size()<10000;e=e->NextSiblingElement("cue")){JF360::CaptionCue cue;cue.start=atof(e->Attribute("start")?e->Attribute("start"):"-1");cue.end=atof(e->Attribute("end")?e->Attribute("end"):"-1");cue.text=e->GetText()?e->GetText():"";if(cue.start>=0&&cue.end>cue.start&&cue.text.size()<=2400)job->cues.push_back(cue);}
  }else job->error=job->request.failure.empty()?"Jellyfin could not load this subtitle track.":job->request.failure;
  }catch(const std::exception& e){job->error=e.what();}catch(...){job->error="Subtitle loading failed.";}
  job->request.response.clear();InterlockedExchange(&job->done,1);return 0;
 }
};
struct CachedCaption {std::string key;std::vector<JF360::CaptionCue> cues;};
std::vector<CachedCaption> captionCache;CaptionJob* captionJob=NULL;HANDLE captionThread=NULL;
std::string desiredCaptionItem,desiredCaptionKey,warmCaptionItem,warmCaptionKey;int desiredCaptionTrack=-1,warmCaptionTrack=-1;unsigned captionGeneration=0;bool captionPending=false;DWORD captionStatusUntil=0,warmCaptionDue=0;
std::string CaptionKey(const Detail& d,int index){JF360::Config c;if(!JF360::Connection(c))return "";char number[20];_snprintf(number,sizeof(number),"%d",index);return c.server+"|"+c.userId+"|"+c.token+"|"+d.id+"|"+d.sourceId+"|"+number;}
bool CachedTrack(const std::string& key,std::vector<JF360::CaptionCue>* output=NULL){for(size_t n=0;n<captionCache.size();++n)if(captionCache[n].key==key){if(output)*output=captionCache[n].cues;return true;}return false;}
void StartCaptionJob(){
 if(captionJob)return;
 bool selected=captionPending&&desiredCaptionTrack>=0;
 if(!selected&&(warmCaptionTrack<0||!active||playing.id!=warmCaptionItem||changing||videoStartPending||JF360::IsBusy()||(LONG)(GetTickCount()-warmCaptionDue)<0))return;
 std::string item=selected?desiredCaptionItem:warmCaptionItem,key=selected?desiredCaptionKey:warmCaptionKey;int index=selected?desiredCaptionTrack:warmCaptionTrack;
 if(!selected&&CachedTrack(key)){warmCaptionTrack=-1;return;}
 JF360::Config config;if(!JF360::Connection(config)){captionPending=false;warmCaptionTrack=-1;return;}std::string scope=config.server+"|"+config.userId+"|"+config.token+"|";
 if(key.compare(0,scope.size(),scope)){captionPending=false;warmCaptionTrack=-1;Prop("jf.captionstatus","");return;}
 CaptionJob* job=new CaptionJob();job->generation=captionGeneration;job->item=item;job->key=key;job->track=index;char track[20];_snprintf(track,sizeof(track),"%d",index);
 job->request.url=config.server+"/v1/captions.xml?id="+JF360::Encode(item)+"&index="+track;job->request.timeout=45;
 captionThread=CreateThread(NULL,0,CaptionJob::Entry,job,0,NULL);if(selected)captionPending=false;else warmCaptionTrack=-1;
 if(!captionThread){delete job;if(selected){Prop("jf.captionstatus","Could not start subtitle loading. Select the track to retry.");captionStatusUntil=GetTickCount()+6000;}return;}captionJob=job;
}
void CancelCaptionLoad(){++captionGeneration;captionPending=false;desiredCaptionItem.clear();desiredCaptionKey.clear();desiredCaptionTrack=-1;warmCaptionItem.clear();warmCaptionKey.clear();warmCaptionTrack=-1;if(captionJob)InterlockedExchange(&captionJob->request.cancel,1);Prop("jf.captionstatus","");}
void WarmCaptions(const Detail& d){
 warmCaptionTrack=-1;if(d.type=="Audio")return;int track=-1;
 for(size_t n=0;n<d.subIds.size();++n)if(d.subIds[n]>=0&&n<d.subText.size()&&d.subText[n]){if(track<0)track=d.subIds[n];if(d.subIds[n]==d.preferredSubtitle){track=d.preferredSubtitle;break;}}
 if(track<0)return;std::string key=CaptionKey(d,track);if(key.empty()||CachedTrack(key)||(captionJob&&!captionJob->request.cancel&&captionJob->key==key))return;
 warmCaptionItem=d.id;warmCaptionKey=key;warmCaptionTrack=track;warmCaptionDue=GetTickCount()+1500;
}
void BeginCaptionLoad(const Detail& d,int index){
 captions.clear();captionItem=d.id;captionTrack=index;captionPending=false;desiredCaptionItem=d.id;desiredCaptionTrack=index;desiredCaptionKey=index<0?"":CaptionKey(d,index);Prop("jf.captionstatus","");
 if(index<0)return;
 if(CachedTrack(desiredCaptionKey,&captions))return;
 Prop("jf.captionstatus","Loading subtitles...");
 if(captionJob&&!captionJob->request.cancel&&captionJob->key==desiredCaptionKey)return; // Adopt the in-flight prefetch without another extraction.
 if(captionJob)InterlockedExchange(&captionJob->request.cancel,1);captionPending=true;StartCaptionJob();
}
void PollCaptions(){
 if(captionStatusUntil&&(LONG)(GetTickCount()-captionStatusUntil)>=0){captionStatusUntil=0;if(!captionJob&&!captionPending)Prop("jf.captionstatus","");}
 if(captionJob&&InterlockedCompareExchange(&captionJob->done,0,0)){
  WaitForSingleObject(captionThread,INFINITE);CloseHandle(captionThread);captionThread=NULL;
  JF360::Config current;bool valid=JF360::Connection(current);std::string scope=current.server+"|"+current.userId+"|"+current.token+"|";
  valid=valid&&captionJob->key.compare(0,scope.size(),scope)==0&&captionJob->generation==captionGeneration&&!captionJob->request.cancel&&active&&playing.id==captionJob->item;
  bool wanted=valid&&playSubtitle==captionJob->track&&desiredCaptionKey==captionJob->key;
  if(valid&&captionJob->error.empty()){
   if(!CachedTrack(captionJob->key)){CachedCaption cache;cache.key=captionJob->key;cache.cues=captionJob->cues;if(captionCache.size()>=3)captionCache.erase(captionCache.begin());captionCache.push_back(cache);}
   if(wanted){captions.swap(captionJob->cues);captionItem=playing.id;captionTrack=playSubtitle;Prop("jf.captionstatus","");}
  }else if(wanted){Prop("jf.captionstatus","Subtitles could not load. Select the track again to retry.");captionStatusUntil=GetTickCount()+6000;JF360::CaptureLog(3,("Subtitle extraction failed: "+JF360::Redact(captionJob->error)).c_str());}
  delete captionJob;captionJob=NULL;
 }
 StartCaptionJob();
}
class WaitDialog:public CGUIDialog {
public:WaitDialog():CGUIDialog(WAIT_WINDOW,"JellyfinLoading.xml"){}
 virtual bool OnAction(const CAction&){return true;}
 virtual void Render(){
  if(quietEpisodeHandoff&&(DWORD)(GetTickCount()-episodeHandoffAt)<1500){
   if(heldEpisodeFrame&&!g_renderManager.HasVideoFrame())CGUITextureD3D::RenderLoadingBackdrop(true);
   return;
  }
  CGUIWindowHome* w=HomeWindow();bool ready=videoTransition?false:CGUITextureD3D::RenderLoadingBackdrop();
  if(w)w->SetProperty("jf.blurready",ready);CGUIDialog::Render();
 }
};
class OptionsDialog:public CGUIDialog {
 CFileItemList m_items; std::string m_heading;int m_selected,m_initial;
public:OptionsDialog():CGUIDialog(OPTIONS_WINDOW,"JellyfinOptions.xml"),m_selected(-1),m_initial(0){}
 int Choose(const char* heading,const std::vector<std::string>& labels,int initial){m_heading=heading;m_selected=-1;m_initial=initial;m_items.Clear();for(size_t i=0;i<labels.size();i++){CFileItemPtr p(new CFileItem(labels[i].c_str()));m_items.Add(p);}DoModal();return m_selected;}
 virtual bool OnMessage(CGUIMessage& msg){if(msg.GetMessage()==GUI_MSG_WINDOW_INIT){CGUIDialog::OnMessage(msg);CGUIMessage heading(GUI_MSG_LABEL_SET,GetID(),1);heading.SetLabel(m_heading.c_str());OnMessage(heading);CGUIMessage bind(GUI_MSG_LABEL_BIND,GetID(),3,m_initial,0,&m_items);CGUIDialog::OnMessage(bind);SET_CONTROL_FOCUS(3,0);return true;}if(msg.GetMessage()==GUI_MSG_CLICKED&&msg.GetSenderId()==3){if(msg.GetParam1()==ACTION_SELECT_ITEM){CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(3);int n=list?list->GetSelectedItem():-1;if(n>=0&&n<m_items.Size()){m_selected=n;Close();}}return true;}return CGUIDialog::OnMessage(msg);}
};
int CompactSelect(const char* heading,const std::vector<std::string>& labels,int initial){if(!g_windowManager.GetWindow(OPTIONS_WINDOW))g_windowManager.Add(new OptionsDialog());return ((OptionsDialog*)g_windowManager.GetWindow(OPTIONS_WINDOW))->Choose(heading,labels,initial);}
void MergeMediaMetadata(const TiXmlElement* r,Detail& v){
 if(!r)return;if(!T(r,"sourceid").empty())v.sourceId=T(r,"sourceid");if(r->FirstChildElement("preferredsubtitle"))v.preferredSubtitle=atoi(T(r,"preferredsubtitle").c_str());
 const TiXmlElement* audio=r->FirstChildElement("audios");if(audio&&(!audio->Attribute("known")||std::string(audio->Attribute("known"))!="false")){v.audioIds.clear();v.audioLabels.clear();for(const TiXmlElement* e=audio->FirstChildElement("track");e&&v.audioIds.size()<128;e=e->NextSiblingElement("track")){int id=atoi(e->Attribute("index")?e->Attribute("index"):"-1");if(id<0||id>1024)continue;v.audioIds.push_back(id);v.audioLabels.push_back(e->GetText()?e->GetText():"Audio track");}}
 const TiXmlElement* subs=r->FirstChildElement("subtitles");if(subs&&(!subs->Attribute("known")||std::string(subs->Attribute("known"))!="false")){v.subIds.clear();v.subLabels.clear();v.subText.clear();for(const TiXmlElement* e=subs->FirstChildElement("track");e&&v.subIds.size()<129;e=e->NextSiblingElement("track")){v.subIds.push_back(atoi(e->Attribute("index")?e->Attribute("index"):"-1"));v.subLabels.push_back(e->GetText()?e->GetText():"Subtitle");v.subText.push_back(e->Attribute("text")&&std::string(e->Attribute("text"))=="true");}}
 if(v.subIds.empty()){v.subIds.push_back(-1);v.subLabels.push_back("Off");v.subText.push_back(false);}
 const TiXmlElement* chapters=r->FirstChildElement("chapters");if(chapters&&chapters->FirstChildElement("chapter")){v.chapters.clear();v.chapterNames.clear();for(const TiXmlElement* e=chapters->FirstChildElement("chapter");e&&v.chapters.size()<256;e=e->NextSiblingElement("chapter")){double at=atof(e->Attribute("start")?e->Attribute("start"):"-1");if(at>=0&&(v.duration<=0||at<v.duration)&&(v.chapters.empty()||at>v.chapters.back())){v.chapters.push_back(at);v.chapterNames.push_back(e->Attribute("name")?e->Attribute("name"):"Chapter");}}}
}
bool ReadDetail(const std::string& id,Detail& out,bool channel=false){WatchScope();TiXmlDocument d;std::string error;if(!PreparedNextDetails(id,d)&&!JF360::Request(std::string(channel?"/v1/channel.xml?id=":"/v1/details.xml?id=")+JF360::Encode(id),d,error)){JF360::NoticeUI(error,"A debug log is kept beside default.xex.");return false;}const TiXmlElement* r=d.RootElement();if(!r||std::string(r->Value())!="details"){JF360::NoticeUI("Could not read title details.");return false;}Detail v;v.id=T(r,"id");v.type=T(r,"type");v.book=v.type=="AudioBook"||T(r,"audiobook")=="true";if(v.book)v.type="Audio";v.title=T(r,"title");v.channelName=T(r,"channelname");v.channelNumber=T(r,"channelnumber");v.channelLogo=T(r,"channellogo");v.plot=T(r,"plot");v.poster=T(r,"poster");v.backdrop=T(r,"backdrop");v.logo=T(r,"logo");v.detailArt=T(r,"detailart");v.next=T(r,"next");v.duration=atof(T(r,"duration").c_str());if(v.duration<=0)v.duration=atof(T(r,"runtime").c_str())*60;v.resume=atof(T(r,"resume").c_str())/10000000.0;v.credits=T(r,"credits");v.artist=T(r,"artist");v.album=T(r,"album");v.rating=T(r,"rating");v.series=T(r,"series");v.seriesId=T(r,"seriesid");v.seasonId=T(r,"seasonid");v.continueId=T(r,"continueid");v.continueTitle=T(r,"continuetitle");if(v.type=="Series"&&!v.continueId.empty())v.resume=atof(T(r,"continueresume").c_str())/10000000.0;v.episodeHeader=v.type=="Episode"?std::string("S")+T(r,"season")+" : E"+T(r,"episode")+"  "+T(r,"episodetitle"):"";v.meta=T(r,"year")+"   "+T(r,"rating");if(atoi(T(r,"runtime").c_str())>0)v.meta+="   "+T(r,"runtime")+" min";v.meta+="   "+T(r,"genres");if(!T(r,"score").empty())v.meta+="   Rating "+T(r,"score");MergeMediaMetadata(r,v);
 v.screensaverArt=T(r,"screensaverart");
 const TiXmlElement* segments=r->FirstChildElement("segments");
 for(const TiXmlElement* e=segments?segments->FirstChildElement("segment"):NULL;e&&v.segments.size()<32;e=e->NextSiblingElement("segment")){
  JF360::MediaSegment marker;
  const char* type=e->Attribute("type");
  const char* start=e->Attribute("start");
  const char* end=e->Attribute("end");
  const char* following=e->Attribute("followingchapter");
  marker.type=type?type:"";
  marker.start=start?atof(start):-1;
  marker.end=end?atof(end):-1;
  marker.followedByChapter=following&&std::string(following)=="true";
  if((marker.type=="intro"||marker.type=="outro"||marker.type=="recap")&&marker.start>=0&&marker.end>marker.start)
   v.segments.push_back(marker);
 }
 if(v.type=="Series"){std::map<std::string,Detail>::const_iterator recent=watchedEpisodes.find(v.id);if(recent!=watchedEpisodes.end()&&(recent->second.duration<=0||recent->second.resume<recent->second.duration-1)&&(DWORD)(GetTickCount()-watchedAt[v.id])<60000){v.continueId=recent->second.id;v.continueTitle=recent->second.title;v.resume=recent->second.resume;}}else if(v.type=="Episode"){std::map<std::string,Detail>::const_iterator recent=watchedEpisodes.find(v.seriesId);if(recent!=watchedEpisodes.end()&&recent->second.id==v.id&&(DWORD)(GetTickCount()-watchedAt[v.seriesId])<60000)v.resume=recent->second.resume;}std::map<std::string,Detail>::const_iterator local=watchedItems.find(v.id);if(local!=watchedItems.end()&&(DWORD)(GetTickCount()-watchedItemAt[v.id])<60000){const Detail& latest=local->second;v.resume=latest.duration>0&&latest.resume>=latest.duration-1?0:latest.resume;}out=v;return !v.id.empty();}
void PresentVideo(){
 if(!active||changing||JF360::IsBusy()||playing.type=="Audio"||!g_application.IsPlayingVideo())return;
 if(!videoStartPending&&g_windowManager.GetActiveWindow()!=WINDOW_HOME)return;
 if(g_windowManager.GetActiveWindow()!=WINDOW_FULLSCREEN_VIDEO)g_windowManager.ActivateWindow(WINDOW_FULLSCREEN_VIDEO);
 if(g_windowManager.GetActiveWindow()==WINDOW_FULLSCREEN_VIDEO&&g_renderManager.HasVideoFrame()){videoStartPending=false;JF360::CaptureLog(2,"Video startup entered fullscreen");}
}
void Play(const Detail& item,double seconds,const std::string& quality,int subtitle,bool keepVideo=false,bool recovery=false,bool retainPaused=false,int audio=-2){
 if(item.id.empty()||changing||JF360::IsBusy())return;
 CancelRelatedDiscovery();
 CancelCaptionLoad();CancelLiveMetadata();if(!recovery)playbackRecoveryUsed=false;
 int selectedAudio=audio==-2?(item.id==playing.id&&(active||keepVideo||recovery)?playAudio:-1):audio;
 Detail requested=item;bool wasLive=active&&playing.type=="TvChannel";if(requested.type=="TvChannel")seconds=0;seconds=JF360::ClampPlaybackTime(seconds,requested.duration);
 if(requested.type=="Episode"&&seconds==0)
  seconds=JF360::AfterSkippedOpening(requested.segments,seconds,requested.duration,prefs.skipSections,prefs.skipSections);
 bool paused=retainPaused||(keepVideo&&active&&g_application.IsPaused()&&g_application.m_pPlayer&&!g_application.m_pPlayer->IsBuffering());
 videoTransition=keepVideo&&g_windowManager.GetActiveWindow()==WINDOW_FULLSCREEN_VIDEO;
 CGUIWindowHome* home=HomeWindow();if(home){home->SetProperty("jf.videoload",videoTransition);home->SetProperty("jf.playback",true);}
 if(!videoTransition)CGUITextureD3D::CaptureLoadingBackdrop();changing=true;if(wasLive){JF360::ReleaseLiveSession(playSession);active=false;}
 std::vector<JF360::CaptionCue> requestedCaptions;bool native=subtitle>=0&&NativeTrack(requested,subtitle);
 // Text subtitles load independently after video opens.
 int serverSubtitle=native?-1:subtitle;
 std::string q=requested.type=="Audio"?"audio":quality;if(serverSubtitle>=0&&q=="original")q="480p";
 char start[64],sub[32],audioTrack[20];_snprintf(audioTrack,sizeof(audioTrack),"%d",selectedAudio);_snprintf(start,sizeof(start),"%.0f",seconds*10000000);_snprintf(sub,sizeof(sub),"%d",serverSubtitle);
 std::string route="/v1/prepare.xml?id="+JF360::Encode(requested.id)+"&quality="+q+"&start="+start+"&subtitle="+sub+"&audio="+audioTrack;
 const int wantedBitrate=prefs.VideoBitrate(q);
 if(wantedBitrate){char bps[16];_snprintf(bps,sizeof(bps),"%d",wantedBitrate);route+=std::string("&bitrate=")+bps;}
 TiXmlDocument doc;std::string error;JF360::CaptureLog(2,("Prepare playback: "+requested.title+" quality="+q+" position="+Clock(seconds)).c_str());
 bool preloaded=TakeNextPreparation(requested.id,q,seconds,serverSubtitle,selectedAudio,doc);CancelNextPreload();
 if(requested.type=="Episode"&&requested.id!=playing.id){
  bool hasRecap=false;
  for(size_t n=0;n<requested.segments.size();++n){
   if(requested.segments[n].type=="recap"){hasRecap=true;break;}
  }
  JF360::CaptureLog(2,hasRecap?"Episode metadata contains a recap marker":"Episode metadata has no recap marker");
 }
 if(!preloaded&&!JF360::Request(route,doc,error)){if(wasLive){g_application.StopPlaying();InterlockedExchange(&mainVideoOwner,0);}changing=false;videoTransition=false;UpdatePosition();JF360::NoticeUI(error,"See jellyfin360.log in the app folder.");return;}
 const TiXmlElement* root=doc.RootElement();std::string stream=T(root,"url");JF360::Config config;JF360::Connection(config);
 if(!JF360::SameServer(config.server,stream)||!JF360::IsMediaPath(stream)){if(requested.type=="TvChannel")JF360::ReleaseLiveSession(T(root,"session"));changing=false;videoTransition=false;UpdatePosition();JF360::NoticeUI("Jellyfin returned an invalid playback address.");return;}
 // PlayFile sets m_bPlaybackStarting before DVDPlayer::OpenFile closes the old stream.
 // Calling StopPlaying here queues an old STOPPED event that deletes the new player.
 InterlockedExchange(&pendingNext,0);InterlockedExchange(&pendingEpisodeNext,0);InterlockedExchange(&pendingEpisodeReturn,0);InterlockedExchange(&pendingLiveReturn,0);
 MergeMediaMetadata(root,requested);active=false;videoStartPending=false;playing=requested;playAudio=root->FirstChildElement("audioindex")?atoi(T(root,"audioindex").c_str()):selectedAudio;playQuality=q;playSubtitle=subtitle;playBurnSubtitle=serverSubtitle;captions.swap(requestedCaptions);captionItem=requested.id;captionTrack=native?subtitle:-1;playSession=T(root,"session");sourceFrameRate=atof(T(root,"sourcefps").c_str());playVideoBitrate=atoi(T(root,"videobitrate").c_str());playBase=q=="original"?0:seconds;
 {CSingleLock lock(logLock);lastPlayerError.clear();lastErrorTime=0;}InterlockedExchange(&pendingFailure,0);
 CFileItem file(requested.title.c_str());file.SetPath(stream.c_str());file.m_bIsFolder=false;file.SetProperty("jellyfin360",true);
 if(requested.type=="Audio"){file.SetMimeType("audio/mpeg");file.GetMusicInfoTag()->SetTitle(requested.title.c_str());file.GetMusicInfoTag()->SetArtist(requested.artist.c_str());file.GetMusicInfoTag()->SetAlbum(requested.album.c_str());file.GetMusicInfoTag()->SetDuration((int)requested.duration);file.GetMusicInfoTag()->SetLoaded();file.SetThumbnailImage(requested.poster.c_str());}
 else{file.GetVideoInfoTag()->m_strTitle=requested.title.c_str();file.GetVideoInfoTag()->m_strPlot=requested.plot.c_str();if(requested.type=="TvChannel")file.GetVideoInfoTag()->m_strStatus="livetv";}
 if(q=="original")file.m_lStartOffset=(long)(seconds*75);
 quietEpisodeHandoff=preloaded&&videoTransition;
 if(quietEpisodeHandoff){
  heldEpisodeFrame=g_renderManager.HasPresentedFrame()&&CGUITextureD3D::CaptureLoadingBackdrop();
  episodeHandoffAt=GetTickCount();
 }
 JF360::Busy(true,videoTransition?"Buffering...":requested.type=="TvChannel"?"Tuning channel...":"Loading movie",25);
 recoveryPosition=seconds;if(requested.type!="Audio")InterlockedExchange(&mainVideoOwner,1);bool ok=g_application.PlayFile(file);if(preloaded)FinishNextPreparation(stream);if(requested.type=="Audio"||!ok)InterlockedExchange(&mainVideoOwner,0);JF360::Busy(false);quietEpisodeHandoff=heldEpisodeFrame=false;active=ok;changing=false;videoTransition=false;if(requested.type=="TvChannel"){if(ok)liveHeaderUntil=GetTickCount()+6500;else JF360::ReleaseLiveSession(playSession);}
 if(ok&&paused&&g_application.m_pPlayer)g_application.m_pPlayer->Pause();
 if(ok&&native)BeginCaptionLoad(requested,subtitle);if(ok)WarmCaptions(requested);
 if(ok){Prop("jf.skipvisible","");Prop("jf.autoplayvisible","");RememberEpisode();if(requested.type!="Audio")episodeAutoplay.Begin(requested.id,requested.type=="Episode"?requested.next:"",requested.duration,requested.segments);else episodeAutoplay.Clear();playOpenedAt=GetTickCount();if(!keepVideo)ratingUntil=GetTickCount()+7000;if(requested.type=="Audio"){musicOpen=true;g_windowManager.ActivateWindow(WINDOW_HOME);}else{musicOpen=false;videoStartPending=true;PresentVideo();}}
 UpdatePosition();JF360::CaptureLog(ok?2:4,(std::string("Playback replacement ")+(ok?"opened at ":"failed at ")+Clock(seconds)).c_str());
 if(!ok&&requested.type!="Audio"&&!playbackRecoveryUsed&&q!="360p"){
  playbackRecoveryUsed=true;JF360::CaptureLog(3,"Video open failed; retrying once with compatibility quality");
  Play(requested,seconds,q=="original"?"480p":"360p",subtitle,keepVideo,true,paused,selectedAudio);return;
 }
 if(!ok){TiXmlDocument failure;std::string why;if(JF360::Request("/v1/session.xml?session="+JF360::Encode(playSession),failure,why))why=T(failure.RootElement(),"error");if(why.empty()){CSingleLock lock(logLock);why=lastPlayerError.empty()?"The player could not open this stream. Check jellyfin360.log for the server response.":lastPlayerError;}JF360::CaptureLog(4,(std::string("Playback failure reason: ")+why).c_str());JF360::NoticeUI(why.substr(0,190),"Debug log: jellyfin360.log beside default.xex");}
}
void SeekAbsolute(double target,bool remote=false){
 if(!active||changing||JF360::IsBusy()||playing.type=="TvChannel")return;target=JF360::ClampPlaybackTime(target,playing.duration);
 if(!remote&&playQuality!="original"&&g_application.m_pPlayer&&g_application.m_pPlayer->SeekReplay((int64_t)((target-playBase)*1000))){JF360::CaptureLog(2,("Cached seek requested at "+Clock(target)).c_str());return;}
 if(playQuality=="original"&&g_application.m_pPlayer&&g_application.m_pPlayer->CanSeek()){
  g_application.SeekTime(target);JF360::CaptureLog(2,("Original-file seek to "+Clock(target)).c_str());return;
 }
 Play(playing,target,playQuality,playSubtitle,true);
}
void Seek(double change){
 if(!active||changing||JF360::IsBusy())return;
 double at=Position(),target=JF360::ClampPlaybackTime(at+change,playing.duration);if(target==at)return;
 bool feedback=playing.type!="Audio";
 if(feedback){seekFeedback.Show(change<0?-1:1,GetTickCount());UpdateSeekFeedback();}
 SeekAbsolute(target);
 // A server fallback may run its render loop while opening. Keep the brief
 // acknowledgement visible when the replacement has actually opened too.
 if(feedback&&active){seekFeedback.Show(change<0?-1:1,GetTickCount());UpdateSeekFeedback();}
}
void ChooseChapter(){
 if(!active||(playing.type=="Audio"&&!playing.book)||playing.type=="TvChannel")return;
 if(playing.chapters.empty()){JF360::NoticeUI("Jellyfin has not supplied chapters for this title.");return;}
 std::vector<std::string> labels;int current=0;double at=Position();
 for(size_t n=0;n<playing.chapters.size();++n){labels.push_back(Clock(playing.chapters[n])+"  "+playing.chapterNames[n]);if(playing.chapters[n]<=at)current=(int)n;}
 int choice=CompactSelect("Chapters",labels,current);if(choice>=0&&choice<(int)playing.chapters.size())SeekAbsolute(playing.chapters[choice]);
}
std::string QualityBitrateLabel(const JF360::QualityPreset& preset){
 char value[56];
 _snprintf(value,sizeof(value),"%s  /  %.2f Mbps video",preset.label,prefs.VideoBitrate(preset.id)/1000000.0);
 return value;
}
void Quality(bool restart){
 unsigned count;const JF360::QualityPreset* all=JF360::VideoQualities(count);
 std::vector<std::string> labels;int initial=0;
 const std::string& current=restart?playQuality:prefs.quality;
 for(unsigned n=0;n<count;++n){labels.push_back(QualityBitrateLabel(all[n]));if(current==all[n].id)initial=n;}
 int choice=restart?CompactSelect("Playback resolution",labels,initial):Select("Playback resolution",labels);
 if(choice<0||(unsigned)choice>=count)return;
 prefs.quality=all[choice].id;prefs.Save();
 if(restart&&active&&(playQuality!=prefs.quality||playVideoBitrate!=prefs.VideoBitrate(prefs.quality)))
  Play(playing,Position(),prefs.quality,playSubtitle,true);
}
void CustomVideoBitrates(){
 unsigned count;const JF360::QualityPreset* all=JF360::VideoQualities(count);
 std::vector<std::string> labels;
 for(unsigned n=0;n<count;++n)labels.push_back(QualityBitrateLabel(all[n]));
 const int choice=Select("Custom video bitrate",labels);
 if(choice<0||(unsigned)choice>=count)return;
 const char* id=all[choice].id;
 CStdString input,heading;
 input.Format("%.3f",prefs.VideoBitrate(id)/1000000.0);
 heading.Format("%s video Mbps  |  Clear for default",id);
 if(!CGUIDialogKeyboard::ShowAndGetInput(input,heading,true))return;
 if(input.IsEmpty())prefs.videoBitrates.erase(id);
 else{
  const int bps=JF360::VideoBitrateFromMbps(input.c_str());
  if(!bps){JF360::NoticeUI("Enter 0.25 to 20 Mbps, or leave the field empty for the default.");return;}
  prefs.videoBitrates[id]=bps;
 }
 prefs.Save();CancelNextPreload();
}
void EpisodeAutomation(){
 int selected=0;
 for(;;){
  std::vector<std::string> labels;
  labels.push_back(prefs.skipSections?"Skip sections  On":"Skip sections  Off");
  labels.push_back(prefs.preloadEpisodes?"Prepare next episode  On":"Prepare next episode  Off");
  labels.push_back(prefs.autoplayEpisodes?"Autoplay next episode  On":"Autoplay next episode  Off");
  labels.push_back("Done");
  selected=CompactSelect("Episode automation",labels,selected);
  if(selected<0||selected>=3)return;
  if(selected==0)prefs.skipSections=!prefs.skipSections;
  if(selected==1)prefs.preloadEpisodes=!prefs.preloadEpisodes;
  if(selected==2)prefs.autoplayEpisodes=!prefs.autoplayEpisodes;
  segmentSkipper.Clear();
  InterlockedExchange(&pendingSegmentSkip,0);
  InterlockedExchange(&pendingEpisodeNext,0);
  CancelNextPreload();
  prefs.Save();
 }
}

void Subtitles(bool restart){
 Detail& d=restart?playing:detail;int initial=0;for(size_t i=0;i<d.subIds.size();i++)if(d.subIds[i]==playSubtitle)initial=(int)i;
 std::vector<std::string> labels=d.subLabels;labels.push_back("Subtitle appearance...");int selected=restart?CompactSelect("Subtitles",labels,initial):Select("Subtitles",labels);
 if(selected==(int)d.subIds.size()){CaptionStyle();return;}if(selected<0||selected>=(int)d.subIds.size())return;
 int value=d.subIds[selected];if(restart&&active){if(value==playSubtitle){if(value>=0&&NativeTrack(d,value)&&playBurnSubtitle<0)BeginCaptionLoad(d,value);return;}
  if(playBurnSubtitle<0&&(value<0||NativeTrack(d,value))){playSubtitle=value;BeginCaptionLoad(d,value);UpdatePosition();return;}
  double at=Position();Play(playing,at,playQuality,value,true);
 }else playSubtitle=value;
}
void AudioTracks(){
 if(!active||playing.audioIds.size()<2){JF360::NoticeUI("Jellyfin exposes only one audio track for this item.");return;}
 int initial=0;for(size_t n=0;n<playing.audioIds.size();++n)if(playing.audioIds[n]==playAudio)initial=(int)n;
 int chosen=CompactSelect("Audio tracks",playing.audioLabels,initial);if(chosen<0||chosen>=(int)playing.audioIds.size()||playing.audioIds[chosen]==playAudio)return;
 Play(playing,Position(),playQuality,playSubtitle,true,false,g_application.IsPaused(),playing.audioIds[chosen]);
}
bool PlayMusicAt(int index,bool showPlayer){
 const JF360::MusicTrack* track=musicQueue.At(index);if(!track)return false;
 Detail song;if(!ReadDetail(track->id,song)||song.type!="Audio")return false;
 std::string before=playSession;if(song.book)musicQueue.SetRepeat(0);Play(song,song.book?song.resume:0,"audio",-1);
 if(active&&playing.type=="Audio"&&playing.id==song.id&&playSession!=before){musicQueue.Select(index);if(!showPlayer)musicOpen=false;UpdatePosition();return true;}return false;
}
bool StartMusic(const std::string& id,const std::string& context,bool shuffle,int selectedIndex=-1){
 std::vector<JF360::MusicTrack> tracks;int offset=0,selected=-1;std::string title;bool truncated=false;
 // Queue metadata is paged independently of the browser, including playlist order.
 do{
  char page[24];_snprintf(page,sizeof(page),"%d",offset);TiXmlDocument doc;std::string error;
  if(!JF360::Request("/v1/music-queue.xml?id="+JF360::Encode(id)+"&context="+JF360::Encode(context)+"&start="+page,doc,error)){
   JF360::NoticeUI(error,"Check the music library and your Jellyfin connection.");return false;}
  const TiXmlElement* r=doc.RootElement();if(!r||std::string(r->Value())!="queue"){JF360::NoticeUI("Invalid music queue metadata.");return false;}
  if(title.empty())title=r->Attribute("title")?r->Attribute("title"):"Music";
  for(const TiXmlElement* e=r->FirstChildElement("track");e;e=e->NextSiblingElement("track")){
   if(tracks.size()>=10000){truncated=true;break;}
   JF360::MusicTrack t;t.id=e->Attribute("id")?e->Attribute("id"):"";t.sourceIndex=atoi(e->Attribute("index")?e->Attribute("index"):"-1");t.title=T(e,"title");t.artist=T(e,"artist");
   if(t.id.empty()||t.id.size()>128||t.id.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")!=std::string::npos)continue;
   if(t.id==id&&(selected<0||t.sourceIndex==selectedIndex))selected=(int)tracks.size();tracks.push_back(t);
  }
  const char* next=r->Attribute("next");if(truncated||!next||!*next)break;
  int nextOffset=atoi(next);if(nextOffset<=offset||nextOffset>1000000){JF360::NoticeUI("Invalid music queue page.");return false;}offset=nextOffset;
  if(tracks.size()>=10000){truncated=true;break;}
 }while(true);
 if(tracks.empty()){JF360::NoticeUI("No playable songs were found.");return false;}
 if(selected<0){Detail song;if(ReadDetail(id,song)&&song.type=="Audio"){JF360::MusicTrack t;t.id=song.id;t.title=song.title;t.artist=song.artist;if(tracks.size()>=10000)tracks.pop_back();selected=(int)tracks.size();tracks.push_back(t);}else selected=0;}
 if(selectedIndex==-2)selected=(int)(GetTickCount()%tracks.size());
 if(selectedIndex==-3)selected=0;
 JF360::MusicQueue previous=musicQueue;std::string previousTitle=musicQueueTitle;
 musicQueue.Load(tracks,selected,shuffle,GetTickCount());musicQueue.SetRepeat(prefs.musicRepeat);musicQueueTitle=title;
 if(!PlayMusicAt(musicQueue.Cursor(),true)){musicQueue=previous;musicQueueTitle=previousTitle;return false;}
 prefs.musicShuffle=shuffle;prefs.Save();
 if(truncated)JF360::NoticeUI("This queue contains the first 10,000 songs.","The song you selected is included.");return true;
}
bool AdvanceMusic(bool automatic){int next=musicQueue.Next(automatic);if(next<0)return false;bool show=g_windowManager.GetActiveWindow()==MUSIC_WINDOW;return PlayMusicAt(next,show);}
void PreviousMusic(){if(!active)return;if(Position()>3){SeekAbsolute(0);return;}int previous=musicQueue.Previous();if(previous>=0)PlayMusicAt(previous,true);else SeekAbsolute(0);}
void ShuffleMusic(){musicQueue.ToggleShuffle(GetTickCount());prefs.musicShuffle=musicQueue.Shuffled();prefs.Save();UpdatePosition();}
void RepeatMusic(){musicQueue.SetRepeat((musicQueue.Repeat()+1)%3);prefs.musicRepeat=musicQueue.Repeat();prefs.Save();UpdatePosition();}
void MusicQueueDialog(){
 if(musicQueue.Empty())return;std::vector<std::string> labels;std::vector<int> positions;int first=max(0,musicQueue.Cursor()-10);int last=min(musicQueue.Size(),first+150);
 for(int n=first;n<last;n++){const JF360::MusicTrack* t=musicQueue.At(n);labels.push_back((n==musicQueue.Cursor()?std::string("Playing: "):std::string(""))+t->title+(t->artist.empty()?"":"  -  "+t->artist));positions.push_back(n);}
 int chosen=CompactSelect("Music queue",labels,musicQueue.Cursor()-first);if(chosen>=0&&chosen<(int)positions.size()&&positions[chosen]!=musicQueue.Cursor())PlayMusicAt(positions[chosen],true);
}
void StartBook(const Detail& book,bool restart){
 if(!restart&&active&&playing.book&&playing.id==book.id){musicOpen=true;return;}
 std::vector<JF360::MusicTrack> tracks;JF360::MusicTrack track;track.id=book.id;track.title=book.title;track.artist=book.artist;tracks.push_back(track);
 JF360::MusicQueue previous=musicQueue;std::string title=musicQueueTitle;musicQueue.Load(tracks,0,false,GetTickCount());musicQueue.SetRepeat(0);musicQueueTitle=book.title;
 Play(book,restart?0:book.resume,"audio",-1);if(!active||playing.id!=book.id){musicQueue=previous;musicQueueTitle=title;}
}
bool StartLive(const std::string& id){
 if(changing||JF360::IsBusy())return false;JF360::Config config;if(!JF360::Connection(config))return false;
 std::string scope=config.server+"|"+config.userId+"|"+config.token+(prefs.liveFavorites?"|favorites":"|all");
 if(liveChannels.empty()||scope!=liveScope||(DWORD)(GetTickCount()-liveChannelsAt)>600000){
  std::vector<std::string> channels;std::set<std::string> unique;int offset=0;
  do{char page[24];_snprintf(page,sizeof(page),"%d",offset);TiXmlDocument doc;std::string error;
   if(!JF360::Request(std::string("/v1/live-channels.xml?start=")+page+"&favorites="+(prefs.liveFavorites?"true":"false"),doc,error)){JF360::NoticeUI(error);return false;}
   const TiXmlElement* root=doc.RootElement();if(!root||std::string(root->Value())!="channels"){JF360::NoticeUI("Invalid Live TV channel list.");return false;}
   for(const TiXmlElement* e=root->FirstChildElement("id");e;e=e->NextSiblingElement("id")){std::string key=e->GetText()?e->GetText():"";if(key.empty()||key.size()>256||key.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")!=std::string::npos)continue;if(unique.insert(key).second&&channels.size()<10000)channels.push_back(key);}
   const char* next=root->Attribute("next");if(!next||!*next||channels.size()>=10000)break;int pageOffset=atoi(next);if(pageOffset<=offset||pageOffset>1000000){JF360::NoticeUI("Invalid Live TV channel page.");return false;}offset=pageOffset;
  }while(true);
  liveChannels.swap(channels);liveScope=scope;liveChannelsAt=GetTickCount();
 }
 Detail channel;if(!ReadDetail(id,channel,true)||channel.type!="TvChannel")return false;
 Play(channel,0,prefs.quality,-1,active&&playing.type=="TvChannel");return active&&playing.type=="TvChannel"&&playing.id==id;
}
void SwitchLiveChannel(int direction){if(!active||changing||JF360::IsBusy()||playing.type!="TvChannel")return;int next=JF360::AdjacentLiveChannel(liveChannels,playing.id,direction);if(next>=0){std::string channel=liveChannels[next];StartLive(channel);}}
void Next(bool autoplay=false){
 if(playing.type=="TvChannel"){SwitchLiveChannel(1);return;}
 if(playing.type=="Audio"){AdvanceMusic(false);return;}
 if(playing.next.empty()){JF360::NoticeUI("No next episode is available for this title.");return;}
 bool atCredits=active&&episodeAutoplay.TerminalOutro(Position());
 bool prepared=NextPreloadReady(playing.next);
 bool keepVideo=(autoplay&&atCredits)||prepared;
 if(atCredits)JF360::CaptureLog(2,prepared?"Credits handoff using prepared next episode":"Credits handoff opening next episode on demand");
 Detail next;if(ReadDetail(playing.next,next))Play(next,0,prefs.quality,-1,keepVideo);
}
void StopPlayback(){CancelNextPreload();segmentSkipper.Clear();InterlockedExchange(&pendingSegmentSkip,0);CancelCaptionLoad();CancelLiveMetadata();if(playing.type=="TvChannel")JF360::ReleaseLiveSession(playSession);InterlockedExchange(&pendingLiveReturn,0);videoStartPending=false;RememberEpisode();ReturnToEpisode();InterlockedExchange(&pendingNext,0);InterlockedExchange(&pendingEpisodeNext,0);InterlockedExchange(&pendingEpisodeReturn,0);episodeAutoplay.Clear();musicOpen=false;active=false;ratingUntil=0;seekFeedback.Clear();UpdatePosition();g_application.StopPlaying();InterlockedExchange(&mainVideoOwner,0);}
bool ParseList(const TiXmlElement* root,CFileItemList* list);
class LiveFavoritesDialog:public CGUIDialog {
 CFileItemList m_items;FetchJob* m_job;HANDLE m_thread;std::string m_account;bool m_reload;
 void Load(const std::string& path){
  if(m_job)return;JF360::Config c;if(!JF360::Connection(c))return;
  m_account=c.server+"|"+c.userId+"|"+c.token;m_job=new FetchJob();m_job->url=JF360::ListingUrl(c,path);m_job->timeout=12;
  Prop("jf.livefavoritesstatus","Loading favorite channels...");m_thread=CreateThread(NULL,0,Fetch,m_job,0,NULL);
  if(!m_thread){delete m_job;m_job=NULL;Prop("jf.livefavoritesstatus","Could not load favorites. Close and try again.");}
 }
public:LiveFavoritesDialog():CGUIDialog(LIVE_FAVORITES_WINDOW,"JellyfinLiveFavorites.xml"),m_job(NULL),m_thread(NULL),m_reload(false){}
 virtual ~LiveFavoritesDialog(){if(m_job){InterlockedExchange(&m_job->cancel,1);WaitForSingleObject(m_thread,INFINITE);CloseHandle(m_thread);delete m_job;}}
 virtual bool OnMessage(CGUIMessage& m){
  if(m.GetMessage()==GUI_MSG_WINDOW_INIT){bool result=CGUIDialog::OnMessage(m);m_items.Clear();CGUIMessage empty(GUI_MSG_LABEL_BIND,GetID(),90,0,0,&m_items);CGUIDialog::OnMessage(empty);if(m_job)InterlockedExchange(&m_job->cancel,1);m_reload=true;Prop("jf.livefavoritesstatus","Loading favorite channels...");return result;}
  if(m.GetMessage()==GUI_MSG_CLICKED){if(m.GetSenderId()==91){Close();return true;}if(m.GetSenderId()==90&&m.GetParam1()==ACTION_SELECT_ITEM){
    CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(90);int selected=list?list->GetSelectedItem():-1;
    if(selected>=0&&selected<m_items.Size()){CFileItemPtr item=m_items.Get(selected);std::string path=item->GetPath().c_str();
      if(item->GetProperty("jf.type")=="TvChannel"){std::string id=item->GetProperty("jf.id").c_str();Close(true);if(id!=playing.id)StartLive(id);}
      else if(path.compare(0,18,"jellyfin://livetv/")==0)Load(path);
    }return true;}}
  return CGUIDialog::OnMessage(m);
 }
 virtual bool OnAction(const CAction& a){int id=a.GetID();if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU||id==ACTION_MOVE_UP){Close();return true;}return CGUIDialog::OnAction(a);}
 virtual void FrameMove(){CGUIDialog::FrameMove();if(!active||playing.type!="TvChannel"){Close();return;}
  if(!m_job){if(m_reload){m_reload=false;Load("jellyfin://livetv/?favorites=true&view=channels");}return;}
  if(!InterlockedCompareExchange(&m_job->done,0,0))return;
  WaitForSingleObject(m_thread,INFINITE);CloseHandle(m_thread);m_thread=NULL;
  JF360::Config c;bool current=JF360::Connection(c)&&m_account==c.server+"|"+c.userId+"|"+c.token;
  if(current&&m_job->ok&&!m_job->cancel&&!m_reload){TiXmlDocument d;d.Parse(m_job->response.c_str());
    if(!d.Error()&&ParseList(d.RootElement(),&m_items)){CGUIMessage bind(GUI_MSG_LABEL_BIND,GetID(),90,0,0,&m_items);CGUIDialog::OnMessage(bind);SET_CONTROL_FOCUS(m_items.Size()?90:91,0);Prop("jf.livefavoritesstatus",m_items.Size()?"":"No favorites yet. Mark channels as favorites in Jellyfin.");}
    else Prop("jf.livefavoritesstatus","Could not read favorite channels.");
  }else if(!m_reload&&!m_job->cancel)Prop("jf.livefavoritesstatus","Could not load favorite channels. Close and try again.");
  delete m_job;m_job=NULL;
 }
 virtual void OnDeinitWindow(int next){m_reload=false;if(m_job)InterlockedExchange(&m_job->cancel,1);CGUIDialog::OnDeinitWindow(next);}
};
void LiveFavorites(){if(!active||playing.type!="TvChannel")return;if(!g_windowManager.GetWindow(LIVE_FAVORITES_WINDOW))g_windowManager.Add(new LiveFavoritesDialog());((CGUIDialog*)g_windowManager.GetWindow(LIVE_FAVORITES_WINDOW))->DoModal();}
class PlayerDialog:public CGUIDialog {
 JF360::PlaybackTimeline timeline;DWORD m_touched;
 void CommitSeek(){double target=timeline.Commit();Close(true);SeekAbsolute(target);}
public:PlayerDialog():CGUIDialog(CONTROLS_WINDOW,"JellyfinControls.xml"),m_touched(0){}
 virtual bool OnAction(const CAction& action){
  m_touched=GetTickCount();int id=action.GetID(),focus=GetFocusedControlID();
  if(playing.type=="TvChannel"&&id==ACTION_MOVE_DOWN){Close(true);LiveFavorites();return true;}if(playing.type=="TvChannel"&&(id==ACTION_PREV_ITEM||id==ACTION_NEXT_ITEM||action.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER||action.GetButtonCode()==KEY_BUTTON_RIGHT_SHOULDER)){Close(true);SwitchLiveChannel(id==ACTION_PREV_ITEM||action.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER?-1:1);return true;}if(id==ACTION_PAUSE&&g_application.m_pPlayer){g_application.m_pPlayer->Pause();if(!g_application.IsPaused())Close();return true;}
  if(focus==20){
   if(!timeline.Editing())timeline.Begin(Position(),playing.duration);
   if(id==ACTION_MOVE_LEFT||id==ACTION_MOVE_RIGHT){timeline.Move(id==ACTION_MOVE_LEFT?-10:10);return true;}
   if(id==ACTION_SCROLL_UP||id==ACTION_SCROLL_DOWN||id==ACTION_PAGE_UP||id==ACTION_PAGE_DOWN){if((id!=ACTION_SCROLL_UP&&id!=ACTION_SCROLL_DOWN)||action.GetAmount()>=0.5f)timeline.Jump(id==ACTION_SCROLL_UP||id==ACTION_PAGE_UP?-60:60,GetTickCount());return true;}
   if(id==ACTION_SELECT_ITEM){CommitSeek();return true;}
   if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){timeline.Cancel();SET_CONTROL_FOCUS(2,0);return true;}
  }
  if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){Close(true);StopPlayback();return true;}
  if(id==ACTION_MOVE_LEFT||id==ACTION_MOVE_RIGHT){
   std::vector<int> buttons;buttons.push_back(1);buttons.push_back(2);buttons.push_back(3);if(!playing.next.empty())buttons.push_back(4);if(playing.audioIds.size()>1)buttons.push_back(9);buttons.push_back(5);buttons.push_back(6);
   for(size_t n=0;n<buttons.size();++n)if(focus==buttons[n]){int next=((int)n+(id==ACTION_MOVE_RIGHT?1:-1)+(int)buttons.size())%(int)buttons.size();SET_CONTROL_FOCUS(buttons[next],0);return true;}
  }
  return CGUIDialog::OnAction(action);
 }
 virtual void FrameMove(){
  CGUIDialog::FrameMove();UpdatePosition();int id=GetFocusedControlID();if(!active){Close(true);return;}if(!g_application.IsPaused()&&id!=20&&GetTickCount()-m_touched>6000){Close();return;}
  if(id==20&&!timeline.Editing())timeline.Begin(Position(),playing.duration);if(id!=20&&timeline.Editing())timeline.Cancel();
  CGUIControl* track=const_cast<CGUIControl*>(GetControl(20));if(track)track->SetEnabled(playing.duration>0);
  double at=timeline.Editing()?timeline.Position():Position();
  CGUIProgressControl* played=(CGUIProgressControl*)GetControl(21);CGUIProgressControl* buffered=(CGUIProgressControl*)GetControl(22);CGUIWindowHome* w=HomeWindow();
  if(played&&w)played->SetPercentage((float)w->GetPropertyInt("jf.playpercent"));if(buffered&&w)buffered->SetPercentage((float)w->GetPropertyInt("jf.bufferpercent"));
  CGUIControl* knob=const_cast<CGUIControl*>(GetControl(24));if(knob){double f=playing.duration>0?at/playing.duration:0;if(f<0)f=0;if(f>1)f=1;float size=id==20?20.0f:14.0f;knob->SetWidth(size);knob->SetHeight(size);knob->SetPosition((float)(74+1132*f-size/2),568-size/2);}
  for(int n=0;n<64;n++){CGUIControl* marker=const_cast<CGUIControl*>(GetControl(30+n));if(marker){bool show=n<(int)playing.chapters.size()&&playing.duration>0;marker->SetVisible(show);if(show)marker->SetPosition((float)(74+1132*playing.chapters[n]/playing.duration-2.5),565.5f);}}
  Prop("jf.currenttime",Clock(at));Prop("jf.chapter",ChapterAt(at));
 }
 virtual bool OnMessage(CGUIMessage& m){
  if(m.GetMessage()==GUI_MSG_WINDOW_INIT){timeline.Cancel();m_touched=GetTickCount();bool result=CGUIDialog::OnMessage(m);SET_CONTROL_FOCUS(focusTimeline?20:2,0);focusTimeline=false;return result;}
  if(m.GetMessage()==GUI_MSG_CLICKED){int id=m.GetSenderId();if(id==20&&m.GetParam1()==ACTION_SELECT_ITEM){if(!timeline.Editing())timeline.Begin(Position(),playing.duration);CommitSeek();return true;}
   if(id==8&&playing.type=="TvChannel"){Close(true);LiveFavorites();return true;}
   if(id==9){Close(true);AudioTracks();return true;}
   if(id>=1&&id<=6){if(id==2&&g_application.m_pPlayer){g_application.m_pPlayer->Pause();if(!g_application.IsPaused())Close();}else if(id==1){Close(true);if(playing.type=="TvChannel")SwitchLiveChannel(-1);else Seek(-10);}else if(id==3){Close(true);if(playing.type=="TvChannel")SwitchLiveChannel(1);else Seek(10);}else if(id==4&&!playing.next.empty()){Close(true);Next();}else if(id==5){Close(true);Quality(true);}else if(id==6){Close(true);Subtitles(true);}return true;}
  }return CGUIDialog::OnMessage(m);
 }
};
void CycleMusicView(){static DWORD next=0;DWORD now=GetTickCount();if(next&&(LONG)(now-next)<0)return;next=now+450;prefs.musicView=prefs.musicView=="cover"?"split":prefs.musicView=="split"?"backdrop":"cover";prefs.Save();}
// One native control owns its fill, icon, repeat badge and state dot.
// The icon never lives in an unrelated image control or visibility expression.
CTextureInfo MusicButtonTexture(bool focused){
 CTextureInfo texture(focused?"jf-button-focus.png":"jf-button.png");
 texture.border.left=texture.border.right=texture.border.top=texture.border.bottom=8;
 if(focused)texture.tint.Parse("$INFO[Window(Home).Property(jf.accent)]",MUSIC_WINDOW);
 return texture;
}
CLabelInfo MusicButtonLabel(bool center){
 CLabelInfo label;label.font=g_fontManager.GetFont("fontSmall");label.align=XBFONT_CENTER_Y|(center?XBFONT_CENTER_X:XBFONT_LEFT);
 label.offsetX=center?0:16;label.textColor=0xffffffff;label.disabledColor=0xff777780;
 label.focusedColor.Parse("$INFO[Window(Home).Property(jf.accentText)]",MUSIC_WINDOW);return label;
}
class MusicTransportButton:public CGUIButtonControl {
 CGUITexture m_glyph,m_dot;std::string m_icon;
public:
 MusicTransportButton(const JF360::MusicTransportControl& c):CGUIButtonControl(MUSIC_WINDOW,c.id,c.x,c.y,c.w,c.h,MusicButtonTexture(true),MusicButtonTexture(false),MusicButtonLabel(false)),
  m_glyph(c.x,c.y,28,28,CTextureInfo(c.icon)),m_dot(c.x,c.y,6,6,CTextureInfo("jf-dot.png")),m_icon(c.icon){
  SetLabel(c.label);SetNavigation(20,20,c.left,c.right);
 }
 virtual CGUIButtonControl* Clone()const{return new MusicTransportButton(*this);}
 virtual void Render(){
  CGUIButtonControl::Render();
  int id=GetID();if(!m_icon.empty()){
   m_glyph.SetFileName(id==2?(g_application.IsPaused()?"jf-icon-play.png":"jf-icon-pause.png"):(id==5&&musicQueue.Repeat()==2?"jf-icon-repeat-one.png":m_icon.c_str()));
   float size=id==7?24.0f:28.0f;m_glyph.SetWidth(size);m_glyph.SetHeight(size);
   m_glyph.SetPosition(GetXPosition()+(id==7?GetWidth()-36:(GetWidth()-size)/2),GetYPosition()+(GetHeight()-size)/2);m_glyph.Render();
  }
  if((id==4&&musicQueue.Shuffled())||(id==5&&musicQueue.Repeat()!=0)){
   m_dot.SetPosition(GetXPosition()+GetWidth()/2-3,GetYPosition()+GetHeight()+3);m_dot.Render();
  }
 }
};
class MusicWindow:public CGUIWindow {
 JF360::PlaybackTimeline timeline;
 void Commit(){double target=timeline.Commit();SET_CONTROL_FOCUS(2,0);SeekAbsolute(target);}
public:MusicWindow():CGUIWindow(MUSIC_WINDOW,"JellyfinMusic.xml"){}
 virtual void OnWindowLoaded(){
  std::vector<CGUIControl*> old=m_children;
  for(size_t n=0;n<old.size();n++)if(!old[n]->IsGroup()&&old[n]->GetYPosition()>=540&&old[n]->GetYPosition()<618){RemoveControl(old[n]);delete old[n];}
  int count=0;const JF360::MusicTransportControl* controls=JF360::MusicTransport(count);
  for(int n=0;n<count;n++)AddControl(new MusicTransportButton(controls[n]));
  CGUIWindow::OnWindowLoaded();JF360::CaptureLog(2,"JF133 native music transport loaded: 8 controls, button-owned icons/focus");
 }

 virtual bool OnAction(const CAction& action){int id=action.GetID();
  if(playing.book&&id==ACTION_MOVE_UP&&GetFocusedControlID()>=1&&GetFocusedControlID()<=8){SET_CONTROL_FOCUS(25,0);return true;}
  if(id==ACTION_NEXT_ITEM||action.GetButtonCode()==KEY_BUTTON_RIGHT_SHOULDER){AdvanceMusic(false);return true;}
  if(id==ACTION_PREV_ITEM||action.GetButtonCode()==KEY_BUTTON_LEFT_SHOULDER){PreviousMusic();return true;}
  if(id==ACTION_CONTEXT_MENU||action.GetButtonCode()==KEY_BUTTON_Y){CycleMusicView();return true;}
  if(action.GetButtonCode()==KEY_BUTTON_X){ShuffleMusic();return true;}
  if(action.GetButtonCode()==KEY_BUTTON_START){if(playing.book)ChooseChapter();else MusicQueueDialog();return true;}
  if(GetFocusedControlID()==20){if(!timeline.Editing())timeline.Begin(Position(),playing.duration);if(id==ACTION_MOVE_LEFT||id==ACTION_MOVE_RIGHT){timeline.Move(id==ACTION_MOVE_LEFT?-10:10);return true;}if(id==ACTION_SELECT_ITEM){Commit();return true;}if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){timeline.Cancel();SET_CONTROL_FOCUS(2,0);return true;}}
  if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){timeline.Cancel();g_windowManager.ActivateWindow(WINDOW_HOME);return true;}
  if(id==ACTION_STOP){StopPlayback();g_windowManager.ActivateWindow(WINDOW_HOME);return true;}
  if(id==ACTION_PAUSE&&g_application.m_pPlayer){g_application.m_pPlayer->Pause();return true;}
  return CGUIWindow::OnAction(action);
 }
 virtual bool OnMessage(CGUIMessage& m){if(m.GetMessage()==GUI_MSG_WINDOW_INIT){timeline.Cancel();bool result=CGUIWindow::OnMessage(m);SET_CONTROL_FOCUS(2,0);return result;}
  if(m.GetMessage()==GUI_MSG_CLICKED){int id=m.GetSenderId();if(id==25&&playing.book){ChooseChapter();return true;}if(id==7){CycleMusicView();return true;}if(id==2&&g_application.m_pPlayer)g_application.m_pPlayer->Pause();else if(id==1)PreviousMusic();else if(id==3)AdvanceMusic(false);else if(id==4)ShuffleMusic();else if(id==5)RepeatMusic();else if(id==6){if(playing.book)ChooseChapter();else MusicQueueDialog();}else if(id==8)g_windowManager.ActivateWindow(WINDOW_HOME);else if(id==20)Commit();return true;}return CGUIWindow::OnMessage(m);}
 virtual void FrameMove(){CGUIWindow::FrameMove();if(JF360::IsBusy()||changing)return;JF360::CheckPlaybackError();UpdatePosition();if(!active&&!changing){g_windowManager.ActivateWindow(WINDOW_HOME);return;}if(GetFocusedControlID()!=20)timeline.Cancel();else if(!timeline.Editing())timeline.Begin(Position(),playing.duration);
  double at=timeline.Editing()?timeline.Position():Position();Prop("jf.currenttime",Clock(at));CGUIProgressControl* progress=(CGUIProgressControl*)GetControl(21);if(progress)progress->SetPercentage((float)(playing.duration>0?at*100/playing.duration:0));CGUIControl* track=const_cast<CGUIControl*>(GetControl(20));if(track)track->SetEnabled(playing.duration>0);
  CGUIControl* knob=const_cast<CGUIControl*>(GetControl(24));if(knob){double fraction=playing.duration>0?at/playing.duration:0;if(fraction<0)fraction=0;if(fraction>1)fraction=1;float size=GetFocusedControlID()==20?20.0f:12.0f;knob->SetWidth(size);knob->SetHeight(size);knob->SetPosition((float)(84+1112*fraction-size/2),669.5f-size/2);}
  CGUIControl* next=const_cast<CGUIControl*>(GetControl(3));if(next)next->SetEnabled(musicQueue.Next(false)>=0);
 }
};
void PlayLocalVideoTest(){
 JF360::CaptureLog(2,"JF133 local H264/AAC playback check requested");
 if(!XFILE::CFile::Exists("D:\\diagnostics\\playback-test.ts")){JF360::NoticeUI("Playback test clip is missing.","Copy the diagnostics folder from this update beside the executable.");return;}
 CFileItem clip(JF360_APP_NAME " local video check");clip.SetPath("D:\\diagnostics\\playback-test.ts");clip.SetMimeType("video/mp2t");clip.m_bIsFolder=false;
 InterlockedExchange(&mainVideoOwner,1);JF360::Busy(true,"Checking video playback",25);
 bool ok=g_application.PlayFile(clip);JF360::Busy(false);
 if(ok)g_windowManager.ActivateWindow(WINDOW_FULLSCREEN_VIDEO);
 else{InterlockedExchange(&mainVideoOwner,0);JF360::NoticeUI("Local video check failed.","Keep jellyfin360.log from this folder for diagnosis.");}
}

std::string FpsLabel(double fps){if(fps<=0)return "Not reported";char b[48];_snprintf(b,sizeof(b),"%.3f FPS",fps);return b;}
std::string PlaybackMetrics(){
 if(!active||playing.type=="Audio"||!g_application.m_pPlayer)return "No video playing";
 CStdString info;g_application.m_pPlayer->GetVideoInfo(info);double streamFps=JF360::DecodedFrameRate(info.c_str());
 char rate[64],drops[32];_snprintf(rate,sizeof(rate),"%.1f FPS",g_renderManager.PresentedFPS());_snprintf(drops,sizeof(drops),"%u",JF360::DroppedVideoFrames(info.c_str()));
 return std::string("Source / target: ")+FpsLabel(sourceFrameRate)+"\nStream metadata: "+FpsLabel(streamFps)+"\nDecoder output: "+FpsLabel(JF360::DecoderOutputRate(info.c_str()))+"\nPresented: "+(GetTickCount()-playOpenedAt<1500?"Measuring...":rate)+" (1.5s sample)\nDropped frames: "+std::string(drops)+"\nQuality: "+playQuality+" | Jellyfin server conversion";
}
struct ReportJob:JF360::Update::Progress {
 std::string destination,folder,summary,error;JF360::DiagnosticResult result;
 volatile LONG done,cancel,percent;
 ReportJob():done(0),cancel(0),percent(0){}
 bool Report(const std::string&,unsigned n,unsigned total){InterlockedExchange(&percent,total?(LONG)(n*100/total):0);return InterlockedCompareExchange(&cancel,0,0)==0;}
 static DWORD WINAPI Entry(LPVOID data){ReportJob* job=(ReportJob*)data;try{JF360::Update::Store source("D:\\"),out(job->destination);job->result=JF360::ExportDiagnostics(source,out,job->folder,job->summary,*job);}catch(const std::exception& e){job->error=e.what();}InterlockedExchange(&job->done,1);return 0;}
};
ReportJob* reportJob=NULL;HANDLE reportThread=NULL;
void PollReport(){
 if(!reportJob)return;
 char progress[80];_snprintf(progress,sizeof(progress),"Exporting diagnostics: %ld%%",InterlockedCompareExchange(&reportJob->percent,0,0));Prop("jf.reportsetting",progress);
 if(!InterlockedCompareExchange(&reportJob->done,0,0))return;
 if(WaitForSingleObject(reportThread,0)!=WAIT_OBJECT_0)return;
 CloseHandle(reportThread);reportThread=NULL;
 std::string error=reportJob->error;
 std::string destination=reportJob->destination+"\\"+reportJob->folder;
 // The result dialog runs FrameMove again. Clear the finished job before opening it.
 delete reportJob;reportJob=NULL;Prop("jf.reportsetting","Export diagnostics to USB...");
 if(error.empty())JF360::NoticeUI("Diagnostic report saved.",destination);
 else JF360::NoticeUI("Could not finish exporting diagnostics.",error);
}
void SaveReport(){
 if(reportJob){std::vector<std::string> options;options.push_back("Keep exporting");options.push_back("Cancel export");if(Select("Diagnostic export is in progress",options)==1&&reportJob)InterlockedExchange(&reportJob->cancel,1);return;}
 VECSOURCES mounted,drives;g_mediaManager.GetLocalDrives(mounted);for(size_t n=0;n<mounted.size();++n)if(JF360::DiagnosticDriveAllowed(mounted[n].strPath.c_str()))drives.push_back(mounted[n]);if(drives.empty()){JF360::NoticeUI("Connect a USB storage device and try again.");return;}CStdString selected;
 if(!CGUIDialogFileBrowser::ShowAndGetDirectory(drives,"Choose storage device and folder",selected,true))return;
 if(selected.IsEmpty())return;std::string destination=selected.c_str();size_t colon=destination.find(':');if(colon==std::string::npos||!JF360::DiagnosticDriveAllowed(destination.substr(0,colon+1))){JF360::NoticeUI("Choose a USB device or normal data storage.");return;}for(size_t n=0;n<destination.size();++n)if(destination[n]=='/')destination[n]='\\';
 SYSTEMTIME now;GetLocalTime(&now);char folder[48];_snprintf(folder,sizeof(folder),"Jellyfin360-Reports-%04d%02d%02d-%02d%02d%02d-%03d",now.wYear,now.wMonth,now.wDay,now.wHour,now.wMinute,now.wSecond,now.wMilliseconds);
 CStdString decoder;if(active&&playing.type!="Audio"&&g_application.m_pPlayer)g_application.m_pPlayer->GetVideoInfo(decoder);
 ReportJob* job=new ReportJob();job->destination=destination;job->folder=folder;MEMORYSTATUS memory;ZeroMemory(&memory,sizeof(memory));memory.dwLength=sizeof(memory);GlobalMemoryStatus(&memory);char ram[112];_snprintf(ram,sizeof(ram),"\nMemory available: %lu MiB / %lu MiB\n",memory.dwAvailPhys/(1024*1024),memory.dwTotalPhys/(1024*1024));job->summary=PlaybackMetrics()+ram+"Decoder details: "+std::string(decoder.c_str()).substr(0,600)+"\nConfigured quality: "+prefs.quality+"\nUpdate channel: "+JF360::Update::ChannelLabel(JF360::GetUpdateView().settings.channel)+"\n\nRecent messages:\n";
 {CSingleLock lock(logLock);for(size_t n=0;n<debugLines.size();++n)job->summary+=debugLines[n]+"\n";}
 reportThread=CreateThread(NULL,256*1024,ReportJob::Entry,job,0,NULL);if(!reportThread){delete job;JF360::NoticeUI("Could not start the diagnostic export.");return;}reportJob=job;Prop("jf.reportsetting","Exporting diagnostics: 0%");
}
class UpdateNoticeDialog:public CGUIDialog {
 DWORD until;
public:UpdateNoticeDialog():CGUIDialog(UPDATE_NOTICE_WINDOW,"JellyfinUpdateNotice.xml"),until(0){m_renderOrder=110;}
 void Announce(const std::string& version){Prop("jf.updatetoastversion",version);until=GetTickCount()+6500;Show();}
 virtual bool OnAction(const CAction&){return false;}
 virtual void FrameMove(){CGUIDialog::FrameMove();if((LONG)(GetTickCount()-until)>=0)Close();}
};
void PollUpdateNotice(){if(JF360::IsBusy()||changing||introRunning)return;std::string version=JF360::TakeUpdateNotice();if(version.empty())return;if(!g_windowManager.GetWindow(UPDATE_NOTICE_WINDOW))g_windowManager.Add(new UpdateNoticeDialog());((UpdateNoticeDialog*)g_windowManager.GetWindow(UPDATE_NOTICE_WINDOW))->Announce(version);}
JF360::PresentedFrameRate uiFrameRate;
unsigned uiFrameSerial=0;
double debugDrawTotal=0;
unsigned debugDrawSamples=0;
bool debugVisible=false;
std::string Metric(double value,const char* unit,int decimals=0){
 if(value<0)return "--";
 char output[32];_snprintf(output,sizeof(output),"%.*f%s",decimals,value,unit);
 return output;
}
class DebugDialog:public CGUIDialog {
 DWORD refreshed,networkAt,thermalAt;
 unsigned lastBytes;
 int cpuTemperature;
 double receiveMbps;
 std::string networkSession;
public:
 DebugDialog():CGUIDialog(DEBUG_WINDOW,"JellyfinDebug.xml"),refreshed(0),networkAt(0),thermalAt(0),
   lastBytes(0),cpuTemperature(-1),receiveMbps(-1){m_renderOrder=100;}
 virtual bool OnAction(const CAction&){return false;}
 virtual bool OnMessage(CGUIMessage& msg){
  if(msg.GetMessage()==GUI_MSG_WINDOW_INIT){refreshed=networkAt=thermalAt=0;cpuTemperature=-1;receiveMbps=-1;networkSession.clear();}
  return CGUIDialog::OnMessage(msg);
 }
 virtual void FrameMove(){
  CGUIDialog::FrameMove();
  const DWORD now=GetTickCount(),elapsed=now-refreshed;
  if(refreshed&&elapsed<500)return;
  if(!thermalAt||now-thermalAt>=2000){
   cpuTemperature=CXBKernalExports::QueryTemps(CPU);
   thermalAt=now;
  }
  const double drawMs=debugDrawSamples?debugDrawTotal/debugDrawSamples:-1;
  debugDrawTotal=0;debugDrawSamples=0;
  refreshed=now;
  const unsigned bytes=XFILE::CCurlFile::MediaBytesReceived();
  const std::string session=active?playSession:"";
  if(!networkAt||session!=networkSession){
   networkSession=session;networkAt=now;lastBytes=bytes;receiveMbps=-1;
  }else if(now-networkAt>=1500){
   receiveMbps=session.empty()?-1:(bytes-lastBytes)*0.008/(now-networkAt);
   networkAt=now;lastBytes=bytes;
  }
  MEMORYSTATUS memory;ZeroMemory(&memory,sizeof(memory));memory.dwLength=sizeof(memory);GlobalMemoryStatus(&memory);
  XVIDEO_MODE mode;XGetVideoMode(&mode);
  const double uiFps=uiFrameRate.FPS(now);
  const double ram=memory.dwTotalPhys&&memory.dwAvailPhys<=memory.dwTotalPhys
     ? 100.0*(memory.dwTotalPhys-memory.dwAvailPhys)/memory.dwTotalPhys : -1;
  char surface[40];
  _snprintf(surface,sizeof(surface),"Render %dx%d",g_graphicsContext.GetWidth(),g_graphicsContext.GetHeight());
  std::string metrics="CPU "+Metric(cpuTemperature>0&&cpuTemperature<=125?cpuTemperature:-1," C")+
    "    RAM "+Metric(ram,"%")+"    Draw "+Metric(drawMs," ms",1)+
    "\nUI "+Metric(uiFps>0?uiFps:-1," FPS",1)+"  |  "+surface+"  |  "+Metric(mode.RefreshRate>0?mode.RefreshRate:-1," Hz",1);
  if(active&&g_application.m_pPlayer&&playing.type!="Audio"){
   CStdString info;g_application.m_pPlayer->GetVideoInfo(info);
   const std::string decoder=info.c_str();
   size_t size=decoder.find("size:");
   std::string resolution="Target "+playQuality;
   if(size!=std::string::npos){
    const std::string actual=decoder.substr(size+5,decoder.find(',',size)-size-5);
    if(actual!="0x0")resolution=actual;
   }
   const double presented=g_renderManager.PresentedFPS(),nominal=JF360::DecodedFrameRate(decoder);
   char drops[20];_snprintf(drops,sizeof(drops),"%u",JF360::DroppedVideoFrames(decoder));
   metrics+="\n"+resolution+"    Video "+Metric(presented>0?presented:-1," FPS",1)+
     " / "+Metric(nominal>0?nominal:-1,"",1)+"    Drops "+drops;
   metrics+="\nRX "+Metric(receiveMbps," Mbps",2)+"    Video target "+Metric(playVideoBitrate/1000000.0," Mbps",2);
  }else if(active){
   metrics+="\nAudio    RX "+Metric(receiveMbps," Mbps",2);
  }
  std::string log;
  {
   CSingleLock lock(logLock);
   const size_t start=debugLines.size()>4?debugLines.size()-4:0;
   for(size_t i=start;i<debugLines.size();++i){
    if(!log.empty())log+='\n';
    log+=debugLines[i];
   }
  }
  Prop("jf.debugmetrics",metrics);Prop("jf.debugtext",log);
 }
};
CGUISound introSound;
bool LocalAsset(const std::string& path,bool gif,unsigned& duration){XFILE::CFile f;if(!f.Open(path.c_str(),READ_NO_CACHE))return false;__int64 length=f.GetLength();if(length<=0||length>(gif?4:2)*1024*1024)return false;std::vector<unsigned char> bytes((size_t)length);size_t at=0;while(at<bytes.size()){unsigned n=f.Read(&bytes[at],bytes.size()-at);if(!n)return false;at+=n;}return gif?JF360::IntroGif(&bytes[0],bytes.size(),duration):JF360::IntroWav(&bytes[0],bytes.size(),&duration);}
void Sound(const char* name){if(!prefs.introEnabled)return;std::string path=std::string("D:\\theme\\")+name;unsigned ignored=0;if(!LocalAsset(path,false,ignored))return;if(introSound.Load(path.c_str(),0))introSound.Play();}
class IntroDialog:public CGUIDialog {
 DWORD started;unsigned duration;
public:IntroDialog():CGUIDialog(INTRO_WINDOW,"JellyfinIntro.xml"),started(0),duration(650){}
 void Run(){unsigned ms=0;bool custom=prefs.introEnabled&&LocalAsset("D:\\theme\\intro.gif",true,ms);duration=custom?ms:650;unsigned soundMs=0;if(prefs.introEnabled&&LocalAsset("D:\\theme\\transition.wav",false,soundMs))duration=max(duration,soundMs);Prop("jf.introimage",custom?"D:\\theme\\intro.gif":"");Prop("jf.customintro",custom?"true":"false");started=GetTickCount();introRunning=true;Sound("transition.wav");DoModal();introSound.Stop();introRunning=false;}
 virtual bool OnAction(const CAction& action){if(action.GetID()==ACTION_SELECT_ITEM||action.GetID()==ACTION_NAV_BACK||action.GetID()==ACTION_PREVIOUS_MENU){Close();return true;}return true;}
 virtual void FrameMove(){CGUIDialog::FrameMove();if(GetTickCount()-started>=duration)Close();}
};
void ImportAsset(bool gif,bool transition=false){VECSOURCES drives;g_mediaManager.GetLocalDrives(drives);CStdString selected="D:\\";if(!CGUIDialogFileBrowser::ShowAndGetFile(drives,gif?".gif":".wav",gif?"Choose transition animation":"Choose intro sound",selected))return;
 unsigned duration=0;if(!LocalAsset(selected.c_str(),gif,duration)){JF360::NoticeUI(gif?"Use a GIF up to 640 x 360, 30 frames, 10 seconds and 4 MB.":"Use a PCM WAV, mono/stereo, 8/16-bit, 8-48 kHz, up to 10 seconds and 2 MB.");return;}
 CreateDirectoryA("D:\\theme",NULL);std::string target=gif?"D:\\theme\\intro.gif":transition?"D:\\theme\\transition.wav":"D:\\theme\\startup.wav";if(selected!=target.c_str()){
  std::string temp=target+".tmp";if(!XFILE::CFile::Cache(selected,temp.c_str())){JF360::NoticeUI("Could not copy the intro file.","Check that the app folder is writable.");return;}
  if(!MoveFileExA(temp.c_str(),target.c_str(),MOVEFILE_REPLACE_EXISTING)){DeleteFileA(temp.c_str());JF360::NoticeUI("Could not install the intro file.");return;}
 }
 prefs.introEnabled=true;prefs.Save();JF360::NoticeUI("Intro file saved.","It will be used at the next app launch or server selection.");
}
void LogoSetting(){
 std::vector<std::string> options;options.push_back("Use server logo when available");options.push_back("Import custom PNG logo");options.push_back("Hide logo");int choice=Select("App logo",options);if(choice<0)return;
 CreateDirectoryA("D:\\theme",NULL);
 if(choice==1){VECSOURCES drives;g_mediaManager.GetLocalDrives(drives);CStdString selected="D:\\";
  if(!CGUIDialogFileBrowser::ShowAndGetFile(drives,".png","Choose a logo (PNG, up to 1024 x 1024)",selected))return;
  XFILE::CFile input;if(!input.Open(selected)) {JF360::NoticeUI("Could not read the logo.");return;}
  __int64 length=input.GetLength();std::vector<unsigned char> bytes;
  if(length>0&&length<=2*1024*1024){bytes.resize((size_t)length);if(input.Read(&bytes[0],(unsigned)length)!=(unsigned)length)bytes.clear();}input.Close();
  if(bytes.empty()||!JF360::LogoPng(&bytes[0],bytes.size())){JF360::NoticeUI("Use a valid RGB or RGBA PNG.","Up to 1024 x 1024, 2 MB, 8-bit and non-interlaced.");return;}
  const char* temp="D:\\theme\\logo.png.tmp";FILE* output=fopen(temp,"wb");bool ok=false;
  if(output){ok=fwrite(&bytes[0],1,bytes.size(),output)==bytes.size();if(fflush(output))ok=false;if(fclose(output))ok=false;}
  if(!ok||!MoveFileExA(temp,"D:\\theme\\logo.png",MOVEFILE_REPLACE_EXISTING)){DeleteFileA(temp);JF360::NoticeUI("Could not save the logo. Check the app storage.");return;}
 }
 FILE* flag=fopen("D:\\theme\\logo.enabled","wb");bool saved=false;if(flag){saved=fputc(choice==1?'1':choice==2?'3':'2',flag)!=EOF;if(fclose(flag))saved=false;}
 if(!saved){JF360::NoticeUI("Could not save the logo preference.");return;}prefs.Apply();JF360::NoticeUI("App logo saved.","The startup logo changes on the next launch.");
}
const int settingsOrder[]={1401,1416,1422,1407,1410,1411,1412,1415,1429,1402,1428,1408,1423,1409,1420,1406,1419,1417,1427,1404,1421};
const int settingsCategoryFirst[]={1401,1402,1409,1420,1406,1417};
int SettingsCategory(int id){if(id==1402||id==1408||id==1423||id==1428)return 1;if(id==1409)return 2;if(id==1420)return 3;if(id==1406||id==1419)return 4;if(id==1417||id==1427||id==1404||id==1421)return 5;return 0;}

void Populate(const std::vector<JF360::Item>& data,CFileItemList* list){list->Clear();for(size_t i=0;i<data.size();i++){const JF360::Item& a=data[i];CFileItemPtr p(new CFileItem(a.label.c_str()));p->SetPath(a.path.c_str());p->SetThumbnailImage(a.thumb.c_str());p->m_bIsFolder=a.folder;p->SetProperty("jf.id",a.id.c_str());p->SetProperty("jf.type",a.type.c_str());p->SetProperty("jf.backdrop",a.backdrop.c_str());p->SetProperty("jf.logo",a.logo.c_str());p->SetProperty("jf.plot",a.plot.c_str());p->SetProperty("jf.resume",atof(a.resume.c_str())/10000000.0);p->SetProperty("jf.meta",(std::string(atoi(a.runtime.c_str())>0?a.runtime+" min   ":"")+a.rating+"   "+a.genres).c_str());p->SetProperty("jf.credits",a.credits.c_str());if(a.type=="TvChannel"){p->SetLabel2(a.plot.c_str());p->SetProperty("jf.tvnext",a.credits.c_str());}p->SetProperty("jf.series",a.series.c_str());p->SetProperty("jf.seriesid",a.seriesId.c_str());if(a.type=="Audio")p->SetProperty("jf.meta",(a.artist+(a.album.empty()?"":"  -  "+a.album)).c_str());p->GetVideoInfoTag()->m_strTitle=a.title.c_str();list->Add(p);}}
bool ParseList(const TiXmlElement* root,CFileItemList* list){JF360::Config c;if(!JF360::Connection(c))return false;TiXmlPrinter p;root->Accept(&p);std::vector<JF360::Item> entries;std::string error;if(!JF360::ParseDirectory(p.CStr(),c,entries,error)){JF360::NoticeUI(error);return false;}Populate(entries,list);return true;}
}

namespace JF360 {
void NoticeUI(const std::string& message,const std::string& info){CGUIDialogOK* d=(CGUIDialogOK*)g_windowManager.GetWindow(WINDOW_DIALOG_OK);if(!d)return;d->SetHeading(std::string(JF360_APP_NAME));d->SetLine(0,message);d->SetLine(1,info);d->SetLine(2,std::string(""));d->DoModal();}
bool IsBusy(){return busy;}
void Busy(bool value,const char* phase,int progress){if(value&&!busy&&!changing)CGUITextureD3D::CaptureLoadingBackdrop();busy=value;Prop("jf.phase",phase);CGUIWindowHome* home=HomeWindow();if(home)home->SetProperty("jf.progress",progress);if(value){if(!g_windowManager.GetWindow(WAIT_WINDOW))g_windowManager.Add(new WaitDialog());((CGUIDialog*)g_windowManager.GetWindow(WAIT_WINDOW))->Show();}else{CGUIDialog* d=(CGUIDialog*)g_windowManager.GetWindow(WAIT_WINDOW);if(d)d->Close(true);}}
bool Request(const std::string& route,TiXmlDocument& doc,std::string& error){Config config;if(!Connection(config)){error="Sign in to Jellyfin first.";return false;}FetchJob job;job.timeout=route.find("prepare")!=std::string::npos?90:45;job.url=config.server+route;CaptureLog(1,("Request "+Redact(route)).c_str());Busy(true,route.find("prepare")!=std::string::npos?(videoTransition?"Buffering...":"Loading movie"):"Loading your library",5);HANDLE thread=CreateThread(NULL,0,Fetch,&job,0,NULL);if(!thread){Busy(false);error="Could not start network request.";return false;}while(WaitForSingleObject(thread,10)==WAIT_TIMEOUT){CGUIWindowHome* w=HomeWindow();if(w)w->SetProperty("jf.progress",(int)job.percent);CTimeUtils::UpdateFrameTime();g_windowManager.ProcessRenderLoop(true);}CloseHandle(thread);Busy(false);char diagnostic[256];_snprintf(diagnostic,sizeof(diagnostic),"Request result: HTTP %ld, curl %d, %lu ms, %u bytes",job.status,(int)job.result,job.elapsed,(unsigned int)job.response.size());CaptureLog(job.ok?1:4,diagnostic);
 if(!job.ok){
  if(!job.failure.empty())error="Jellyfin: "+Redact(job.failure).substr(0,150);
  else if(job.status==404)error="Jellyfin could not find this item or feature.";
  else if(job.status!=200){char code[32];_snprintf(code,sizeof(code),"HTTP %ld: ",job.status);error=std::string(code)+Redact(job.response).substr(0,140);}
  else error="Jellyfin returned an empty metadata response.";
  CaptureLog(4,error.c_str());return false;
 }if(job.response.find("<!DOCTYPE")!=std::string::npos||job.response.find("<!ENTITY")!=std::string::npos){error="Unsupported local metadata.";return false;}doc.Parse(job.response.c_str());if(doc.Error()){error="Invalid local metadata.";return false;}return true;}
bool SearchPageActive(){
 CGUIWindowHome* home=HomeWindow();
 return home&&home->GetProperty("jf.mode")=="search";
}
void ToggleDebugOverlay(){
 if(ObserveInput(ACTION_SELECT_ITEM))return;
 DebugDialog* debug=static_cast<DebugDialog*>(g_windowManager.GetWindow(DEBUG_WINDOW));
 if(!debug){debug=new DebugDialog();g_windowManager.Add(debug);}
 if(debug->IsDialogRunning()){debug->Close(true);debugVisible=false;}
 else{debugDrawTotal=0;debugDrawSamples=0;debug->Show();debugVisible=debug->IsDialogRunning();}
}
bool DebugOverlayVisible(){return debugVisible;}
void RecordUIFrame(double drawMs){
 uiFrameRate.Presented(++uiFrameSerial,GetTickCount());
 if(drawMs>=0){debugDrawTotal+=drawMs;++debugDrawSamples;}
}
bool MainThreadVideo(){return InterlockedCompareExchange(&mainVideoOwner,0,0)!=0;}
bool OpaqueArtworkScreensaver(){
 ArtworkDialog* artwork=static_cast<ArtworkDialog*>(g_windowManager.GetWindow(ART_WINDOW));
 return artwork && artwork->CoversPlayback();
}
bool ActivePlayback(){return active;}
bool LocalCaptions(){return active&&captionTrack>=0;}
bool RatingOverlay(){return active&&playing.type!="Audio"&&!playing.rating.empty()&&(LONG)(ratingUntil+450-GetTickCount())>0;}
bool LiveOverlay(){return active&&playing.type=="TvChannel"&&(LONG)(liveHeaderUntil+250-GetTickCount())>0;}
bool SeekOverlay(){return active&&playing.type!="Audio"&&seekFeedback.RenderNeeded(GetTickCount());}
void UpdateTimedText(){UpdateSeekFeedback();Prop("jf.caption",active?JF360::CaptionAt(captions,Position()):"");}
void ReplaySeekFailed(const std::string& path,double seconds){CSingleLock lock(logLock);failedReplayPath=path;failedReplayAt=seconds;InterlockedExchange(&failedReplay,1);}
bool ObserveInput(int action){
 if(action==ACTION_NONE)return false;
 artworkIdle.Input(GetTickCount());
 CGUIDialog* art=static_cast<CGUIDialog*>(g_windowManager.GetWindow(ART_WINDOW));
 if(!art||!art->IsDialogRunning())return false;
 art->Close(true);
 return true;
}
int ControllerDeadzone(){return prefs.stickDeadzone;}
bool EpisodeOverlay(){bool visible=active&&playing.type!="Audio"&&(episodeAutoplay.SegmentEnd("recap",Position())>0||episodeAutoplay.SegmentEnd("intro",Position())>0||episodeAutoplay.Counting()||episodeAutoplay.SegmentEnd("outro",Position())>0);if(visible)episodeOverlayUntil=GetTickCount()+250;return visible||(LONG)(episodeOverlayUntil-GetTickCount())>0;}
bool PlaybackButton(int button){
 if(!active||playing.type=="Audio")return false;
 if(playing.type=="TvChannel"&&button==KEY_BUTTON_DPAD_DOWN){LiveFavorites();return true;}
 if(playing.type=="TvChannel"&&(button==KEY_BUTTON_LEFT_SHOULDER||button==KEY_BUTTON_RIGHT_SHOULDER)){SwitchLiveChannel(button==KEY_BUTTON_LEFT_SHOULDER?-1:1);return true;}
 if(button==KEY_BUTTON_Y&&(episodeAutoplay.Counting()||(pendingEpisodeNext&&pendingEpisodeItem==playing.id))){episodeAutoplay.Cancel();CancelNextPreload();InterlockedExchange(&pendingEpisodeNext,0);Prop("jf.autoplayvisible","");return true;}
 if(button!=KEY_BUTTON_X)return false;
 double end=episodeAutoplay.SegmentEnd("recap",Position());if(end>0){SeekAbsolute(end);return true;}
 end=episodeAutoplay.SegmentEnd("intro",Position());if(end>0){SeekAbsolute(end);return true;}
 end=episodeAutoplay.SegmentEnd("outro",Position());
 if(episodeAutoplay.Counting()||(end>0&&!playing.next.empty()&&episodeAutoplay.TerminalOutro(Position()))){Next();return true;}
 if(end>0){SeekAbsolute(end);return true;}Controls();return true;
}
void UpdatePlaybackUI(){
 PollCaptions();PollLiveMetadata();PollUpdateNotice();PresentVideo();UpdatePosition();PollNextPreload();
 bool buffering=g_application.m_pPlayer&&g_application.m_pPlayer->IsBuffering();
 bool video=active&&!changing&&!busy&&!videoStartPending&&playing.type!="Audio"&&g_windowManager.GetActiveWindow()==WINDOW_FULLSCREEN_VIDEO;
 bool held=!video||g_application.IsPaused()||buffering;double at=Position();
 bool creditsAutoplay=prefs.autoplayEpisodes&&prefs.skipSections;
 bool skipAll=prefs.skipSections;
 if(video){
  bool terminalNext=episodeAutoplay.TerminalOutro(at)&&!playing.next.empty()&&prefs.autoplayEpisodes;
  // Let the current episode keep playing if the next stream is still preparing.
  // An error or end of file can still use the ordinary transition.
  bool waitForNext=skipAll&&terminalNext&&NextPreloadPending(playing.next);
  if(episodeAutoplay.Update(at,held||waitForNext,creditsAutoplay,GetTickCount(),skipAll)){
   InterlockedExchange(&pendingSegmentSkip,0);
   pendingEpisodeItem=playing.id;
   InterlockedExchange(&pendingEpisodeNext,1);
  }else if(!terminalNext||!creditsAutoplay){
   double target=segmentSkipper.Update(playing.id,playing.segments,at,held,prefs.skipSections,prefs.skipSections,prefs.skipSections);
   if(target>0){pendingSegmentEnd=target;pendingSegmentSession=playSession;pendingSegmentType=segmentSkipper.Kind();InterlockedExchange(&pendingSegmentSkip,1);}
  }
 }else if(changing||busy)episodeAutoplay.Update(at,true,creditsAutoplay,GetTickCount(),skipAll);
 CGUIWindowHome* home=HomeWindow();if(home){
  double recap=episodeAutoplay.SegmentEnd("recap",at),intro=episodeAutoplay.SegmentEnd("intro",at),outro=episodeAutoplay.SegmentEnd("outro",at);
  home->SetProperty("jf.skipvisible",video&&(recap>0||intro>0||(outro>0&&!episodeAutoplay.Counting())));
  Prop("jf.skiplabel",recap>0?"Skip recap":intro>0?"Skip intro":!playing.next.empty()&&episodeAutoplay.TerminalOutro(at)?"Next episode":"Skip credits");
  home->SetProperty("jf.autoplayvisible",video&&episodeAutoplay.Counting());char countdown[80];_snprintf(countdown,sizeof(countdown),"Next episode in %d",episodeAutoplay.Remaining());Prop("jf.autoplaylabel",countdown);
 }
 if(video&&!buffering&&g_application.IsPaused()&&!pauseControlsShown){pauseControlsShown=true;CGUIDialog* dialog=(CGUIDialog*)g_windowManager.GetWindow(CONTROLS_WINDOW);if(!dialog||!dialog->IsDialogRunning())Controls();}else if(!g_application.IsPaused()||buffering)pauseControlsShown=false;

 if(musicOpen&&active&&playing.type=="Audio"&&!changing){musicOpen=false;if(!g_windowManager.GetWindow(MUSIC_WINDOW))g_windowManager.Add(new MusicWindow());g_windowManager.ActivateWindow(MUSIC_WINDOW);}
}
ArtworkIdle::Mode ArtworkIdleMode(){
 if(busy||changing||videoStartPending||introRunning||reportJob)return ArtworkIdle::Inactive;
 const int modal=g_windowManager.GetTopMostModalDialogID();
 if(active){
  const bool paused=g_application.m_pPlayer&&g_application.IsPaused()&&
                    !g_application.m_pPlayer->IsBuffering();
  const bool pauseControls=modal==WINDOW_INVALID||modal==CONTROLS_WINDOW;
  return paused&&pauseControls?ArtworkIdle::Paused:ArtworkIdle::Inactive;
 }
 if(g_application.IsPlaying()||modal!=WINDOW_INVALID||g_windowManager.GetActiveWindow()!=WINDOW_HOME)
  return ArtworkIdle::Inactive;
 const CGUIWindowHome* home=HomeWindow();
 if(!home)return ArtworkIdle::Inactive;
 const CStdString mode=home->GetProperty("jf.mode");
 return !mode.empty()&&mode!="connect"&&mode!="updates"?ArtworkIdle::Menu:ArtworkIdle::Inactive;
}
bool ArtworkScreensaverArmed(){return artworkIdle.Armed();}
void PollArtworkScreensaver(){
 ArtworkIdle::Mode mode=ArtworkIdleMode();
 const Detail& fallback=mode==ArtworkIdle::Paused?playing:hero;
 if(mode!=ArtworkIdle::Inactive&&ArtworkImage(fallback).empty()){
  size_t i=0;
  while(i<showcase.size()&&ArtworkImage(showcase[i]).empty())++i;
  if(i==showcase.size())mode=ArtworkIdle::Inactive;
 }
 const bool due=artworkIdle.Update(mode,GetTickCount(),prefs.pauseMinutes*60000);
 ArtworkDialog* art=static_cast<ArtworkDialog*>(g_windowManager.GetWindow(ART_WINDOW));
 if(!due){
  if(art&&art->IsDialogRunning())art->Close(true);
  return;
 }
 if(!art){art=new ArtworkDialog();g_windowManager.Add(art);}
 if(!art->IsDialogRunning()){
  CGUIDialog* controls=static_cast<CGUIDialog*>(g_windowManager.GetWindow(CONTROLS_WINDOW));
  if(mode==ArtworkIdle::Paused&&controls)controls->Close(true);
  art->Start(fallback);
 }
}
void Controls(){if(!active)return;if(playing.type=="Audio"){musicOpen=true;return;}if(!g_windowManager.GetWindow(CONTROLS_WINDOW))g_windowManager.Add(new PlayerDialog());((CGUIDialog*)g_windowManager.GetWindow(CONTROLS_WINDOW))->DoModal();}
bool PlaybackAction(int action){if(!active)return false;if(playing.type=="TvChannel"&&action==ACTION_MOVE_DOWN){LiveFavorites();return true;}if(playing.type=="TvChannel"){if(action==ACTION_PREV_ITEM||action==ACTION_STEP_BACK||action==ACTION_SMALL_STEP_BACK||action==ACTION_BIG_STEP_BACK){SwitchLiveChannel(-1);return true;}if(action==ACTION_NEXT_ITEM||action==ACTION_STEP_FORWARD||action==ACTION_BIG_STEP_FORWARD){SwitchLiveChannel(1);return true;}}if(action==ACTION_PAUSE&&g_application.m_pPlayer){g_application.m_pPlayer->Pause();if(g_application.IsPaused()){pauseControlsShown=true;Controls();}return true;}if(action==ACTION_STOP||action==ACTION_NAV_BACK||action==ACTION_PREVIOUS_MENU){StopPlayback();return true;}if(action==ACTION_SHOW_OSD||action==ACTION_CONTEXT_MENU||action==ACTION_MOVE_UP||action==ACTION_MOVE_DOWN){Controls();return true;}if(action==ACTION_STEP_BACK||action==ACTION_SMALL_STEP_BACK){Seek(-10);return true;}if(action==ACTION_STEP_FORWARD){Seek(10);return true;}if(action==ACTION_BIG_STEP_BACK){Seek(-10);return true;}if(action==ACTION_BIG_STEP_FORWARD){Seek(10);return true;}if(action==ACTION_ANALOG_SEEK_FORWARD||action==ACTION_ANALOG_SEEK_BACK){focusTimeline=true;Controls();return true;}if(action==ACTION_NEXT_ITEM){Next();return true;}return false;}
void PlaybackEnded(bool ended){if(!changing&&active){if(playing.type=="Audio"||playing.type=="Episode"||playing.type=="TvChannel"){CaptureLog(2,ended?"Playback reached end; awaiting main-thread handoff":"Playback stopped; awaiting main-thread notification");return;}active=false;{CSingleLock lock(logLock);if(!ended&&lastErrorTime&&GetTickCount()-lastErrorTime<5000)InterlockedExchange(&pendingFailure,1);}musicOpen=false;CaptureLog(2,ended?"Playback ended":"Playback stopped");}}
bool HandleMusicPlaybackEvent(const std::string& path,bool ended){
 // Called after Application rejects stale notifications, on the GUI thread.
 // The legacy XBMC playlist player does not own Jellyfin music queues.
 if((playing.type!="Audio"&&playing.type!="Episode"&&playing.type!="TvChannel"&&playing.type!="Movie"&&playing.type!="Video"&&playing.type!="MusicVideo")||!IsMediaPath(path)||Query(path,"jf360_session")!=playSession)return false;
 if(changing)return false;
 if(active){if(playing.type=="TvChannel"){JF360::ReleaseLiveSession(playSession);InterlockedExchange(&pendingLiveReturn,1);}RememberEpisode(ended);if(playing.type!="Audio"&&playing.type!="TvChannel"){ReturnToEpisode();InterlockedExchange(&pendingEpisodeReturn,1);}active=false;musicOpen=false;bool error=false;{CSingleLock lock(logLock);error=lastErrorTime&&GetTickCount()-lastErrorTime<5000;}
  if(error)InterlockedExchange(&pendingFailure,1);else if(ended){if(playing.type=="Audio")InterlockedExchange(&pendingNext,1);else if(prefs.autoplayEpisodes&&!episodeAutoplay.Cancelled()&&!playing.next.empty()){pendingEpisodeItem=playing.id;InterlockedExchange(&pendingEpisodeNext,1);}}UpdatePosition();}
 return ended;
}
void CheckPlaybackError(){
 if(!changing&&!IsBusy()&&!g_application.IsPaused()&&(!g_application.m_pPlayer||!g_application.m_pPlayer->IsBuffering())&&InterlockedExchange(&pendingSegmentSkip,0)){
  bool enabled=prefs.skipSections;
  if(active&&enabled&&pendingSegmentSession==playSession&&!g_application.IsPaused()&&
     episodeAutoplay.SegmentEnd(pendingSegmentType,Position())==pendingSegmentEnd){
   double target=pendingSegmentEnd;
   if(pendingSegmentType!="outro")
    target=AfterSkippedOpening(playing.segments,target,playing.duration,prefs.skipSections,prefs.skipSections);
   SeekAbsolute(target);
  }
 }

 // A running audio clock is not proof that a video frame reached the display.
 if(active&&videoStartPending&&!changing&&!IsBusy()&&playing.type!="Audio"&&!g_renderManager.HasPresentedFrame()&&(DWORD)(GetTickCount()-playOpenedAt)>=30000){
  CaptureLog(4,"Video startup timed out before a frame could be drawn");
  if(!playbackRecoveryUsed&&playQuality!="360p"){
   playbackRecoveryUsed=true;Detail retry=playing;std::string quality=playQuality=="original"?"480p":"360p";
   Play(retry,recoveryPosition,quality,playSubtitle,false,true);return;
  }
  StopPlayback();NoticeUI("Video could not reach the display.","Debug log: jellyfin360.log beside default.xex");return;
 }
 if(!changing&&!IsBusy()&&InterlockedExchange(&pendingEpisodeNext,0)){
  if(playing.type=="Episode"&&pendingEpisodeItem==playing.id&&prefs.autoplayEpisodes&&!playing.next.empty())Next(true);
 }
 if(!changing&&!IsBusy()&&InterlockedCompareExchange(&pendingNext,0,1)==1){AdvanceMusic(true);}if(InterlockedExchange(&failedReplay,0)){std::string path;double seconds;{CSingleLock lock(logLock);path=failedReplayPath;seconds=failedReplayAt;}if(active&&JF360::Query(path,"jf360_session")==playSession)SeekAbsolute(playBase+seconds,true);}if(InterlockedExchange(&pendingFailure,0)){
 if(!changing&&!active&&playing.type!="Audio"&&!playbackRecoveryUsed&&playQuality!="360p"&&GetTickCount()-playOpenedAt<15000){
  playbackRecoveryUsed=true;Detail retry=playing;double at=recoveryPosition;std::string q=playQuality=="original"?"480p":"360p";
  CaptureLog(3,"Decoder stopped during startup; retrying compatibility quality once");Play(retry,at,q,playSubtitle,false,true);return;
 }
 std::string reason;{CSingleLock lock(logLock);reason=lastPlayerError;}if(!reason.empty())NoticeUI(reason.substr(0,190),"Debug log: jellyfin360.log in the app folder.");}if(!changing&&!IsBusy()&&!active&&playing.type=="TvChannel"&&InterlockedExchange(&pendingLiveReturn,0)){StopPlayback();if(g_windowManager.GetActiveWindow()==WINDOW_FULLSCREEN_VIDEO)g_windowManager.ActivateWindow(WINDOW_HOME);}if(!changing&&!IsBusy()&&!active&&playing.type!="Audio"&&playing.type!="TvChannel"&&InterlockedExchange(&pendingEpisodeReturn,0)){StopPlayback();if(g_windowManager.GetActiveWindow()==WINDOW_FULLSCREEN_VIDEO)g_windowManager.ActivateWindow(WINDOW_HOME);}}

void CaptureLog(int level,const char* message){if(level==0)return;std::string clean=Redact(message?message:"");CSingleLock lock(logLock);std::string tail=clean.substr(0,68);for(size_t n=0;n<tail.size();n++)if(tail[n]=='['||tail[n]==']'||tail[n]=='\n'||tail[n]=='\r')tail[n]=' ';debugLines.push_back(tail);if(debugLines.size()>6)debugLines.erase(debugLines.begin());if(level>=4&&clean.find("Creating XAudio2 Audio Renderer")==std::string::npos&&clean.find("Got MSGQ_ABORT")==std::string::npos&&clean.find("texture")==std::string::npos&&clean.find("/v1/image/")==std::string::npos){lastPlayerError=clean;lastErrorTime=GetTickCount();}FILE* check=fopen("D:\\jellyfin360.log","rb");if(check){fseek(check,0,SEEK_END);long size=ftell(check);fclose(check);if(size>2*1024*1024){DeleteFileA("D:\\jellyfin360.previous.log");MoveFileA("D:\\jellyfin360.log","D:\\jellyfin360.previous.log");}}FILE* f=fopen("D:\\jellyfin360.log","ab");if(f){fprintf(f,"%lu [%d] %s\n",GetTickCount(),level,clean.c_str());fclose(f);}}
void ShutdownDiagnostics(){ShutdownNextPreload();if(playing.type=="TvChannel"){Config config;if(Connection(config)){std::string response,error;long status;DirectFetch(config,"/v1/live-close.xml",response,error,status,8);}}CancelLiveMetadata();if(liveMetadataJob){WaitForSingleObject(liveMetadataThread,INFINITE);CloseHandle(liveMetadataThread);delete liveMetadataJob;liveMetadataJob=NULL;liveMetadataThread=NULL;}CancelCaptionLoad();if(captionJob){WaitForSingleObject(captionThread,INFINITE);CloseHandle(captionThread);delete captionJob;captionJob=NULL;captionThread=NULL;}if(reportJob){InterlockedExchange(&reportJob->cancel,1);WaitForSingleObject(reportThread,INFINITE);CloseHandle(reportThread);delete reportJob;reportJob=NULL;reportThread=NULL;}try{Update::Store storage("D:\\");EndDiagnosticSession(storage);}catch(const std::exception&){} }
}

CGUIWindowHome::CGUIWindowHome():CGUIWindow(WINDOW_HOME,"Home.xml"),m_settingsCategory(0),m_started(false),m_browserId(610),m_pendingFocus(0),m_homeFocus(601),m_backdropDue(0),m_creditLine(0),m_episodeDue(0){m_loadOnDemand=false;for(int i=0;i<5;i++)m_rows[i]=new CFileItemList();m_browser=new CFileItemList();m_seasons=new CFileItemList();m_people=new CFileItemList();m_similar=new CFileItemList();}
CGUIWindowHome::~CGUIWindowHome(){ShutdownNextPreload();CancelSearch();if(logoThread){InterlockedExchange(&logoJob->cancel,1);WaitForSingleObject(logoThread,INFINITE);CloseHandle(logoThread);delete logoJob;}if(episodeJob){InterlockedExchange(&episodeJob->cancel,1);WaitForSingleObject(episodeThread,INFINITE);CloseHandle(episodeThread);delete episodeJob;episodeJob=NULL;}if(relatedJob){InterlockedExchange(&relatedJob->cancel,1);WaitForSingleObject(relatedThread,INFINITE);CloseHandle(relatedThread);delete relatedJob;relatedJob=NULL;}if(brandingThread){InterlockedExchange(&brandingJob->cancel,1);WaitForSingleObject(brandingThread,INFINITE);CloseHandle(brandingThread);delete brandingJob;}for(int i=0;i<5;i++)delete m_rows[i];delete m_browser;delete m_seasons;delete m_people;delete m_similar;}
void CGUIWindowHome::Mode(const char* mode,int focus){if(std::string(mode)!="seasons"&&episodeJob)InterlockedExchange(&episodeJob->cancel,1);m_mode=mode;SetProperty("jf.mode",mode);m_focusPath.clear();m_pendingBackdrop.clear();m_backdropDue=0;SetProperty("jf.herochanging",false);m_pendingFocus=focus;}
void CGUIWindowHome::OnInitWindow(){CGUIWindow::OnInitWindow();if(!m_started){m_started=true;DeleteFileA(BUG_REPORT_QR);prefs.Load();JF360::InitializeUpdates();Prop("jf.reportsetting","Export diagnostics to USB...");try{JF360::Update::Store storage("D:\\");JF360::BeginDiagnosticSession(storage);}catch(const std::exception& e){JF360::CaptureLog(3,e.what());}JF360::CaptureLog(2,JF360_APP_NAME " " JF360_VERSION " started");HANDLE module=NULL;const char* names[]={"Jellyfin360-Direct-Playback-Test.xex","Jellyfin360-Direct.xex","default.xex"};for(int n=0;n<3;n++)if(XexGetModuleHandle(names[n],&module)==0&&module){JF360::CaptureLog(2,(std::string("Loaded executable module: ")+names[n]).c_str());localVideoTestPending=n==0;break;}Connect();Sound("startup.wav");}else{prefs.Apply();RefreshPlaybackReturn();}}
void CGUIWindowHome::Connect(){JF360::Config c;bool saved=JF360::Connection(c);bool known=saved&&prefs.savedBridge==c.server+"|"+c.userId;
 showcase.clear();hero=Detail();
 SetProperty("jf.server",known&&!prefs.savedName.empty()?prefs.savedName.c_str():JF360_APP_NAME);SetProperty("jf.savedlabel",known&&!prefs.savedName.empty()?(std::string("Continue on ")+prefs.savedName).c_str():"Continue on saved server");
 SetProperty("jf.preview","");
 if(!known){DeleteFileA("D:\\theme\\server-logo.png");if(logoJob)InterlockedExchange(&logoJob->cancel,1);prefs.Apply();}if(saved&&!known)DeleteFileA("D:\\jf-server-background.jpg");
 bool cached=known&&XFILE::CFile::Exists("D:\\jf-server-background.jpg");
 SetProperty("jf.backdrop",cached?"D:\\jf-server-background.jpg":known?prefs.savedArtwork.c_str():"");SetProperty("jf.bridge",saved?c.server.c_str():"Sign in to your Jellyfin server");SetProperty("jf.saved",saved);Mode("connect",saved?1001:1002);
 if(saved&&!brandingJob){brandingStage=0;brandingJob=new FetchJob();brandingJob->timeout=12;brandingJob->url=c.server+"/v1/branding.xml";brandingThread=CreateThread(NULL,0,Fetch,brandingJob,0,NULL);if(!brandingThread){delete brandingJob;brandingJob=NULL;}}
}
void CGUIWindowHome::PollBranding(){PollServerLogo();if(!brandingJob||!brandingJob->done)return;
 JF360::Config c;bool same=JF360::Connection(c)&&brandingJob->account==c.server+"|"+c.userId&&brandingJob->url.compare(0,c.server.size()+1,c.server+"/")==0;
 std::string next;int stage=brandingStage;
 if(same&&stage<2){
  std::string name,art;
  if(brandingJob->ok){TiXmlDocument doc;doc.Parse(brandingJob->response.c_str());const TiXmlElement* r=doc.RootElement();
   if(!doc.Error()&&r){name=T(r,"server");
    if(stage==0&&std::string(r->Value())=="branding"){art=T(r,"backdrop");QueueServerLogo(T(r,"logo"));}
    else if(stage==1&&std::string(r->Value())=="home"){
     const TiXmlElement* slides=r->FirstChildElement("showcase");
     for(const TiXmlElement* e=slides?slides->FirstChildElement("slide"):NULL;e&&art.empty();e=e->NextSiblingElement("slide"))art=T(e,"backdrop");
    }
   }
  }
  if(!name.empty()){prefs.savedBridge=c.server+"|"+c.userId;prefs.savedName=name.substr(0,120);
   if(m_mode=="connect"){SetProperty("jf.server",prefs.savedName.c_str());SetProperty("jf.savedlabel",(std::string("Continue on ")+prefs.savedName).c_str());}}
  if(art.compare(0,c.server.size()+1,c.server+"/")!=0)art.clear();
  if(!art.empty()){prefs.savedArtwork=art;next=art;brandingStage=2;
   if(m_mode=="connect"&&!XFILE::CFile::Exists("D:\\jf-server-background.jpg"))SetProperty("jf.backdrop",art.c_str());}
  else if(stage==0){next=c.server+"/v1/home.xml";brandingStage=1;}
  if(!name.empty())prefs.Save();
 }else if(same&&stage==2&&brandingJob->ok){
  const std::string& bytes=brandingJob->response;
  bool jpeg=bytes.size()>3&&(unsigned char)bytes[0]==255&&(unsigned char)bytes[1]==216;
  bool png=bytes.size()>8&&bytes.compare(0,8,"\x89PNG\r\n\x1a\n",8)==0;
  if(jpeg||png){FILE* f=fopen("D:\\jf-server-background.tmp","wb");bool ok=false;
   if(f){ok=fwrite(bytes.data(),1,bytes.size(),f)==bytes.size();if(fclose(f))ok=false;}
   if(ok&&MoveFileExA("D:\\jf-server-background.tmp","D:\\jf-server-background.jpg",MOVEFILE_REPLACE_EXISTING)){
    if(m_mode=="connect")SetProperty("jf.backdrop","D:\\jf-server-background.jpg");
   }else DeleteFileA("D:\\jf-server-background.tmp");
  }
 }
 CloseHandle(brandingThread);brandingThread=NULL;delete brandingJob;brandingJob=NULL;
 if(!next.empty()){
  brandingJob=new FetchJob();brandingJob->timeout=12;brandingJob->url=next;
  brandingThread=CreateThread(NULL,0,Fetch,brandingJob,0,NULL);
  if(!brandingThread){delete brandingJob;brandingJob=NULL;}
 }
}
void CGUIWindowHome::StartHome(){if(!g_windowManager.GetWindow(INTRO_WINDOW))g_windowManager.Add(new IntroDialog());((IntroDialog*)g_windowManager.GetWindow(INTRO_WINDOW))->Run();Home();}
void CGUIWindowHome::Bind(int id,CFileItemList* list){std::string key=id>=600&&id<605?std::string("home")+char(id-600+'0'):m_path;int selected=m_selection[key];if(selected>=list->Size())selected=0;CGUIMessage msg(GUI_MSG_LABEL_BIND,GetID(),id,selected,0,list);CGUIWindow::OnMessage(msg);}
void CGUIWindowHome::Home(){TiXmlDocument doc;std::string error;if(!JF360::Request("/v1/home.xml",doc,error)){JF360::NoticeUI(error);Connect();return;}const TiXmlElement* root=doc.RootElement();if(!root||std::string(root->Value())!="home"){JF360::NoticeUI("Could not read the Jellyfin home screen.");return;}SetProperty("jf.server",T(root,"server").c_str());JF360::Config saved;if(JF360::Connection(saved)){WatchScope();prefs.savedBridge=saved.server+"|"+saved.userId;prefs.savedName=T(root,"server");prefs.Save();}const char* kinds[]={"views","resume","movies","shows","nextup"};for(int n=0;n<5;n++){m_rows[n]->Clear();for(const TiXmlElement* s=root->FirstChildElement("section");s;s=s->NextSiblingElement("section")){if(s->Attribute("id")&&std::string(s->Attribute("id"))==kinds[n]){const TiXmlElement* d=s->FirstChildElement("directory");if(d)ParseList(d,m_rows[n]);}}if(n==1){for(int row=0;row<m_rows[n]->Size();row++){CFileItemPtr item=m_rows[n]->Get(row);std::string series=item->GetProperty("jf.seriesid").c_str();std::map<std::string,Detail>::const_iterator latest=watchedEpisodes.find(series);if(latest!=watchedEpisodes.end()&&(latest->second.duration<=0||latest->second.resume<latest->second.duration-1)&&(DWORD)(GetTickCount()-watchedAt[series])<60000){const Detail& v=latest->second;item->SetLabel(v.title.c_str());item->SetPath(("jellyfin://detail/"+v.id+"/").c_str());item->SetThumbnailImage(v.poster.c_str());item->SetProperty("jf.id",v.id.c_str());item->SetProperty("jf.resume",v.resume);item->SetProperty("jf.plot",v.plot.c_str());item->SetProperty("jf.backdrop",v.backdrop.c_str());item->SetProperty("jf.logo",v.logo.c_str());}}}SetProperty((std::string("jf.row")+char('0'+n)).c_str(),m_rows[n]->Size()>0);Bind(600+n,m_rows[n]);}showcase.clear();const TiXmlElement* art=root->FirstChildElement("showcase");for(const TiXmlElement* e=art?art->FirstChildElement("slide"):NULL;e&&showcase.size()<24;e=e->NextSiblingElement("slide")){Detail v=Feature(e);if(!v.id.empty())showcase.push_back(v);}if(!showcase.empty())SetHero(showcase[0]);SetProperty("jf.hero",!showcase.empty());
 int first=104;for(int n=4;n>=0;n--)if(m_rows[n]->Size()>0)first=600+n;SetProperty("jf.homeempty",first==104);m_history.clear();m_path="jellyfin://home/";if(m_homeFocus>=600&&m_homeFocus<=604&&m_rows[m_homeFocus-600]->Size()>0)first=m_homeFocus;if(first>=600&&first<=604)m_homeFocus=first;Mode("home",first);}
void CGUIWindowHome::Browse(const std::string& requested,bool remember){std::string path=requested;if(path=="jellyfin://livetv/")path=LivePath();if(path.compare(0,19,"jellyfin://channel/")==0){size_t end=path.find('/',19);StartLive(path.substr(19,end==std::string::npos?end:end-19));return;}if(path=="jellyfin://root/"||path=="jellyfin://home/"){Home();return;}if(remember&&!m_path.empty())m_history.push_back(m_path);m_path=path;size_t begin=path.find("://");size_t slash=path.find('/',begin+3);std::string kind=path.substr(begin+3,slash-begin-3);if(m_mode!="seasons"&&(kind=="seasons"||kind=="folder"))CGUITextureD3D::CaptureSeasonBackdrop();if(kind=="seasons"){
  std::string series=path.substr(slash+1,path.find('/',slash+1)-slash-1);TiXmlDocument rows;std::string error;
  std::string page=JF360::Query(path,"start"),source="jellyfin://folder/"+series+"/?start="+page;
  if(!JF360::Request("/v1/list.xml?path="+JF360::Encode(source),rows,error)){JF360::NoticeUI(error);return;}
  if(rows.RootElement())Seasons(series,JF360::Query(path,"season"),rows.RootElement(),page,JF360::Query(path,"episode_start"));return;
 }if(kind=="search"){Search(path);return;}if(kind=="item"||kind=="detail"){size_t end=path.find('/',slash+1);Details(path.substr(slash+1,end-slash-1));return;}TiXmlDocument doc;std::string error;if(!JF360::Request("/v1/list.xml?path="+JF360::Encode(path),doc,error)){JF360::NoticeUI(error);return;}const TiXmlElement* r=doc.RootElement();if(!r)return;
 std::string content=r->Attribute("content")?r->Attribute("content"):"";
 if(content=="seasons"){Seasons(r->Attribute("seriesid")?r->Attribute("seriesid"):"","",r,JF360::Query(path,"start"));return;}
 if(content=="episodes"){
  std::string series=r->Attribute("seriesid")?r->Attribute("seriesid"):"",season=r->Attribute("seasonid")?r->Attribute("seasonid"):"";TiXmlDocument rows;
  if(!series.empty()&&JF360::Request("/v1/list.xml?path="+JF360::Encode("jellyfin://folder/"+series+"/"),rows,error)&&rows.RootElement())Seasons(series,season,rows.RootElement(),"",JF360::Query(path,"start"));return;
 }
 if(!ParseList(r,m_browser))return;bool wide=r->Attribute("layout")&&std::string(r->Attribute("layout"))=="landscape";bool square=r->Attribute("layout")&&std::string(r->Attribute("layout"))=="square";bool tracks=r->Attribute("tracks")&&std::string(r->Attribute("tracks"))=="true";bool tv=r->Attribute("content")&&std::string(r->Attribute("content"))=="livetv";m_browserId=tv?617:tracks?613:square?612:wide?611:610;CGUIControl* movieGrid=const_cast<CGUIControl*>(GetControl(610));if(movieGrid){movieGrid->SetPosition(128,content=="movies"?216:184);movieGrid->SetHeight(content=="movies"?484:516);}SetProperty("jf.alphabet",content=="movies");SetProperty("jf.tvbrowse",tv);if(tv)SetProperty("jf.backdrop",GetProperty("jf.themebackground"));SetProperty("jf.tvguide",tv&&JF360::Query(path,"view")=="guide");SetProperty("jf.tvsearchlabel",liveSearch.empty()?"Search TV":"Search: "+liveSearch);SetProperty("jf.musictracks",tracks);SetProperty("jf.musiclibrary",r->Attribute("content")&&std::string(r->Attribute("content"))=="music");SetProperty("jf.wide",wide);SetProperty("jf.square",square);SetProperty("jf.heading",r->Attribute("title")?r->Attribute("title"):"Library");SetProperty("jf.emptylabel",r->Attribute("content")&&std::string(r->Attribute("content"))=="livetv"?"No matching channels. Try turning favorites off or clearing TV search.":"No titles found.");SetProperty("jf.empty",m_browser->Size()==0);Bind(m_browserId,m_browser);Mode("browse",tv&&m_browser->Size()==0?622:m_browserId);}
// The season list stays in place while the selected season loads asynchronously.
void CGUIWindowHome::Seasons(const std::string& series,const std::string& season,const TiXmlElement* rows,const std::string& page,const std::string& episodePage){
  if(series.empty()||!rows||!ParseList(rows,m_seasons))return;
 m_seriesId=series;m_seasonPage=page;m_seasonId.clear();m_episodeSent.clear();m_episodePath.clear();
 m_path="jellyfin://seasons/"+series+"/?start="+page;
 SetProperty("jf.heading",rows->Attribute("title")?rows->Attribute("title"):"Episodes");
 SetProperty("jf.episodestatus",m_seasons->Size()?"Choose a season":"Jellyfin has no seasons for this series.");SetProperty("jf.episodeempty",true);
 m_browser->Clear();Bind(1911,m_browser);
 int selected=m_selection["seasons/"+series];if(!season.empty())for(int n=0;n<m_seasons->Size();++n)if(m_seasons->Get(n)->GetProperty("jf.id")==season.c_str()){selected=n;break;}
 if(selected<0||selected>=m_seasons->Size())selected=0;m_selection[m_path]=selected;Bind(1910,m_seasons);Mode("seasons",1910);
 if(m_seasons->Size()){
  CFileItemPtr item=m_seasons->Get(selected);if(item->GetProperty("jf.type")=="Season"){
   m_seasonId=item->GetProperty("jf.id").c_str();m_selection["seasons/"+series]=selected;
   QueueEpisodes(std::string(item->GetPath().c_str())+"?start="+episodePage);
  }
 }
}
void CGUIWindowHome::QueueEpisodes(const std::string& path){
 if(episodeJob)InterlockedExchange(&episodeJob->cancel,1);m_episodePath=path;m_episodeSent.clear();m_episodeDue=GetTickCount()+180;
 m_path="jellyfin://seasons/"+m_seriesId+"/?start="+m_seasonPage+"&season="+JF360::Encode(m_seasonId)+"&episode_start="+JF360::Query(path,"start");
 m_browser->Clear();Bind(1911,m_browser);SetProperty("jf.episodeempty",true);SetProperty("jf.episodeloading",true);SetProperty("jf.episodestatus","Loading episodes...");
}
void CGUIWindowHome::SelectSeason(bool enter){
 CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(1910);int n=list?list->GetSelectedItem():-1;if(n<0||n>=m_seasons->Size())return;CFileItemPtr item=m_seasons->Get(n);
 if(item->GetProperty("jf.type")!="Season"){if(enter)Browse(item->GetPath().c_str(),false);return;}
 std::string id=item->GetProperty("jf.id").c_str();m_selection["seasons/"+m_seriesId]=n;
 if(id!=m_seasonId){m_seasonId=id;QueueEpisodes(item->GetPath().c_str());}
 else if(enter&&!m_browser->Size()&&GetProperty("jf.episodeloading")!="1")QueueEpisodes(item->GetPath().c_str());
 if(enter&&m_browser->Size())m_pendingFocus=1911;
}
void CGUIWindowHome::PollEpisodes(){
 if(episodeJob&&InterlockedCompareExchange(&episodeJob->done,0,0)){
  WaitForSingleObject(episodeThread,INFINITE);CloseHandle(episodeThread);episodeThread=NULL;
  JF360::Config c;bool current=m_mode=="seasons"&&m_episodeSent==m_episodePath&&!episodeJob->cancel&&JF360::Connection(c)&&episodeJob->account==c.server+"|"+c.userId;
  if(current){bool ok=false;TiXmlDocument doc;doc.Parse(episodeJob->response.c_str());const TiXmlElement* r=doc.RootElement();
   if(episodeJob->ok&&!doc.Error()&&r&&r->Attribute("seriesid")&&m_seriesId==r->Attribute("seriesid")&&r->Attribute("seasonid")&&m_seasonId==r->Attribute("seasonid"))ok=ParseList(r,m_browser);
   if(ok){Bind(1911,m_browser);SetProperty("jf.episodeempty",!m_browser->Size());SetProperty("jf.episodestatus",m_browser->Size()?"":"No episodes in this season.");}
   else {m_browser->Clear();Bind(1911,m_browser);SetProperty("jf.episodeempty",true);SetProperty("jf.episodestatus","Could not load episodes. Select the season to retry.");}
   SetProperty("jf.episodeloading",false);
  }
  delete episodeJob;episodeJob=NULL;
 }
 if(m_mode!="seasons")return;
 if(GetFocusedControlID()==1910)SelectSeason();
 if(episodeJob||m_episodePath.empty()||m_episodeSent==m_episodePath||(LONG)(GetTickCount()-m_episodeDue)<0)return;
 JF360::Config c;if(!JF360::Connection(c))return;episodeJob=new FetchJob();episodeJob->timeout=12;episodeJob->url=JF360::ListingUrl(c,m_episodePath);m_episodeSent=m_episodePath;
 episodeThread=CreateThread(NULL,0,Fetch,episodeJob,0,NULL);if(!episodeThread){delete episodeJob;episodeJob=NULL;SetProperty("jf.episodeloading",false);SetProperty("jf.episodestatus","Could not load episodes. Select the season to retry.");}
}
void CGUIWindowHome::PlayEpisode(int selected){
 if(selected<0||selected>=m_browser->Size())return;CFileItemPtr item=m_browser->Get(selected);m_selection[m_path]=selected;
 if(item->GetProperty("jf.id").IsEmpty()){QueueEpisodes(item->GetPath().c_str());m_pendingFocus=1910;return;}
 Detail episode;if(ReadDetail(item->GetProperty("jf.id").c_str(),episode)&&episode.type=="Episode")Play(episode,episode.resume,prefs.quality,-1);
}
void CGUIWindowHome::SelectSettings(int category,bool focus){if(category<0||category>5)return;m_settingsCategory=category;char value[12];_snprintf(value,sizeof(value),"%d",category);SetProperty("jf.settingscategory",value);if(focus)m_pendingFocus=settingsCategoryFirst[category];}
void CGUIWindowHome::StartRelated(const std::string& id){
 if(relatedJob)InterlockedExchange(&relatedJob->cancel,1);
 relatedItem=id;m_people->Clear();m_similar->Clear();Bind(1336,m_people);Bind(1337,m_similar);
 SetProperty("jf.castempty",true);SetProperty("jf.similarempty",true);SetProperty("jf.relatedstatus","Loading cast and similar titles...");
}
void CGUIWindowHome::PollRelated(){
 if(relatedJob&&InterlockedCompareExchange(&relatedJob->done,0,0)){
  WaitForSingleObject(relatedThread,INFINITE);CloseHandle(relatedThread);relatedThread=NULL;
  JF360::Config c;bool scope=JF360::Connection(c)&&relatedJob->account==c.server+"|"+c.userId;
  if(m_mode=="detail"&&scope&&relatedJob->ok&&!relatedJob->cancel){TiXmlDocument d;d.Parse(relatedJob->response.c_str());const TiXmlElement* r=d.RootElement();
   if(!d.Error()&&r&&T(r,"id")==detail.id){const TiXmlElement* cast=r->FirstChildElement("cast"),*similar=r->FirstChildElement("similar");
    if(cast)ParseList(cast->FirstChildElement("directory"),m_people);if(similar)ParseList(similar->FirstChildElement("directory"),m_similar);
    Bind(1336,m_people);Bind(1337,m_similar);SetProperty("jf.castempty",m_people->Size()==0);SetProperty("jf.similarempty",m_similar->Size()==0);
    SetProperty("jf.relatedstatus",T(r,"available")=="true"?"Jellyfin has no additional items for this section.":"Jellyfin did not provide similar titles.");
   }
  }else if(m_mode=="detail"&&!relatedJob->cancel)SetProperty("jf.relatedstatus","Could not load discovery information. Reopen this title to retry.");
  delete relatedJob;relatedJob=NULL;
 }
 if(relatedJob||relatedItem.empty()||m_mode!="detail")return;
 JF360::Config c;if(!JF360::Connection(c))return;relatedJob=new FetchJob();relatedJob->timeout=12;relatedJob->url=c.server+"/v1/related.xml?id="+JF360::Encode(relatedItem);relatedItem.clear();
 relatedThread=CreateThread(NULL,0,Fetch,relatedJob,0,NULL);if(!relatedThread){delete relatedJob;relatedJob=NULL;SetProperty("jf.relatedstatus","Could not load discovery information.");}
}
void CGUIWindowHome::Details(const std::string& id){if(!ReadDetail(id,detail))return;m_path="jellyfin://detail/"+detail.id+"/";SetProperty("jf.title",(detail.type=="Episode"&&!detail.series.empty()?detail.series:detail.title).c_str());SetProperty("jf.detaillogo",detail.logo.c_str());const bool resumeArt=m_mode=="home"&&m_homeFocus==601&&!detail.backdrop.empty();
 SetProperty("jf.detailart",(resumeArt?detail.backdrop:detail.detailArt).c_str());SetProperty("jf.browseepisodes",!detail.seriesId.empty()&&(detail.type!="Series"||!detail.continueId.empty()));SetProperty("jf.detailnext",detail.type=="Episode"&&!detail.next.empty());SetProperty("jf.browselabel",detail.type=="Series"?"Browse seasons":detail.seasonId.empty()?"Browse series":"Browse episodes");SetProperty("jf.plot",detail.plot.c_str());SetProperty("jf.meta",detail.meta.c_str());SetProperty("jf.detailseries",detail.series.c_str());SetProperty("jf.detailepisode",detail.episodeHeader.c_str());SetProperty("jf.credits",detail.credits.c_str());SetProperty("jf.poster",detail.poster.c_str());SetProperty("jf.backdrop",detail.backdrop.c_str());SetProperty("jf.resume",detail.resume>0);SetProperty("jf.series",detail.type=="Series");SetProperty("jf.episode",detail.type=="Episode");SetProperty("jf.playlabel",detail.type=="Series"?(detail.continueId.empty()?"Browse seasons":detail.resume>0?"Resume episode":"Play episode"):detail.resume>0?"Resume":"Play");playSubtitle=-1;m_creditLine=0;CGUITextBox* credits=(CGUITextBox*)GetControl(1321);if(credits)credits->Scroll(0);SetProperty("jf.detailsection","overview");StartRelated(id);Mode("detail",1301);}
void CGUIWindowHome::PlaybackReturn(const std::string& id){m_playbackReturn=id;}
void CGUIWindowHome::RefreshPlaybackReturn(){if(m_playbackReturn.empty())return;std::string item=m_playbackReturn;m_playbackReturn.clear();if(m_mode=="home")Home();else if(m_mode=="seasons")QueueEpisodes(m_episodePath);else Details(item);}
void CGUIWindowHome::Settings(){prefs.Apply();SelectSettings(m_settingsCategory,false);Mode("settings",1440+m_settingsCategory);}
void CGUIWindowHome::Choose(int id){CFileItemList* list=id>=600&&id<605?m_rows[id-600]:m_browser;CGUIBaseContainer* control=(CGUIBaseContainer*)GetControl(id);int selected=control?control->GetSelectedItem():-1;if(selected>=0&&selected<list->Size()){if(id<605){m_homeFocus=id;m_selection[std::string("home")+char(id-600+'0')]=selected;}else m_selection[m_path]=selected;CFileItemPtr song=list->Get(selected);if(song->GetProperty("jf.type")=="Audio"){StartMusic(song->GetProperty("jf.id").c_str(),m_path,prefs.musicShuffle,atoi(JF360::Query(m_path,"start").c_str())+selected);return;}Browse(song->GetPath().c_str());}}
void CGUIWindowHome::PlayMusicList(bool shuffle){
 for(int n=0;n<m_browser->Size();n++){CFileItemPtr song=m_browser->Get(n);if(song->GetProperty("jf.type")=="Audio"){StartMusic(song->GetProperty("jf.id").c_str(),m_path,shuffle,shuffle?-2:-3);return;}}
}
void CGUIWindowHome::MusicMenu(){
 CGUIBaseContainer* control=(CGUIBaseContainer*)GetControl(m_browserId);int selected=control?control->GetSelectedItem():-1;
 if(selected<0||selected>=m_browser->Size())return;CFileItemPtr item=m_browser->Get(selected);std::string type=item->GetProperty("jf.type").c_str(),id=item->GetProperty("jf.id").c_str();
 if(type!="Audio"&&type!="MusicAlbum"&&type!="Playlist"&&type!="MusicArtist")return;
 std::vector<std::string> labels;labels.push_back(type=="Audio"?"Play from here":"Play all");labels.push_back("Shuffle play");if(type=="Audio"){labels.push_back("Play next");labels.push_back("Add to queue");}labels.push_back("Now playing");labels.push_back("Stop music");
 int option=Select("Music",labels);if(option<0)return;
 if(option==0||option==1){StartMusic(id,type=="Audio"?m_path:"",option==1,option==1?-2:type=="Audio"?atoi(JF360::Query(m_path,"start").c_str())+selected:-3);return;}
 if(type=="Audio"&&(option==2||option==3)){
  if(!active||playing.type!="Audio"){StartMusic(id,m_path,prefs.musicShuffle,atoi(JF360::Query(m_path,"start").c_str())+selected);return;}
  JF360::MusicTrack track;track.id=id;track.title=item->GetLabel().c_str();if(!musicQueue.Add(track,option==2)){JF360::NoticeUI("The queue is full.");return;}UpdatePosition();return;
 }
 if(option==(int)labels.size()-2){if(active&&playing.type=="Audio")musicOpen=true;return;}
 if(option==(int)labels.size()-1)StopPlayback();
}
void CGUIWindowHome::Back(){if(m_mode=="updates"){prefs.Apply();Mode("settings",1419);return;}if(!m_history.empty()){std::string path=m_history.back();m_history.pop_back();Browse(path,false);}else if(m_mode!="connect")Home();}
bool CGUIWindowHome::OnAction(const CAction& action){
 if(JF360::IsBusy())return true;int id=action.GetID();int focused=GetFocusedControlID();
 if(m_mode=="settings"){
  if(focused>=1440&&focused<=1445&&id==ACTION_MOVE_RIGHT){SelectSettings(focused-1440);return true;}
  for(size_t n=0;n<sizeof(settingsOrder)/sizeof(settingsOrder[0]);++n)if(settingsOrder[n]==focused){
   if(id==ACTION_MOVE_LEFT){m_pendingFocus=1440+SettingsCategory(focused);return true;}
   if(id==ACTION_MOVE_UP||id==ACTION_MOVE_DOWN){int next=(int)n+(id==ACTION_MOVE_UP?-1:1);while(next>=0&&next<(int)(sizeof(settingsOrder)/sizeof(settingsOrder[0]))&&SettingsCategory(settingsOrder[next])!=m_settingsCategory)next+=id==ACTION_MOVE_UP?-1:1;if(next>=0&&next<(int)(sizeof(settingsOrder)/sizeof(settingsOrder[0])))m_pendingFocus=settingsOrder[next];return true;}
  }
 }
 if(m_mode=="seasons"){
  if(focused==1910&&(id==ACTION_MOVE_RIGHT||id==ACTION_SELECT_ITEM)){SelectSeason(true);return true;}
  if(focused==1911&&id==ACTION_MOVE_LEFT){m_pendingFocus=1910;return true;}
 }
 if(m_mode=="browse"&&GetProperty("jf.alphabet")=="1"){
  if(focused>=2001&&focused<=2028&&id==ACTION_MOVE_DOWN){if(m_browser->Size())m_pendingFocus=m_browserId;return true;}
  if(focused==610&&id==ACTION_MOVE_UP){CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(610);if(list&&list->GetSelectedItem()<5){std::string letter=JF360::Query(m_path,"alpha");size_t n=std::string("#ABCDEFGHIJKLMNOPQRSTUVWXYZ").find(letter);m_pendingFocus=letter.size()==1&&n!=std::string::npos?2002+(int)n:2001;return true;}}
 }
 if(m_mode=="browse"&&focused==617&&id==ACTION_MOVE_UP){CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(617);if(list&&list->GetSelectedItem()==0){m_pendingFocus=620;return true;}}
 if(m_mode=="browse"&&(id==ACTION_CONTEXT_MENU||action.GetButtonCode()==KEY_BUTTON_X)){MusicMenu();return true;}
 if(m_mode=="browse"&&focused>=614&&focused<=616&&id==ACTION_MOVE_DOWN){m_pendingFocus=m_browserId;return true;}
 if(m_mode=="browse"&&action.GetButtonCode()==KEY_BUTTON_Y&&active&&playing.type=="Audio"){musicOpen=true;return true;}
 if(m_mode=="browse"&&focused==613&&id==ACTION_MOVE_UP){CGUIBaseContainer* list=(CGUIBaseContainer*)GetControl(613);if(list&&list->GetSelectedItem()==0){m_pendingFocus=614;return true;}}
 if(m_mode=="home"&&focused>=600&&focused<=604){
  const int order[]={601,600,602,603,604};int row=0;while(row<5&&order[row]!=focused)row++;
  CGUIBaseContainer* c=(CGUIBaseContainer*)GetControl(focused);int selected=c?c->GetSelectedItem():0;
  if(id==ACTION_MOVE_RIGHT&&selected>=m_rows[focused-600]->Size()-1)return true;
  if(id==ACTION_MOVE_LEFT&&selected<=0){m_pendingFocus=101;return true;}
  if(id==ACTION_MOVE_UP||id==ACTION_MOVE_DOWN){int step=id==ACTION_MOVE_UP?-1:1;for(int next=row+step;next>=0&&next<5;next+=step)if(m_rows[order[next]-600]->Size()){m_pendingFocus=order[next];return true;}if(step<0)m_pendingFocus=101;return true;}
 }

 if(m_mode=="detail"){
  bool action=focused==1301||focused==1302||focused==1304||focused==1305;
  if(action&&id==ACTION_MOVE_DOWN){if(m_people->Size())m_pendingFocus=1336;else if(m_similar->Size())m_pendingFocus=1337;return true;}
  if(focused==1336&&id==ACTION_MOVE_UP){m_pendingFocus=1301;return true;}
  if(focused==1336&&id==ACTION_MOVE_DOWN){if(m_similar->Size())m_pendingFocus=1337;return true;}
  if(focused==1337&&id==ACTION_MOVE_UP){m_pendingFocus=m_people->Size()?1336:1301;return true;}
  if(focused==1337&&id==ACTION_MOVE_DOWN)return true;
 }
 if(m_mode=="detail"&&(focused==1301||focused==1302||focused==1304||focused==1305)&&(id==ACTION_MOVE_LEFT||id==ACTION_MOVE_RIGHT)){
  std::vector<int> actions;actions.push_back(1301);if(detail.resume>0&&detail.type!="Series")actions.push_back(1302);if(detail.type=="Episode"&&!detail.next.empty())actions.push_back(1305);if(!detail.seriesId.empty()&&(detail.type!="Series"||!detail.continueId.empty()))actions.push_back(1304);for(size_t n=0;n<actions.size();n++)if(actions[n]==focused){int next=(int)n+(id==ACTION_MOVE_RIGHT?1:-1);if(next<0)m_pendingFocus=101;else if(next<(int)actions.size())m_pendingFocus=actions[next];return true;}
 }

 if(m_mode=="search"){
  JF360::SearchShortcut shortcut=JF360::SearchButton(action.GetButtonCode(),KEY_BUTTON_X,KEY_BUTTON_Y,KEY_BUTTON_START);
  if(shortcut==JF360::SEARCH_DELETE)id=ACTION_BACKSPACE;else if(shortcut==JF360::SEARCH_SPACE)id=ACTION_SHIFT;else if(shortcut==JF360::SEARCH_RESULTS)id=ACTION_ENTER;
  if(id==ACTION_BACKSPACE){SearchKey(8);return true;}if(id==ACTION_SHIFT){SearchKey(' ');return true;}if(id==ACTION_ENTER){if(!GetProperty("jf.searcherror").IsEmpty()){searchSent.clear();searchDue=GetTickCount();}m_pendingFocus=m_browser->Size()?1510:1600;return true;}
  wchar_t key=action.GetUnicode();if(key>=32&&key<127){SearchKey((char)key);return true;}
 }
 if(id==ACTION_MOVE_RIGHT&&GetFocusedControlID()>=101&&GetFocusedControlID()<=105){m_pendingFocus=m_mode=="connect"?1002:m_mode=="detail"?1301:m_mode=="settings"?settingsCategoryFirst[m_settingsCategory]:m_mode=="updates"?1801:m_mode=="seasons"?1910:m_mode=="browse"?(m_path.compare(0,18,"jellyfin://livetv/")==0?620:m_browserId):m_mode=="search"?1600:m_homeFocus;return true;}
 if(id==ACTION_NAV_BACK||id==ACTION_PREVIOUS_MENU){if(m_mode=="search"&&GetFocusedControlID()==1510)m_pendingFocus=1600;else Back();return true;}
 return CGUIWindow::OnAction(action);
}
bool CGUIWindowHome::OnMessage(CGUIMessage& msg){if(msg.GetMessage()==GUI_MSG_CLICKED){if(JF360::IsBusy())return true;int id=msg.GetSenderId();if((id>=600&&id<=613)||id==617||id==1510){if(msg.GetParam1()==ACTION_SELECT_ITEM)Choose(id);return true;}if(id==614||id==615){PlayMusicList(id==615);return true;}if(id==616){if(active&&playing.type=="Audio")musicOpen=true;return true;}if(id>=1600&&id<1640){const char* keys="1234567890qwertyuiopasdfghjkl-zxcvbnm,.?";char key=keys[id-1600];SearchKey(key);return true;}if(id==1520){Browse("jellyfin://movies/");return true;}if(id==1521){Browse("jellyfin://shows/");return true;}

 if(id==1910){if(msg.GetParam1()==ACTION_SELECT_ITEM)SelectSeason(true);return true;}
 if(id==1911){if(msg.GetParam1()==ACTION_SELECT_ITEM){CGUIBaseContainer* control=(CGUIBaseContainer*)GetControl(1911);PlayEpisode(control?control->GetSelectedItem():-1);}return true;}
 if(id==1336||id==1337){CFileItemList* items=id==1336?m_people:m_similar;CGUIBaseContainer* control=(CGUIBaseContainer*)GetControl(id);int selected=control?control->GetSelectedItem():-1;if(selected>=0&&selected<items->Size())Browse(items->Get(selected)->GetPath().c_str());return true;}
 if(id==1304){std::string target=detail.type=="Series"?detail.id:detail.seasonId.empty()?detail.seriesId:detail.seasonId;if(!target.empty())Browse("jellyfin://folder/"+target+"/");return true;}if(id==1305){Detail next;if(!detail.next.empty()&&ReadDetail(detail.next,next))Play(next,0,prefs.quality,-1);return true;}
 if(id>=1440&&id<=1445){SelectSettings(id-1440);return true;}
 if(id==1423){EpisodeAutomation();return true;}
 if(id==1428){CustomVideoBitrates();return true;}
 if(id==1429){prefs.menuMotion=!prefs.menuMotion;prefs.Save();return true;}
 if(id==1422){LogoSetting();return true;}
 if(id==1427){OpenBugReport();return true;}
 if(id==1421){localVideoTestPending=true;return true;}
 if(id==1420){prefs.liveFavorites=!prefs.liveFavorites;prefs.Save();liveChannelsAt=0;return true;}
 if(id>=620&&id<=623){if(id==620)liveView="channels";else if(id==621)liveView="guide";else if(id==622){prefs.liveFavorites=!prefs.liveFavorites;prefs.Save();liveChannelsAt=0;}else {CStdString term=liveSearch.c_str();if(!CGUIDialogKeyboard::ShowAndGetInput(term,"Search TV channels (empty clears)",true))return true;liveSearch=term.c_str();}Browse(LivePath(),false);return true;}
 if(id>=2001&&id<=2028){std::string base=m_path.substr(0,m_path.find('?'));std::string letter=id==2001?"all":std::string(1,"#ABCDEFGHIJKLMNOPQRSTUVWXYZ"[id-2002]);Browse(base+"?alpha="+JF360::Encode(letter),false);return true;}
 if(id==1419){Mode("updates",1801);return true;}
 if(id>=1801&&id<=1807){JF360::UpdateView u=JF360::GetUpdateView();std::string error;
  if(id==1801){std::vector<std::string> channels;channels.push_back("Official releases (stable)");channels.push_back("Developer releases (prerelease)");int n=Select("Update channel",channels);if(n>=0&&n<2&&!JF360::SetUpdateChannel(n==1?JF360::Update::Developer:JF360::Update::Official,error))JF360::NoticeUI(error);}
  else if(id==1802){if(!JF360::CheckUpdates(error))JF360::NoticeUI(error);else m_pendingFocus=1806;}
  else if(id==1803){if(active||g_application.IsPlaying())JF360::NoticeUI("Stop playback before installing an update.");else{std::vector<std::string> choices;choices.push_back("Download, install and restart " JF360_APP_NAME);choices.push_back("Cancel");std::string heading=std::string("Install ")+JF360::Update::ChannelLabel(u.settings.channel)+" "+u.version+"?";if(Select(heading.c_str(),choices)==0&&!JF360::InstallUpdate(error))JF360::NoticeUI(error);}}
  else if(id==1804){if(!JF360::SetUpdateOptions(!u.settings.autoCheck,false,error))JF360::NoticeUI(error);}
  else if(id==1805)SelectPreviousUpdate(u);
  else if(id==1806){JF360::CancelUpdate();m_pendingFocus=1802;}else{prefs.Apply();Mode("settings",1419);}return true;
 }
 if(id==1417){std::vector<std::string> labels;labels.push_back("35% - light filtering");labels.push_back("45% - normal");labels.push_back("55% - drift protection");labels.push_back("65% - strong filtering");labels.push_back("75% - very strong filtering");int chosen=Select("Left stick dead zone",labels);if(chosen>=0&&chosen<5){prefs.stickDeadzone=35+chosen*10;prefs.Save();}return true;}
 if(id==1416){std::vector<std::string> names;const char* labels[]={"White","Jellyfin blue","Purple","Green","Orange","Netflix red"};const char* colors[]={"ffffffff","ff00b4e8","ffaa5cc3","ff43d69a","ffffa640","ffe50914"};for(int n=0;n<6;n++)names.push_back(labels[n]);int n=Select("Selector color",names);if(n>=0&&n<6){prefs.selector=colors[n];prefs.Save();}return true;}if(id==1410){ImportAsset(false);return true;}if(id==1411){ImportAsset(true);return true;}if(id==1412){ImportAsset(false,true);return true;}if(id==1415){prefs.introEnabled=!prefs.introEnabled;prefs.Save();return true;}
 if(id==1408){
  const int minutes[]={1,5,10,0};std::vector<std::string> labels;
  labels.push_back("After 1 minute");labels.push_back("After 5 minutes");
  labels.push_back("After 10 minutes");labels.push_back("Off");
  int n=Select("Artwork screensaver (menus and paused playback)",labels);
  if(n>=0&&n<4){prefs.pauseMinutes=minutes[n];prefs.Save();artworkIdle.Input(GetTickCount());}
  return true;
 }
 if(id==1409){CaptionStyle();return true;}
 if(id==101){Home();return true;}if(id==102){Search();return true;}if(id==103){Connect();return true;}if(id==104||id==1003){Settings();return true;}if(id==105){ExitApp();return true;}if(id==1001){StartHome();return true;}if(id==1002){CancelSearch();if(JF360::Setup())StartHome();return true;}if(id==1301){if(detail.type=="Series"){if(!detail.continueId.empty()){Detail latest;if(ReadDetail(detail.continueId,latest))Play(latest,detail.resume,prefs.quality,-1);}else Browse("jellyfin://folder/"+detail.id+"/");}else if(detail.book)StartBook(detail,false);else if(detail.type=="Audio")StartMusic(detail.id,"",prefs.musicShuffle);else Play(detail,detail.resume,prefs.quality,playSubtitle);return true;}if(id==1302){if(detail.book)StartBook(detail,true);else if(detail.type=="Audio")StartMusic(detail.id,"",prefs.musicShuffle);else Play(detail,0,prefs.quality,playSubtitle);return true;}if(id==1401){std::vector<std::string> names;const char* a[]={"Jellyfin blue","Purple","Green","Orange","Netflix red","White"};const char* colors[]={"ff00b4e8","ffaa5cc3","ff43d69a","ffffa640","ffe50914","fff4f4f7"};for(int n=0;n<6;n++)names.push_back(a[n]);int n=Select("Accent color",names);if(n>=0&&n<6){prefs.accent=colors[n];prefs.Save();}return true;}if(id==1402){Quality(false);return true;}if(id==1407){JF360::NoticeUI("Add PNG images inside the app's theme folder.","background.png, fallback-wide.png, fallback-poster.png; optional startup.wav, transition.wav, intro.gif.");return true;}if(id==1404){SaveReport();return true;}if(id==1406){Connect();return true;}}
 if(msg.GetMessage()==GUI_MSG_WINDOW_INIT){bool r=CGUIWindow::OnMessage(msg);if(!msg.GetStringParam().IsEmpty())Browse(msg.GetStringParam().c_str());return r;}return CGUIWindow::OnMessage(msg);}
void CGUIWindowHome::UpdateRailFocus(int focused){
 const bool rail=focused>=101&&focused<=105;
 SetProperty("jf.rail",rail);
 for(int n=101;n<=105;++n){
  CGUIControl* button=const_cast<CGUIControl*>(GetControl(n));
  if(button)button->SetWidth(rail?270.0f:64.0f);
 }
 CGUIControl* frame=const_cast<CGUIControl*>(GetControl(106));
 const CGUIControl* button=rail?GetControl(focused):NULL;
 if(frame)frame->SetVisible(button&&prefs.menuMotion);
 if(!frame||!button||!prefs.menuMotion){m_railFocus.Reset();return;}
 const float y=m_railFocus.Update(button->GetYPosition(),GetTickCount());
 if(frame->GetYPosition()!=y)frame->SetPosition(frame->GetXPosition(),y);
}
void CGUIWindowHome::FrameMove(){
 CGUIWindow::FrameMove();PollEpisodes();PollRelated();PollReport();JF360::PollUpdates(!active&&!g_application.IsPlaying()&&!JF360::IsBusy()&&!introRunning);
 JF360::UpdateView update=JF360::GetUpdateView();Prop("jf.updatechannel",JF360::Update::ChannelLabel(update.settings.channel));Prop("jf.updateversion",std::string("Installed: ")+JF360_VERSION+" ("+JF360_BUILD_CHANNEL+")");Prop("jf.updatestatus",update.status);Prop("jf.updatenotes",update.notes);Prop("jf.updateinstall",update.available?std::string("Download and install ")+update.version:"Install update");Prop("jf.updatecheck",update.settings.autoCheck?"Automatic checks: On":"Automatic checks: Off");Prop("jf.updateauto",update.settings.autoInstall?"Automatic installation: On":"Automatic installation: Off");Prop("jf.updatesetting",update.available?"Application updates: Available":"Application updates");Prop("jf.updateavailable",update.available?"true":"false");
 for(int n=1801;n<=1805;++n){CGUIControl* c=const_cast<CGUIControl*>(GetControl(n));if(c)c->SetEnabled(!update.busy&&!update.ready&&(n!=1803||update.available));}CGUIControl* cancel=const_cast<CGUIControl*>(GetControl(1806));if(cancel)cancel->SetEnabled(update.busy||update.ready);CGUIProgressControl* progress=(CGUIProgressControl*)GetControl(1808);if(progress)progress->SetPercentage((float)update.percent);
 if(m_mode=="updates"){int focus=GetFocusedControlID();if(update.busy&&focus>=1801&&focus<=1805)m_pendingFocus=1806;else if(!update.busy&&!update.ready&&focus==1806)m_pendingFocus=update.available?1803:1802;}
 if(JF360::IsBusy())return;if(localVideoTestPending){localVideoTestPending=false;PlayLocalVideoTest();return;}int id=GetFocusedControlID();if(m_mode=="settings"&&id>=1440&&id<=1445&&m_settingsCategory!=id-1440)SelectSettings(id-1440,false);UpdateRailFocus(id);
 if(m_mode=="home"){
  const CGUITextBox* synopsis=static_cast<const CGUITextBox*>(GetControl(1192));
  CGUIControl* metadata=const_cast<CGUIControl*>(GetControl(1193));
  if(synopsis&&metadata){
   float width=0,height=0;
   synopsis->GetTextExtent(width,height);
   // The textbox adds line padding beyond the measured glyph extent.
   float used=0;
   if(!hero.plot.empty())
    used=height>0?min(synopsis->GetHeight(),height+12.0f):synopsis->GetHeight();
   metadata->SetPosition(metadata->GetXPosition(),synopsis->GetYPosition()+used+6.0f);
  }
 }
 PollSearch();PollBranding();
 if((id<600||id>604)&&id!=610&&id!=611&&id!=612&&id!=613&&id!=617&&id!=1510){m_backdropDue=0;m_focusPath.clear();SetProperty("jf.herochanging",false);return;}
 if(id>=600&&id<=604)m_homeFocus=id;
 CFileItemList* list=id<605?m_rows[id-600]:m_browser;CGUIBaseContainer* c=(CGUIBaseContainer*)GetControl(id);int n=c?c->GetSelectedItem():-1;
 if(n>=0&&n<list->Size()){CFileItemPtr item=list->Get(n);if(item->GetPath().c_str()!=m_focusPath){m_focusPath=item->GetPath().c_str();SetProperty("jf.preview",item->GetLabel());m_pendingBackdrop=item->GetProperty("jf.backdrop").c_str();m_backdropDue=GetTickCount()+240;
  pendingHero=Detail();pendingHero.id=item->GetProperty("jf.id").c_str();pendingHero.path=item->GetPath().c_str();pendingHero.type=item->GetProperty("jf.type").c_str();pendingHero.title=item->GetLabel().c_str();if(pendingHero.type=="Episode"&&!item->GetProperty("jf.series").IsEmpty())pendingHero.title=item->GetProperty("jf.series").c_str();pendingHero.plot=item->GetProperty("jf.plot").c_str();pendingHero.meta=item->GetProperty("jf.meta").c_str();pendingHero.backdrop=m_pendingBackdrop;pendingHero.logo=item->GetProperty("jf.logo").c_str();pendingHero.resume=item->GetPropertyDouble("jf.resume");if(m_mode=="home")SetProperty("jf.herochanging",true);
 }}
 if(m_backdropDue&&(LONG)(GetTickCount()-m_backdropDue)>=0){if(m_mode=="home"){SetHero(pendingHero);SetProperty("jf.herochanging",false);}else if(m_mode!="search")SetProperty("jf.backdrop",m_pendingBackdrop.c_str());m_backdropDue=0;}
}
void CGUIWindowHome::Search(const std::string& page){searchForced=page;searchSent.clear();searchDue=GetTickCount()+1;m_path="jellyfin://search/"+JF360::Encode(searchText)+"/";SetProperty("jf.searchquery",searchText.empty()?"Search movies and series":searchText.c_str());Mode("search",1600);}
void CGUIWindowHome::SearchKey(char key){if(key==8){if(!searchText.empty())searchText.resize(searchText.size()-1);}else if(searchText.size()<100)searchText+=key;searchForced.clear();m_browser->Clear();CGUIMessage empty(GUI_MSG_LABEL_BIND,GetID(),1510,0,0,m_browser);CGUIWindow::OnMessage(empty);SetProperty("jf.searchempty",false);searchDue=GetTickCount()+550;m_path="jellyfin://search/"+JF360::Encode(searchText)+"/";SetProperty("jf.searchquery",searchText.empty()?"Search movies and series":searchText.c_str());SetProperty("jf.searcherror","");}
void CGUIWindowHome::PollSearch(){
 std::string route=searchForced.empty()?(searchText.empty()?"jellyfin://movies/":"jellyfin://search/"+JF360::Encode(searchText)+"/"):searchForced;
 if(searchJob&&searchJob->done){
  if(m_mode=="search"&&searchSent==route&&searchJob->ok){TiXmlDocument d;d.Parse(searchJob->response.c_str());if(!d.Error()&&d.RootElement()&&ParseList(d.RootElement(),m_browser)){CGUIMessage msg(GUI_MSG_LABEL_BIND,GetID(),1510,0,0,m_browser);CGUIWindow::OnMessage(msg);SetProperty("jf.searchempty",m_browser->Size()==0);SetProperty("jf.searcherror","");}}
  else if(m_mode=="search"&&searchSent==route)SetProperty("jf.searcherror","Search could not reach Jellyfin. Press Start to retry.");
  CloseHandle(searchThread);searchThread=NULL;delete searchJob;searchJob=NULL;SetProperty("jf.searching",false);
 }
 if(m_mode!="search"||searchJob||searchSent==route||(LONG)(GetTickCount()-searchDue)<0)return;
 JF360::Config config;if(!JF360::Connection(config))return;searchJob=new FetchJob();searchJob->timeout=12;searchJob->url=JF360::ListingUrl(config,route);searchSent=route;SetProperty("jf.searchheading",searchText.empty()?"Search recommendations":"Search results");SetProperty("jf.searching",true);searchThread=CreateThread(NULL,0,Fetch,searchJob,0,NULL);
 if(!searchThread){delete searchJob;searchJob=NULL;SetProperty("jf.searching",false);SetProperty("jf.searcherror","Could not start search. Press Start to retry.");}
}
void CGUIWindowHome::Render(){if(m_mode=="seasons")CGUITextureD3D::RenderSeasonBackdrop();CGUIWindow::Render();if(m_pendingFocus){int focus=m_pendingFocus;m_pendingFocus=0;SET_CONTROL_FOCUS(focus,0);}}
