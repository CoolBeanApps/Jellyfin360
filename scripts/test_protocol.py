#!/usr/bin/env python3
"""Compile the production C++ protocol parser against the upstream TinyXML."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent.parent


def compile_probe(source, output):
    with tempfile.TemporaryDirectory(prefix="jf360-tinyxml-") as t:
        temp=Path(t)
        tiny=source/"xbmc360/guilib/tinyxml"
        for file in tiny.glob("*"):
            if file.is_file():shutil.copyfile(file,temp/file.name)
        # Host-test adaptation only: use stdio instead of Xbox filesystem wrappers.
        cpp=temp/"tinyxml.cpp"
        cpp.write_text(cpp.read_text().replace("#define USE_XBMC_FILESYSTEM","// Host test: no Xbox filesystem wrappers"))
        command=["g++","-std=c++03","-O2","-I"+str(ROOT/"native"),"-I"+str(source/"xbmc360"),
                 str(ROOT/"native/Protocol.cpp"),str(ROOT/"native/protocol_probe.cpp"),
                 str(cpp),str(temp/"tinyxmlparser.cpp"),str(temp/"tinyxmlerror.cpp"),"-o",str(output)]
        subprocess.run(command,check=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();compile_probe(a.source,a.output)
    print("Native protocol test executable compiled:",a.output)
