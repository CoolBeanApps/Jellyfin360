// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdateFiles.h"
namespace JF360 { namespace Update {
void ValidateExecutable(Store& store,const std::string& path);
// Long final names must not acquire a suffix beyond FATX's 42-byte limit.
std::string StagingTemporaryPath(const File& file);
void StagePackage(Store& store,const Manifest& manifest,Progress& progress);
void ValidateStaged(Store& store,const Manifest& manifest,Progress& progress);
void ClearStaged(Store& store,const Manifest& manifest);
} }
