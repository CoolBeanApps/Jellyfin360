// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "JellyfinDirectory.h"
#include "DirectNative.h"
#include "FileItem.h"
#include "JellyfinUI.h"
#include "Protocol.h"
#include "guilib/GUIWindowManager.h"
#include "guilib/dialogs/GUIDialogKeyboard.h"
#include "guilib/tinyxml/tinyxml.h"
#include "utils/Log.h"
#include "utils/TimeUtils.h"
#include "video/VideoInfoTag.h"
#include <algorithm>
#include <deque>
#include <winsockx.h>
#include <xtl.h>

namespace {
bool ReadConnectionFile(const char *path, JF360::Config &config) {
  TiXmlDocument doc;
  if (!doc.LoadFile(path))
    return false;
  TiXmlPrinter printer;
  doc.Accept(&printer);
  std::string error;
  return JF360::ParseConfig(printer.CStr(), config, error);
}
bool SaveConnection(const JF360::Config &config) {
  TiXmlDocument doc;
  TiXmlElement *root = new TiXmlElement("jellyfin360");
  doc.LinkEndChild(root);
  const char *names[] = {"mode", "server", "token", "userId", "deviceId", "username"};
  const std::string values[] = {"direct",      config.server,   config.token,
                                config.userId, config.deviceId, config.username};
  for (int n = 0; n < 6; n++) {
    TiXmlElement *e = new TiXmlElement(names[n]);
    e->LinkEndChild(new TiXmlText(values[n].c_str()));
    root->LinkEndChild(e);
  }
  if (!doc.SaveFile("D:\\jellyfin360-direct.tmp"))
    return false;
  if (!MoveFileExA("D:\\jellyfin360-direct.tmp", "D:\\jellyfin360-direct.xml",
                   MOVEFILE_REPLACE_EXISTING)) {
    DeleteFileA("D:\\jellyfin360-direct.tmp");
    return false;
  }
  CopyFileA("D:\\jellyfin360-direct.xml", "D:\\jellyfin360-direct-backup.xml", FALSE);
  return true;
}
bool LoadConnection(JF360::Config &config) {
  if (ReadConnectionFile("D:\\jellyfin360-direct.xml", config))
    return true;
  if (ReadConnectionFile("D:\\jellyfin360-direct-backup.xml", config)) {
    SaveConnection(config);
    return true;
  }
  return false;
}
void Open(const std::string &path) { g_windowManager.ActivateWindow(WINDOW_HOME, path.c_str()); }
struct Report {
  JF360::Config config;
  std::string route;
};
CRITICAL_SECTION reportLock;
std::deque<Report> reports;
bool reportInitialized = false;
DWORD WINAPI ReportWorker(LPVOID) {
  for (;;) {
    Report r;
    EnterCriticalSection(&reportLock);
    if (!reports.empty()) {
      r = reports.front();
      reports.pop_front();
    }
    LeaveCriticalSection(&reportLock);
    if (r.route.empty()) {
      Sleep(100);
      continue;
    }
    std::string response, error;
    long status = 0;
    if (!JF360::DirectFetch(r.config, r.route, response, error, status, 8))
      CLog::Log(LOGWARNING,
                "Jellyfin 360: watch progress report failed; server progress may lag.");
  }
  return 0;
}
void QueueReport(const JF360::Config &c, const std::string &route) {
  if (!reportInitialized) {
    InitializeCriticalSection(&reportLock);
    HANDLE t = CreateThread(NULL, 0, ReportWorker, NULL, 0, NULL);
    if (!t)
      return;
    CloseHandle(t);
    reportInitialized = true;
  }
  Report r;
  r.config = c;
  r.route = route;
  EnterCriticalSection(&reportLock);
  if (reports.size() >= 16)
    reports.pop_front();
  reports.push_back(r);
  LeaveCriticalSection(&reportLock);
}
struct LoginJob {
  std::string server, user, password, device, error;
  JF360::DirectConfig result;
  bool ok;
  LoginJob() : ok(false) {}
};
DWORD WINAPI LoginWorker(LPVOID context) {
  LoginJob *j = (LoginJob *)context;
  j->ok = JF360::DirectLogin(j->server, j->user, j->password, j->device, j->result, j->error);
  std::fill(j->password.begin(), j->password.end(), 0);
  j->password.clear();
  return 0;
}
} // namespace

bool XFILE::CJellyfinDirectory::GetDirectory(const CStdString &path, CFileItemList &items) {
  JF360::Config c;
  if (!LoadConnection(c)) {
    JF360::NoticeUI("Sign in to your Jellyfin server.");
    return false;
  }
  std::string response, error;
  long status = 0;
  if (!JF360::DirectFetch(c, "/v1/list.xml?path=" + JF360::Encode(path.c_str()), response, error,
                          status, 40))
    return false;
  std::vector<JF360::Item> entries;
  if (!JF360::ParseDirectory(response, c, entries, error))
    return false;
  for (size_t n = 0; n < entries.size(); ++n) {
    const JF360::Item &i = entries[n];
    CFileItemPtr item(new CFileItem(i.label.c_str()));
    item->SetLabelPreformated(true);
    item->SetPath(i.path.c_str());
    item->m_bIsFolder = i.folder;
    item->SetThumbnailImage(i.thumb.c_str());
    CVideoInfoTag *tag = item->GetVideoInfoTag();
    tag->m_strTitle = i.title.c_str();
    tag->m_strPlot = i.plot.c_str();
    tag->m_iYear = i.year;
    tag->m_strRuntime = i.runtime.c_str();
    tag->m_iSeason = i.season;
    tag->m_iEpisode = i.episode;
    tag->m_playCount = i.playcount;
    item->SetProperty("jellyfin360", true);
    items.Add(item);
  }
  return true;
}
void JF360::Search() {
  CStdString text;
  if (CGUIDialogKeyboard::ShowAndGetInput(text, "Search Jellyfin", false))
    Open("jellyfin://search/" + Encode(text.c_str()) + "/");
}
bool JF360::Setup() {
  Config current;
  LoadConnection(current);
  CStdString address = current.server.c_str(), user = current.username.c_str(), password;
  if (!CGUIDialogKeyboard::ShowAndGetInput(address, "Jellyfin server address (normally port 8096)",
                                           false))
    return false;
  if (!CGUIDialogKeyboard::ShowAndGetInput(user, "Jellyfin username", false))
    return false;
  if (!CGUIDialogKeyboard::ShowAndGetInput(password, "Jellyfin password", true, true))
    return false;
  LoginJob job;
  job.server = address.c_str();
  job.user = user.c_str();
  job.password = password.c_str();
  password.Empty();
  job.device = current.deviceId;
  if (job.device.empty()) {
    BYTE random[16] = {0};
    if(XNetRandom(random, sizeof(random))!=0){NoticeUI("Could not create a device identifier.");return false;}
    const char *hex = "0123456789abcdef";
    for (int n = 0; n < 16; ++n) {
      job.device += hex[random[n] >> 4];
      job.device += hex[random[n] & 15];
    }
  }
  Busy(true, "Signing in to Jellyfin", 5);
  HANDLE thread = CreateThread(NULL, 0, LoginWorker, &job, 0, NULL);
  if (!thread) {
    Busy(false);
    NoticeUI("Could not start sign in.");
    return false;
  }
  while (WaitForSingleObject(thread, 10) == WAIT_TIMEOUT) {
    CTimeUtils::UpdateFrameTime();
    g_windowManager.ProcessRenderLoop(true);
  }
  CloseHandle(thread);
  Busy(false);
  if (!job.ok) {
    NoticeUI(job.error, "Use the Jellyfin address, not the former bridge address.");
    return false;
  }
  Config saved;
  static_cast<DirectConfig &>(saved) = job.result;
  if (!SaveConnection(saved)) {
    NoticeUI("Signed in, but could not save your connection.",
             "Check that the Xbox app folder is writable.");
    return false;
  }
  DeleteFileA("D:\\jf-server-background.jpg");
  return true;
}
void JF360::PollPlayback(const char *path, double seconds, bool playing, bool paused) {
  static std::string previous;
  static Config previousConfig;
  static double previousSeconds = 0;
  static DWORD lastReport = 0;
  std::string current = path ? path : "", session;
  Config c;
  if (playing && IsMediaPath(current) && LoadConnection(c) && SameServer(c.server, current))
    session = Query(current, "jf360_session");
  if (session != previous) {
    if (!previous.empty())
      QueueReport(previousConfig, EventUrl(previousConfig, previous, "stop", previousSeconds, false)
                                      .substr(previousConfig.server.size()));
    previous = session;
    previousConfig = c;
    previousSeconds = seconds;
    lastReport = GetTickCount();
    if (!session.empty())
      QueueReport(c, EventUrl(c, session, "start", seconds, paused).substr(c.server.size()));
  } else if (!session.empty()) {
    previousSeconds = seconds;
    if (GetTickCount() - lastReport >= 10000) {
      QueueReport(previousConfig, EventUrl(previousConfig, session, "progress", seconds, paused)
                                      .substr(previousConfig.server.size()));
      lastReport = GetTickCount();
    }
  }
}
namespace JF360 {
void ReleaseLiveSession(const std::string& session) {
  Config config;
  if (!session.empty() && LoadConnection(config))
    QueueReport(config, "/v1/live-close.xml?session=" + Encode(session));
}
bool Connection(Config &config) { return LoadConnection(config); }
} // namespace JF360
