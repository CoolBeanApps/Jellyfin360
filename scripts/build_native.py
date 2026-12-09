#!/usr/bin/env python3
"""Run the real Xbox 360 build; never substitutes a different executable."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import json
import hashlib
from configure_xex import configure

CLIENT_XEX = "Unofficial-JFin-360.xex"
BUILD_VARIANT = "jfin360"

def source_fingerprint(source):
    digest=hashlib.sha256()
    roots=[source/"xbmc360",source/"libraries",source/"sources"]
    files=sorted(p for root in roots for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".cpp",".c",".h",".hpp",".vcxproj",".sln",".asm",".def"})
    for p in files:
        digest.update(p.relative_to(source).as_posix().encode()+b"\0")
        digest.update(hashlib.sha256(p.read_bytes()).digest())
    return digest.hexdigest()


def complete_report(source, xdk, output, report, wibo=None, linker=None):
    from dashboard_branding import verify
    report.update(verify(source, output / CLIENT_XEX))
    from build_update_helper import build
    helper, details = build(source, xdk, output / "helper", wibo, linker)
    target = output / "Jellyfin360-Updater.xex"
    shutil.copy2(helper, target)
    import re
    version = (source / "xbmc360/jellyfin360/Version.h").read_text()
    report["version"] = re.search(r'#define JF360_VERSION "([^"]+)"', version).group(1)
    report["channel"] = re.search(r'#define JF360_BUILD_CHANNEL "([^"]+)"', version).group(1)
    report["helper_sha256"] = details["xex_sha256"]
    report["helper_native_units"] = details["native_units"]
    report["updater_format"] = 1
    report["auto_update"] = True
    report["console_tested"] = False
    (output / "build.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True,help="Prepared source tree")
    p.add_argument("--xdk",type=Path,default=Path(os.environ["XEDK"]) if os.environ.get("XEDK") else None)
    p.add_argument("--configuration",choices=["Debug","Release"],default="Release")
    p.add_argument("--diagnose",action="store_true")
    p.add_argument("--wibo",type=Path,help="Patched Linux Wibo loader; see docs/LINUX_BUILD.md")
    p.add_argument("--linker",type=Path,help="Isolated link.exe folder with the open-source PDB shim")
    p.add_argument("--output",type=Path,help="Linux build output directory")
    p.add_argument("--jobs",type=int,default=4)
    a=p.parse_args()
    missing=[]
    if not (a.source/"JELLYFIN360-CHANGES.txt").is_file():missing.append("prepared Jellyfin360 source tree")
    if a.xdk is None:missing.append("Xbox 360 XDK path (--xdk or XEDK)")
    else:
        for name in ["bin/win32/cl.exe","bin/win32/link.exe","bin/win32/imagexex.exe","include/xbox/xtl.h","lib/xbox/xboxkrnl.lib"]:
            if not (a.xdk/name).is_file():missing.append(str(a.xdk/name))
    if os.name!="nt":
        if not a.wibo or not a.wibo.is_file():missing.append("patched Wibo loader (--wibo)")
        if not a.linker or not a.linker.is_file():missing.append("isolated Xbox 360 linker (--linker)")
        if a.configuration!="Release":missing.append("the Linux driver currently supports Release only")
    if missing:
        print("Native XEX build is blocked by these missing requirements:")
        for entry in missing:print(" - "+entry)
        print("No default.xex was generated.")
        return 2
    if a.diagnose:
        print("XDK tools found. Full compilation is still needed to validate all libraries and platform targets.")
        return 0
    from generate_embedded_skin import generate
    if (a.source / "xbmc360/jellyfin360/EmbeddedSkin.h").read_text() != generate(a.source):
        p.error("Embedded player skin is stale. Regenerate it and sync the prepared source before building.")
    source_sha=source_fingerprint(a.source.resolve())
    if os.name!="nt":
        output=(a.output or a.source.parent/"jellyfin360-native-build").resolve()
        scripts=Path(__file__).resolve().parent
        env=os.environ.copy();env["WIBO_PRECOMMIT_RW_RESERVATIONS"]="1"
        common=["--source",str(a.source.resolve()),"--xdk",str(a.xdk.resolve()),"--wibo",str(a.wibo.resolve())]
        command=[sys.executable,str(scripts/"wibo_compile.py")]+common+["--out",str(output/"objects"),"--jobs",str(a.jobs)]
        result=subprocess.run(command,env=env)
        if result.returncode:return result.returncode
        command=[sys.executable,str(scripts/"wibo_link.py")]+common+["--linker",str(a.linker.resolve()),"--objects",str(output/"objects"),"--out",str(output/"link")]
        result=subprocess.run(command,env=env)
        if result.returncode:return result.returncode
        win=lambda x:"Z:"+str(x).replace("/","\\")
        env["WIBO_PATH"]=str(a.xdk.resolve()/"bin/win32")
        raw=output/"link/Jellyfin360-raw.xex"
        command=[str(a.wibo.resolve()),str(a.xdk.resolve()/"bin/win32/imagexex.exe"),"/NOLOGO","/IN:"+win(output/"link/Jellyfin360.exe"),"/OUT:"+win(raw)]
        result=subprocess.run(command,env=env)
        if result.returncode:return result.returncode
        final=output/CLIENT_XEX
        from dashboard_branding import pe_resource_info
        report=configure(raw,final,dashboard_resource=pe_resource_info(output/"link/Jellyfin360.exe"))
        report["xex_sha256"]=hashlib.sha256(final.read_bytes()).hexdigest()
        report["console_tested"]=False
        report["variant"]=BUILD_VARIANT
        report["source_sha256"]=source_sha
        complete_report(a.source.resolve(), a.xdk.resolve(), output, report, a.wibo, a.linker)
        print("Built Xbox 360 executable:",final)
        return 0
    env=os.environ.copy();env["XEDK"]=str(a.xdk.resolve())+os.sep
    import time
    started=time.time()
    result=subprocess.run(["cmd.exe","/d","/c","Build.bat",a.configuration],cwd=a.source,env=env)
    if result.returncode:return result.returncode
    candidates=[p for p in a.source.rglob("*.xex") if p.stat().st_mtime>=started-2 and "build/native" not in p.as_posix()]
    if len(candidates)!=1:
        print("Expected exactly one freshly compiled XEX; found",len(candidates))
        print("No install package was generated.")
        return 2
    output=(a.output or a.source/"build/native").resolve();output.mkdir(parents=True,exist_ok=True)
    final=output/CLIENT_XEX
    report=configure(candidates[0],final)
    report["xex_sha256"]=hashlib.sha256(final.read_bytes()).hexdigest()
    report["console_tested"]=False
    report["variant"]=BUILD_VARIANT
    report["source_sha256"]=source_sha
    complete_report(a.source.resolve(), a.xdk.resolve(), output, report, a.wibo, a.linker)
    print("Built Xbox 360 executable:",final)
    return 0


if __name__=="__main__":raise SystemExit(main())
