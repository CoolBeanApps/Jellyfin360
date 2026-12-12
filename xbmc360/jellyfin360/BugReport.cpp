// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#ifdef _XBOX
#include <xtl.h>
#include <winsockx.h>
#define CURL CURL_HANDLE
#include <curl/curl.h>
#undef CURL
#include "filesystem/CurlSessionPool.h"
extern "C" int xbmc_curl_sockopt_cb(void*,curl_socket_t,curlsocktype);
#else
#include <curl/curl.h>
typedef CURL CURL_HANDLE;
#endif
#include "BugReport.h"
#include "DirectClient.h"
#include "Version.h"
#include "vendor/qrcodegen.h"
#include <cstdio>
#include <cstring>
#include <zlib.h>

namespace JF360 { namespace BugReport {
namespace {

const char REPORT_HOST[] = "https://coolbeanapps.lol";
const char REPORT_API[] = "/api/bug-reports/";
const char APPLICATION[] = "Jellyfin360";
const char HEX[] = "0123456789abcdef";
const unsigned MAX_RESPONSE = 8192;
const unsigned MAX_TXT = 65536;

bool ValidReport(const Report& report) {
  if (report.id.size() != 32 || report.id.find_first_not_of(HEX) != std::string::npos ||
      report.date.size() != 10 || report.date[4] != '-' || report.date[7] != '-') return false;
  for (size_t i = 0; i < report.date.size(); ++i)
    if (i != 4 && i != 7 && (report.date[i] < '0' || report.date[i] > '9')) return false;
  return true;
}

std::string MetadataQuery(const Report& report) {
  return std::string("?application=") + APPLICATION + "&version=" + DirectEncode(JF360_VERSION) +
         "&date=" + report.date;
}

struct Transfer {
  CURL_HANDLE* handle;
  curl_slist* headers;
  std::string body;
  volatile long* cancel;
  unsigned retryAfter;
  Transfer(CURL_HANDLE* connection, volatile long* cancellation)
    :handle(connection),headers(NULL),cancel(cancellation),retryAfter(0){}
  ~Transfer() {
    if (handle) curl_easy_cleanup(handle);
    if (headers) curl_slist_free_all(headers);
  }
  bool Header(const char* header) {
    curl_slist* next = curl_slist_append(headers,header);
    if (!next) return false;
    headers = next;
    return true;
  }
};

size_t Receive(char* data, size_t size, size_t count, void* opaque) {
  Transfer& transfer = *static_cast<Transfer*>(opaque);
  if (size && count > (MAX_RESPONSE - transfer.body.size()) / size) return 0;
  try { transfer.body.append(data,size*count); }
  catch (const std::exception&) { return 0; }
  return size*count;
}

size_t ReceiveHeader(char* data, size_t size, size_t count, void* opaque) {
  const size_t length = size*count; // libcurl calls this with size equal to one.
  const char name[] = "retry-after:";
  if (length < sizeof(name) || length > 64) return length;
  for (size_t i = 0; i < sizeof(name)-1; ++i)
    if (std::tolower((unsigned char)data[i]) != name[i]) return length;
  char value[65];
  std::memcpy(value,data+sizeof(name)-1,length-sizeof(name)+1);
  value[length-sizeof(name)+1] = '\0';
  char* end = NULL;
  const unsigned long seconds = std::strtoul(value,&end,10);
  if (end != value && seconds <= 86400 && std::strspn(end," \t\r\n")==std::strlen(end))
    static_cast<Transfer*>(opaque)->retryAfter = (unsigned)seconds;
  return length;
}

int Progress(void* opaque, double, double, double, double) {
  const Transfer& transfer = *static_cast<Transfer*>(opaque);
  return transfer.cancel && *transfer.cancel ? 1 : 0;
}

const char* ServiceError(long code) {
  switch (code) {
    case 410: return "This report link expired. Reopen Report a bug for a new link.";
    case 409: return "This report already has different information saved.";
    case 429: return "Report requests are limited. Please wait before retrying.";
    case 404: case 405: return "Bug reporting is unavailable on the website.";
    default: return "The website could not complete the report request.";
  }
}

void AppendU32(std::string& out, unsigned value) {
  for (int shift = 24; shift >= 0; shift -= 8) out += (char)(value >> shift);
}

void AppendChunk(std::string& image, const char* type, const std::string& content) {
  AppendU32(image,(unsigned)content.size());
  const size_t start = image.size();
  image.append(type,4);
  image += content;
  AppendU32(image,(unsigned)crc32(0,(const Bytef*)image.data()+start,(uInt)content.size()+4));
}
}

#ifdef _XBOX
Report NewReport() {
  Report report;
  BYTE random[16];
  if (XNetRandom(random,sizeof(random)) != 0) return report;
  SYSTEMTIME utc;
  GetSystemTime(&utc);
  char date[16];
  std::sprintf(date,"%04u-%02u-%02u",(unsigned)utc.wYear,(unsigned)utc.wMonth,(unsigned)utc.wDay);
  report.date = date;
  for (size_t i = 0; i < sizeof(random); ++i) {
    report.id += HEX[random[i] >> 4];
    report.id += HEX[random[i] & 15];
  }
  return report;
}
#endif

std::string PhoneUrl(const Report& report) {
  if (!ValidReport(report)) return "";
  return std::string(REPORT_HOST) + "/bug-report/" + MetadataQuery(report) + "&id=" + report.id;
}

Response Request(Operation operation, const Report& report, const std::string& text, volatile long* cancel) {
  Response response;
  if (!ValidReport(report) || (operation == UploadDiagnostics && (text.empty() || text.size() > MAX_TXT))) {
    response.error = "The report ID or diagnostic text is invalid.";
    return response;
  }
#ifdef _XBOX
  Transfer transfer(g_curlSessionPool.CreateIndependent(),cancel);
#else
  Transfer transfer(curl_easy_init(),cancel);
#endif
  if (!transfer.handle || !transfer.Header("Accept: application/json") ||
      !transfer.Header("Accept-Encoding: identity") ||
      (operation == UploadDiagnostics &&
       (!transfer.Header("Content-Type: text/plain; charset=utf-8") ||
        !transfer.Header("Content-Disposition: attachment; filename=\"jfin360-report.txt\"") ||
        !transfer.Header("Expect:")))) {
    response.error = "Could not start the bug report request.";
    return response;
  }
  std::string path = REPORT_API + report.id;
  if (operation == UploadDiagnostics) path += "/upload.txt" + MetadataQuery(report);
  std::string url = REPORT_HOST + path;
  long protocols = CURLPROTO_HTTPS;
#if defined(JF360_REPORT_TEST_HTTP) && !defined(_XBOX)
  const char* fixture = std::getenv("JF360_REPORT_TEST_ENDPOINT");
  if (fixture) { url = fixture + path; protocols = CURLPROTO_HTTP; }
#endif
  if (operation == UploadDiagnostics) {
    curl_easy_setopt(transfer.handle,CURLOPT_CUSTOMREQUEST,"PUT");
    curl_easy_setopt(transfer.handle,CURLOPT_POSTFIELDS,text.c_str());
    curl_easy_setopt(transfer.handle,CURLOPT_POSTFIELDSIZE,(long)text.size());
  }
  curl_easy_setopt(transfer.handle,CURLOPT_URL,url.c_str());
  curl_easy_setopt(transfer.handle,CURLOPT_HTTPHEADER,transfer.headers);
  curl_easy_setopt(transfer.handle,CURLOPT_USERAGENT,"Unofficial-JFin-360/" JF360_VERSION);
  curl_easy_setopt(transfer.handle,CURLOPT_HTTP_VERSION,(long)CURL_HTTP_VERSION_1_1);
  curl_easy_setopt(transfer.handle,CURLOPT_PROTOCOLS,protocols);
  curl_easy_setopt(transfer.handle,CURLOPT_FOLLOWLOCATION,0L);
  curl_easy_setopt(transfer.handle,CURLOPT_SSLVERSION,(long)CURL_SSLVERSION_TLSv1_2);
  curl_easy_setopt(transfer.handle,CURLOPT_SSL_VERIFYPEER,1L);
  curl_easy_setopt(transfer.handle,CURLOPT_SSL_VERIFYHOST,2L);
  curl_easy_setopt(transfer.handle,CURLOPT_NOSIGNAL,1L);
  curl_easy_setopt(transfer.handle,CURLOPT_CONNECTTIMEOUT,6L);
  curl_easy_setopt(transfer.handle,CURLOPT_TIMEOUT,12L);
  curl_easy_setopt(transfer.handle,CURLOPT_WRITEFUNCTION,Receive);
  curl_easy_setopt(transfer.handle,CURLOPT_WRITEDATA,&transfer);
  curl_easy_setopt(transfer.handle,CURLOPT_HEADERFUNCTION,ReceiveHeader);
  curl_easy_setopt(transfer.handle,CURLOPT_HEADERDATA,&transfer);
  curl_easy_setopt(transfer.handle,CURLOPT_NOPROGRESS,0L);
  curl_easy_setopt(transfer.handle,CURLOPT_PROGRESSFUNCTION,Progress);
  curl_easy_setopt(transfer.handle,CURLOPT_PROGRESSDATA,&transfer);
#ifdef _XBOX
  curl_easy_setopt(transfer.handle,CURLOPT_CAINFO,"D:\\cacert.pem");
  curl_easy_setopt(transfer.handle,CURLOPT_SOCKOPTFUNCTION,xbmc_curl_sockopt_cb);
#endif
  if (curl_easy_perform(transfer.handle) != CURLE_OK) {
    response.error = "Could not reach Cool Bean Apps. Try again.";
    return response;
  }
  curl_easy_getinfo(transfer.handle,CURLINFO_RESPONSE_CODE,&response.httpStatus);
  response.retryAfterSeconds = transfer.retryAfter;
  if (response.httpStatus != 200 && response.httpStatus != 201) {
    response.error = ServiceError(response.httpStatus);
    return response;
  }
  try {
    const Json payload = Json::Parse(transfer.body);
    if (payload["reportId"].Text() != report.id || payload["detailsSaved"].kind != Json::Boolean ||
        payload["txtSaved"].kind != Json::Boolean ||
        (operation == UploadDiagnostics && !payload["txtSaved"].True()))
      throw std::runtime_error("Invalid response fields.");
    response.detailsSaved = payload["detailsSaved"].True();
    response.txtSaved = payload["txtSaved"].True();
  }catch (const std::exception&) {
    response.error = "The website returned an invalid bug report response.";
  }
  return response;
}

std::string QrPng(const Report& report) {
  const std::string phoneUrl = PhoneUrl(report);
  if (phoneUrl.empty()) return "";
  const int maxVersion = 10;
  uint8_t code[qrcodegen_BUFFER_LEN_FOR_VERSION(maxVersion)];
  uint8_t scratch[qrcodegen_BUFFER_LEN_FOR_VERSION(maxVersion)];
  if (!qrcodegen_encodeText(phoneUrl.c_str(),scratch,code,qrcodegen_Ecc_MEDIUM,
                           1,maxVersion,qrcodegen_Mask_AUTO,true)) return "";
  const int quiet = 4;
  const int scale = 6;
  const int edge = (qrcodegen_getSize(code)+2*quiet)*scale;
  std::string rows((edge*3+1)*edge,'\xff');
  for (int y = 0; y < edge; ++y) {
    const size_t offset = (edge*3+1)*y;
    rows[offset] = 0;
    for (int x = 0; x < edge; ++x) if (qrcodegen_getModule(code,x/scale-quiet,y/scale-quiet)) {
      rows[offset+3*x+1] = rows[offset+3*x+2] = rows[offset+3*x+3] = 0;
    }
  }
  uLongf size = compressBound((uLong)rows.size());
  std::vector<unsigned char> compressed(size);
  if (compress2(&compressed[0],&size,(const Bytef*)rows.data(),(uLong)rows.size(),Z_BEST_SPEED) != Z_OK) return "";
  std::string header;
  AppendU32(header,edge);
  AppendU32(header,edge);
  header.append("\x08\x02\0\0\0",5);
  std::string image("\x89PNG\r\n\x1a\n",8);
  AppendChunk(image,"IHDR",header);
  AppendChunk(image,"IDAT",std::string((const char*)&compressed[0],size));
  AppendChunk(image,"IEND","");
  return image;
}

std::string PreviousSessionState(const char* filePath) {
  FILE* file = std::fopen(filePath,"rb");
  if (!file) return "unknown";
  char state[64] = {0};
  std::fgets(state,sizeof(state),file);
  std::fclose(file);
  if (std::strcmp(state,"State: running\n") == 0) return "unclean_exit";
  if (std::strcmp(state,"State: closed normally\n") == 0) return "closed_normally";
  return "unknown";
}

std::string SafeLogExcerpt(const char* filePath) {
  FILE* file = std::fopen(filePath,"rb");
  if (!file) return "";
  long size = std::fseek(file,0,SEEK_END) ? -1 : std::ftell(file);
  const long tail = 64*1024;
  const long start = size > tail ? size-tail : 0;
  std::string content;
  if (size >= 0 && !std::fseek(file,start,SEEK_SET)) {
    char block[4096];
    for (long remaining = size-start; remaining > 0;) {
      const size_t chunk = (size_t)(remaining > (long)sizeof(block) ? sizeof(block) : remaining);
      const size_t read = std::fread(block,1,chunk,file);
      if (!read) break;
      content.append(block,read);
      remaining -= (long)read;
    }
  }
  std::fclose(file);

  // Match complete fixed messages. Arbitrary log content never reaches the website.
  const char* events[] = {
    "Next episode reused its buffered HTTP connection",
    "Next-episode preload unavailable; normal playback remains available",
    "Episode metadata contains a recap marker",
    "Episode metadata has no recap marker",
    "Credits handoff using prepared next episode",
    "Credits handoff opening next episode on demand",
    "Video startup timed out before a frame could be drawn",
    "Video open failed; retrying once with compatibility quality",
    "Decoder stopped during startup; retrying compatibility quality once"
  };
  std::vector<std::string> matched;
  size_t at = 0;
  for (size_t end; (end=content.find('\n',at))!=std::string::npos; at=end+1) {
    const size_t message = content.find("] ",at);
    if ((at==0 && start>0) || message>=end || message-at>24) continue;
    size_t limit = end;
    if (limit > message+2 && content[limit-1]=='\r') --limit;
    for (size_t n=0; n<sizeof(events)/sizeof(events[0]); ++n)
      if (limit-message-2==std::strlen(events[n]) && content.compare(message+2,limit-message-2,events[n])==0)
        matched.push_back(events[n]);
  }
  std::string excerpt;
  for (size_t n=matched.size()>16?matched.size()-16:0; n<matched.size(); ++n)
    excerpt += matched[n] + "\n";
  return excerpt;
}

} }
