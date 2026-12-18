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
  const bool indexedBackdrop=type.compare(0,9,"Backdrop/")==0&&type.size()>9&&
    type.size()<=13&&type.find_first_not_of("0123456789",9)==std::string::npos;
  return type=="Primary"||type=="Backdrop"||indexedBackdrop||type=="Thumb"||type=="Logo";
}
inline bool HasArtworkOption(const std::string& url, const std::string& option) {
  size_t position = url.find('?');
  if (position == std::string::npos) return false;
  do {
    ++position;
    size_t end = url.find_first_of("&#", position);
    if (url.compare(position, end - position, option) == 0) return true;
    position = end;
  } while (position != std::string::npos && url[position] == '&');
  return false;
}
inline bool IsDirectPngArtwork(const std::string& url) {
  return HasArtworkOption(url, "Format=Png") && IsDirectArtwork(url);
}
inline void ScreensaverArtworkBounds(bool portrait, int& width, int& height) {
  width = portrait ? 1280 : 1920;
  height = portrait ? 1920 : 1080;
}
inline void ApplyScreensaverArtworkBounds(const std::string& url, int& width, int& height) {
  // The dedicated requests and their decode bounds agree even on a 720p GUI.
  if (HasArtworkOption(url, "jf360_image=5") && IsDirectArtwork(url))
    ScreensaverArtworkBounds(false, width, height);
  else if (HasArtworkOption(url, "jf360_image=6") && IsDirectArtwork(url))
    ScreensaverArtworkBounds(true, width, height);
}
inline void ArtworkSize(unsigned sourceWidth,unsigned sourceHeight,int limitWidth,int limitHeight,
                        unsigned& width,unsigned& height) {
  width=sourceWidth;height=sourceHeight;if(!width||!height)return;
  double scale=1.0;
  if(limitWidth>0&&width>(unsigned)limitWidth)scale=double(limitWidth)/width;
  if(limitHeight>0&&height*scale>limitHeight)scale=double(limitHeight)/height;
  width=(unsigned)(width*scale+0.5);height=(unsigned)(height*scale+0.5);
  if(!width)width=1;if(!height)height=1;
}
}
