// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdateFiles.h"
namespace JF360 {
bool DiagnosticDriveAllowed(const std::string& root);
std::string SanitizeDiagnostics(const std::string& text);
void BeginDiagnosticSession(Update::Store& source);
void EndDiagnosticSession(Update::Store& source);
struct DiagnosticResult {unsigned files,bytes;std::string omitted;DiagnosticResult():files(0),bytes(0){}};
DiagnosticResult ExportDiagnostics(Update::Store& source,Update::Store& destination,
 const std::string& folder,const std::string& summary,Update::Progress& progress);
}
