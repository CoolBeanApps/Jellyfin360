"""Use the production CurlFile and ring buffer against a real local HTTP server."""
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path(os.environ.get('JF360_SOURCE_ROOT',ROOT/'work/native'))
PAYLOAD=bytes(range(256))*8192

ADAPTERS=r'''
#include <bits/stdc++.h>
#include <sys/select.h>
#include <sys/stat.h>
#include <unistd.h>
#define CURL CURL_HANDLE
#include <curl/curl.h>
#undef CURL
#define __int64 int64_t
#define __stat64 stat
#define SOCKET_ERROR -1
typedef unsigned DWORD;typedef int32_t LONG;
LONG InterlockedExchangeAdd(volatile LONG* p,LONG v){return __sync_fetch_and_add(p,v);}
LONG InterlockedCompareExchange(volatile LONG* p,LONG a,LONG b){return __sync_val_compare_and_swap(p,b,a);}
std::atomic<unsigned> clockOffset(0);
DWORD GetTickCount(){return (unsigned)std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()+clockOffset;}
void Sleep(unsigned ms){std::this_thread::sleep_for(std::chrono::milliseconds(ms));}
class CStdString:public std::string {
public:using std::string::string;CStdString(const std::string& v):std::string(v){}CStdString(){}
 bool IsEmpty()const{return empty();}void Empty(){clear();}bool Equals(const char* s)const{return *this==s;}
 int Find(const char* s,unsigned from=0)const{auto n=find(s,from);return n==npos?-1:(int)n;}
 void Trim(){auto a=find_first_not_of(" \t\r\n");auto b=find_last_not_of(" \t\r\n");*this=a==npos?"":substr(a,b-a+1);}
 void ToLower(){for(char& c:*this)c=tolower((unsigned char)c);}
 void Replace(const char* a,const char* b){auto p=find(a);if(p!=npos)replace(p,strlen(a),b);}
};
class CURL {CStdString value;public:CURL(const CStdString& s):value(s){}CStdString Get()const{return value;}
 CStdString GetProtocol()const{return value.substr(0,value.find(":"));}
 CStdString GetHostName()const{auto at=value.find("://")+3;return value.substr(at,value.find("/",at)-at);}
};
class IFile{};
struct CCriticalSection{std::recursive_mutex lock;};
struct CSingleLock{CCriticalSection& c;CSingleLock(CCriticalSection& v):c(v){c.lock.lock();}~CSingleLock(){c.lock.unlock();}};
struct CLog{static void Log(int,const char*,...){}};
enum{LOGERROR,LOGWARNING,LOGNOTICE,LOGDEBUG};
struct Network{bool IsAvailable(){return true;}};
struct App{Network n;Network& getNetwork(){return n;}}g_application;
struct System{CStdString GetUserAgent(){return "host-preload-probe";}}g_sysinfo;
struct Advanced{int m_curlretries=0;}g_advancedSettings;
struct Pool{
 void easy_aquire(const CStdString&,const CStdString&,void** e,void** m){*e=curl_easy_init();*m=curl_multi_init();}
 void easy_release(void** e,void** m){if(*e)curl_easy_cleanup(*e);if(*m)curl_multi_cleanup(*m);*e=*m=nullptr;}
}g_curlSessionPool;
namespace JF360{
std::string authorization="fixture-auth",server;
std::string MediaAuthorization(const std::string& url){return url.find(server+"/")==0?authorization:"";}
bool IsMediaPath(const std::string& url){return url.find("jf360_session=")!=std::string::npos;}
std::string Redact(const std::string& s){return s;}
std::string Query(const std::string&,const char*){return "";}
void CaptureLog(int,const char*){}
}
'''

CASES=r'''
int main(int argc,char** argv){assert(argc==3);curl_global_init(CURL_GLOBAL_DEFAULT);JF360::server=argv[1];
 std::string mode=argv[2],url=JF360::server+"/Videos/one/stream.ts?jf360_session=one";
 volatile long cancel=0;
 if(mode=="cancel"){
  bool result=true;std::thread t([&]{result=XFILE::CCurlFile::Preload(url+"&slow=1",&cancel);});
  Sleep(100);auto at=std::chrono::steady_clock::now();cancel=1;t.join();assert(!result);
  assert(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-at).count()<1500);return 0;
 }
 assert(XFILE::CCurlFile::Preload(url,&cancel));
 assert(XFILE::CCurlFile::MediaBytesReceived()==0);
 assert(preloadedFile&&preloadedFile->m_state->m_buffer.getSize()==3*512*1024);
 assert(preloadedFile->m_state->m_buffer.getMaxReadSize()>=512*1024&&preloadedFile->m_state->m_buffer.getMaxReadSize()<=512*1024+CURL_MAX_WRITE_SIZE);
 assert(preloadedFile->m_state->m_overflowSize==0);
 if(mode=="discard")XFILE::CCurlFile::DiscardPreload(url);
 if(mode=="auth")JF360::authorization="second-fixture-auth";
 if(mode=="expired")clockOffset+=90001;
 std::string opened=mode=="mismatch"?JF360::server+"/Videos/two/stream.ts?jf360_session=two":url;
 {
  XFILE::CCurlFile stream;assert(stream.Open(CURL(opened.c_str())));assert(stream.GetPosition()==0);
  size_t total=0;char bytes[16384];unsigned n;
  while((n=stream.Read(bytes,sizeof(bytes)))>0){for(unsigned i=0;i<n;++i)assert((unsigned char)bytes[i]==((total+i)%256));total+=n;}
  assert(total==2*1024*1024&&stream.GetPosition()==(int64_t)total);
  assert(XFILE::CCurlFile::MediaBytesReceived()>0&&XFILE::CCurlFile::MediaBytesReceived()<=total);
 }
 XFILE::CCurlFile::DiscardPreload(url);curl_global_cleanup();return 0;
}
'''


class HttpFixture(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    calls=[]
    def log_message(self,*args):pass
    def handle_one_request(self):
        try:super().handle_one_request()
        except (ConnectionResetError,BrokenPipeError):self.close_connection=True
    def do_GET(self):
        self.calls.append(self.path)
        assert self.headers.get('Authorization') in {'fixture-auth','second-fixture-auth'}
        self.send_response(200);self.send_header('Content-Length',str(len(PAYLOAD)))
        self.send_header('Accept-Ranges','none');self.end_headers()
        try:
            self.wfile.write(PAYLOAD[:32768]);self.wfile.flush()
            if 'slow=1' in self.path:time.sleep(.7)
            self.wfile.write(PAYLOAD[32768:])
        except (BrokenPipeError,ConnectionResetError):pass


class PreloadedHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out=ROOT/'work/preloaded-http-tests';out.mkdir(parents=True,exist_ok=True)
        def code(path):return re.sub(r'^\s*#(?:include|pragma once)[^\n]*','',path.read_text(),flags=re.M)
        utils=SOURCE/'xbmc360/utils';fs=SOURCE/'xbmc360/filesystem'
        combined=ADAPTERS+code(utils/'RingBuffer.h')+code(utils/'RingBuffer.cpp')
        combined+=code(utils/'HttpHeader.h')+code(utils/'HttpHeader.cpp')
        combined+=code(fs/'CurlFile.h').replace('protected:', 'public:')+code(fs/'CurlFile.cpp')+CASES
        cpp=out/'curl.cpp';cpp.write_text(combined);cls.exe=out/'curl-probe'
        flags=subprocess.check_output(['pkg-config','--cflags','--libs','libcurl'],text=True).split()
        subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined',
                        '-Wno-deprecated-declarations','-pthread',str(cpp),'-o',str(cls.exe)]+flags,check=True)
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),HttpFixture)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()

    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close()

    def test_production_http_handoff_preserves_bytes_and_avoids_second_request(self):
        for case in ['ready','discard','auth','expired','mismatch','cancel']:
            with self.subTest(case=case):
                HttpFixture.calls=[]
                r=subprocess.run([str(self.exe),f'http://127.0.0.1:{self.server.server_port}',case],
                    capture_output=True,text=True,timeout=12,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
                self.assertEqual(len(HttpFixture.calls),1 if case in ['ready','cancel'] else 2)


if __name__=='__main__':unittest.main()
