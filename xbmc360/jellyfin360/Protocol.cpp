// Jellyfin360 native client additions. GPL-2.0-or-later.
#include "Protocol.h"
#include "guilib/tinyxml/tinyxml.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sstream>
#include <cctype>

namespace JF360 {
static std::string Text(const TiXmlElement* parent, const char* name) {
  const TiXmlElement* child = parent->FirstChildElement(name);
  return child && child->GetText() ? child->GetText() : "";
}
static bool Starts(const std::string& value, const std::string& prefix) {
  return value.compare(0, prefix.size(), prefix) == 0;
}
std::string Encode(const std::string& value) {
  static const char* hex = "0123456789ABCDEF";
  std::string result;
  for (size_t i=0; i<value.size(); ++i) {
    unsigned char c = (unsigned char)value[i];
    if ((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'||c=='.'||c=='~') result += (char)c;
    else { result += '%'; result += hex[c>>4]; result += hex[c&15]; }
  }
  return result;
}
std::string Redact(const std::string& input) {
  std::string s=input;const char* keys[]={"key=","api_key=","access_token=","token=","pairing=","password=","pw="};
  for(int k=0;k<7;k++){size_t pos=0;for(;;){std::string lower=s;for(size_t n=0;n<lower.size();n++)lower[n]=(char)std::tolower((unsigned char)lower[n]);pos=lower.find(keys[k],pos);if(pos==std::string::npos)break;size_t at=pos+std::strlen(keys[k]);char quote=at<s.size()&&(s[at]=='\"'||s[at]=='\'')?s[at++]:0;size_t end=quote?s.find(quote,at):s.find_first_of("& \r\n\t\"'<>|",at);if(end==std::string::npos)end=s.size();s.replace(at,end-at,"[redacted]");pos=at+10;}}
  return s;
}
static int Hex(char c) {
  if (c>='0'&&c<='9') return c-'0';
  if (c>='a'&&c<='f') return c-'a'+10;
  if (c>='A'&&c<='F') return c-'A'+10;
  return -1;
}
static std::string Decode(const std::string& s) {
  std::string out;
  for (size_t i=0;i<s.size();++i) {
    if (s[i]=='%'&&i+2<s.size()&&Hex(s[i+1])>=0&&Hex(s[i+2])>=0) {
      out+=(char)((Hex(s[i+1])<<4)|Hex(s[i+2]));i+=2;
    } else out += s[i]=='+' ? ' ' : s[i];
  }
  return out;
}
std::string Query(const std::string& url, const std::string& name) {
  size_t begin=url.find('?');
  if (begin==std::string::npos) return "";
  ++begin;
  while (begin<url.size()) {
    size_t end=url.find('&',begin);
    if (end==std::string::npos) end=url.size();
    size_t eq=url.find('=',begin);
    if (eq<end&&Decode(url.substr(begin,eq-begin))==name) return Decode(url.substr(eq+1,end-eq-1));
    begin=end+1;
  }
  return "";
}
bool ParseConfig(const std::string& xml, Config& result, std::string& error) {
  if (xml.size()>16384 || xml.find("<!DOCTYPE")!=std::string::npos || xml.find("<!ENTITY")!=std::string::npos) {
    error="Invalid or oversized connection configuration"; return false;
  }
  TiXmlDocument doc;doc.Parse(xml.c_str());
  const TiXmlElement* root=doc.RootElement();
  if (doc.Error()||!root||std::strcmp(root->Value(),"jellyfin360")) { error="Invalid jellyfin360.xml";return false; }
  Config value;value.server=Text(root,"server");value.token=Text(root,"token");
  value.username=Text(root,"username");value.userId=Text(root,"userId");value.deviceId=Text(root,"deviceId");
  if(Text(root,"mode")!="direct"){error="Sign in directly to Jellyfin. Bridge pairing cannot be reused.";return false;}
  try{value.server=NormalizeServer(value.server);DirectAuthorization(value);}catch(const std::exception& e){error=e.what();return false;}
  if(value.token.empty()||value.userId.empty()||value.userId.size()>256||value.userId.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-")!=std::string::npos){error="Sign in to Jellyfin.";return false;}
  result=value;return true;
}
bool ParseDirectory(const std::string& xml, const Config& config,
                    std::vector<Item>& items, std::string& error) {
  if (xml.size()>2*1024*1024||xml.find("<!DOCTYPE")!=std::string::npos||xml.find("<!ENTITY")!=std::string::npos) {
    error="Oversized or invalid directory response";return false;
  }
  TiXmlDocument doc;doc.Parse(xml.c_str());
  const TiXmlElement* root=doc.RootElement();
  if (doc.Error()||!root||std::strcmp(root->Value(),"directory")) {error="Invalid library metadata";return false;}
  if (!root->Attribute("version")||std::strcmp(root->Attribute("version"),"1")) {error="Unsupported local directory version";return false;}
  std::vector<Item> parsed;
  for (const TiXmlElement* e=root->FirstChildElement("item");e;e=e->NextSiblingElement("item")) {
    if (parsed.size()>=200) {error="Too many directory items";return false;}
    Item i;i.label=Text(e,"label");i.path=Text(e,"path");i.thumb=Text(e,"thumb");i.plot=Text(e,"plot");
    i.title=Text(e,"title");i.runtime=Text(e,"runtime");i.id=Text(e,"id");i.type=Text(e,"type");i.backdrop=Text(e,"backdrop");i.logo=Text(e,"logo");
    i.artist=Text(e,"artist");i.album=Text(e,"album");
    i.seriesId=Text(e,"seriesid");i.seasonId=Text(e,"seasonid");
    i.resume=Text(e,"resume");i.rating=Text(e,"rating");i.genres=Text(e,"genres");i.credits=Text(e,"credits");i.series=Text(e,"series");i.episodeTitle=Text(e,"episodetitle");
    i.folder=e->Attribute("folder")&&std::strcmp(e->Attribute("folder"),"true")==0;
    i.year=std::atoi(Text(e,"year").c_str());i.season=std::atoi(Text(e,"season").c_str());
    i.episode=std::atoi(Text(e,"episode").c_str());i.playcount=std::atoi(Text(e,"playcount").c_str());
    if (i.label.empty()||i.path.empty()||i.path.size()>4096||i.label.size()>4096) {error="A directory item is incomplete";return false;}
    if (!(i.folder?Starts(i.path,"jellyfin://"):SameServer(config.server,i.path)&&IsMediaPath(i.path))) {error="Item URL is outside the Jellyfin server";return false;}
    if (!i.thumb.empty()&&!SameServer(config.server,i.thumb)) {error="Image URL is outside the Jellyfin server";return false;}
    if (!i.logo.empty()&&!SameServer(config.server,i.logo)) {error="Logo URL is outside the Jellyfin server";return false;}
    if (!i.backdrop.empty()&&!SameServer(config.server,i.backdrop)) {error="Backdrop URL is outside the Jellyfin server";return false;}
    parsed.push_back(i);
  }
  items.swap(parsed);return true;
}
std::string ListingUrl(const Config& config, const std::string& path) {
  return config.server+"/v1/list.xml?path="+Encode(path);
}
std::string EventUrl(const Config& config, const std::string& session,
                     const std::string& state, double seconds, bool paused) {
  if (seconds<0||seconds!=seconds||seconds>604800) seconds=0;
  std::ostringstream number;number.setf(std::ios::fixed);number.precision(3);number<<seconds;
  return config.server+"/v1/event?session="+Encode(session)+
    "&state="+Encode(state)+"&seconds="+number.str()+"&paused="+(paused?"1":"0");
}
}
