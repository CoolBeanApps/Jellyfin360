// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include <xtl.h>
#include <winsockx.h>
#define CURL CURL_HANDLE
#include <curl/curl.h>
#undef CURL
#include "DirectNative.h"
#include "Version.h"
#include "JellyfinUI.h"
#include "Protocol.h"
#include "filesystem/CurlSessionPool.h"
#include "utils/CriticalSection.h"
#include "utils/SingleLock.h"
#include <cstdio>

extern "C" int xbmc_curl_sockopt_cb(void *, curl_socket_t, curlsocktype);
namespace JF360 {
namespace {
class XboxTransport : public DirectTransport {
  struct Transfer {
    std::string text;
    size_t limit;
    volatile long *cancel;
  };
  static size_t Receive(char *data, size_t a, size_t b, void *p) {
    Transfer *t = (Transfer *)p;
    if (a && b > t->limit / a)
      return 0;
    size_t n = a * b;
    if (t->text.size() + n > t->limit)
      return 0;
    t->text.append(data, n);
    return n;
  }
  static int Progress(void *p, double, double, double, double) {
    Transfer *t = (Transfer *)p;
    return t->cancel && *t->cancel ? 1 : 0;
  }

public:
  long timeout;
  volatile long *cancel;
  XboxTransport() : timeout(40), cancel(NULL) {}
  virtual DirectResponse Send(const std::string &method, const std::string &url,
                              const std::map<std::string, std::string> &headers,
                              const std::string &body, size_t limit) {
    DirectResponse out;
    CURL_HANDLE *easy = g_curlSessionPool.CreateIndependent();
    if (!easy) {
      out.error = "Could not allocate a network request.";
      return out;
    }
    Transfer t;
    t.limit = limit;
    t.cancel = cancel;
    curl_slist *list = NULL;
    for (std::map<std::string, std::string>::const_iterator i = headers.begin(); i != headers.end();
         ++i)
      list = curl_slist_append(list, (i->first + ": " + i->second).c_str());
    curl_easy_setopt(easy, CURLOPT_URL, url.c_str());
    curl_easy_setopt(easy, CURLOPT_PROTOCOLS, (long)(CURLPROTO_HTTP | CURLPROTO_HTTPS));
    // A redirect is not followed with credentials; the user supplies the final URL.
    curl_easy_setopt(easy, CURLOPT_FOLLOWLOCATION, 0L);
    curl_easy_setopt(easy, CURLOPT_NOSIGNAL, 1L);
    curl_easy_setopt(easy, CURLOPT_SSL_VERIFYPEER, 1L);
    curl_easy_setopt(easy, CURLOPT_SSL_VERIFYHOST, 2L);
    curl_easy_setopt(easy, CURLOPT_CAINFO, "D:\\cacert.pem");
    curl_easy_setopt(easy, CURLOPT_CONNECTTIMEOUT, 8L);
    curl_easy_setopt(easy, CURLOPT_TIMEOUT, timeout);
    curl_easy_setopt(easy, CURLOPT_USERAGENT, "Unofficial-JFin-360/" JF360_VERSION);
    curl_easy_setopt(easy, CURLOPT_HTTPHEADER, list);
    curl_easy_setopt(easy, CURLOPT_WRITEFUNCTION, Receive);
    curl_easy_setopt(easy, CURLOPT_WRITEDATA, &t);
    curl_easy_setopt(easy, CURLOPT_NOPROGRESS, 0L);
    curl_easy_setopt(easy, CURLOPT_PROGRESSFUNCTION, Progress);
    curl_easy_setopt(easy, CURLOPT_PROGRESSDATA, &t);
    curl_easy_setopt(easy, CURLOPT_SOCKOPTFUNCTION, xbmc_curl_sockopt_cb);
    if (method == "POST") {
      curl_easy_setopt(easy, CURLOPT_POST, 1L);
      curl_easy_setopt(easy, CURLOPT_POSTFIELDS, body.data());
      curl_easy_setopt(easy, CURLOPT_POSTFIELDSIZE, (long)body.size());
    } else if (method != "GET")
      curl_easy_setopt(easy, CURLOPT_CUSTOMREQUEST, method.c_str());
    CURLcode result = curl_easy_perform(easy);
    curl_easy_getinfo(easy, CURLINFO_RESPONSE_CODE, &out.status);
    if (result != CURLE_OK) {
      out.error = curl_easy_strerror(result);
      if (result != CURLE_ABORTED_BY_CALLBACK) {
        char* peer = NULL;
        double tcp = 0, tls = 0, firstByte = 0, total = 0;
        curl_easy_getinfo(easy, CURLINFO_PRIMARY_IP, &peer);
        curl_easy_getinfo(easy, CURLINFO_CONNECT_TIME, &tcp);
        curl_easy_getinfo(easy, CURLINFO_APPCONNECT_TIME, &tls);
        curl_easy_getinfo(easy, CURLINFO_STARTTRANSFER_TIME, &firstByte);
        curl_easy_getinfo(easy, CURLINFO_TOTAL_TIME, &total);
        char details[240];
        std::sprintf(details, "Jellyfin transport error: curl %d, server HTTP %ld, TCP connected %s, TCP %ld ms, TLS %ld ms, first byte %ld ms, total %ld ms",
                     (int)result, out.status, peer && *peer ? "yes" : "no", (long)(tcp * 1000), (long)(tls * 1000),
                     (long)(firstByte * 1000), (long)(total * 1000));
        CaptureLog(3, details);
      }
    }
    out.body.swap(t.text);
    curl_easy_cleanup(easy);
    curl_slist_free_all(list);
    return out;
  }
};
CCriticalSection directLock;
XboxTransport transport;
DirectClient client(transport);
} // namespace
bool DirectFetch(const DirectConfig &c, const std::string &route, std::string &response,
                 std::string &error, long &status, long timeout, volatile long *cancel) {
  if(route.compare(0,15,"/v1/preload.xml")==0){
    XboxTransport background;background.timeout=timeout;background.cancel=cancel;DirectClient reader(background);
    bool ok=false;
    try {
      reader.Configure(c);ok=reader.Request(route,response,error,status);
      Config saved;
      if(ok&&(!cancel||!*cancel)&&Connection(saved)&&saved.server==c.server&&saved.userId==c.userId&&saved.token==c.token&&saved.deviceId==c.deviceId){
        CSingleLock guard(directLock);client.Configure(c);ok=client.AcceptPrepared(reader);
      }else ok=false;
    }catch(const std::exception& e){error=e.what();ok=false;}
    if(!ok){
      background.cancel=NULL;background.timeout=5;
      try{reader.DiscardPrepared();}catch(const std::exception&){}
      response.clear();status=409;
      if(error.empty())error="Next-episode preparation was cancelled.";
    }
    return ok;
  }
  if(route.compare(0,16,"/v1/captions.xml")==0){
    Config saved;if(!Connection(saved)||saved.server!=c.server||saved.userId!=c.userId||saved.token!=c.token){error="The signed-in account changed.";status=409;return false;}
    XboxTransport captions;captions.timeout=timeout;captions.cancel=cancel;DirectClient reader(captions);
    try{reader.Configure(c);return reader.Request(route,response,error,status);}catch(const std::exception& e){error=e.what();status=502;return false;}
  }
  CSingleLock guard(directLock);
  Config saved;
  if (!Connection(saved) || saved.server != c.server || saved.userId != c.userId ||
      saved.token != c.token) {
    error = "The signed-in account changed. Open the library again.";
    status = 409;
    return false;
  }
  transport.timeout = timeout;
  transport.cancel = cancel;
  try {
    client.Configure(c);
    bool ok = client.Request(route, response, error, status);
    transport.cancel = NULL;
    return ok;
  } catch (const std::exception &e) {
    error = e.what();
    status = 502;
    transport.cancel = NULL;
    return false;
  }
}
bool DirectLogin(const std::string &server, const std::string &user, const std::string &password,
                 const std::string &device, DirectConfig &result, std::string &error) {
  // Login uses an independent client: a failed account switch leaves the saved
  // account/session state intact. Configure the shared client on its next request.
  XboxTransport t;
  DirectClient login(t);
  try {
    result = login.Login(server, user, password, device);
    return true;
  } catch (const std::exception &e) {
    error = e.what();
    return false;
  }
}
void DiscardNextPreparation(const DirectConfig& c,const std::string& session) {
  if(session.empty())return;
  try {
    CSingleLock guard(directLock);
    const DirectConfig& current=client.Configuration();
    if(current.server==c.server&&current.userId==c.userId&&current.token==c.token&&current.deviceId==c.deviceId){
      transport.timeout=5;transport.cancel=NULL;client.DiscardPrepared(session);
    }else{
      XboxTransport cleanup;cleanup.timeout=5;DirectClient isolated(cleanup);isolated.Configure(c);isolated.DiscardEncoding(session);
    }
  }catch(const std::exception&){}
}
std::string MediaAuthorization(const std::string &url) {
  Config c;
  if (!Connection(c) || !SameServer(c.server, url))
    return "";
  try {
    return DirectAuthorization(c);
  } catch (const std::exception &) {
    return "";
  }
}
} // namespace JF360
