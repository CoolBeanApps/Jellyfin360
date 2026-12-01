// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdateFiles.h"
namespace JF360 { namespace Update {
// Uses its own unauthenticated requests. Jellyfin sessions are never reused.
class Http {
  Store& store; Progress& progress;
  void Transfer(const std::string& url,unsigned limit,std::string* text,FILE* file,Hash* hash=NULL);
public:
  Http(Store& s,Progress& p):store(s),progress(p){}
  std::string Catalog(unsigned page);
  std::string Metadata(const Asset& asset);
  void Download(const Asset& asset);
};
bool AllowedRedirect(const std::string& url);
} }
