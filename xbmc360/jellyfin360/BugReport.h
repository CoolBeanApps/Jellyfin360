// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>

namespace JF360 { namespace BugReport {

enum Operation { CheckReport, UploadDiagnostics };

struct Report {
  std::string id, date;
};

struct Response {
  bool detailsSaved, txtSaved;
  long httpStatus;
  unsigned retryAfterSeconds;
  std::string error;
  Response():detailsSaved(false),txtSaved(false),httpStatus(0),retryAfterSeconds(0){}
};

#ifdef _XBOX
Report NewReport();
#endif
std::string PhoneUrl(const Report& report);
Response Request(Operation operation, const Report& report, const std::string& text, volatile long* cancel);
std::string QrPng(const Report& report);
std::string PreviousSessionState(const char* filePath);
std::string SafeLogExcerpt(const char* filePath);

} }
