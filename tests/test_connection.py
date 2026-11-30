"""Run production direct-account save/load functions with host file adapters."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get("JF360_SOURCE_ROOT", ROOT / "work/native"))


class ConnectionTests(unittest.TestCase):
    def test_atomic_save_backup_and_bridge_separation(self):
        source = (SOURCE / "xbmc360/jellyfin360/JellyfinDirectory.cpp").read_text()
        functions = source[source.index("bool ReadConnectionFile("):source.index("void Open(")]
        pre = r'''
#include <cstdio>
#include <fstream>
#include <cassert>
#include "jellyfin360/Protocol.h"
#include "tinyxml.h"
const int FALSE=0,MOVEFILE_REPLACE_EXISTING=1;
bool failMove=false;
bool CopyFileA(const char* a,const char* b,int){std::ifstream in(a,std::ios::binary);if(!in)return false;std::ofstream out(b,std::ios::binary);out<<in.rdbuf();return out.good();}
bool MoveFileExA(const char* a,const char* b,int){if(failMove){failMove=false;return false;}return std::rename(a,b)==0;}
void DeleteFileA(const char* p){std::remove(p);}
'''
        cases = r'''
void write(const char* p,const char* v){std::ofstream f(p);f<<v;assert(f.good());}
int main(){
 JF360::Config c;c.server="http://127.0.0.1:8096/jellyfin";c.token="fixture-token-0123456789";c.userId="fixture-user";c.deviceId="fixture-device";c.username="Chris & Unicode";
 JF360::Config loaded;
 // Old bridge pairing must never be treated as a Jellyfin access token.
 write("D:\\jellyfin360.xml","<jellyfin360><bridge>http://127.0.0.1:8098</bridge><key>old-bridge-key</key></jellyfin360>");
 assert(!LoadConnection(loaded));
 assert(SaveConnection(c));assert(LoadConnection(loaded));assert(loaded.token==c.token&&loaded.server==c.server&&loaded.username==c.username);
 // A truncated connection file is recovered from the last valid direct login.
 write("D:\\jellyfin360-direct.xml","broken");assert(LoadConnection(loaded)&&loaded.token==c.token);
 // An interrupted replacement preserves the last successfully saved account.
 JF360::Config next=c;next.token="replacement-token";failMove=true;assert(!SaveConnection(next));assert(LoadConnection(loaded)&&loaded.token==c.token);
 // Saved files contain a token, device ID and user ID, never a password field.
 std::ifstream in("D:\\jellyfin360-direct.xml");std::string text((std::istreambuf_iterator<char>(in)),std::istreambuf_iterator<char>());assert(text.find("<mode>direct</mode>")!=std::string::npos&&text.find("password")==std::string::npos);
 return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix="jf360-save-") as directory:
            out = Path(directory)
            for p in (SOURCE / "xbmc360/guilib/tinyxml").iterdir():
                if p.is_file():
                    shutil.copy2(p, out / p.name)
            p = out / "tinyxml.cpp"
            p.write_text(p.read_text().replace("#define USE_XBMC_FILESYSTEM", "// Host uses stdio"))
            cpp = out / "save.cpp"
            cpp.write_text(pre + functions + cases)
            exe = out / "save"
            subprocess.run(["g++", "-std=c++03", "-O1", "-I" + str(out), "-I" + str(SOURCE / "xbmc360"),
                            str(cpp), str(SOURCE / "xbmc360/jellyfin360/Protocol.cpp"),
                            str(SOURCE / "xbmc360/jellyfin360/DirectClient.cpp"),
                            str(out / "tinyxml.cpp"), str(out / "tinyxmlparser.cpp"),
                            str(out / "tinyxmlerror.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=out, check=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
