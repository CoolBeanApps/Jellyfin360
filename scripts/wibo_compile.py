#!/usr/bin/env python3
"""Local investigation driver for the pinned XBMC-360 vcxproj files.

This invokes the real SDK compiler. It does not implement general MSBuild.
Release builds use embedded debug info and ordinary COFF instead of PDB/LTCG.
"""
from pathlib import Path
import argparse, concurrent.futures, hashlib, json, os, re, shlex, subprocess, sys
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.microsoft.com/developer/msbuild/2003'}
PROJECTS = [
 'libraries/ffmpeg/vcproj/libavutil/libavutil.vcxproj',
 'libraries/ffmpeg/vcproj/libswscale/libswscale.vcxproj',
 'libraries/ffmpeg/vcproj/libswresample/libswresample.vcxproj',
 'libraries/ffmpeg/vcproj/libavcodec/libavcodec.vcxproj',
 'libraries/ffmpeg/vcproj/libavformat/libavformat.vcxproj',
 'libraries/ffmpeg/vcproj/pthreads/pthreads.vcxproj',
 'libraries/ffmpeg/vcproj/external/zlib/zlib.vcxproj',
 'libraries/freetype/freetype/freetype.vcxproj',
 'libraries/libcurl/mbedTLS/mbedtls.vcxproj',
 'libraries/libcurl/libcurl.vcxproj',
 'libraries/libsmb2/libsmb2.vcxproj',
 'libraries/libUPnP/libPlatinum.vcxproj',
 'libraries/sqlite3/sqlite3.vcxproj',
 'libraries/libiconv/libiconv.vcxproj',
 'libraries/libid3tag/libid3tag.vcxproj',
 'libraries/libmicrohttpd/libmicrohttpd.vcxproj',
 'libraries/libPython/libPython.vcxproj',
 'libraries/libjpeg/libjpeg.vcxproj',
 'sources/PAPlayer/libmad/libmad.vcxproj',
 'sources/PAPlayer/libFlac/libFlac.vcxproj',
 'sources/360MilkDrop2/360MilkDrop2.vcxproj',
 'xbmc360/xbmc360.vcxproj',
]

def condition(s, props):
 if not s: return True
 s=re.sub(r'\$\(([^)]+)\)',lambda m:props[m[1]],s)
 ors=re.split(r'\s+or\s+',s,flags=re.I)
 def atom(s):
  m=re.fullmatch(r"\s*'([^']*)'\s*(==|!=)\s*'([^']*)'\s*",s)
  if not m: raise ValueError('Unsupported condition: '+s)
  return (m[1].lower()==m[3].lower()) == (m[2]=='==')
 return any(all(atom(a) for a in re.split(r'\s+and\s+',o,flags=re.I)) for o in ors)

def expand(s, props):
 return re.sub(r'\$\(([^)]+)\)',lambda m:props[m[1]],s)

def settings(nodes, props, base=None):
 d=dict(base or {})
 for node in nodes:
  if condition(node.get('Condition'),props):
   k=node.tag.split('}')[-1]
   d[k]=expand(node.text or '',props).replace('%('+k+')',d.get(k,''))
 return d

def parts(s):return [x for x in s.split(';') if x and not x.startswith('%(')]

def casepath(p):
 p=Path(os.path.abspath(p))
 if p.exists():return p
 current=Path(p.anchor)
 for part in p.parts[1:]:
  candidate=current/part
  if not candidate.exists() and current.is_dir():
   matches=[q for q in current.iterdir() if q.name.lower()==part.lower()]
   if len(matches)==1:candidate=matches[0]
  current=candidate
 return current

def windows(p):return 'Z:'+str(p).replace('/','\\')

def command_for(project, item, base, props, args):
 d=settings(item,props,base)
 if d.get('ExcludedFromBuild','').lower()=='true':return None
 source=casepath(project.parent/item.get('Include').replace('\\','/'))
 if not source.is_file():raise FileNotFoundError(source)
 out=args.out/project.stem
 out.mkdir(parents=True,exist_ok=True)
 stem=source.stem+'-'+hashlib.sha256(str(source).encode()).hexdigest()[:12]
 obj=out/(stem+'.obj');log=out/(stem+'.log');meta=out/(stem+'.json')
 c=[str(args.wibo),str(args.compiler or args.xdk/'bin/win32/cl.exe'),'/nologo','/c','/Z7','/showIncludes','/D_PPC_']
 c+=['/Od' if d.get('Optimization')=='Disabled' else '/O2']
 c+=['/MTd' if d.get('RuntimeLibrary')=='MultiThreadedDebug' else '/MT']
 if d.get('BufferSecurityCheck')=='false':c+=['/GS-']
 if d.get('FunctionLevelLinking')=='true':c+=['/Gy']
 if d.get('StringPooling')=='true':c+=['/GF']
 if d.get('IntrinsicFunctions')=='true':c+=['/Oi']
 if d.get('RuntimeTypeInfo')=='true':c+=['/GR']
 if d.get('InlineFunctionExpansion')=='AnySuitable':c+=['/Ob2']
 if d.get('CompileAs')=='CompileAsC':c+=['/TC']
 elif d.get('CompileAs')=='CompileAsCpp':c+=['/TP']
 c+=['/W3']
 c+=['/D'+x for x in parts(d.get('PreprocessorDefinitions',''))]
 for inc in parts(d.get('AdditionalIncludeDirectories','')):
  c+=['/I'+windows(casepath(project.parent/inc.replace('\\','/')))]
 c+=['/FI'+x for x in parts(d.get('ForcedIncludeFiles',''))]
 c+=['/wd'+x for x in parts(d.get('DisableSpecificWarnings',''))]
 extra=d.get('AdditionalOptions','').strip()
 if extra:c+=shlex.split(extra, posix=False)
 c+=args.flag or []
 c+=['/Fo'+windows(obj),windows(source)]
 return project,source,obj,log,meta,c

def compile_one(task,env):
 p,s,o,l,m,c=task
 toolfiles=[Path(c[0]),Path(c[1])]+[Path(c[1]).parent/n for n in ['c1.dll','c1xx.dll','c2.dll']]
 toolstate=[(str(x),x.stat().st_size,x.stat().st_mtime_ns) for x in toolfiles]
 sig=hashlib.sha256(json.dumps([c,toolstate,env.get('WIBO_PRECOMMIT_RW_RESERVATIONS','')]).encode()).hexdigest()
 if o.is_file() and o.stat().st_size>=20 and o.read_bytes()[:2]==b'\xf2\x01' and m.exists():
  try:saved=json.loads(m.read_text())
  except (OSError,ValueError):saved={}
  if saved.get('command')==sig and all(Path(f).exists() and Path(f).stat().st_mtime_ns==t for f,t in saved['dependencies'].items()):
   return s,0,'cached'
 r=subprocess.run(c,cwd=p.parent,env=env,capture_output=True,text=True)
 output=r.stdout+r.stderr;l.write_text(output)
 if r.returncode==0 and (not o.is_file() or o.stat().st_size<20 or o.read_bytes()[:2]!=b'\xf2\x01'):
  l.write_text(r.stdout+"\nInvalid or empty PPCBE compiler output\n")
  return s,1,str(l)
 if r.returncode==0:
  deps={str(s):s.stat().st_mtime_ns}
  for line in output.splitlines():
   if line.startswith('Note: including file:'):
    f=line.split('Note: including file:',1)[1].strip().replace('\\','/')
    if f.lower().startswith('z:'):f=f[2:]
    f=casepath(f)
    if f.is_file():deps[str(f)]=f.stat().st_mtime_ns
  temporary=m.with_name(m.name+'.tmp.'+str(os.getpid()))
  temporary.write_text(json.dumps({'command':sig,'dependencies':deps}));temporary.replace(m)
 return s,r.returncode,str(l)

def main():
 a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True);a.add_argument('--xdk',type=Path,required=True);a.add_argument('--wibo',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--jobs',type=int,default=4);a.add_argument('--project',action='append');a.add_argument('--limit',type=int);a.add_argument('--manifest-only',action='store_true');a.add_argument('--file',action='append');a.add_argument('--flag',action='append')
 a.add_argument('--compiler',type=Path)
 args=a.parse_args()
 for k in ['source','xdk','wibo','out']:setattr(args,k,getattr(args,k).resolve())
 args.out.mkdir(parents=True,exist_ok=True)
 tasks=[];catalog={}
 for rel in PROJECTS:
  p=args.source/rel
  if args.project and p.stem not in args.project:continue
  props={'Configuration':'Release','Platform':'Xbox 360','ProjectDir':str(p.parent)+'/', 'ProjectName':p.stem,'SolutionDir':str(args.source)+'/', 'OutDir':str(args.out/p.stem)+'/', 'IntDir':str(args.out/p.stem)+'/'}
  r=ET.parse(p).getroot();base={}
  for g in r.findall('m:ItemDefinitionGroup',NS):
   if condition(g.get('Condition'),props):
    for cl in g.findall('m:ClCompile',NS):base=settings(cl,props,base)
  rows=[]
  for item in r.findall('m:ItemGroup/m:ClCompile',NS):
   if not condition(item.get('Condition'),props):continue
   if args.file and Path(item.get('Include').replace('\\','/')).name not in args.file:continue
   task=command_for(p,item,base,props,args)
   if task:tasks.append(task);rows.append(str(task[2]))
  catalog[p.stem]={'project':str(p),'objects':rows,'settings':base}
 if args.limit:tasks=tasks[:args.limit]
 (args.out/'projects.json').write_text(json.dumps(catalog,indent=2))
 print('Prepared',len(tasks),'compiler invocations across',len(catalog),'projects',flush=True)
 if args.manifest_only:return 0
 env=os.environ.copy();env['VSLANG']='1033';env['INCLUDE']=';'.join(windows(args.xdk/q) for q in ['include/xbox','include/xbox/sys','TechPreview/Jul12Compiler/include/xbox'])
 failures=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
  futures={ex.submit(compile_one,t,env):t for t in tasks}
  for i,f in enumerate(concurrent.futures.as_completed(futures),1):
   s,rc,note=f.result()
   if rc:failures.append({'source':str(s),'exit':rc,'log':note});print('FAILED',s,note,flush=True)
   elif i%25==0 or i==len(tasks):print('COMPILED',i,'/',len(tasks),flush=True)
 (args.out/'failures.json').write_text(json.dumps(failures,indent=2))
 print('Compiler failures:',len(failures),flush=True)
 return bool(failures)

if __name__=='__main__':sys.exit(main())
