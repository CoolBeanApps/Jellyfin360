#!/usr/bin/env python3
from pathlib import Path
import argparse, json, os, struct, subprocess, sys

def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--xdk',type=Path,required=True);p.add_argument('--wibo',type=Path,required=True);p.add_argument('--linker',type=Path,required=True);p.add_argument('--objects',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=True);libs=a.out/'lib';libs.mkdir(exist_ok=True)
 win=lambda p:'Z:'+str(p.resolve()).replace('/','\\')
 env=os.environ.copy();env['LIB']=win(a.xdk/'lib/xbox');env['WIBO_PATH']=str((a.xdk/'bin/win32').resolve());env['WIBO_PRECOMMIT_RW_RESERVATIONS']='1'
 projects=json.loads((a.objects/'projects.json').read_text());archives=[]
 for name,project in projects.items():
  if name=='xbmc360':continue
  objects=[Path(x) for x in project['objects']]
  if not objects:raise ValueError('No objects for '+name)
  for obj in objects:
   if not obj.is_file() or obj.stat().st_size<20 or obj.read_bytes()[:2]!=b'\xf2\x01':raise ValueError('Invalid PPCBE object: '+str(obj))
  outfile=libs/('python34.lib' if name=='libPython' else name+'.lib')
  response=a.out/(name+'.rsp');response.write_text('\n'.join(subprocess.list2cmdline([win(x)]) for x in objects))
  cmd=[str(a.wibo),str(a.linker),'/LIB','/NOLOGO','/MACHINE:PPCBE','/OUT:'+win(outfile),'@'+win(response)]
  r=subprocess.run(cmd,env=env,capture_output=True,text=True);(a.out/(name+'-archive.log')).write_text(r.stdout+r.stderr)
  if r.returncode:print(name,r.returncode,r.stdout,r.stderr,flush=True);return r.returncode
  archives.append(outfile);print('Archived',name,len(objects),'objects',flush=True)
 main=projects['xbmc360'];rows=[win(Path(x)) for x in main['objects']]
 from dashboard_branding import write_object
 rows.append(win(write_object(a.source,a.out/'dashboard-resource.obj')))
 rows+=['/NOLOGO','/MACHINE:PPCBE','/SUBSYSTEM:XBOX','/XEX:NO','/INCREMENTAL:NO','/PDB:NONE','/OPT:REF','/OPT:ICF','/STACK:2097152,2097152','/OUT:'+win(a.out/'Jellyfin360.exe')]
 ns={'m':'http://schemas.microsoft.com/developer/msbuild/2003'}
 import xml.etree.ElementTree as E
 root=E.parse(a.source/'xbmc360/xbmc360.vcxproj').getroot()
 group=next(x for x in root.findall('m:ItemDefinitionGroup',ns) if "=='Release|Xbox 360'" in x.get('Condition',''))
 names=(group.find('m:Link/m:AdditionalDependencies',ns).text or '').split(';')
 built={p.name.lower():p for p in archives};sdk={p.name.lower():p for p in (a.xdk/'lib/xbox').iterdir() if p.is_file()}
 for n in names:
  if not n or n.startswith('%'):continue
  match=built.get(n.lower()) or sdk.get(n.lower())
  if not match:raise FileNotFoundError('Link dependency '+n)
  rows.append(win(match))
 rows.append(win(built['mbedtls.lib']))
 response=a.out/'client-link.rsp';response.write_text('\n'.join(subprocess.list2cmdline([x]) for x in rows))
 cmd=[str(a.wibo),str(a.linker),'@'+win(response)]
 r=subprocess.run(cmd,env=env,capture_output=True,text=True);(a.out/'client-link.log').write_text(r.stdout+r.stderr)
 print('Client link:',r.returncode,(r.stdout+r.stderr)[-14000:],flush=True)
 return r.returncode
if __name__=='__main__':sys.exit(main())
