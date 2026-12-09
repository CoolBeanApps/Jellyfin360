// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "DirectJson.h"
#include "SeriesPlayback.h"
#include <ctime>
#include <set>

namespace JF360 {
struct DirectConfig {
  std::string server, token, userId, deviceId, username;
};
struct DirectResponse {
  long status;
  std::string body, error;
  DirectResponse() : status(0) {}
};
class DirectTransport {
public:
  virtual ~DirectTransport() {}
  virtual DirectResponse Send(const std::string &method, const std::string &url,
                              const std::map<std::string, std::string> &headers,
                              const std::string &body, size_t limit) = 0;
};
std::string DirectEncode(const std::string &text);
std::string DirectQuery(const std::string &url, const std::string &key);
std::string DirectDecode(const std::string &text);
std::string NormalizeServer(const std::string &address);
bool SameServer(const std::string &server, const std::string &url);
std::string DirectAuthorization(const DirectConfig &config);

// This is a client-side data adapter, linked into the XEX. It opens no listener.
// XML is an in-memory view model for the existing UI; every network call is REST
// directly to Jellyfin. Access tokens never appear in generated media/image URLs.
class DirectClient {
  DirectTransport &transport;
  DirectConfig config;
  struct Session {
    std::string item, source, playSession, method, type, liveStream;
    double base;int audioIndex,subtitleIndex;
    bool started;
    Session() : base(0), audioIndex(-1), subtitleIndex(-1), started(false) {}
  };
  std::map<std::string, Session> sessions;
  unsigned counter;
  std::map<std::string, Json> itemCache;
  std::map<std::string, Json> latestEpisodes;
  std::string homeCache;
  time_t homeTime,displayConfigTime;int groupMovies;std::set<std::string> audiobookIds;
  Json Call(const std::string &path,
            const std::map<std::string, std::string> &query = std::map<std::string, std::string>(),
            const Json *body = NULL, const std::string &method = "GET", bool authenticated = true);
  Json Item(const std::string &id, bool fresh = false);
  void MovieDisplay(std::map<std::string,std::string>& query);
  Json Listing(const std::string &path, int limit = 80);
  std::string Directory(const std::string &path, int limit = 80);
  std::string Entry(const Json &item, bool wide = false);
  std::string Artwork(const Json &item, const std::string &shape);
  std::string TitleLogo(const Json &item);
  std::string Home();
  std::string Details(const std::string &id, bool channel = false,
                      std::vector<MediaSegment>* preloadSegments = NULL);
  std::string Related(const std::string &id);
  std::string LiveChannels(const std::string &route);
  void Release(Session &session);
  void ReleaseLiveSessions(const std::string &session = "");
  std::string Prepare(const std::string &route, bool freshItem = true);
  std::string PrepareNext(const std::string &route);
  std::string Queue(const std::string &route);
  std::string Captions(const std::string &route);
  std::string Event(const std::string &route);
  std::string Next(const Json &item);
  Json Continue(const std::string &series);

public:
  explicit DirectClient(DirectTransport &t) : transport(t), counter(0), homeTime(0), displayConfigTime(0), groupMovies(-1) {}
  void Configure(const DirectConfig &c);
  DirectConfig Login(const std::string &address, const std::string &username,
                     const std::string &password, const std::string &deviceId);
  bool Request(const std::string &route, std::string &output, std::string &error, long &status);
  const DirectConfig &Configuration() const { return config; }
  bool AcceptPrepared(DirectClient &from);
  void DiscardPrepared(const std::string &session = "");
  void DiscardEncoding(const std::string &session);
};
} // namespace JF360
