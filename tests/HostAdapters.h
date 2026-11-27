// Host-only adapters for Xbox thread locking and the Xbox curl handle factory.
// DirectNative.cpp's transport/authentication function bodies are not changed.
#pragma once
#include "jellyfin360/Protocol.h"
#include <curl/curl.h>
#include <pthread.h>
typedef void CURL_HANDLE;
class CCriticalSection {
public:
  pthread_mutex_t mutex;
  CCriticalSection() { pthread_mutex_init(&mutex, NULL); }
  ~CCriticalSection() { pthread_mutex_destroy(&mutex); }
};
class CSingleLock {
  CCriticalSection &section;

public:
  explicit CSingleLock(CCriticalSection &s) : section(s) { pthread_mutex_lock(&s.mutex); }
  ~CSingleLock() { pthread_mutex_unlock(&section.mutex); }
};
struct HostCurlPool {
  void *CreateIndependent() { return curl_easy_init(); }
};
extern HostCurlPool g_curlSessionPool;
extern JF360::Config hostConnection;
namespace JF360 {
bool Connection(Config &);
}
