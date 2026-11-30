#!/usr/bin/env python3
"""Build the standalone Xbox installer using the real external XDK tools."""
import argparse,hashlib,json,os,pathlib,subprocess
from configure_xex import configure

def build(source,xdk,output,wibo=None,linker=None):
 source=source.resolve();xdk=xdk.resolve();output=output.resolve();output.mkdir(parents=True,exist_ok=True)
 win=lambda p:str(p.resolve()) if os.name=='nt' else 'Z:'+str(p.resolve()).replace('/','\\')
 wrap=[] if os.name=='nt' else [str(wibo.resolve())]
 compiler=xdk/'bin/win32/cl.exe';linker=linker or xdk/'bin/win32/link.exe'
 env=os.environ.copy();env['WIBO_PRECOMMIT_RW_RESERVATIONS']='1';env['WIBO_PATH']=str(xdk/'bin/win32')
 env['INCLUDE']=';'.join(win(xdk/p) for p in ['include/xbox','include/xbox/sys','TechPreview/Jul12Compiler/include/xbox']);env['LIB']=win(xdk/'lib/xbox')
 includes=[source/'xbmc360/jellyfin360',source/'libraries/libcurl/mbedTLS/include',source/'libraries/ffmpeg/vcproj/external/zlib']
 units=[source/'xbmc360/jellyfin360'/name for name in ['UpdaterMain.cpp','UpdateCore.cpp','UpdateFiles.cpp','UpdatePackage.cpp','UpdateEngine.cpp']]
 units += [source/'libraries/libcurl/mbedTLS/library'/name for name in ['sha256.c','platform_util.c']]
 units += [source/'libraries/ffmpeg/vcproj/external/zlib'/name for name in ['adler32.c','crc32.c','inflate.c','inffast.c','inftrees.c','zutil.c']]
 objects=[]
 for n,p in enumerate(units):
  obj=output/(p.stem+'.obj');objects.append(obj)
  cmd=wrap+[str(compiler),'/nologo','/c','/O2','/MT','/GS-','/Z7','/W3','/D_XBOX','/D_PPC_','/EHa']+['/I'+win(i) for i in includes]+['/TC' if p.suffix=='.c' else '/TP','/Fo'+win(obj),win(p)]
  r=subprocess.run(cmd,env=env,capture_output=True,text=True);(output/(p.stem+'.log')).write_text(r.stdout+r.stderr)
  if r.returncode:raise RuntimeError('Updater compile failed: '+str(p)+'\n'+(r.stdout+r.stderr)[-8000:])
  if obj.read_bytes()[:2]!=b'\xf2\x01':raise RuntimeError('Updater object is not PowerPC: '+str(obj))
  print('Updater compiled',n+1,'/',len(units),p.name,flush=True)
 rows=[win(p) for p in objects]+['/NOLOGO','/MACHINE:PPCBE','/SUBSYSTEM:XBOX','/XEX:NO','/INCREMENTAL:NO','/PDB:NONE','/OPT:REF','/OPT:ICF','/STACK:2097152,2097152','/OUT:'+win(output/'Jellyfin360-Updater.exe')]
 sdk={p.name.lower():p for p in (xdk/'lib/xbox').iterdir() if p.is_file()}
 for name in ['d3d9.lib','d3dx9.lib','xgraphics.lib','xapilib.lib','xboxkrnl.lib','xnet.lib']:
  if name not in sdk:raise RuntimeError('Missing SDK link library '+name)
  rows.append(win(sdk[name]))
 response=output/'helper-link.rsp';response.write_text('\n'.join(subprocess.list2cmdline([x]) for x in rows))
 r=subprocess.run(wrap+[str(linker),'@'+win(response)],env=env,capture_output=True,text=True);(output/'helper-link.log').write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError('Updater link failed\n'+(r.stdout+r.stderr)[-12000:])
 raw=output/'updater-raw.xex';r=subprocess.run(wrap+[str(xdk/'bin/win32/imagexex.exe'),'/NOLOGO','/IN:'+win(output/'Jellyfin360-Updater.exe'),'/OUT:'+win(raw)],env=env,capture_output=True,text=True);(output/'imagexex.log').write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError('Updater image generation failed\n'+r.stdout+r.stderr)
 final=output/'Jellyfin360-Updater.xex';report=configure(raw,final);report.update(xex_sha256=hashlib.sha256(final.read_bytes()).hexdigest(),native_units=len(units),console_tested=False)
 (output/'helper-build.json').write_text(json.dumps(report,indent=2)+'\n');print('Built standalone Xbox updater:',final,flush=True);return final,report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--xdk',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--wibo',type=pathlib.Path);p.add_argument('--linker',type=pathlib.Path);a=p.parse_args();build(a.source,a.xdk,a.output,a.wibo,a.linker)
