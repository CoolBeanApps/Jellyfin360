// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdateCore.h"
namespace JF360 {
struct UpdateView {
 Update::Settings settings;
 std::string status,version,notes;
 bool busy,available,ready;
 int percent;
 UpdateView():busy(false),available(false),ready(false),percent(0){}
};
void InitializeUpdates();
void PollUpdates(bool idle);
UpdateView GetUpdateView();
bool SetUpdateChannel(Update::Channel channel,std::string& error);
bool SetUpdateOptions(bool check,bool install,std::string& error);
bool CheckUpdates(std::string& error);
bool InstallUpdate(std::string& error);
std::vector<std::string> PreviousUpdateVersions();
bool InstallPreviousUpdate(const std::string& version,std::string& error);
std::string TakeUpdateNotice();
void CancelUpdate();
void StopUpdates();
// Runs before GUI/assets initialize. Recovers interrupted swaps first.
void UpdateBootRecovery();
}
