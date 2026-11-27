#!/usr/bin/env python3
"""Run production critical-section helpers with Xbox-style opaque thread owners."""
from pathlib import Path
import argparse,subprocess,tempfile,os
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path);p.add_argument('--critical-source',type=Path);a=p.parse_args();S=a.source.resolve();O=(a.output or Path(tempfile.mkdtemp(prefix='jf360-owner-'))).resolve();O.mkdir(parents=True,exist_ok=True)
t=(a.critical_source or S/'xbmc360/utils/CriticalSection.cpp').read_text();at=t.index('BOOL NTAPI OwningCriticalSection');body=t[at:]
pre=r'''
#include <cassert>
#include <mutex>
#include <thread>
#include <future>
#include <atomic>
#include <chrono>
#include <iostream>
#include <cstdint>
#define NTAPI
const int FALSE=0,TRUE=1;typedef int BOOL;typedef unsigned DWORD;typedef void VOID;typedef void* HANDLE;
thread_local int threadObject;HANDLE object(){return &threadObject;}
DWORD GetCurrentThreadId(){return 13;} // Intentionally unrelated to the thread-object address.
struct Critical{std::recursive_mutex mutex;int RecursionCount=0;HANDLE OwningThread=NULL;};typedef Critical* LPCRITICAL_SECTION;
void EnterCriticalSection(LPCRITICAL_SECTION s){s->mutex.lock();assert(s->OwningThread==NULL||s->OwningThread==object());s->OwningThread=object();s->RecursionCount++;}
BOOL TryEnterCriticalSection(LPCRITICAL_SECTION s){if(!s->mutex.try_lock())return FALSE;assert(s->OwningThread==NULL||s->OwningThread==object());s->OwningThread=object();s->RecursionCount++;return TRUE;}
void LeaveCriticalSection(LPCRITICAL_SECTION s){assert(s->OwningThread==object()&&s->RecursionCount>0);if(--s->RecursionCount==0)s->OwningThread=NULL;s->mutex.unlock();}
'''
tests=r'''
int main(){
 Critical cs;assert(!OwningCriticalSection(&cs)&&cs.RecursionCount==0);assert(ExitCriticalSection(&cs)==0);
 for(unsigned n:{1u,3u,7u}){for(unsigned i=0;i<n;i++)EnterCriticalSection(&cs);assert(cs.OwningThread!=(HANDLE)(uintptr_t)GetCurrentThreadId());assert(OwningCriticalSection(&cs)&&cs.RecursionCount==(int)n);DWORD depth=ExitCriticalSection(&cs);assert(depth==n&&cs.RecursionCount==0);bool worker=false;std::thread prepare([&]{EnterCriticalSection(&cs);worker=true;LeaveCriticalSection(&cs);});prepare.join();assert(worker);RestoreCriticalSection(&cs,depth);assert(OwningCriticalSection(&cs)&&cs.RecursionCount==(int)n);for(unsigned i=0;i<n;i++)LeaveCriticalSection(&cs);}
 std::promise<void> acquired,release;auto ready=acquired.get_future();auto finish=release.get_future();std::thread holder([&]{EnterCriticalSection(&cs);acquired.set_value();finish.wait();LeaveCriticalSection(&cs);});ready.wait();auto start=std::chrono::steady_clock::now();assert(!OwningCriticalSection(&cs)&&ExitCriticalSection(&cs)==0);assert(std::chrono::steady_clock::now()-start<std::chrono::milliseconds(100));release.set_value();holder.join();assert(!OwningCriticalSection(&cs));
 std::cout<<"Production critical-section helpers passed with Xbox-style thread-object ownership: free/current/other-thread detection, recursion 1/3/7, complete release for worker startup, exact restoration and nonblocking ownership checks. ASan/UBSan enabled.\n";
}
'''
f=O/'lock_owner_probe.cpp';f.write_text(pre+body+tests);exe=O/'lock_owner_probe';subprocess.run(['g++','-std=c++17','-O1','-g','-fsanitize=address,undefined','-pthread',str(f),'-o',str(exe)],check=True);env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0';subprocess.run([str(exe)],check=True,env=env,timeout=10)
