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
#define CURL_HANDLE CURL
#endif
#include "UpdateHttp.h"
#include "Version.h"
#include <cstring>
#include <cstdlib>
#include <sstream>
#include <stdexcept>
namespace JF360 { namespace Update {
namespace {
void Need(bool b,const char* text){if(!b)throw std::runtime_error(text);}
struct TransferState {
 std::string* text;FILE* file;Hash* hash;Progress* progress;std::string location,error;unsigned limit,written,redirectBytes;long status;
 TransferState():text(NULL),file(NULL),hash(NULL),progress(NULL),limit(0),written(0),redirectBytes(0),status(0){}
};
size_t Receive(char* p,size_t a,size_t b,void* user){TransferState* s=(TransferState*)user;if(a&&b>((size_t)-1)/a)return 0;size_t n=a*b;
 if(s->status!=200){if(n>65536-s->redirectBytes)return 0;s->redirectBytes+=(unsigned)n;return n;}
 if(n>s->limit-s->written){s->error="Update download exceeds its declared size.";return 0;}
 if(s->file&&std::fwrite(p,1,n,s->file)!=n){s->error="Not enough writable storage for the update.";return 0;}
 if(s->hash){try{s->hash->Add(p,n);}catch(const std::exception&){s->error="Download checksum calculation failed.";return 0;}}if(s->text)s->text->append(p,n);s->written+=(unsigned)n;return n;
}
size_t Header(char* p,size_t a,size_t b,void* user){TransferState* s=(TransferState*)user;if(a&&b>((size_t)-1)/a)return 0;size_t n=a*b;if(n>16384)return 0;std::string line(p,n);if(line.compare(0,5,"HTTP/")==0){size_t space=line.find(' ');s->status=space==std::string::npos?0:std::strtol(line.c_str()+space+1,NULL,10);s->location.clear();}
 else if(Lower(line.substr(0,9))=="location:"){size_t start=line.find_first_not_of(" \t",9),end=line.find_last_not_of("\r\n \t");if(start!=std::string::npos&&end>=start)s->location=line.substr(start,end-start+1);}
 return n;
}
int Tick(void* user,double total,double now,double,double){TransferState* s=(TransferState*)user;unsigned size=total>0&&total<=s->limit?(unsigned)total:s->limit;unsigned done=now>0&&now<=s->limit?(unsigned)now:s->written;return s->progress->Report(s->file?"Downloading update":"Contacting GitHub",done,size)?0:1;}
struct Easy {CURL_HANDLE* h;curl_slist* headers;Easy():h(NULL),headers(NULL){}
 ~Easy(){if(h)curl_easy_cleanup(h);if(headers)curl_slist_free_all(headers);}
};
}
bool AllowedRedirect(const std::string& url){if(AllowedApi(url)||AllowedDownload(url))return true;const std::string https="https://";if(url.compare(0,https.size(),https))return false;size_t slash=url.find('/',https.size());if(slash==std::string::npos||url.find_first_of("\\\r\n\t #")!=std::string::npos)return false;std::string host=Lower(url.substr(https.size(),slash-https.size()));if(host!="release-assets.githubusercontent.com"&&host!="objects.githubusercontent.com")return false;const std::string prefix="/github-production-release-asset";return url.compare(slash,prefix.size(),prefix)==0;}
void Http::Transfer(const std::string& first,unsigned limit,std::string* text,FILE* file,Hash* hash){Need(AllowedApi(first)||AllowedDownload(first),"Unexpected GitHub update address.");std::string url=first;
 for(int redirects=0;redirects<=5;++redirects){Need(AllowedRedirect(url),"GitHub redirected the update to an unsupported address.");Easy easy;
#ifdef _XBOX
  easy.h=g_curlSessionPool.CreateIndependent();
#else
  easy.h=curl_easy_init();
#endif
  Need(easy.h!=NULL,"Could not allocate an update network request.");TransferState state;state.limit=limit;state.text=text;state.file=file;state.hash=hash;state.progress=&progress;
  easy.headers=curl_slist_append(easy.headers,AllowedApi(first)?"Accept: application/vnd.github+json":"Accept: application/octet-stream");easy.headers=curl_slist_append(easy.headers,"X-GitHub-Api-Version: 2026-03-10");
  std::string target=url;
#if defined(JF360_UPDATE_TEST_HTTP) && !defined(_XBOX)
  // Host test adapter changes only the connection destination, after URL checks.
  const char* fixture=std::getenv("JF360_TEST_ENDPOINT");if(fixture){size_t slash=target.find('/',8);target=std::string(fixture)+target.substr(slash);}
#endif
  curl_easy_setopt(easy.h,CURLOPT_URL,target.c_str());curl_easy_setopt(easy.h,CURLOPT_PROTOCOLS,(long)CURLPROTO_HTTPS);
#if defined(JF360_UPDATE_TEST_HTTP) && !defined(_XBOX)
  if(fixture)curl_easy_setopt(easy.h,CURLOPT_PROTOCOLS,(long)(CURLPROTO_HTTP|CURLPROTO_HTTPS));
#endif
  curl_easy_setopt(easy.h,CURLOPT_HTTPHEADER,easy.headers);curl_easy_setopt(easy.h,CURLOPT_USERAGENT,"Unofficial-JFin-360/" JF360_VERSION);
  curl_easy_setopt(easy.h,CURLOPT_FOLLOWLOCATION,0L);curl_easy_setopt(easy.h,CURLOPT_NOSIGNAL,1L);curl_easy_setopt(easy.h,CURLOPT_SSL_VERIFYPEER,1L);curl_easy_setopt(easy.h,CURLOPT_SSL_VERIFYHOST,2L);
#ifdef _XBOX
  curl_easy_setopt(easy.h,CURLOPT_CAINFO,"D:\\cacert.pem");curl_easy_setopt(easy.h,CURLOPT_SOCKOPTFUNCTION,xbmc_curl_sockopt_cb);
#endif
  curl_easy_setopt(easy.h,CURLOPT_BUFFERSIZE,65536L);curl_easy_setopt(easy.h,CURLOPT_CONNECTTIMEOUT,8L);curl_easy_setopt(easy.h,CURLOPT_TIMEOUT,file?600L:20L);curl_easy_setopt(easy.h,CURLOPT_LOW_SPEED_LIMIT,1024L);curl_easy_setopt(easy.h,CURLOPT_LOW_SPEED_TIME,30L);
  curl_easy_setopt(easy.h,CURLOPT_WRITEFUNCTION,Receive);curl_easy_setopt(easy.h,CURLOPT_WRITEDATA,&state);curl_easy_setopt(easy.h,CURLOPT_HEADERFUNCTION,Header);curl_easy_setopt(easy.h,CURLOPT_HEADERDATA,&state);
  curl_easy_setopt(easy.h,CURLOPT_NOPROGRESS,0L);curl_easy_setopt(easy.h,CURLOPT_PROGRESSFUNCTION,Tick);curl_easy_setopt(easy.h,CURLOPT_PROGRESSDATA,&state);
  char detail[CURL_ERROR_SIZE];std::memset(detail,0,sizeof(detail));curl_easy_setopt(easy.h,CURLOPT_ERRORBUFFER,detail);
  curl_easy_setopt(easy.h,CURLOPT_SSLVERSION,(long)CURL_SSLVERSION_TLSv1_2);
  CURLcode result=curl_easy_perform(easy.h);long code=0;curl_easy_getinfo(easy.h,CURLINFO_RESPONSE_CODE,&code);
  if(result!=CURLE_OK){if(!state.error.empty())throw std::runtime_error(state.error);if(result==CURLE_ABORTED_BY_CALLBACK)throw std::runtime_error("Update cancelled.");throw std::runtime_error(std::string("GitHub connection failed: ")+curl_easy_strerror(result)+(detail[0]?std::string(". ")+detail:std::string("")));}
  if(code==301||code==302||code==303||code==307||code==308){Need(!state.location.empty()&&redirects<5,"Too many GitHub download redirects.");if(state.location[0]=='/'){size_t slash=url.find('/',8);state.location=url.substr(0,slash)+state.location;}url=state.location;continue;}
  Need(code!=403&&code!=429,"GitHub temporarily limited update checks. Try again later.");Need(code==200,"GitHub did not return a downloadable update.");return;
 }
 throw std::runtime_error("Too many GitHub download redirects.");
}
std::string Http::Catalog(unsigned page){Need(page>0&&page<=10,"Too many release pages.");std::ostringstream u;u<<"https://api.github.com/repos/"<<REPOSITORY<<"/releases?per_page=100&page="<<page;std::string text;Transfer(u.str(),MAX_MANIFEST,&text,NULL);return text;}
std::string Http::Metadata(const Asset& a){Need(a.size>0&&a.size<=MAX_MANIFEST&&ValidHash(a.sha256)&&AllowedDownload(a.url),"Invalid update manifest asset.");std::string text;Transfer(a.url,a.size,&text,NULL);Hash h;h.Add(text.data(),text.size());Need(text.size()==a.size&&h.Finish()==a.sha256,"Downloaded update manifest failed checksum verification.");return text;}
void Http::Download(const Asset& a){Need(a.size>0&&a.size<=MAX_PACKAGE&&ValidHash(a.sha256)&&AllowedDownload(a.url),"Invalid Xbox update package asset.");const std::string temp="jf360-update/package.part",final="jf360-update/package.zip";store.Parents(temp);std::vector<char> buffer(65536);FILE* out=std::fopen(store.Full(temp).c_str(),"wb");Need(out!=NULL,"Cannot write the update download.");try{Need(std::setvbuf(out,&buffer[0],_IOFBF,buffer.size())==0,"Could not buffer the update download.");Hash hash;Transfer(a.url,a.size,NULL,out,&hash);Need(std::fflush(out)==0,"Could not finish the update download.");int closed=std::fclose(out);out=NULL;Need(closed==0,"Could not close the update download.");Need(store.Size(temp)==a.size&&hash.Finish()==a.sha256,"Downloaded update package failed checksum verification.");store.Remove(final);store.Rename(temp,final);}catch(...){if(out)std::fclose(out);try{store.Remove(temp);}catch(const std::exception&){}throw;}}
} }
