// Host harness for the production direct client. No Xbox rendering is emulated.
#include "jellyfin360/DirectClient.h"
#include "jellyfin360/Protocol.h"
#include <curl/curl.h>
#include <iostream>
#include <pthread.h>
#include <unistd.h>
#include <sys/time.h>

#include "HostAdapters.h"
#include "jellyfin360/DirectNative.h"
HostCurlPool g_curlSessionPool;
JF360::Config hostConnection;
namespace JF360 {
void CaptureLog(int, const char*) {}
bool Connection(Config &c) {
  c = hostConnection;
  return !c.token.empty();
}
} // namespace JF360
extern "C" int xbmc_curl_sockopt_cb(void *, curl_socket_t, curlsocktype) { return CURL_SOCKOPT_OK; }
JF360::DirectResponse HostFetch(const std::string &);
struct CaptionProbe{JF360::DirectResponse result;};
void* CaptionFetch(void* data){CaptionProbe* probe=(CaptionProbe*)data;probe->result=HostFetch(hostConnection.server+"/v1/captions.xml?id=movie&index=2");return NULL;}
void* NextFetch(void* data){CaptionProbe* probe=(CaptionProbe*)data;probe->result=HostFetch(hostConnection.server+"/v1/preload.xml?id=e2&quality=480p");return NULL;}
double Millis(){timeval t;gettimeofday(&t,NULL);return t.tv_sec*1000.0+t.tv_usec/1000.0;}
int main() {
  curl_global_init(CURL_GLOBAL_DEFAULT);

  std::string line;
  while (std::getline(std::cin, line)) {
    JF360::Json out(JF360::Json::Object);
    try {
      JF360::Json command = JF360::Json::Parse(line);
      std::string op = command["op"].Text();
      if (op == "login") {
        JF360::DirectConfig c;
        std::string loginError;
        if (!JF360::DirectLogin(command["server"].Text(), command["user"].Text(),
                                command["password"].Text(), "host-fixture-device", c, loginError))
          throw std::runtime_error(loginError);
        static_cast<JF360::DirectConfig &>(hostConnection) = c;
        out["userId"] = JF360::Json(c.userId);
        out["server"] = JF360::Json(c.server);
        out["ok"] = JF360::Json::Bool(true);
      } else if(op=="discard-preload"){
        JF360::DiscardNextPreparation(hostConnection,command["session"].Text());
        out["ok"]=JF360::Json::Bool(true);
      } else if(op=="concurrent-preload"){
        CaptionProbe next;pthread_t worker;pthread_create(&worker,NULL,NextFetch,&next);usleep(150000);double at=Millis();
        JF360::DirectResponse control=HostFetch(hostConnection.server+"/v1/prepare.xml?id=movie&quality=480p&start=0&subtitle=-1");
        char elapsed[40];sprintf(elapsed,"%.0f",Millis()-at);out["control_ms"]=JF360::Json::Num(elapsed);
        pthread_join(worker,NULL);out["ok"]=JF360::Json::Bool(control.status==200);out["preload_ok"]=JF360::Json::Bool(next.result.status==200);
      } else if(op=="concurrent-captions"){
        CaptionProbe captions;pthread_t worker;pthread_create(&worker,NULL,CaptionFetch,&captions);usleep(150000);double at=Millis();
        JF360::DirectResponse control=HostFetch(hostConnection.server+"/v1/prepare.xml?id=movie&quality=480p&start=0&subtitle=-1");
        out["control_ms"]=JF360::Json::Num(JF360::Json::Num("0").value);char elapsed[40];sprintf(elapsed,"%.0f",Millis()-at);out["control_ms"]=JF360::Json::Num(elapsed);
        pthread_join(worker,NULL);out["ok"]=JF360::Json::Bool(control.status==200);out["captions_ok"]=JF360::Json::Bool(captions.result.status==200);
      } else if (op == "parse") {
        out["result"] = JF360::Json::Parse(command["text"].Text());
        out["ok"] = JF360::Json::Bool(true);
      } else if (op == "authorization") {
        out["value"] = JF360::Json(JF360::MediaAuthorization(command["url"].Text()));
        out["ok"] = JF360::Json::Bool(true);
      } else if (op == "config") {
        JF360::Config c;
        std::string e;
        bool ok = JF360::ParseConfig(command["xml"].Text(), c, e);
        out["ok"] = JF360::Json::Bool(ok);
        out["error"] = JF360::Json(e);
      } else if (op == "directory") {
        JF360::Config c;
        static_cast<JF360::DirectConfig &>(c) = hostConnection;
        std::vector<JF360::Item> items;
        std::string error;
        bool ok = JF360::ParseDirectory(command["xml"].Text(), c, items, error);
        out["ok"] = JF360::Json::Bool(ok);
        out["count"] = JF360::Json::Num(JF360::Json::Num("0").value);
        out["error"] = JF360::Json(error);
      } else {
        std::string response, error;
        long status;
        JF360::DirectResponse result = HostFetch(hostConnection.server + command["route"].Text());
        response = result.body;
        error = result.error;
        status = result.status;
        bool ok = status == 200 && error.empty();
        out["ok"] = JF360::Json::Bool(ok);
        out["response"] = JF360::Json(response);
        out["error"] = JF360::Json(error);
      }
    } catch (const std::exception &e) {
      out["ok"] = JF360::Json::Bool(false);
      out["error"] = JF360::Json(e.what());
    }
    std::cout << out.Dump() << std::endl;
  }
  curl_global_cleanup();
  return 0;
}
