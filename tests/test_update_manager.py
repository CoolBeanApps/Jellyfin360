"""Run the production worker/UI coordination with host thread and launch adapters."""
import hashlib,json,os,pathlib,re,subprocess,tempfile,unittest
from unittest import mock
import test_updates as core
R=pathlib.Path(__file__).resolve().parents[1];S=pathlib.Path(os.environ.get('JF360_SOURCE_ROOT',R/'work/native')).resolve()
class UpdateManagerTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  out=R/'work/update-manager-tests';out.mkdir(parents=True,exist_ok=True);cls.exe=out/'probe';ad=out/'adapters';(ad/'utils').mkdir(parents=True,exist_ok=True)
  (ad/'xtl.h').write_text('''#pragma once
#include <atomic>
#include <thread>
#include <chrono>
#include <mutex>
#include <cstdint>
#define WINAPI
#define NULL 0
using DWORD=uint32_t;using LONG=long;using LPVOID=void*;
const DWORD INFINITE=0xffffffff,WAIT_OBJECT_0=0,WAIT_TIMEOUT=258;
struct Thread{std::thread t;std::atomic<bool> done;Thread():done(false){}};using HANDLE=Thread*;
inline void Sleep(unsigned n){std::this_thread::sleep_for(std::chrono::milliseconds(n));}
inline HANDLE CreateThread(void*,unsigned,DWORD (*fn)(LPVOID),LPVOID data,unsigned,void*){Thread* p=new Thread;p->t=std::thread([=]{fn(data);p->done=true;});return p;}
inline DWORD WaitForSingleObject(HANDLE p,DWORD timeout){if(!p->done&&timeout==0)return WAIT_TIMEOUT;if(p->t.joinable())p->t.join();return WAIT_OBJECT_0;}
inline void CloseHandle(HANDLE p){if(p->t.joinable())p->t.join();delete p;}
inline LONG InterlockedExchange(volatile LONG* p,LONG v){return __sync_lock_test_and_set(p,v);}
inline LONG InterlockedCompareExchange(volatile LONG* p,LONG n,LONG old){return __sync_val_compare_and_swap(p,old,n);}
DWORD GetTickCount();int XNetRandom(unsigned char*,unsigned);void XLaunchNewImage(const char*,DWORD);
#define XLAUNCH_KEYWORD_DEFAULT_APP ""
''')
  (ad/'winsockx.h').write_text('#pragma once\n')
  (ad/'Application.h').write_text('#pragma once\nstruct Application{int stops=0;void Stop(){stops++;}};extern Application g_application;\n')
  (ad/'utils/CriticalSection.h').write_text('#pragma once\n#include <mutex>\nstruct CCriticalSection{std::recursive_mutex m;};\n')
  (ad/'utils/SingleLock.h').write_text('#pragma once\n#include "CriticalSection.h"\nstruct CSingleLock{CCriticalSection& s;CSingleLock(CCriticalSection& v):s(v){s.m.lock();}~CSingleLock(){s.m.unlock();}};\n')
  native=(S/'xbmc360/jellyfin360/UpdateNative.cpp').read_text();needle='Store storage("D:'+chr(92)*2+'");';assert needle in native;native=native.replace(needle,'Store storage(".");');(out/'manager.cpp').write_text(native)
  inc='-I'+str(S/'libraries/libcurl/mbedTLS/include');flags=['-O1','-g','-fsanitize=address,undefined']
  for n in ['sha256','platform_util']:subprocess.run(['gcc','-std=c99']+flags+[inc,'-c',str(S/'libraries/libcurl/mbedTLS/library'/(n+'.c')),'-o',str(out/(n+'.o'))],check=True,capture_output=True)
  r=subprocess.run(['g++','-std=c++17']+flags+['-I'+str(ad),inc,'-I'+str(S/'xbmc360'),'-I'+str(S/'xbmc360/jellyfin360'),str(out/'manager.cpp'),str(R/'tests/update_manager_probe.cpp')]+[str(S/'xbmc360/jellyfin360'/('Update'+n+'.cpp')) for n in ['Core','Files','Package','Engine']]+[str(out/'sha256.o'),str(out/'platform_util.o'),'-pthread','-lz','-o',str(cls.exe)],capture_output=True,text=True)
  if r.returncode:raise RuntimeError(r.stderr)
 def run_case(self,mode,**environment):
  with tempfile.TemporaryDirectory() as d:
   header=(S/'xbmc360/jellyfin360/Version.h').read_text();current=re.search(r'JF360_VERSION "([^"]+)"',header).group(1);installed_channel=re.search(r'JF360_BUILD_CHANNEL "([^"]+)"',header).group(1);major,minor,patch=map(int,current.split('-')[0].split('.'));channel=installed_channel if mode=='retry' else 'developer';version=f'{major}.{minor+1}.0'+('-dev.1' if channel=='developer' else '');package='Jellyfin360-Direct-'+version+'-Xbox360.zip'
   with mock.patch.multiple(core,VERSION=version,PACKAGE=package):root,files,old,keep,m=core.fixture(d)
   text=json.dumps(m).encode();data=(root/'jf360-update/package.zip').read_bytes();(root/'test-manifest.json').write_bytes(text);(root/'test-package.zip').write_bytes(data)
   r=core.release(version,channel=='developer');r['assets'][0]=core.asset(version,'Jellyfin360-Direct-Update.json',len(text),core.sha(text));r['assets'][1]=core.asset(version,package,len(data),core.sha(data));(root/'test-releases.json').write_text(json.dumps([r]));(root/'jellyfin360-updates.json').write_text(json.dumps(core.settings()))
   env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',**environment);result=subprocess.run([str(self.exe),mode],cwd=d,env=env,text=True,capture_output=True,timeout=30);self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertNotIn('runtime error:',result.stderr)
   for name,b in old.items():self.assertEqual((root/name).read_bytes(),b)
   for name,b in keep.items():
    if name!='jellyfin360-updates.json':self.assertEqual((root/name).read_bytes(),b)
 def test_channels_cannot_change_during_active_check(self):self.run_case('channels',JF360_BLOCK_CATALOG='1')
 def test_checks_and_repeated_polls_never_download_without_confirmation(self):self.run_case('retry',JF360_FAIL_METADATA='1')
 def test_cancel_at_ready_boundary_never_launches_installer(self):self.run_case('cancel-ready',JF360_BLOCK_NONCE='1')
 def test_install_handoff_waits_until_playback_is_idle(self):self.run_case('idle-handoff')

 def test_developer_default_and_once_per_release_notification(self):self.run_case('notice')
