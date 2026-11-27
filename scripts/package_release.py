#!/usr/bin/env python3
"""Package a verified native build, exact source and bridge without personal state."""
from pathlib import Path
import argparse, hashlib, json, shutil, struct, zipfile
from package_usb import package
from generate_embedded_skin import generate

ROOT=Path(__file__).resolve().parents[1]
VERSION='0.13.4'
BRIDGE_VERSION='0.13.0'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def files(path):
    return sorted(f for f in path.rglob('*') if f.is_file() and not {'__pycache__','.git'} & set(f.relative_to(path).parts) and f.suffix not in ('.pyc','.pyo'))
def archive(path,entries):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for source,name in entries:
            z.write(source,name,compress_type=zipfile.ZIP_STORED if source.suffix=='.zip' else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(set(z.namelist()))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert (ROOT/"native/patches/xbmc360/jellyfin360/EmbeddedSkin.h").read_text()==generate()
    source=a.source.resolve();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    xex=build/'Jellyfin360.xex';report=json.loads((build/'build.json').read_text())
    assert digest(xex)==report['xex_sha256'] and xex.read_bytes()[:4]==b'XEX2'
    assert struct.unpack_from('>I',xex.read_bytes(),4)[0]&1
    assert json.loads((build/'objects/failures.json').read_text())==[]
    projects=json.loads((build/'objects/projects.json').read_text());units=sum(len(v['objects']) for v in projects.values());assert units==1838 and len(projects)==22
    count=0
    for f in (build/'objects').glob('*/*.json'):
        for name,mtime in json.loads(f.read_text()).get('dependencies',{}).items():
            assert Path(name).is_file() and Path(name).stat().st_mtime_ns==mtime, name
            count+=1
    for base,dest in [(ROOT/'native/patches',source),(ROOT/'native/skin',source/'skins/PM3.HD')]:
        for f in files(base):assert f.read_bytes()==(dest/f.relative_to(base)).read_bytes(),str(f)
    evidence=json.loads((ROOT/'build-evidence.json').read_text());evidence.update(report);evidence.update(source_dependencies_checked=count,client_version=VERSION,bridge_version=BRIDGE_VERSION)
    (ROOT/'build-evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    archive(ROOT/'source/XBMC-360-Jellyfin360-source.zip',[(f,'XBMC-360-Jellyfin360-source/'+f.relative_to(source).as_posix()) for f in files(source)])
    (ROOT/'source/SOURCE.json').write_text(json.dumps(dict(version=VERSION,sha256=digest(ROOT/'source/XBMC-360-Jellyfin360-source.zip'),upstream_commit='20658be9228c7d433300e498f4fd5804a052a275',complete_modified_source=True),indent=2)+'\n')
    print('Exact corresponding source archived',flush=True)
    stage=out/'usb-stage'
    if stage.exists():shutil.rmtree(stage)
    package(xex,source,None,stage)
    runtime=ROOT/'USB/Jellyfin360'
    if runtime.exists():shutil.rmtree(runtime)
    stage.rename(runtime)
    # Named launches make it possible to distinguish this executable from an old dashboard shortcut.
    for name in ['Jellyfin360-v0.13.4.xex','Jellyfin360-Playback-Test-v0.13.4.xex']:shutil.copy2(xex,runtime/name)
    (runtime/'BUILD-0.13.4.txt').write_text('Jellyfin360 0.13.4\nXEX SHA256: '+digest(xex)+'\n')
    # Small updates include only owned skin overlays, keymap and the executable.
    entries=[(xex,'USB/Jellyfin360/default.xex')]
    for name in ['Jellyfin360-v0.13.4.xex','Jellyfin360-Playback-Test-v0.13.4.xex','BUILD-0.13.4.txt']:entries.append((runtime/name,'USB/Jellyfin360/'+name))
    for f in files(ROOT/'native/diagnostics'):entries.append((f,'USB/Jellyfin360/diagnostics/'+f.relative_to(ROOT/'native/diagnostics').as_posix()))
    for name in ['COPYING','JELLYFIN360-CHANGES.txt','INSTALL.txt']:entries.append((runtime/name,'USB/Jellyfin360/'+name))
    entries.append((source/'system/keymap.xml','USB/Jellyfin360/system/keymap.xml'))
    for f in files(ROOT/'native/skin'):entries.append((f,'USB/Jellyfin360/skins/PM3.HD/'+f.relative_to(ROOT/'native/skin').as_posix()))
    app=out/'Jellyfin360-SignIn-Update.zip';archive(app,entries)
    with zipfile.ZipFile(app) as z:
        forbidden={'jellyfin360.xml','jellyfin360-settings.xml','settings.xml','sources.xml','connection.json','series-progress.json'}
        assert not any(Path(n).name in forbidden or '/theme/' in n or '.backup' in n.lower() for n in z.namelist())
        assert digest(xex)==hashlib.sha256(z.read('USB/Jellyfin360/default.xex')).hexdigest()
        for f in files(ROOT/'native/skin'):assert z.read('USB/Jellyfin360/skins/PM3.HD/'+f.relative_to(ROOT/'native/skin').as_posix())==f.read_bytes()
    print('Preserving app update archived',app.stat().st_size,flush=True)
    shutil.copy2(ROOT/'Jellyfin360-ZimaOS.yml',out/'Jellyfin360-ZimaOS.yml')
    bridge_entries=[(ROOT/'Jellyfin360-ZimaOS.yml','Jellyfin360-ZimaOS-App/Jellyfin360-ZimaOS.yml'),(ROOT/'PAIRING-UPDATE.md','Jellyfin360-ZimaOS-App/INSTALL.txt'),(ROOT/'COPYING','Jellyfin360-ZimaOS-App/COPYING')]
    bridge_entries += [(f,'Jellyfin360-ZimaOS-App/bridge/'+f.relative_to(ROOT/'bridge').as_posix()) for f in files(ROOT/'bridge')]
    bridge_entries += [(f,'Jellyfin360-ZimaOS-App/zimaos/'+f.relative_to(ROOT/'zimaos').as_posix()) for f in files(ROOT/'zimaos')]
    archive(out/'Jellyfin360-ZimaOS-App.zip',bridge_entries)
    (ROOT/'SHA256SUMS').write_text(''.join(digest(f)+'  '+f.relative_to(ROOT).as_posix()+'\n' for f in files(ROOT) if f.name!='SHA256SUMS'))
    archive(out/'Jellyfin360-Prototype.zip',[(f,'Jellyfin360-Prototype/'+f.relative_to(ROOT).as_posix()) for f in files(ROOT)])
    final=dict(version=VERSION,bridge_version=BRIDGE_VERSION,bridge_update_required=False,xex_sha256=digest(xex),source_sha256=digest(ROOT/'source/XBMC-360-Jellyfin360-source.zip'),compiled_units=units,compiler_dependency_records=count,pairing_preferences_theme_omitted_from_update=True,console_tested=False,artifacts={f.name:dict(bytes=f.stat().st_size,sha256=digest(f)) for f in sorted(out.glob('*')) if f.is_file()})
    (out/'release-verification.json').write_text(json.dumps(final,indent=2)+'\n')
    print(json.dumps(final,indent=2),flush=True)

if __name__=='__main__':main()
