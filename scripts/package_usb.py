#!/usr/bin/env python3
"""Make a USB folder only from a newly built, validated native executable."""
import argparse
from pathlib import Path
import shutil
import struct


def package(binary, runtime, config, dest):
    data = binary.read_bytes()
    if len(data)<24 or data[:4]!=b"XEX2" or not struct.unpack_from(">I",data,4)[0]&1:
        raise ValueError("Input is not an executable XEX2 image")
    if not (runtime/"JELLYFIN360-CHANGES.txt").is_file():
        raise ValueError("Use the patched build tree, not a stock XBMC-360 release")
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Choose a new or empty output folder")
    dest.mkdir(parents=True,exist_ok=True)
    for name in ("language","media","skins","system","web","diagnostics"):
        if (runtime/name).is_dir():shutil.copytree(runtime/name,dest/name)
    for name in ("settings.xml","sources.xml"):
        shutil.copyfile(runtime/name,dest/name)
    # Pairing creates this file. Only include it when explicitly requested.
    if config is not None:shutil.copyfile(config,dest/"jellyfin360.xml")
    shutil.copyfile(binary,dest/"default.xex")
    shutil.copyfile(Path(__file__).resolve().parent.parent/"COPYING",dest/"COPYING")
    (dest/"JELLYFIN360-CHANGES.txt").write_bytes((runtime/"JELLYFIN360-CHANGES.txt").read_bytes())
    (dest/"INSTALL.txt").write_text((Path(__file__).resolve().parent.parent/"PAIRING-UPDATE.md").read_text())
    print("USB folder created:",dest)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--xex",type=Path,required=True)
    parser.add_argument("--runtime",type=Path,required=True)
    parser.add_argument("--config",type=Path,help="Optional personal connection; omit for updates to preserve saved pairing")
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    package(a.xex,a.runtime,a.config,a.output)
