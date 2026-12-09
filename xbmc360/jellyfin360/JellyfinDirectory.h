// Jellyfin360 native client additions. GPL-2.0-or-later.
#pragma once
#include "filesystem/IDirectory.h"

namespace XFILE {
class CJellyfinDirectory : public IDirectory {
public:
  virtual bool GetDirectory(const CStdString& path, CFileItemList& items);
  virtual DIR_CACHE_TYPE GetCacheType(const CStdString&) const { return DIR_CACHE_NEVER; }
};
}
namespace JF360 {
void Search();
bool Setup();
void PollPlayback(const char* path, double seconds, bool playing, bool paused);
}
