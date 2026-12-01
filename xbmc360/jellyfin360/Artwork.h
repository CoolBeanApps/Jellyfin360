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
inline bool IsDirectPngArtwork(const std::string& url) {
  if(!IsDirectArtwork(url))return false;
  size_t query=url.find('?');if(query==std::string::npos)return false;
  size_t at=url.find("Format=Png",query+1);
  return at!=std::string::npos&&(at==query+1||url[at-1]=='&')&&
    (at+10==url.size()||url[at+10]=='&');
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
