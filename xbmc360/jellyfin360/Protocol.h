// Jellyfin360 native client additions. GPL-2.0-or-later.
#pragma once
#include <string>
#include <vector>
#include "DirectClient.h"

namespace JF360 {
struct Config : public DirectConfig {};
inline bool IsMediaPath(const std::string& p){return p.find("jf360_session=")!=std::string::npos;}
inline bool IsVideoPath(const std::string& p){return IsMediaPath(p)&&p.find("jf360_kind=video")!=std::string::npos;}
inline bool IsCompatibilityPath(const std::string& p){return IsMediaPath(p)&&p.find("/stream.ts?")!=std::string::npos;}
struct Item {
  std::string label, path, thumb, plot, title, runtime, id, type, backdrop,logo,resume,rating,genres,credits,series,episodeTitle,artist,album,seriesId,seasonId;
  bool folder;
  int year, season, episode, playcount;
};
bool ParseConfig(const std::string& xml, Config& result, std::string& error);
bool ParseDirectory(const std::string& xml, const Config& config,
                    std::vector<Item>& items, std::string& error);
std::string Redact(const std::string& value);
std::string Encode(const std::string& value);
std::string Query(const std::string& url, const std::string& name);
std::string ListingUrl(const Config& config, const std::string& path);
std::string EventUrl(const Config& config, const std::string& session,
                     const std::string& state, double seconds, bool paused);
}
