#!/usr/bin/env python3
"""Create the GitHub update asset for an exact, newly built Xbox install ZIP."""
import argparse,hashlib,json,pathlib,re,zipfile
PRODUCT='jfin360-xbox360'
ARCHIVE_ROOT='Unofficial JFin 360/'
PACKAGE_PREFIX='Unofficial-JFin-360-'
NAME='Unofficial-JFin-360-Update.json'
ROOT_FILES={'default.xex','Jellyfin360-Direct.xex','Jellyfin360-Direct-Playback-Test.xex','Jellyfin360-Updater.xex','cacert.pem','CERTIFICATES-LICENSE.txt','COPYING','README.md','VALIDATION.md','INSTALL.txt','VERIFICATION.json','build.json','release-info.json'}
def safe(path):
 p=path.split('/')
 if not path or len(path)>190 or path.lower()=='system/mediasources.xml':return False
 for part in p:
  if not part or part in {'.','..'} or len(part)>42 or part[-1] in {' ','.'}:return False
  if any(ord(c)<32 or ord(c)>126 or c in '\\:*?"<>|%' for c in part):return False
 return p[0] in {'skins','language','system','media','diagnostics'} if len(p)>1 else path in ROOT_FILES

def make(package,output):
 prefix=ARCHIVE_ROOT;files=[];seen=set();total=0
 with zipfile.ZipFile(package) as z:
  if z.testzip() is not None:raise ValueError('Install ZIP failed integrity verification.')
  info=json.loads(z.read(prefix+'release-info.json'));report=json.loads(z.read(prefix+'build.json'))
  version=info['version'];channel=info['channel']
  if info['product']!=PRODUCT or info['updater_format']!=1 or report.get('version')!=version or report.get('channel')!=channel:raise ValueError('Package metadata disagrees with its native build.')
  if channel not in {'official','developer'} or bool('-' in version)!=(channel=='developer'):raise ValueError('Version and release channel do not agree.')
  if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?',version):raise ValueError('Unsupported release version.')
  parts=version.split('-',1);numbers=parts[0].split('.')
  if any(int(n)>999999 for n in numbers):raise ValueError('Release version exceeds console limits.')
  if len(parts)>1 and any(x.isdigit() and len(x)>1 and x.startswith('0') for x in parts[1].split('.')):raise ValueError('Prerelease numbers cannot have leading zeros.')
  if package.name!=PACKAGE_PREFIX+version+'-Xbox360.zip':raise ValueError('Install ZIP filename must include its exact version.')
  for entry in z.infolist():
   if not entry.filename.startswith(prefix):raise ValueError('Unexpected archive root.')
   name=entry.filename[len(prefix):]
   if len(name.rsplit("/",1)[-1].encode("utf-8"))+5>42:raise ValueError("Filename cannot be staged by previous Xbox installers: "+name)
   if not safe(name) or name.lower() in seen or entry.is_dir():raise ValueError('Unsafe or duplicate update filename: '+name)
   seen.add(name.lower());h=hashlib.sha256()
   with z.open(entry) as stream:
    for block in iter(lambda:stream.read(65536),b''):h.update(block)
   digest=h.hexdigest();files.append(dict(path=name,size=entry.file_size,sha256=digest));total+=entry.file_size
   if name=='default.xex' and digest!=report.get('xex_sha256'):raise ValueError('Client executable hash mismatch.')
   if name=='system/jf360-installer.bin' and digest!=report.get('helper_sha256'):raise ValueError('Updater executable hash mismatch.')
 if not {'default.xex','system/jf360-installer.bin','release-info.json','cacert.pem'}<=seen:raise ValueError('Install package is incomplete.')
 if len(files)>4096 or total>512*1024**2 or package.stat().st_size>256*1024**2:raise ValueError('Update package exceeds console limits.')
 h=hashlib.sha256()
 with package.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 manifest=dict(format=1,product=PRODUCT,version=version,channel=channel,updater_format=1,package_name=package.name,package_sha256=h.hexdigest(),package_size=package.stat().st_size,unpacked_size=total,files=files)
 data=json.dumps(manifest,indent=2)+'\n'
 if len(data.encode())>2*1024**2:raise ValueError('Update manifest exceeds console limits.')
 output.parent.mkdir(parents=True,exist_ok=True);output.write_text(data);return manifest
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=pathlib.Path);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();m=make(a.package,a.output);print('Created',a.output,'for',m['channel'],m['version'],'with',len(m['files']),'verified files')
