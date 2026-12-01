#ifndef GUILIB_GUIWINDOWHOME_H
#define GUILIB_GUIWINDOWHOME_H
#include "..\GUIWindow.h"
#include <vector>
#include <map>
class CFileItemList;
class CGUIWindowHome : public CGUIWindow {
public:
 CGUIWindowHome(); virtual ~CGUIWindowHome();
 virtual void OnInitWindow(); virtual bool OnMessage(CGUIMessage& message);
 virtual bool OnAction(const CAction& action); virtual void FrameMove();
 virtual void Render();
 void Browse(const std::string& path, bool remember=true);
 void Home(); void Connect(); void Settings();
 void PlaybackReturn(const std::string& id);
private:
 void Mode(const char* mode,int focus); void Bind(int id,CFileItemList* list);
 void Search(const std::string& page="");void SearchKey(char key);void PollSearch();
 void StartRelated(const std::string& id);void PollRelated();
 void PollBranding();void StartHome();
 void Details(const std::string& id); void Choose(int id); void Back();
 void MusicMenu();void PlayMusicList(bool shuffle);
 bool m_started; std::string m_mode,m_path,m_focusPath,m_pendingBackdrop;
 std::string m_playbackReturn;
 std::vector<std::string> m_history; CFileItemList* m_rows[5];
 CFileItemList* m_people;CFileItemList* m_similar;CFileItemList* m_browser; int m_browserId,m_pendingFocus,m_homeFocus; std::map<std::string,int> m_selection; unsigned long m_backdropDue;unsigned m_creditLine;
};
#endif
