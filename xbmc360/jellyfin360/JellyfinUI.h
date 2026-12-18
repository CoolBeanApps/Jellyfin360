#pragma once
#include <string>
#include "Protocol.h"
class TiXmlDocument;
namespace JF360 {
 bool Connection(Config& config);
 bool Request(const std::string& route,TiXmlDocument& doc,std::string& error);
 void NoticeUI(const std::string& message,const std::string& detail="");
 void Busy(bool active,const char* phase="Loading",int progress=0);
 bool MainThreadVideo();bool IsBusy(); bool ActivePlayback(); void Controls(); void UpdatePlaybackUI();
 bool OpaqueArtworkScreensaver();
 bool SearchPageActive();
 void ToggleDebugOverlay();
 bool DebugOverlayVisible();
 void RecordUIFrame(double drawMs);
 void PollArtworkScreensaver();
 bool ArtworkScreensaverArmed();
 bool PlaybackAction(int action); void PlaybackEnded(bool ended); void CheckPlaybackError();
 bool HandleMusicPlaybackEvent(const std::string& path,bool ended);
 int ControllerDeadzone();bool PlaybackButton(int button);bool EpisodeOverlay();
 void ShutdownDiagnostics();
void CaptureLog(int level,const char* text);
 void ReplaySeekFailed(const std::string& path,double seconds);
 bool ObserveInput(int action);
 void UpdateTimedText();
 bool LocalCaptions();bool RatingOverlay();bool SeekOverlay();
 bool LiveOverlay();
 void ReleaseLiveSession(const std::string& session);
 std::string Redact(const std::string& text);
}
