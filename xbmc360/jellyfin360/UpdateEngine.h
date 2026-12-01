// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdatePackage.h"
namespace JF360 { namespace Update {
// All state stays below jf360-update. Only validated manifest paths enter the app.
bool HasTransaction(Store& store);
bool NeedsRecovery(Store& store);
void PrepareInstaller(Store& store);
void BeginStaging(Store& store);
void MakeReady(Store& store,const Manifest& manifest,const std::string& manifestText,const std::string& nonce);
// Format 2 queues an already downloaded archive for staging in the standalone installer.
bool HasReady(Store& store);
void QueuePackage(Store& store,const Manifest& manifest,const std::string& manifestText,const std::string& nonce);
void InstallReady(Store& store,Progress& progress);
void Recover(Store& store,Progress& progress);
void FinalizeHelper(Store& store);
} }
