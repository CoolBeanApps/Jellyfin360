// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>
namespace JF360 {
// Jellyfin image routes have no filename extension. Only classify the image
// endpoint here; credential scoping remains the transport's responsibility.
inline bool IsDirectArtwork(const std::string& url) {
  if (url.compare(0,7,"http://") && url.compare(0,8,"https://")) return false;
  size_t authority=url.find("://")+3, path=url.find('/',authority);
  if(path==std::string::npos)return false;
  size_t query=url.find_first_of("?#",path);
  std::string route=url.substr(path,query-path);
  size_t item=route.find("/Items/"), image=route.find("/Images/");
  if(item==std::string::npos||image==std::string::npos||image<=item+7)return false;
  std::string type=route.substr(image+8);
  return type=="Primary"||type=="Backdrop"||type=="Backdrop/0"||type=="Thumb"||type=="Logo";
}
}
