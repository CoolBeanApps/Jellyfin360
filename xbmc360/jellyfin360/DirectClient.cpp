#include "Version.h"
// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "DirectClient.h"
#include "Artwork.h"
#include "PlaybackQuality.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <set>

namespace JF360 {
namespace {
typedef std::map<std::string, std::string> Params;
std::string Number(double v) {
  std::ostringstream s;
  s.setf(std::ios::fixed);
  s.precision(0);
  s << v;
  return s.str();
}
std::string Decimal(double v) {
  std::ostringstream s;
  s.setf(std::ios::fixed);
  s.precision(3);
  s << v;
  return s.str();
}
std::string Lower(std::string v) {
  for (size_t i = 0; i < v.size(); ++i)
    v[i] = (char)std::tolower((unsigned char)v[i]);
  return v;
}
std::string Id(const std::string &v) {
  if (v.empty() || v.size() > 256 ||
      v.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-") !=
          std::string::npos)
    throw std::runtime_error("Invalid Jellyfin item identifier.");
  return v;
}
std::string Xml(const std::string &s) {
  std::string o;
  for (size_t i = 0; i < s.size(); ++i) {
    unsigned char c = s[i];
    switch (c) {
    case '&':
      o += "&amp;";
      break;
    case '<':
      o += "&lt;";
      break;
    case '>':
      o += "&gt;";
      break;
    case '\"':
      o += "&quot;";
      break;
    case '\'':
      o += "&apos;";
      break;
    default:
      if (c >= 32 || c == '\n' || c == '\r' || c == '\t')
        o += (char)c;
    }
  }
  return o;
}
std::string Tag(const std::string &k, const std::string &v) {
  return "<" + k + ">" + Xml(v) + "</" + k + ">";
}
std::string Plain(const std::string &s) {
  bool tag = false;
  std::string o;
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '<')
      tag = true;
    else if (s[i] == '>')
      tag = false;
    else if (!tag)
      o += s[i];
  }
  return o;
}
std::string Join(const Json &a, const std::string &sep) {
  std::string o;
  for (size_t i = 0; i < a.array.size(); ++i) {
    std::string s = a.array[i].kind == Json::Object ? a.array[i]["Name"].Text() : a.array[i].Text();
    if (s.empty())
      continue;
    if (!o.empty())
      o += sep;
    o += s;
  }
  return o;
}
const std::vector<Json> &Items(const Json &j) {
  return j.kind == Json::Array ? j.array : j["Items"].array;
}
std::string With(const std::string &url, const Params &q) {
  std::string out = url;
  for (Params::const_iterator i = q.begin(); i != q.end(); ++i) {
    out += out.find('?') == std::string::npos ? '?' : '&';
    out += DirectEncode(i->first) + "=" + DirectEncode(i->second);
  }
  return out;
}
void SplitPath(const std::string &path, std::string &kind, std::string &parent, int &start) {
  if (path.compare(0, 11, "jellyfin://") != 0)
    throw std::runtime_error("Invalid library path.");
  size_t slash = path.find('/', 11);
  kind = path.substr(11, slash == std::string::npos ? std::string::npos : slash - 11);
  parent = "";
  if (slash != std::string::npos) {
    size_t end = path.find_first_of("/?", slash + 1);
    parent = DirectDecode(path.substr(slash + 1, end == std::string::npos ? end : end - slash - 1));
  }
  start = atoi(DirectQuery(path, "start").c_str());
  if (start < 0 || start > 1000000)
    throw std::runtime_error("Invalid library page.");
}
std::string Credits(const Json &item) {
  std::string out;
  const char *types[] = {"Director", "Writer", "Actor"};
  const char *headings[] = {"Directed by: ", "Written by: ", "Cast: "};
  for (int t = 0; t < 3; ++t) {
    std::string names;
    std::set<std::string> seen;
    for (size_t i = 0; i < item["People"].array.size() && seen.size() < 100; ++i) {
      const Json &p = item["People"].array[i];
      std::string type = p["Type"].Text(), name = p["Name"].Text();
      if (type != types[t] && !(t == 2 && type == "GuestStar"))
        continue;
      if (name.empty() || !seen.insert(name).second)
        continue;
      if (!names.empty())
        names += ", ";
      names += name;
      if (t == 2 && !p["Role"].Text().empty())
        names += " as " + p["Role"].Text();
    }
    if (!names.empty()) {
      if (!out.empty())
        out += "\n\n";
      out += headings[t] + names;
    }
  }
  return out;
}
int Index(const Json &j, bool season) {
  const Json &n = j["IndexNumber"];
  if (n.kind == Json::Number)
    return (int)n.Numeric();
  std::string s = Lower(j["Name"].Text());
  if (season) {
    if (s == "specials")
      return 0;
    size_t p = s.find("season");
    if (p != std::string::npos) {
      p += 6;
      while (p < s.size() && (s[p] == ' ' || s[p] == '0'))
        ++p;
      if (p == s.size())
        return 0;
      if (std::isdigit((unsigned char)s[p]))
        return atoi(s.c_str() + p);
    }
  }
  return -1;
}
int Physical(const Json &j) {
  return j["IsVirtualItem"].True() || j["LocationType"].Text() == "Virtual" ? 0
         : j["ChildCount"].Numeric() > 0                                    ? 3
                                                                            : 2;
}
std::vector<Json> Unique(const std::vector<Json> &raw, const std::string &type) {
  std::vector<Json> out;
  std::map<std::string, size_t> keys;
  for (size_t i = 0; i < raw.size(); ++i) {
    const Json &j = raw[i];
    std::string key = j["Id"].Text();
    int number = Index(j, type == "Season");
    if (number >= 0)
      key = (type == "Episode" ? j["ParentIndexNumber"].Text() + ":" : "") + Number(number);
    std::map<std::string, size_t>::iterator k = keys.find(key);
    if (k == keys.end()) {
      keys[key] = out.size();
      out.push_back(j);
    } else if (Physical(j) > Physical(out[k->second]))
      out[k->second] = j;
  }
  return out;
}
bool TextTrack(const Json &stream) {
  std::string codec = Lower(stream["Codec"].Text());
  return codec == "srt" || codec == "subrip" || codec == "ass" || codec == "ssa" ||
         codec == "webvtt" || codec == "vtt" || codec == "mov_text" || codec == "text";
}
double CueTime(std::string s) {
  std::replace(s.begin(), s.end(), ',', '.');
  int h = 0, m = 0;
  double sec = 0;
  if (std::sscanf(s.c_str(), "%d:%d:%lf", &h, &m, &sec) != 3 || h < 0 || m < 0 || m > 59 ||
      sec < 0 || sec >= 60)
    return -1;
  return h * 3600 + m * 60 + sec;
}
} // namespace

std::string DirectEncode(const std::string &value) {
  const char *h = "0123456789ABCDEF";
  std::string out;
  for (size_t i = 0; i < value.size(); ++i) {
    unsigned char c = value[i];
    if ((std::isalnum(c) && c < 128) || c == '-' || c == '_' || c == '.' || c == '~')
      out += (char)c;
    else {
      out += '%';
      out += h[c >> 4];
      out += h[c & 15];
    }
  }
  return out;
}
std::string DirectDecode(const std::string &s) {
  std::string out;
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '%' && i + 2 < s.size()) {
      char hex[3] = {s[i + 1], s[i + 2], 0};
      char *end = NULL;
      long c = strtol(hex, &end, 16);
      if (*end == 0) {
        if (c == 0)
          throw std::runtime_error("Invalid URL escape.");
        out += (char)c;
        i += 2;
        continue;
      }
    }
    out += s[i] == '+' ? ' ' : s[i];
  }
  return out;
}
std::string DirectQuery(const std::string &u, const std::string &k) {
  size_t p = u.find('?');
  if (p == std::string::npos)
    return "";
  for (++p; p < u.size();) {
    size_t end = u.find('&', p);
    if (end == std::string::npos)
      end = u.size();
    size_t eq = u.find('=', p);
    if (eq < end && DirectDecode(u.substr(p, eq - p)) == k)
      return DirectDecode(u.substr(eq + 1, end - eq - 1));
    p = end + 1;
  }
  return "";
}
std::string NormalizeServer(const std::string &address) {
  std::string s = address;
  while (!s.empty() && s[0] == ' ')
    s.erase(0, 1);
  while (!s.empty() && (s[s.size() - 1] == ' ' || s[s.size() - 1] == '/'))
    s.resize(s.size() - 1);
  if (s.empty())
    throw std::runtime_error("Enter your Jellyfin server address.");
  if (s.find("://") == std::string::npos) {
    if (s.find(':') == std::string::npos)
      s += ":8096";
    s = "http://" + s;
  }
  if (s.compare(0, 7, "http://") && s.compare(0, 8, "https://"))
    throw std::runtime_error("Use a Jellyfin HTTP or HTTPS server address.");
  size_t p = s.find("://") + 3, end = s.find('/', p);
  std::string host = s.substr(p, end == std::string::npos ? end : end - p);
  if (host.empty() || s.size() > 2048 ||
      s.find_first_of("\r\n\t @?#\\|\"<>") != std::string::npos ||
      s.find("..", p) != std::string::npos)
    throw std::runtime_error("Invalid Jellyfin server address.");
  return s;
}
bool SameServer(const std::string &server, const std::string &url) {
  return !server.empty() && url.size() > server.size() &&
         url.compare(0, server.size(), server) == 0 && url[server.size()] == '/' &&
         url.find_first_of("\r\n\\|#") == std::string::npos;
}
// Read a logo reference only. Web CSS is never executed by the console.
std::string ServerLogo(const std::string& server,const std::string& css){
  if(css.size()>256*1024)return "";
  size_t at=0;
  while(at<css.size()){
    size_t open=css.find('{',at),close=open==std::string::npos?open:css.find('}',open);
    if(close==std::string::npos)break;
    std::string selector=Lower(css.substr(at,open-at));at=close+1;
    if(selector.find("pagetitlewithlogo")==std::string::npos&&selector.find("pagetitlewithdefaultlogo")==std::string::npos&&selector.find("splashlogo")==std::string::npos&&selector.find("headerlogo")==std::string::npos)continue;
    std::string body=css.substr(open+1,close-open-1),lower=Lower(body);size_t url=lower.find("url(");
    if(url==std::string::npos)continue;size_t end=body.find(')',url+4);if(end==std::string::npos)continue;
    std::string value=body.substr(url+4,end-url-4);size_t first=value.find_first_not_of(" \t\r\n\"'"),last=value.find_last_not_of(" \t\r\n\"'");
    if(first==std::string::npos)continue;value=value.substr(first,last-first+1);
    if(value.size()>2048||value.find("..")!=std::string::npos||value.find_first_of("\r\n\t\\|#\"'")!=std::string::npos)continue;
    if(value.find("://")==std::string::npos){
      if(value.compare(0,2,"//")==0)continue;
      if(value[0]=='/'){size_t root=server.find('/',server.find("://")+3);value=server.substr(0,root)+value;}
      else value=server+"/web/"+value;
    }
    size_t query=value.find('?');std::string path=Lower(value.substr(0,query));
    if(SameServer(server,value)&&path.size()>=4&&path.substr(path.size()-4)==".png")return value;
  }
  return "";
}
std::string DirectAuthorization(const DirectConfig &c) {
  Id(c.deviceId);
  std::string a = "MediaBrowser Client=\"" JF360_APP_NAME "\", Device=\"Xbox 360\", DeviceId=\"" +
                  c.deviceId + "\", Version=\"" JF360_VERSION "\"";
  if (!c.token.empty()) {
    Id(c.token);
    a += ", Token=\"" + c.token + "\"";
  }
  return a;
}
void DirectClient::Configure(const DirectConfig &c) {
  DirectConfig next = c;
  next.server = NormalizeServer(c.server);
  if (next.server != config.server || next.token != config.token || next.userId != config.userId) {
    sessions.clear();
    itemCache.clear();
    latestEpisodes.clear();
    homeCache.clear();
    homeTime = 0;displayConfigTime=0;groupMovies=-1;audiobookIds.clear();
  }
  config = next;
}
DirectConfig DirectClient::Login(const std::string &address, const std::string &username,
                                 const std::string &password, const std::string &device) {
  DirectConfig c;
  c.server = NormalizeServer(address);
  c.username = username;
  c.deviceId = Id(device);
  Configure(c);
  Json body(Json::Object);
  body["Username"] = Json(username);
  body["Pw"] = Json(password);
  Json result = Call("/Users/AuthenticateByName", Params(), &body, "POST", false);
  c.token = Id(result["AccessToken"].Text());
  c.userId = Id(result["User"]["Id"].Text());
  Configure(c);
  return c;
}
Json DirectClient::Call(const std::string &path, const Params &query, const Json *body,
                        const std::string &method, bool authenticated) {
  if (path.empty() || path[0] != '/' || path.compare(0, 2, "//") == 0)
    throw std::runtime_error("Invalid Jellyfin API route.");
  if (authenticated && (config.token.empty() || config.userId.empty()))
    throw std::runtime_error("Sign in to your Jellyfin server.");
  Params headers;
  headers["Authorization"] = DirectAuthorization(config);
  headers["Accept"] = "application/json";
  if (body)
    headers["Content-Type"] = "application/json";
  DirectResponse r = transport.Send(method, With(config.server + path, query), headers,
                                    body ? body->Dump() : "", 2 * 1024 * 1024);
  if (r.status == 401)
    throw std::runtime_error(authenticated ? "Jellyfin login expired. Sign in again."
                                           : "Jellyfin username or password is incorrect.");
  if (r.status == 403 && path.compare(0, 8, "/LiveTv/") == 0)
    throw std::runtime_error("This Jellyfin account does not have Live TV access. Enable Live TV playback in the server's user settings.");
  if (path == "/LiveStreams/Close" && (r.status == 404 || r.status == 410)) return Json();
  if (r.status < 200 || r.status >= 300) {
    std::string reason = r.error.empty() ? "HTTP " + Number(r.status) : r.error;
    throw std::runtime_error("Jellyfin request failed: " + reason);
  }
  if (r.body.empty())
    return Json();
  Json j = Json::Parse(r.body);
  if (j.kind != Json::Object && j.kind != Json::Array)
    throw std::runtime_error("Jellyfin returned an unexpected API response.");
  return j;
}
Json DirectClient::Item(const std::string &id, bool fresh) {
  Id(id);
  std::map<std::string, Json>::iterator i = itemCache.find(id);
  if (!fresh && i != itemCache.end())
    return i->second;
  Params q;q["Fields"]="Chapters,MediaSources,MediaStreams,Overview,People";
  Json j = Call("/Users/" + Id(config.userId) + "/Items/" + id,q);
  if (itemCache.size() >= 32)
    itemCache.erase(itemCache.begin());
  itemCache[id] = j;
  return j;
}

// Explicitly mirror the server preference. An omitted collapse flag can group
// movies even when the server has grouping disabled on recent server versions.
void DirectClient::MovieDisplay(Params& query){
 time_t now=time(NULL);if(!displayConfigTime||now-displayConfigTime>=60){
  displayConfigTime=now;groupMovies=-1;
  try{Json display=Call("/System/Configuration");if(display["EnableGroupingMoviesIntoCollections"].kind==Json::Boolean)groupMovies=display["EnableGroupingMoviesIntoCollections"].True()?1:0;}catch(const std::exception&){}
 }
 // Older servers may restrict configuration reads. A flat list remains usable.
 query["CollapseBoxSetItems"]=groupMovies==1?"true":"false";
}
Json DirectClient::Listing(const std::string &path, int limit) {
  std::string kind, parent;
  int start;
  SplitPath(path, kind, parent, start);
  Params q;
  q["UserId"] = Id(config.userId);
  q["StartIndex"] = Number(start);
  q["Limit"] = Number(limit);
  q["Fields"] = "Overview,Genres,ParentId,DateLastMediaAdded,PrimaryImageAspectRatio";
  q["EnableUserData"] = "true";
  q["EnableImages"] = "true";
  q["EnableTotalRecordCount"] = "true";
  q["SortOrder"] = "Ascending";
  q["SortBy"] = "SortName";
  q["Recursive"] = "true";
  std::string route = "/Users/" + Id(config.userId) + "/Items", title = "Library",
              content = "videos", layout = "portrait", seriesId, seasonId;bool movieLibrary=false,bookLibrary=false;
  Json result;
  if (kind == "views") {
    route = "/Users/" + Id(config.userId) + "/Views";
    title = "Your libraries";
    layout = "landscape";
  } else if (kind == "person") {
    q["PersonIds"] = Id(parent);q["IncludeItemTypes"] = "Movie,Series";
    title = DirectQuery(path,"name");if(title.empty())title="Filmography";
  } else if (kind == "livetv") {
    route = "/LiveTv/Channels";
    title = "Live TV";
    content = "livetv";
    layout = "channels";
    q["SortBy"] = "ChannelNumber,SortName";
    if (DirectQuery(path,"favorites")=="true") q["IsFavorite"]="true";
    std::string term=DirectQuery(path,"term");
    if(!term.empty()) { route="/Items";q["IncludeItemTypes"]="LiveTvChannel";q["SearchTerm"]=term.substr(0,100);title="Search TV channels"; }

    q["AddCurrentProgram"] = "true";
    q["Fields"] = "Overview,ChannelInfo";
    q["Type"] = "TV";
    q.erase("Recursive");
  } else if (kind == "resume") {
    route += "/Resume";
    title = "Continue watching";
    layout = "landscape";
    q["MediaTypes"] = "Video";
    q["SortBy"] = "DatePlayed";
    q["SortOrder"] = "Descending";
    q["Limit"] = "300";
    q["StartIndex"] = "0";
  } else if (kind == "nextup") {
    route = "/Shows/NextUp";
    title = "Next up";
    layout = "landscape";
    q["EnableResumable"] = "false";
  } else if (kind == "movies" || kind == "shows" || kind == "recent") {
    q["IncludeItemTypes"] = kind == "shows"    ? "Series"
                            : kind == "movies" ? "Movie"
                                               : "Movie,Series";
    movieLibrary=kind=="movies";
    q["SortBy"] = movieLibrary&&DirectQuery(path,"sort")!="recent"?"SortName":"DateCreated";
    q["SortOrder"] = movieLibrary&&DirectQuery(path,"sort")!="recent"?"Ascending":"Descending";
    title = kind == "shows" ? "Series" : "Movies";
  } else if (kind == "search") {
    q["SearchTerm"] = parent;
    q["IncludeItemTypes"] = "Movie,Series,MusicAlbum,Audio";
    title = "Search results";
  } else if (kind == "folder") {
    Json p = Item(parent);
    std::string type = p["Type"].Text();
    title = p["Name"].Text("Library");
    q["ParentId"] = Id(parent);
    q["Recursive"] = "false";
    if (type == "Series") {
      route = "/Shows/" + Id(parent) + "/Seasons";
      content = "seasons";seriesId = parent;q["Limit"] = "256";q["SortBy"] = "IndexNumber,SortName";
      q["IsMissing"] = "false";
      q["Fields"] += ",ChildCount";
    } else if (type == "Season") {
      std::string series = p["SeriesId"].Text(p["ParentId"].Text());
      content = "episodes";seriesId = series;seasonId = parent;
      route = "/Shows/" + Id(series) + "/Episodes";
      q["SeasonId"] = Id(parent);
      q["SortBy"] = "IndexNumber";
      q["IsMissing"] = "false";
      layout = "landscape";
      title = Index(p, true) == 0 ? "Specials" : "Season " + Number(Index(p, true));
    } else if (type == "Playlist") {
      route = "/Playlists/" + Id(parent) + "/Items";
      q.erase("SortBy");
      content = "music";
      layout = "square";
    } else if (type == "MusicAlbum") {
      q["IncludeItemTypes"] = "Audio";
      q["SortBy"] = "ParentIndexNumber,IndexNumber,SortName";
      content = "music";
      layout = "square";
    } else if (type == "MusicArtist") {
      q["ArtistIds"] = Id(parent);
      q.erase("ParentId");
      q["IncludeItemTypes"] = "MusicAlbum";
      q["Recursive"] = "true";
      content = "music";
      layout = "square";
    } else if(p["CollectionType"].Text()=="movies"||type=="BoxSet"){
      movieLibrary=true;q["IncludeItemTypes"]="Movie";q["Recursive"]=type=="BoxSet"?"false":"true";q["SortBy"]="SortName";
    } else if(p["CollectionType"].Text()=="books"||p["CollectionType"].Text()=="audiobooks"){
      bookLibrary=true;content="books";layout="square";q["IncludeItemTypes"]="AudioBook,Audio";q["Recursive"]="true";q["SortBy"]="SortName";
    } else if (p["CollectionType"].Text() == "music") {
      kind = "music";
      q["IncludeItemTypes"] = "MusicAlbum";
      q["Recursive"] = "true";
      content = "music";
      layout = "square";
    } else if (p["CollectionType"].Text() == "livetv") {
      return Listing("jellyfin://livetv/?start=" + Number(start), limit);
    }
  } else if (kind == "music" || kind == "songs" || kind == "albums" || kind == "artists" ||
             kind == "playlists" || kind == "playlist") {
    content = "music";
    layout = "square";
    title = kind == "songs"                             ? "Songs"
            : kind == "artists"                         ? "Artists"
            : kind == "playlists" || kind == "playlist" ? "Playlists"
                                                        : "Albums";
    q["IncludeItemTypes"] = kind == "artists"                     ? "MusicArtist"
                            : kind == "playlists"                 ? "Playlist"
                            : kind == "albums" || kind == "music" ? "MusicAlbum"
                                                                  : "Audio";
    if (!parent.empty()) {
      Json p = Item(parent);
      if (p["Type"].Text() == "MusicArtist")
        q["ArtistIds"] = Id(parent);
      else
        q["ParentId"] = Id(parent);
    }
    if (kind == "artists") {
      route = "/Artists";
      q.erase("IncludeItemTypes");
    }
    if (kind == "playlist") {
      route = "/Playlists/" + Id(parent) + "/Items";
      q.erase("SortBy");
    }
    if (kind == "playlists") {
      q["MediaTypes"] = "Audio";
      q.erase("ParentId");
    }
  } else
    throw std::runtime_error("This library type is not supported.");
  if(movieLibrary){
    content="movies";MovieDisplay(q);std::string letter=DirectQuery(path,"alpha");
    if(!letter.empty()&&letter!="all"){
      if(letter.size()!=1||(letter!="#"&&(letter[0]<'A'||letter[0]>'Z')))throw std::runtime_error("Choose a movie letter from A to Z.");
      q[letter=="#"?"NameLessThan":"NameStartsWithOrGreater"]=letter=="#"?"A":letter;
      q["SortBy"]="SortName";q["SortOrder"]="Ascending";
    }
  }
  result = Call(route, q);
  if (kind == "music" && Items(result).empty()) {
    q["IncludeItemTypes"] = "Audio";
    result = Call(route, q);
  }
  std::vector<Json> raw = Items(result), values = raw;
  if(bookLibrary)for(size_t n=0;n<values.size();++n){if(audiobookIds.size()>=2048)audiobookIds.erase(audiobookIds.begin());audiobookIds.insert(values[n]["Id"].Text());}
  if (kind == "views" && start == 0) {
    bool found = false;
    for (size_t n = 0; n < values.size(); ++n)
      if (values[n]["CollectionType"].Text() == "livetv") found = true;
    if (!found) {
      Json tv(Json::Object);
      tv["Id"] = Json("jf360-livetv"); tv["Name"] = Json("Live TV");
      tv["Type"] = Json("CollectionFolder"); tv["CollectionType"] = Json("livetv");
      values.push_back(tv);
    }
  }
  if (!values.empty() &&
      (values[0]["Type"].Text() == "Season" || values[0]["Type"].Text() == "Episode") &&
      kind != "resume" && kind != "nextup")
    values = Unique(values, values[0]["Type"].Text());
  size_t resumeTotal = 0;
  if (kind == "resume") {
    std::vector<Json> grouped;
    std::set<std::string> seen;
    for (size_t i = 0; i < values.size(); ++i) {
      Json item = values[i];
      std::string series = item["SeriesId"].Text(),
                  key = series.empty() ? item["Id"].Text() : series;
      if (!seen.insert(key).second)
        continue;
      std::map<std::string, Json>::iterator latest = latestEpisodes.find(series);
      if (latest != latestEpisodes.end())
        item = latest->second;
      grouped.push_back(item);
    }
    values = grouped;
    resumeTotal = values.size();
    size_t from = std::min((size_t)start, values.size()),
           to = std::min(from + (size_t)limit, values.size());
    std::vector<Json> page(values.begin() + from, values.begin() + to);
    values = page;
  }
  if(kind=="livetv"&&DirectQuery(path,"view")=="guide"&&!values.empty()) {
    Params guide;guide["UserId"]=config.userId;guide["SortBy"]="StartDate";guide["SortOrder"]="Ascending";
    guide["EnableImages"]="false";guide["EnableUserData"]="false";guide["EnableTotalRecordCount"]="false";guide["Limit"]="1000";
    std::string ids;for(size_t n=0;n<values.size();++n){if(n)ids+=",";ids+=Id(values[n]["Id"].Text());}
    guide["ChannelIds"]=ids;
    time_t now=time(NULL),until=now+3*60*60;char date[32];struct tm* utc=gmtime(&now);if(utc){strftime(date,sizeof(date),"%Y-%m-%dT%H:%M:%SZ",utc);guide["MinEndDate"]=date;}utc=gmtime(&until);if(utc){strftime(date,sizeof(date),"%Y-%m-%dT%H:%M:%SZ",utc);guide["MaxStartDate"]=date;}
    std::map<std::string,std::vector<Json> > programs;
    try{Json epg=Call("/LiveTv/Programs",guide);const std::vector<Json>& rows=Items(epg);for(size_t n=0;n<rows.size();++n)if(programs[rows[n]["ChannelId"].Text()].size()<3)programs[rows[n]["ChannelId"].Text()].push_back(rows[n]);}catch(const std::exception&){}
    for(size_t n=0;n<values.size();++n){Json& channel=values[n];const std::vector<Json>& rows=programs[channel["Id"].Text()];channel["JF360Guide"]=Json::Bool(true);
      channel["JF360Now"]=Json(channel["CurrentProgram"]["Name"].Text("No guide information supplied by the server"));
      std::string upcoming;for(size_t k=0;k<rows.size();++k){const Json& program=rows[k];std::string begin=program["StartDate"].Text();std::string label=(begin.size()>=16?begin.substr(11,5)+" UTC  ":"")+program["Name"].Text();if(k==0)channel["JF360Now"]=Json(label);else {if(!upcoming.empty())upcoming+="  |  ";upcoming+=label;}}
      channel["JF360Next"]=Json(upcoming.empty()?"No further programme information":upcoming);
    }
    title="TV guide (next 3 hours, UTC)";
  }
  Json out(Json::Object);
  out["Items"] = Json(Json::Array);
  out["Items"].array = values;
  out["Title"] = Json(title);
  out["Content"] = Json(content);
  out["Layout"] = Json(layout);
  out["SeriesId"] = Json(seriesId);out["SeasonId"] = Json(seasonId);
  out["Consumed"] = Json::Num(Number(raw.size()));
  out["TotalRecordCount"] = result["TotalRecordCount"].kind == Json::Number
                                ? result["TotalRecordCount"]
                                : Json::Num(Number(raw.size()));
  if (kind == "resume") {
    out["Consumed"] = Json::Num(Number(values.size()));
    out["TotalRecordCount"] = Json::Num(Number(resumeTotal));
  }
  return out;
}

std::string DirectClient::Artwork(const Json &item, const std::string &shape) {
  std::string id = item["Id"].Text(), type = "Primary", kind = item["Type"].Text();
  bool music = kind == "Audio" || kind == "AudioBook" || kind == "MusicAlbum" || kind == "MusicArtist";
  const bool screensaver = shape == "screensaver";
  const bool detailBackdrop = shape == "detailbackdrop";
  const bool backdrop = shape == "backdrop" || detailBackdrop;
  const bool wide = shape == "wide";
  std::string tag;
  int backdropIndex = 0;
  if (item["CollectionType"].Text() == "livetv") return "";
  if (music && item["ImageTags"]["Primary"].kind == Json::Null && !item["AlbumId"].Text().empty())
    id = item["AlbumId"].Text();
  if (wide && !music && kind != "TvChannel" && !item["ImageTags"]["Thumb"].Text().empty()) {
    type = "Thumb";
  } else if (!music && kind != "TvChannel" && (screensaver || backdrop || (wide && kind != "Episode"))) {
    const std::vector<Json>& ownTags = item["BackdropImageTags"].array;
    if (!ownTags.empty()) {
      type = "Backdrop";
      backdropIndex = detailBackdrop && ownTags.size() > 1 ? 1 : 0;
      tag = ownTags[backdropIndex].Text();
    } else if (!item["ParentBackdropItemId"].Text().empty()) {
      id = item["ParentBackdropItemId"].Text();
      type = "Backdrop";
      const std::vector<Json>& parentTags = item["ParentBackdropImageTags"].array;
      backdropIndex = detailBackdrop && parentTags.size() > 1 ? 1 : 0;
      if (!parentTags.empty()) tag = parentTags[backdropIndex].Text();
    } else if (item["ImageTags"]["Thumb"].kind != Json::Null)
      type = "Thumb";
    else if (backdrop && !item["SeriesId"].Text().empty()) {
      id = item["SeriesId"].Text();
      type = "Backdrop";
    }
  }
  if (id.empty())
    return "";
  Params q;
  q["MaxWidth"] = music ? "480" : backdrop || shape == "episode" ? "960" : wide ? "320" : "200";
  q["MaxHeight"] = music ? "480" : backdrop || shape == "episode" ? "540" : wide ? "180" : "300";
  q["Quality"] = "80";
  q["jf360_user"] = config.userId;
  q["jf360_image"] = kind=="TvChannel"?"3":"2";
  if (screensaver) {
    const bool portrait = type == "Primary" && (kind == "Movie" || kind == "Series" || kind == "Season");
    int width, height;
    ScreensaverArtworkBounds(portrait, width, height);
    q["MaxWidth"] = Number(width);
    q["MaxHeight"] = Number(height);
    q["Quality"] = "90";
    q["jf360_image"] = portrait ? "6" : "5";
  }
  // Keep channel transparency. Flattening a dark transparent logo to JPEG
  // creates a black tile in the player; the skin supplies a neutral backing.
  q["Format"] = kind=="TvChannel"?"Png":"Jpg";
  if (tag.empty()) tag = item["ImageTags"][type].Text();
  if (!tag.empty()) q["Tag"] = tag;
  std::string path = config.server + "/Items/" + Id(id) + "/Images/" + type;
  if (backdropIndex) path += "/" + Number(backdropIndex);
  return With(path, q);
}
std::string DirectClient::TitleLogo(const Json &item) {
  const std::string kind = item["Type"].Text();
  if (kind != "Movie" && kind != "Series" && kind != "Episode" && kind != "Season") return "";
  std::string id = item["Id"].Text(), tag = item["ImageTags"]["Logo"].Text();
  if (tag.empty()) {
    id = item["ParentLogoItemId"].Text();
    tag = item["ParentLogoImageTag"].Text();
  }
  // ParentLogoItemId is supplied by Jellyfin for episodes. No per-card requests
  // or guesses at series artwork: missing metadata leaves the title readable.
  if (id.empty() || tag.empty()) return "";
  Params q; q["MaxWidth"] = "720"; q["MaxHeight"] = "240";
  q["Format"] = "Png"; q["Tag"] = tag;
  q["jf360_user"] = config.userId; q["jf360_image"] = "4";
  return With(config.server + "/Items/" + Id(id) + "/Images/Logo", q);
}
std::string DirectClient::Entry(const Json &i, bool wide) {
  std::string id = Id(i["Id"].Text()), type = i["Type"].Text(), label = i["Name"].Text("Untitled");
  if (type == "Season" && Index(i, true) >= 0)
    label = Index(i, true) == 0 ? "Specials" : "Season " + Number(Index(i, true));
  bool detail = type == "Movie" || type == "Series" || type == "Episode" || type == "Audio" ||
                type == "Video" || type == "MusicVideo" || type=="AudioBook";
  std::string out = "<item folder=\"true\">";
  std::string path = type == "TvChannel" ? "jellyfin://channel/" + id + "/"
                     : i["CollectionType"].Text() == "livetv" ? "jellyfin://livetv/" : "";
  if (type == "TvChannel") {
    std::string number = i["ChannelNumber"].Text(), program = i["CurrentProgram"]["Name"].Text();
    label = (number.empty() ? "" : number + "  ") + label;
    if (!program.empty()&&!i["JF360Guide"].True()) label += "  -  " + program;
  }
  out += Tag("id", id) + Tag("type", type) + Tag("label", label) + Tag("title", label) +
         Tag("path", path.empty() ? "jellyfin://" +
                         std::string(detail               ? "detail"
                                     : type == "Playlist" ? "playlist"
                                                          : "folder") +
                         "/" + id + "/" : path);
  out += Tag("logo", TitleLogo(i)) + Tag("thumb", Artwork(i, wide ? "wide" : "poster")) +
         Tag("backdrop", type=="TvChannel"?"":Artwork(i, "backdrop")) + Tag("plot", i["JF360Guide"].True()?i["JF360Now"].Text():Plain(i["Overview"].Text())) +
         Tag("year", i["ProductionYear"].Text()) +
         Tag("runtime", Number(i["RunTimeTicks"].Numeric() / 600000000.0));
  out += Tag("resume", i["UserData"]["PlaybackPositionTicks"].Text("0")) +
         Tag("playcount", i["UserData"]["Played"].True() ? "1" : "0") +
         Tag("rating", i["OfficialRating"].Text()) + Tag("genres", Join(i["Genres"], " / ")) +
         Tag("credits", i["JF360Guide"].True()?i["JF360Next"].Text():Credits(i));
  out += Tag("series", i["SeriesName"].Text()) + Tag("seriesid", i["SeriesId"].Text()) +
         Tag("seasonid", i["SeasonId"].Text()) + Tag("season", i["ParentIndexNumber"].Text()) +
         Tag("episode", i["IndexNumber"].Text()) + Tag("episodetitle", i["Name"].Text()) +
         Tag("artist", Join(i["Artists"], " / ")) + Tag("album", i["Album"].Text());
  return out + "</item>";
}
std::string DirectClient::Directory(const std::string &path, int limit) {
  Json data = Listing(path, limit);
  const std::vector<Json> &values = Items(data);
  bool tracks = false;
  for (size_t i = 0; i < values.size(); ++i)
    if (values[i]["Type"].Text() == "Audio")
      tracks = true;
  std::string out = "<directory version=\"1\" title=\"" + Xml(data["Title"].Text()) +
                    "\" layout=\"" + data["Layout"].Text() + "\" content=\"" +
                    data["Content"].Text() + "\" tracks=\"" + (tracks ? "true" : "false") + "\" seriesid=\"" + Xml(data["SeriesId"].Text()) + "\" seasonid=\"" + Xml(data["SeasonId"].Text()) + "\">";
  for (size_t i = 0; i < values.size(); ++i)
    out += Entry(values[i], data["Layout"].Text() == "landscape");
  std::string kind, parent;
  int start;
  SplitPath(path, kind, parent, start);
  int consumed = (int)data["Consumed"].Numeric();
  if (consumed > 0 && start + consumed < data["TotalRecordCount"].Numeric())
    out += "<item folder=\"true\">" + Tag("label", data["Content"].Text()=="episodes"?"More episodes":data["Content"].Text()=="seasons"?"More seasons":"More titles") +
           Tag("path", "jellyfin://" + kind + "/" + DirectEncode(parent) +
                           "/?start=" + Number(start + consumed)+(kind=="livetv"?"&favorites="+DirectQuery(path,"favorites")+"&view="+DirectQuery(path,"view")+"&term="+DirectEncode(DirectQuery(path,"term")):data["Content"].Text()=="movies"?"&alpha="+DirectEncode(DirectQuery(path,"alpha"))+"&sort="+DirectEncode(DirectQuery(path,"sort")):"")) +
           "</item>";
  return out + "</directory>";
}
std::string DirectClient::Home() {
  if (!homeCache.empty() && time(NULL) - homeTime < 15)
    return homeCache;
  Json info = Call("/System/Info/Public");
  std::string out = "<home version=\"2\">" + Tag("server", info["ServerName"].Text("Jellyfin"));
  const char *kinds[] = {"views", "resume", "movies", "shows", "nextup"};
  std::string slides;
  std::set<std::string> seen;
  for (int k = 0; k < 5; ++k) {
    Json data = Listing(std::string("jellyfin://") + kinds[k] + (std::string(kinds[k])=="movies"?"/?sort=recent":"/"), 12);
    std::string list = "<directory version=\"1\" layout=\"" + data["Layout"].Text() + "\">";
    const std::vector<Json> &items = Items(data);
    for (size_t i = 0; i < items.size() && i < 12; ++i) {
      std::string e = Entry(items[i], k < 2 || k == 4);
      list += e;
      std::string id = items[i]["Id"].Text();
      if (k > 0 && k < 4 && seen.size() < 24 && seen.insert(id).second) {
        size_t begin = e.find('>');
        size_t end = e.rfind("</item>");
        slides += "<slide>" + e.substr(begin + 1, end - begin - 1) +
                  Tag("screensaverart", Artwork(items[i], "screensaver")) + "</slide>";
      }
    }
    out += "<section id=\"" + std::string(kinds[k]) + "\">" + list + "</directory></section>";
  }
  out += "<showcase>" + slides + "</showcase></home>";
  homeCache = out;
  homeTime = time(NULL);
  return out;
}

std::string DirectClient::Next(const Json &item) {
  std::string type = item["Type"].Text(), route;
  Params q;
  q["UserId"] = config.userId;
  if (type == "Episode" && !item["SeriesId"].Text().empty()) {
    route = "/Shows/" + Id(item["SeriesId"].Text()) + "/Episodes";
    q["AdjacentTo"] = Id(item["Id"].Text());
    q["IsMissing"] = "false";
  } else if (type == "Audio" && !item["AlbumId"].Text().empty()) {
    route = "/Users/" + Id(config.userId) + "/Items";
    q["ParentId"] = Id(item["AlbumId"].Text());
    q["IncludeItemTypes"] = "Audio";
    q["SortBy"] = "ParentIndexNumber,IndexNumber,SortName";
    q["Limit"] = "1000";
  } else
    return "";
  Json data = Call(route, q);
  std::vector<Json> entries = type == "Episode" ? Unique(Items(data), "Episode") : Items(data);
  for (size_t i = 0; i + 1 < entries.size(); ++i)
    if (entries[i]["Id"].Text() == item["Id"].Text() ||
        (type == "Episode" && entries[i]["IndexNumber"].Text() == item["IndexNumber"].Text() &&
         entries[i]["ParentIndexNumber"].Text() == item["ParentIndexNumber"].Text()))
      return entries[i + 1]["Id"].Text();
  return "";
}
Json DirectClient::Continue(const std::string &series) {
  std::map<std::string, Json>::iterator i = latestEpisodes.find(series);
  if (i != latestEpisodes.end())
    return i->second;
  Params q;
  q["UserId"] = config.userId;
  q["SeriesId"] = Id(series);
  q["EnableResumable"] = "true";
  q["Limit"] = "1";
  Json j = Call("/Shows/NextUp", q);
  if (!Items(j).empty())
    return Items(j)[0];
  q.erase("SeriesId");
  q["SortBy"] = "ParentIndexNumber,IndexNumber";
  q["SortOrder"] = "Ascending";
  j = Call("/Shows/" + Id(series) + "/Episodes", q);
  return Items(j).empty() ? Json() : Items(j)[0];
}

// Optional discovery is fetched separately, never on the playback-start path.
std::string DirectClient::Related(const std::string &id) {
  Json item=Item(id);std::string cast="<directory version=\"1\">";
  std::set<std::string> people;
  const std::vector<Json>& persons=item["People"].array;
  for(size_t n=0;n<persons.size()&&people.size()<60;++n){
    const Json& person=persons[n];std::string pid=person["Id"].Text(),name=person["Name"].Text();
    if(pid.empty()||name.empty()||!people.insert(pid).second)continue;
    Json image(Json::Object);image["Id"]=Json(Id(pid));image["Type"]=Json("Person");
    image["ImageTags"]=Json(Json::Object);image["ImageTags"]["Primary"]=person["PrimaryImageTag"];
    std::string role=person["Role"].Text(person["Type"].Text());
    cast+="<item folder=\"true\">"+Tag("id",pid)+Tag("type","Person")+Tag("label",name)+
      Tag("path","jellyfin://person/"+Id(pid)+"/?name="+DirectEncode(name))+
      Tag("thumb",person["PrimaryImageTag"].Text().empty()?"":Artwork(image,"poster"))+
      Tag("plot",role)+Tag("credits",role)+"</item>";
  }
  std::string similar="<directory version=\"1\">";bool available=true;
  try{Params q;q["UserId"]=config.userId;q["Limit"]="18";q["Fields"]="Overview,Genres,PrimaryImageAspectRatio";
    std::string target=item["Type"].Text()=="Episode"&&!item["SeriesId"].Text().empty()?Id(item["SeriesId"].Text()):Id(id);
    Json result=Call("/Items/"+target+"/Similar",q);std::set<std::string> seen;
    const std::vector<Json>& entries=Items(result);
    for(size_t n=0;n<entries.size()&&seen.size()<18;++n){const Json& value=entries[n];
      std::string key=value["Id"].Text(),type=value["Type"].Text();
      if(key.empty()||key==id||key==target||(type!="Movie"&&type!="Series")||!seen.insert(key).second)continue;
      similar+=Entry(value);
    }
  }catch(const std::exception&){available=false;}
  return "<related>"+Tag("id",id)+Tag("available",available?"true":"false")+
    "<cast>"+cast+"</directory></cast><similar>"+similar+"</directory></similar></related>";
}

namespace {
std::vector<Json> ChapterList(const Json& item,const Json& source){std::vector<Json> chapters=item["Chapters"].array;if(chapters.empty())chapters=source["Chapters"].array;return chapters;}
std::string ChapterXml(const Json& item,const Json& source){
 std::string out="<chapters>";std::vector<Json> chapters=ChapterList(item,source);double duration=item["RunTimeTicks"].Numeric()/10000000.0;double previous=-1;
 for(size_t n=0;n<chapters.size()&&n<256;++n){double at=chapters[n]["StartPositionTicks"].Numeric(-1)/10000000.0;if(at<0||at<=previous||(duration>0&&at>=duration))continue;previous=at;out+="<chapter start=\""+Decimal(at)+"\" name=\""+Xml(chapters[n]["Name"].Text("Chapter "+Number(n+1)))+"\"/>";}
 return out+"</chapters>";
}
std::string TrackXml(const Json& source){
 std::string out=Tag("sourceid",source["Id"].Text())+Tag("preferredsubtitle",source["DefaultSubtitleStreamIndex"].Text("-1"))+"<audios known=\""+(source["MediaStreams"].array.empty()?"false":"true")+"\">";
 const std::vector<Json>& streams=source["MediaStreams"].array;
 for(size_t n=0;n<streams.size()&&n<128;++n){const Json& stream=streams[n];int index=(int)stream["Index"].Numeric(-1);if(stream["Type"].Text()!="Audio"||index<0||index>1024)continue;std::string label=stream["DisplayTitle"].Text();if(label.empty()){label=stream["Language"].Text("Audio")+"  "+stream["Codec"].Text();if(stream["Channels"].Numeric()>0)label+="  "+stream["Channels"].Text()+" ch";}out+="<track index=\""+Number(index)+"\">"+Xml(label)+"</track>";}
 out+="</audios><subtitles known=\""+std::string(source["MediaStreams"].array.empty()?"false":"true")+"\"><track index=\"-1\">Off</track>";
 for(size_t n=0;n<streams.size()&&n<128;++n){const Json& stream=streams[n];int index=(int)stream["Index"].Numeric(-1);if(stream["Type"].Text()!="Subtitle"||index<0||index>1024)continue;out+="<track index=\""+Number(index)+"\" text=\""+(TextTrack(stream)?"true":"false")+"\">"+Xml(stream["DisplayTitle"].Text(stream["Language"].Text("Subtitle")))+"</track>";}
 return out+"</subtitles>";
}
int AudioIndex(const std::string& text){if(text.empty()||text=="-1")return -1;char* end=NULL;long value=std::strtol(text.c_str(),&end,10);if(!end||*end||value<0||value>1024)throw std::runtime_error("Invalid audio track.");return (int)value;}
bool HasAudio(const Json& source,int index){for(size_t n=0;n<source["MediaStreams"].array.size();++n){const Json& stream=source["MediaStreams"].array[n];if(stream["Type"].Text()=="Audio"&&(int)stream["Index"].Numeric(-1)==index)return true;}return false;}

bool ChapterPhrase(const std::string& label,const std::string& phrase) {
  return label.compare(0,phrase.size(),phrase)==0 &&
         (label.size()==phrase.size()||std::string(" \t:.-(").find(label[phrase.size()])!=std::string::npos);
}

std::string ChapterLabel(const std::string& name) {
  const size_t first=name.find_first_not_of(" \t\r\n"),last=name.find_last_not_of(" \t\r\n");
  if(first==std::string::npos)return "";
  std::string label=Lower(name.substr(first,last-first+1));
  const size_t digits=label.find_first_not_of("0123456789");
  if(digits!=0&&digits!=std::string::npos&&std::string(" \t.:-)").find(label[digits])!=std::string::npos){
    const size_t title=label.find_first_not_of(" \t.:-)",digits);
    if(title!=std::string::npos)label.erase(0,title);
  }
  return label;
}

std::string ChapterSegmentType(const std::string& label) {
  const std::string name=ChapterLabel(label);
  if(ChapterPhrase(name,"recap")||ChapterPhrase(name,"episode recap")||
     ChapterPhrase(name,"previously on")||name=="previously"||name=="previously..."||
     ChapterPhrase(name,"the story so far")||ChapterPhrase(name,"last time on"))return "recap";
  if(ChapterPhrase(name,"intro")||name=="introduction"||name=="opening credits")return "intro";
  if(name=="credits"||name=="end credits"||name=="closing credits"||ChapterPhrase(name,"outro"))return "outro";
  return "";
}

bool AddMediaSegment(std::vector<MediaSegment>& segments,const std::string& type,
                     double begin,double end,double runtime) {
  if(runtime>0&&end>runtime)end=runtime;
  if(!(begin>=0&&end>begin&&end<=604800))return false;
  MediaSegment marker;
  marker.type=type;
  // Match the precision consumed by the Xbox player from the details XML.
  marker.start=std::floor(begin*1000+.5)/1000;
  marker.end=std::floor(end*1000+.5)/1000;
  if(marker.end<=marker.start)return false;
  segments.push_back(marker);
  return true;
}

void AddChapterSegments(const std::vector<Json>& chapters,double runtime,
                        std::set<std::string>& marked,std::vector<MediaSegment>& segments) {
  for(size_t n=0;n<chapters.size()&&n<64;++n){
    const std::string type=ChapterSegmentType(chapters[n]["Name"].Text());
    if(type.empty()||marked.count(type))continue;
    const double begin=chapters[n]["StartPositionTicks"].Numeric(-1)/10000000.0;
    // Only closing credits can use the episode's end as the next chapter boundary.
    double end=type=="outro"?runtime:-1;
    for(size_t next=n+1;next<chapters.size();++next){
      const double boundary=chapters[next]["StartPositionTicks"].Numeric(-1)/10000000.0;
      if(boundary>begin){end=boundary;break;}
    }
    if(AddMediaSegment(segments,type,begin,end,runtime))marked.insert(type);
  }
}

bool ChapterFollowsCredits(const std::vector<Json>& chapters,double end,double runtime) {
  for(size_t n=0;n<chapters.size();++n){
    const double at=chapters[n]["StartPositionTicks"].Numeric(-1)/10000000.0;
    if(at<end-.001||at>=runtime)continue;
    const std::string name=ChapterLabel(chapters[n]["Name"].Text());
    if(name!="end"&&name!="end of episode"&&ChapterSegmentType(name)!="outro")return true;
  }
  return false;
}
}
std::string DirectClient::Details(const std::string &id, bool channel,std::vector<MediaSegment>* preloadSegments) {
  Json i;
  if (channel) {
    Params q; q["UserId"] = config.userId;
    i = Call("/LiveTv/Channels/" + Id(id), q);
    if (i["Type"].Text() != "TvChannel") throw std::runtime_error("This item is not a Live TV channel.");
    itemCache[id] = i;
  } else i = Item(id, true);
  if(preloadSegments&&i["Type"].Text()!="Episode")throw std::runtime_error("Only episodes can be preloaded.");
  if (i["Type"].Text() == "TvChannel") {
    const Json& program = i["CurrentProgram"];
    return "<details version=\"3\">" + Tag("id", id) + Tag("type", "TvChannel") +
           Tag("title", program["Name"].Text(i["Name"].Text())) +
           Tag("channelname", i["Name"].Text()) + Tag("channelnumber", i["ChannelNumber"].Text()) +
           Tag("channellogo", Artwork(i, "wide")) + Tag("poster", Artwork(i, "wide")) +
           Tag("plot", Plain(program["Overview"].Text(i["Overview"].Text()))) +
           Tag("duration", "0") + Tag("resume", "0") +
           "<subtitles><track index=\"-1\">Off</track></subtitles></details>";
  }
  std::string type = i["Type"].Text(), title = i["Name"].Text(), out = "<details version=\"3\">";
  out += Tag("id", id) + Tag("type", type) + Tag("audiobook",type=="AudioBook"||audiobookIds.count(id)?"true":"false") + Tag("title", title) +
         Tag("plot", Plain(i["Overview"].Text("No description available."))) +
         Tag("poster", Artwork(i, type == "Episode" ? "wide" : "poster")) +
         Tag("backdrop", Artwork(i, "detailbackdrop")) + Tag("logo", TitleLogo(i)) +
         Tag("screensaverart", Artwork(i, "screensaver")) +
         Tag("detailart", Artwork(i, type == "Episode" ? "episode" : "detailbackdrop"));
  out += Tag("duration", Decimal(i["RunTimeTicks"].Numeric() / 10000000.0)) +
         Tag("runtime", Number(i["RunTimeTicks"].Numeric() / 600000000.0)) +
         Tag("year", i["ProductionYear"].Text()) + Tag("rating", i["OfficialRating"].Text()) +
         Tag("score", i["CommunityRating"].Text()) + Tag("genres", Join(i["Genres"], " / ")) +
         Tag("credits", Credits(i));
  out += Tag("resume", i["UserData"]["PlaybackPositionTicks"].Text("0")) +
         Tag("series", i["SeriesName"].Text()) +
         Tag("seriesid", type == "Series" ? id : i["SeriesId"].Text()) +
         Tag("seasonid", i["SeasonId"].Text()) + Tag("season", i["ParentIndexNumber"].Text()) +
         Tag("episode", i["IndexNumber"].Text()) + Tag("episodetitle", title) +
         Tag("artist", Join(i["Artists"], " / ")) + Tag("album", i["Album"].Text());
  try {
    out += Tag("next", Next(i));
  } catch (const std::exception &) {
    out += Tag("next", "");
  }
  if (type == "Series") {
    Json current = Continue(id);
    out += Tag("continueid", current["Id"].Text()) + Tag("continuetitle", current["Name"].Text()) +
           Tag("continueresume", current["UserData"]["PlaybackPositionTicks"].Text("0"));
  }
  const Json& metadataSource=i["MediaSources"].array.empty()?i:i["MediaSources"].array[0];
  out+=ChapterXml(i,metadataSource)+"<segments>";
  Json markers;
  try {
    markers = Call("/MediaSegments/" + Id(id));
  } catch (const std::exception &) {
  }
  std::set<std::string> marked;
  std::vector<MediaSegment> segments;
  const double runtime=i["RunTimeTicks"].Numeric()/10000000.0;
  for(size_t n=0;n<Items(markers).size()&&n<32;++n){
    const Json& m=Items(markers)[n];const std::string type=Lower(m["Type"].Text());
    if((type=="intro"||type=="outro"||type=="recap")&&AddMediaSegment(segments,type,
        m["StartTicks"].Numeric(-1)/10000000.0,m["EndTicks"].Numeric(-1)/10000000.0,runtime))
      marked.insert(type);
  }
  // Generic item chapters can coexist with named chapters in the source metadata.
  const Json& item=i;
  AddChapterSegments(item["Chapters"].array,runtime,marked,segments);
  if(&metadataSource!=&i)AddChapterSegments(metadataSource["Chapters"].array,runtime,marked,segments);
  for(size_t n=0;n<segments.size();++n){
    MediaSegment& marker=segments[n];
    if(marker.type=="outro"&&marker.end<runtime){
      marker.followedByChapter=ChapterFollowsCredits(i["Chapters"].array,marker.end,runtime)||
                               (&metadataSource!=&i&&ChapterFollowsCredits(metadataSource["Chapters"].array,marker.end,runtime));
    }
    out+="<segment type=\""+marker.type+"\" start=\""+Decimal(marker.start)+"\" end=\""+Decimal(marker.end)+"\"";
    if(marker.followedByChapter)out+=" followingchapter=\"true\"";
    out+="/>";
  }
  if(preloadSegments)preloadSegments->swap(segments);
  return out+"</segments>"+TrackXml(metadataSource)+"</details>";
}

std::string DirectClient::Prepare(const std::string &route,bool freshItem) {
  std::string id = Id(DirectQuery(route, "id")), quality = DirectQuery(route, "quality");
  double start = std::strtod(DirectQuery(route, "start").c_str(), NULL);
  std::string subtitle = DirectQuery(route, "subtitle");
  int sub = subtitle.empty() ? -1 : atoi(subtitle.c_str());
  if (!(start >= 0) || start > 604800.0 * 10000000 || sub < -1 || sub > 1024)
    throw std::runtime_error("Invalid playback position or subtitle track.");
  bool audio = quality == "audio";int requestedAudio=AudioIndex(DirectQuery(route,"audio"));
  const QualityPreset* preset = FindVideoQuality(quality);
  if (!audio && !preset) throw std::runtime_error("Choose a server-conversion quality from 360p to 1080p.");
  bool original = false;
  int width=preset?preset->width:0, height=preset?preset->height:0, bitrate=preset?preset->bitrate:0;
  const std::string requestedBitrate=DirectQuery(route,"bitrate");
  if (!audio && !requestedBitrate.empty()) {
    bitrate=ValidVideoBitrate(requestedBitrate);
    if (!bitrate) throw std::runtime_error("Video bitrate must be between 0.25 and 20 Mbps.");
  }
  Json item = Item(id, freshItem);
  bool live = item["Type"].Text() == "TvChannel";
  // Release a previous tuner before opening another, including one-tuner servers.
  // Old asynchronous stop reports become harmless after this removes the session.
  ReleaseLiveSessions();
  if (live) start = 0;
  audio = audio || item["Type"].Text() == "Audio" || item["Type"].Text()=="AudioBook";
  const std::vector<Json> &sources = item["MediaSources"].array;
  double sourceFps=0;
  if(!sources.empty())for(size_t n=0;n<sources[0]["MediaStreams"].array.size();++n){
    const Json& video=sources[0]["MediaStreams"].array[n];
    if(video["Type"].Text()=="Video"){sourceFps=video["AverageFrameRate"].Numeric();if(!(sourceFps>0&&sourceFps<=240))sourceFps=video["RealFrameRate"].Numeric();if(sourceFps>0&&sourceFps<=240)break;sourceFps=0;}
  }

  if (sources.empty() && !live)
    throw std::runtime_error("This title has no playable media source.");
  // Live sources are allocated at tune time. The item's stored source ID can
  // differ from the dynamic tuner source returned by PlaybackInfo.
  std::string source = live || sources.empty() ? "" : Id(sources[0]["Id"].Text());
  if(requestedAudio>=0&&!sources.empty()&&!HasAudio(sources[0],requestedAudio))throw std::runtime_error("Audio track is not available.");
  if (sub >= 0) {
    if (sources.empty()) throw std::runtime_error("This live source does not expose subtitle tracks before tuning.");
    bool found = false;
    for (size_t n = 0; n < sources[0]["MediaStreams"].array.size(); ++n) {
      const Json &s = sources[0]["MediaStreams"].array[n];
      if (s["Type"].Text() == "Subtitle" && (int)s["Index"].Numeric(-1) == sub)
        found = true;
    }
    if (!found)
      throw std::runtime_error("Subtitle track is not available.");
    if (original)
      throw std::runtime_error("Choose a compatibility quality for server-rendered subtitles.");
  }
  Json profile(Json::Object);
  profile["Name"] = Json(JF360_APP_NAME " compatibility");
  profile["MaxStreamingBitrate"] = Json::Num(Number(audio      ? 320000
                                                    : original ? 80000000
                                                               : bitrate + 192000));
  profile["MaxStaticBitrate"] = profile["MaxStreamingBitrate"];
  profile["DirectPlayProfiles"] = Json(Json::Array);
  profile["TranscodingProfiles"] = Json(Json::Array);
  profile["CodecProfiles"] = Json(Json::Array);
  profile["SubtitleProfiles"] = Json(Json::Array);
  Json trans(Json::Object);
  trans["Container"] = Json(audio ? "mp3" : "ts");
  trans["Type"] = Json(audio ? "Audio" : "Video");
  if (!audio)
    trans["VideoCodec"] = Json("h264");
  trans["AudioCodec"] = Json(audio ? "mp3" : "aac");
  trans["Protocol"] = Json("http");
  trans["Context"] = Json("Streaming");
  trans["MaxAudioChannels"] = Json("2");
  trans["CopyTimestamps"] = Json::Bool(false);
  profile["TranscodingProfiles"].array.push_back(trans);
  if (!audio && !original) {
    Json codec(Json::Object);
    codec["Type"] = Json("Video");
    codec["Codec"] = Json("h264");
    codec["Conditions"] = Json(Json::Array);
    const char *keys[] = {"Width", "Height", "VideoLevel", "VideoProfile"};
    std::string values[] = {Number(width), Number(height), preset->codecLevel,
                            "baseline|constrained baseline"};
    for (int n = 0; n < 4; ++n) {
      Json c(Json::Object);
      c["Property"] = Json(keys[n]);
      c["Condition"] = Json(n == 3 ? "EqualsAny" : "LessThanEqual");
      c["Value"] = Json(values[n]);
      c["IsRequired"] = Json::Bool(true);
      codec["Conditions"].array.push_back(c);
    }
    profile["CodecProfiles"].array.push_back(codec);
  }
  if (original) {
    Json direct(Json::Object);
    direct["Type"] = Json(audio ? "Audio" : "Video");
    profile["DirectPlayProfiles"].array.push_back(direct);
  }
  if (sub >= 0) {
    const char *formats[] = {"srt", "ass", "ssa", "pgssub", "dvdsub", "vtt", "subrip"};
    for (int n = 0; n < 7; ++n) {
      Json s(Json::Object);
      s["Format"] = Json(formats[n]);
      s["Method"] = Json("Encode");
      profile["SubtitleProfiles"].array.push_back(s);
    }
  }
  Json body(Json::Object);
  body["UserId"] = Json(config.userId);
  if (!source.empty()) body["MediaSourceId"] = Json(source);
  body["DeviceProfile"] = profile;
  body["StartTimeTicks"] = Json::Num(Number(start));
  body["SubtitleStreamIndex"] = Json::Num(Number(sub));
  if(requestedAudio>=0)body["AudioStreamIndex"]=Json::Num(Number(requestedAudio));
  body["IsPlayback"] = Json::Bool(true);
  body["AutoOpenLiveStream"] = Json::Bool(true);
  body["EnableDirectPlay"] = Json::Bool(original);
  body["EnableDirectStream"] = Json::Bool(false);
  body["EnableTranscoding"] = Json::Bool(!original);
  body["AllowVideoStreamCopy"] = Json::Bool(false);
  body["AllowAudioStreamCopy"] = Json::Bool(false);
  body["MaxAudioChannels"] = Json::Num("2");
  body["MaxStreamingBitrate"] = profile["MaxStreamingBitrate"];
  Params q;
  q["UserId"] = config.userId;
  q["DeviceId"] = config.deviceId;
  Json info = Call("/Items/" + id + "/PlaybackInfo", q, &body, "POST");
  if (info["MediaSources"].array.empty())
    throw std::runtime_error(
        "Jellyfin returned no playable source. Check the user's playback permissions.");
  Json chosen = info["MediaSources"].array[0];
  std::string openedLive = chosen["LiveStreamId"].Text();
  try {
  if (chosen["RequiresOpening"].True() && openedLive.empty()) {
    if (chosen["OpenToken"].Text().empty()) throw std::runtime_error("Jellyfin could not open this live source. Check that the tuner is available.");
    Json open = body;
    open["OpenToken"] = chosen["OpenToken"];
    open["ItemId"] = Json(id); open["PlaySessionId"] = info["PlaySessionId"];
    Json result = Call("/LiveStreams/Open", Params(), &open, "POST");
    chosen = result["MediaSource"];
    openedLive = chosen["LiveStreamId"].Text();
    if (openedLive.empty()) throw std::runtime_error("Jellyfin did not open a live stream. Check the tuner and Live TV permissions.");
  }
  if(requestedAudio>=0&&!chosen["MediaStreams"].array.empty()&&!HasAudio(chosen,requestedAudio))throw std::runtime_error("Jellyfin did not expose the requested audio track.");
  int actualAudio=requestedAudio>=0?requestedAudio:(int)chosen["DefaultAudioStreamIndex"].Numeric(-1);
  source = Id(chosen["Id"].Text(source));
  std::string session = Id(info["PlaySessionId"].Text());
  if (openedLive.size() > 2048 || openedLive.find_first_of("\r\n") != std::string::npos)
    throw std::runtime_error("Jellyfin returned an invalid live stream identifier.");
  for (size_t n = 0; n < chosen["MediaStreams"].array.size(); ++n) {
    const Json& video = chosen["MediaStreams"].array[n];
    if (video["Type"].Text() != "Video") continue;
    double fps = video["AverageFrameRate"].Numeric();
    if (!(fps > 0 && fps <= 240)) fps = video["RealFrameRate"].Numeric();
    if (fps > 0 && fps <= 240) sourceFps = fps;
    break;
  }
  q.clear();
  q["MediaSourceId"] = source;
  q["DeviceId"] = config.deviceId;
  q["PlaySessionId"] = session;
  q["jf360_session"] = session;
  q["jf360_kind"] = audio ? "audio" : "video";
  if(actualAudio>=0)q["AudioStreamIndex"]=Number(actualAudio);
  if (!openedLive.empty()) q["LiveStreamId"] = openedLive;
  if (live) q["jf360_live"] = "1";
  std::string stream;
  if (original) {
    q["Static"] = "true";
    stream = With(config.server + std::string(audio ? "/Audio/" : "/Videos/") + id + "/stream", q);
  } else {
    std::string upstream = chosen["TranscodingUrl"].Text();
    if (upstream.empty())
      throw std::runtime_error(
          "Jellyfin did not provide a compatible stream. Check transcoding permissions.");
    if (upstream.compare(0, 2, "//") == 0)
      throw std::runtime_error("Jellyfin returned an invalid stream address.");
    if (upstream.find("://") != std::string::npos && !SameServer(config.server, upstream))
      throw std::runtime_error("Jellyfin returned a stream on another server.");
    q["StartTimeTicks"] = Number(start);
    q["CopyTimestamps"] = "false";
    q["SubtitleStreamIndex"] = Number(sub);
    q["AudioCodec"] = audio ? "mp3" : "aac";
    q["AudioBitRate"] = "192000";
    q["MaxAudioChannels"] = "2";
    q["TranscodingMaxAudioChannels"] = "2";
    q["AllowAudioStreamCopy"] = "false";
    q["AudioChannels"] = "2";
    q["AudioSampleRate"] = "48000";
    q["EnableAutoStreamCopy"] = "false";
    q["Context"] = "Streaming";
    if (live) { q["StartTimeTicks"] = "0"; q["ReadAtNativeFramerate"] = "true"; }
    if (!audio) {
      q["VideoCodec"] = "h264";
      q["VideoBitRate"] = Number(bitrate);
      q["MaxWidth"] = Number(width);
      q["MaxHeight"] = Number(height);
      // Preserve source cadence; do not impose a 30 FPS ceiling.
      q["Profile"] = "baseline";
      q["Level"] = preset->level;
      q["AllowVideoStreamCopy"] = "false";
    }
    if (sub >= 0)
      q["SubtitleMethod"] = "Encode";
    // Explicit progressive endpoint: the native player is not a browser HLS player.
    stream = With(config.server + std::string(audio ? "/Audio/" : "/Videos/") + id +
                      std::string(audio ? "/stream.mp3" : "/stream.ts"),
                  q);
  }
  if (sessions.size() >= 32)
    sessions.erase(sessions.begin());
  Session s;s.audioIndex=actualAudio;s.subtitleIndex=sub;
  s.item = id;
  s.source = source;
  s.playSession = session;
  s.method = original ? "DirectPlay" : "Transcode";
  s.type = item["Type"].Text();
  s.liveStream = openedLive;
  s.base = original ? 0 : start;
  sessions[session] = s;
  return "<playback version=\"2\">" + Tag("url", stream) + Tag("session", session) +
         Tag("method", s.method) + Tag("sourcefps", Decimal(sourceFps)) + Tag("videobitrate",Number(audio?0:bitrate)) +
         Tag("audioindex",Number(actualAudio)) + ChapterXml(item,chosen) + TrackXml(chosen) + "</playback>";
  } catch (...) {
    // AutoOpenLiveStream already acquired a tuner, even if URL/profile validation failed.
    if (!openedLive.empty()) { Session failed; failed.liveStream = openedLive; failed.playSession = info["PlaySessionId"].Text(); failed.method = "Transcode"; try { Release(failed); } catch (...) {} }
    throw;
  }
}

std::string DirectClient::PrepareNext(const std::string& route) {
  const std::string id=Id(DirectQuery(route,"id"));
  std::vector<MediaSegment> markers;
  const std::string details=Details(id,false,&markers);
  const double duration=Item(id)["RunTimeTicks"].Numeric()/10000000.0;
  const double start=AfterSkippedOpening(markers,0,duration,DirectQuery(route,"skipintro")=="true",
                                       DirectQuery(route,"skiprecap")=="true");
  std::string playback=Prepare("/v1/prepare.xml?id="+DirectEncode(id)+"&quality="+
      DirectEncode(DirectQuery(route,"quality"))+"&bitrate="+DirectEncode(DirectQuery(route,"bitrate"))+
      "&start="+Number(start*10000000.0)+"&subtitle=-1&audio=-1",false);
  return "<next>"+Tag("start",Decimal(start))+details+playback+"</next>";
}
bool DirectClient::AcceptPrepared(DirectClient& from) {
  if(config.server!=from.config.server||config.userId!=from.config.userId||
     config.token!=from.config.token||config.deviceId!=from.config.deviceId)return false;
  for(std::map<std::string,Session>::const_iterator i=from.sessions.begin();i!=from.sessions.end();++i)
    if(i->second.started||i->second.type!="Episode"||sessions.count(i->first)||sessions.size()>=32)return false;
  for(std::map<std::string,Session>::const_iterator i=from.sessions.begin();i!=from.sessions.end();++i){
    sessions[i->first]=i->second;
    std::map<std::string,Json>::const_iterator item=from.itemCache.find(i->second.item);
    if(item!=from.itemCache.end())itemCache[item->first]=item->second;
  }
  from.sessions.clear();return true;
}
void DirectClient::DiscardPrepared(const std::string& session) {
  for(std::map<std::string,Session>::iterator i=sessions.begin();i!=sessions.end();){
    std::map<std::string,Session>::iterator current=i++;
    if(current->second.started||(!session.empty()&&current->first!=session))continue;
    Release(current->second);sessions.erase(current);
  }
}
void DirectClient::DiscardEncoding(const std::string& session) {
  Session s;s.playSession=Id(session);s.method="Transcode";Release(s);
}
std::string DirectClient::LiveChannels(const std::string& route) {
  int start = atoi(DirectQuery(route, "start").c_str());
  if (start < 0 || start > 1000000) throw std::runtime_error("Invalid channel page.");
  Params q;q["UserId"]=config.userId;q["StartIndex"]=Number(start);q["Limit"]="500";q["SortBy"]="ChannelNumber,SortName";q["SortOrder"]="Ascending";q["Type"]="TV";q["AddCurrentProgram"]="false";q["EnableImages"]="false";q["EnableUserData"]="false";
  if(DirectQuery(route,"favorites")=="true")q["IsFavorite"]="true";
  Json data=Call("/LiveTv/Channels",q);data["Consumed"]=Json::Num(Number(Items(data).size()));
  const std::vector<Json>& channels = Items(data);
  int consumed = (int)data["Consumed"].Numeric();
  std::string out = "<channels next=\"" + (consumed > 0 && start + consumed < data["TotalRecordCount"].Numeric() ? Number(start + consumed) : "") + "\">";
  for (size_t n = 0; n < channels.size(); ++n)
    if (channels[n]["Type"].Text() == "TvChannel") out += Tag("id", Id(channels[n]["Id"].Text()));
  return out + "</channels>";
}

void DirectClient::Release(Session& session) {
  if (!session.liveStream.empty()) {
    Params q; q["LiveStreamId"] = session.liveStream;
    Call("/LiveStreams/Close", q, NULL, "POST");
    session.liveStream.clear();
  }
  if (session.method == "Transcode" && !session.playSession.empty()) {
    Params q; q["DeviceId"] = config.deviceId; q["PlaySessionId"] = session.playSession;
    try { Call("/Videos/ActiveEncodings", q, NULL, "DELETE"); } catch (const std::exception&) {}
  }
}
void DirectClient::ReleaseLiveSessions(const std::string& session) {
  for (std::map<std::string, Session>::iterator i = sessions.begin(); i != sessions.end();) {
    std::map<std::string, Session>::iterator current = i++;
    Session& s = current->second;
    if ((s.type != "TvChannel" && s.liveStream.empty()) || (!session.empty() && current->first != session)) continue;
    Json body(Json::Object); body["ItemId"] = Json(s.item); body["MediaSourceId"] = Json(s.source);
    body["PlaySessionId"] = Json(s.playSession); body["LiveStreamId"] = Json(s.liveStream);
    body["PositionTicks"] = Json::Num("0");
    try { Call("/Sessions/Playing/Stopped", Params(), &body, "POST"); } catch (const std::exception&) {}
    Release(s);
    sessions.erase(current);
  }
}

std::string DirectClient::Queue(const std::string &route) {
  Json selected = Item(Id(DirectQuery(route, "id")));
  if(selected["Type"].Text()=="AudioBook"||audiobookIds.count(selected["Id"].Text()))return "<queue version=\"1\" title=\""+Xml(selected["Name"].Text("Audiobook"))+"\" offset=\"0\" total=\"1\" next=\"\"><track id=\""+Id(selected["Id"].Text())+"\" index=\"0\">"+Tag("title",selected["Name"].Text())+Tag("artist",Join(selected["Artists"]," / "))+"</track></queue>";
  std::string context = DirectQuery(route, "context"), kind, parent;
  int ignored, start = atoi(DirectQuery(route, "start").c_str());
  if (start < 0 || start > 1000000)
    throw std::runtime_error("Invalid music queue page.");
  if (context.compare(0, 11, "jellyfin://") == 0)
    SplitPath(context, kind, parent, ignored);
  bool accepted = kind == "songs" || kind == "folder" || kind == "playlist" || kind == "music" ||
                  kind == "albums" || kind == "artists";
  if (!accepted) {
    std::string type = selected["Type"].Text();
    parent = type == "Audio" ? selected["AlbumId"].Text(selected["ParentId"].Text())
                             : selected["Id"].Text();
    kind = type == "Playlist"                                             ? "playlist"
           : type == "MusicAlbum" || (type == "Audio" && !parent.empty()) ? "folder"
                                                                          : "songs";
  }
  if (kind == "music" || kind == "albums" || kind == "artists")
    kind = "songs";
  Params q;
  q["UserId"] = config.userId;
  q["StartIndex"] = Number(start);
  q["Limit"] = "500";
  q["IncludeItemTypes"] = "Audio";
  q["Recursive"] = "true";
  q["SortBy"] = "SortName";
  q["SortOrder"] = "Ascending";
  std::string title = "All songs", path = "/Users/" + Id(config.userId) + "/Items";
  if (!parent.empty()) {
    Json p = Item(Id(parent));
    title = p["Name"].Text("Music");
    if (p["Type"].Text() == "MusicArtist")
      q["ArtistIds"] = Id(parent);
    else
      q["ParentId"] = Id(parent);
    if (p["Type"].Text() == "MusicAlbum") {
      q["Recursive"] = "false";
      q["SortBy"] = "ParentIndexNumber,IndexNumber,SortName";
    }
    if (kind == "playlist" || p["Type"].Text() == "Playlist") {
      path = "/Playlists/" + Id(parent) + "/Items";
      q.erase("SortBy");
    }
  }
  Json data = Call(path, q);
  const std::vector<Json> &values = Items(data);
  int total = (int)data["TotalRecordCount"].Numeric(start + values.size());
  std::string next =
      !values.empty() && start + (int)values.size() < total ? Number(start + values.size()) : "";
  std::string out = "<queue version=\"1\" title=\"" + Xml(title) + "\" offset=\"" + Number(start) +
                    "\" total=\"" + Number(total) + "\" next=\"" + next + "\">";
  for (size_t i = 0; i < values.size(); ++i)
    if (values[i]["Type"].Text() == "Audio")
      out += "<track id=\"" + Id(values[i]["Id"].Text()) + "\" index=\"" + Number(start + i) +
             "\">" + Tag("title", values[i]["Name"].Text().substr(0, 256)) +
             Tag("artist", Join(values[i]["Artists"], " / ").substr(0, 192)) + "</track>";
  return out + "</queue>";
}
std::string DirectClient::Captions(const std::string &route) {
  std::string id = Id(DirectQuery(route, "id"));
  int index = atoi(DirectQuery(route, "index").c_str());
  Json item = Item(id);
  const std::vector<Json> &sources = item["MediaSources"].array;
  if (sources.empty() || index < 0 || index > 1024)
    throw std::runtime_error("Invalid subtitle track.");
  bool text = false;
  for (size_t i = 0; i < sources[0]["MediaStreams"].array.size(); ++i) {
    const Json &s = sources[0]["MediaStreams"].array[i];
    if (s["Type"].Text() == "Subtitle" && (int)s["Index"].Numeric(-1) == index)
      text = TextTrack(s);
  }
  if (!text)
    throw std::runtime_error("This subtitle track requires server rendering.");
  Params headers;
  headers["Authorization"] = DirectAuthorization(config);
  DirectResponse r =
      transport.Send("GET",
                     config.server + "/Videos/" + id + "/" + Id(sources[0]["Id"].Text()) +
                         "/Subtitles/" + Number(index) + "/0/Stream.srt",
                     headers, "", 2 * 1024 * 1024);
  if (r.status != 200)
    throw std::runtime_error("Jellyfin could not load this subtitle track.");
  std::istringstream input(r.body);
  std::string line, out = "<captions version=\"1\">";
  unsigned cues = 0;
  while (std::getline(input, line)) {
    size_t arrow = line.find("-->");
    if (arrow == std::string::npos)
      continue;
    double begin = CueTime(line.substr(0, arrow)), end = CueTime(line.substr(arrow + 3));
    std::string text;
    unsigned lines = 0;
    while (std::getline(input, line)) {
      if (!line.empty() && line[line.size() - 1] == '\r')
        line.resize(line.size() - 1);
      if (line.empty())
        break;
      if (lines++ < 3) {
        if (!text.empty())
          text += '\n';
        text += Plain(line).substr(0, 600);
      }
    }
    if (begin < 0 || end <= begin)
      continue;
    if (++cues > 10000)
      throw std::runtime_error("This subtitle track is too large.");
    out += "<cue start=\"" + Decimal(begin) + "\" end=\"" + Decimal(end) + "\">" + Xml(text) +
           "</cue>";
    if (out.size() > 1536 * 1024)
      throw std::runtime_error("This subtitle track is too large.");
  }
  return out + "</captions>";
}
std::string DirectClient::Event(const std::string &route) {
  std::string id = DirectQuery(route, "session"), state = DirectQuery(route, "state");
  std::map<std::string, Session>::iterator found = sessions.find(id);
  if (found == sessions.end())
    return "<ok/>";
  Session &s = found->second;
  double seconds = std::strtod(DirectQuery(route, "seconds").c_str(), NULL);
  if (!(seconds >= 0) || seconds > 604800)
    seconds = 0;
  double ticks = s.base + seconds * 10000000.0;
  Json body(Json::Object);
  body["ItemId"] = Json(s.item);
  body["MediaSourceId"] = Json(s.source);
  body["PlaySessionId"] = Json(s.playSession);
  body["PositionTicks"] = Json::Num(Number(ticks));
  body["IsPaused"] = Json::Bool(DirectQuery(route, "paused") == "1");
  body["CanSeek"] = Json::Bool(s.type != "TvChannel");
  body["PlayMethod"] = Json(s.method);if(s.audioIndex>=0)body["AudioStreamIndex"]=Json::Num(Number(s.audioIndex));body["SubtitleStreamIndex"]=Json::Num(Number(s.subtitleIndex));
  if (!s.liveStream.empty()) body["LiveStreamId"] = Json(s.liveStream);
  if (state != "start" && state != "progress" && state != "stop")
    throw std::runtime_error("Invalid playback event.");
  std::string path = state == "stop" ? "/Sessions/Playing/Stopped"
                     : !s.started    ? "/Sessions/Playing"
                                     : "/Sessions/Playing/Progress";
  if (state == "stop") {
    homeCache.clear();
    // Preserve ordinary movie/episode stop bookkeeping while keeping tuner
    // cleanup independent of reporting failures and additional metadata calls.
    std::map<std::string, Json>::iterator cached = itemCache.find(s.item);
    if (s.type != "TvChannel" && cached != itemCache.end()) {
      Json item = cached->second;
      item["UserData"]["PlaybackPositionTicks"] = Json::Num(Number(ticks));
      cached->second = item;
      std::string series = item["SeriesId"].Text();
      if (!series.empty()) {
        if (latestEpisodes.size() >= 256) latestEpisodes.erase(latestEpisodes.begin());
        latestEpisodes[series] = item;
      }
    }
    std::string failure;
    try { Call(path, Params(), &body, "POST"); } catch (const std::exception& e) { failure = e.what(); }
    // Tuner release must still run if the watch-state report failed.
    Release(s); sessions.erase(found);
    if (!failure.empty()) throw std::runtime_error(failure);
    return "<ok/>";
  }
  Call(path, Params(), &body, "POST");
  s.started = true;
  if (s.type == "TvChannel") return "<ok/>";
  homeCache.clear();
  Json item = Item(s.item);
  item["UserData"]["PlaybackPositionTicks"] = Json::Num(Number(ticks));
  itemCache[s.item] = item;
  std::string series = item["SeriesId"].Text();
  if (!series.empty()) {
    if (latestEpisodes.size() >= 256)
      latestEpisodes.erase(latestEpisodes.begin());
    latestEpisodes[series] = item;
  }
  return "<ok/>";
}
bool DirectClient::Request(const std::string &route, std::string &output, std::string &error,
                           long &status) {
  output.clear();
  error.clear();
  status = 200;
  try {
    if (route.compare(0, 12, "/v1/home.xml") == 0)
      output = Home();
    else if (route.compare(0, 12, "/v1/list.xml") == 0)
      output = Directory(DirectQuery(route, "path"));
    else if (route.compare(0, 15, "/v1/related.xml") == 0)
      output = Related(Id(DirectQuery(route, "id")));
    else if (route.compare(0, 15, "/v1/details.xml") == 0)
      output = Details(Id(DirectQuery(route, "id")));
    else if (route.compare(0, 15, "/v1/channel.xml") == 0)
      output = Details(Id(DirectQuery(route, "id")), true);
    else if (route.compare(0, 21, "/v1/live-channels.xml") == 0)
      output = LiveChannels(route);
    else if (route.compare(0, 18, "/v1/live-close.xml") == 0) {
      ReleaseLiveSessions(DirectQuery(route, "session")); output = "<ok/>";
    }
    else if (route.compare(0, 15, "/v1/preload.xml") == 0)
      output = PrepareNext(route);
    else if (route.compare(0, 15, "/v1/prepare.xml") == 0)
      output = Prepare(route);
    else if (route.compare(0, 19, "/v1/music-queue.xml") == 0)
      output = Queue(route);
    else if (route.compare(0, 16, "/v1/captions.xml") == 0)
      output = Captions(route);
    else if (route.compare(0, 9, "/v1/event") == 0)
      output = Event(route);
    else if (route.compare(0, 15, "/v1/session.xml") == 0)
      output = "<session>" + Tag("error", "") + "</session>";
    else if (route.compare(0, 16, "/v1/branding.xml") == 0) {
      Json info = Call("/System/Info/Public");
      std::string logo;try{Json branding=Call("/Branding/Configuration");logo=ServerLogo(config.server,branding["CustomCss"].Text());}catch(const std::exception&){}
      output = "<branding>" + Tag("server", info["ServerName"].Text("Jellyfin")) +
               Tag("backdrop", "") + Tag("logo",logo) + "</branding>";
    } else
      throw std::runtime_error("Unsupported local view request.");
    if (output.size() > 2 * 1024 * 1024)
      throw std::runtime_error("This Jellyfin response is too large.");
    return true;
  } catch (const std::exception &e) {
    error = e.what();
    output.clear();
    status = 502;
    return false;
  }
}
} // namespace JF360
