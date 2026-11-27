#!/usr/bin/env python3
"""Apply Jellyfin360 changes to the pinned, included XBMC-360 source."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import xml.etree.ElementTree as ET
import zipfile
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
COMMIT = "20658be9228c7d433300e498f4fd5804a052a275"
NS = "http://schemas.microsoft.com/developer/msbuild/2003"


def replace_once(path, before, after):
    text = path.read_text(encoding="utf-8-sig")
    if text.count(before) != 1:
        raise RuntimeError("Patch anchor missing or ambiguous in " + str(path))
    path.write_text(text.replace(before, after), encoding="utf-8")


def extract(archive, dest):
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Choose a new or empty build-source directory")
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir():
                continue
            if ".." in path.parts or path.is_absolute():
                raise ValueError("Unsafe source archive path")
            target = dest.joinpath(*path.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))


def prepare(dest):
    exact = ROOT / "source/XBMC-360-Jellyfin360-source.zip"
    source_lock = ROOT / "source/SOURCE.json"
    if exact.is_file() and source_lock.is_file():
        if hashlib.sha256(exact.read_bytes()).hexdigest() != json.loads(source_lock.read_text())["sha256"]:
            raise ValueError("Included corresponding source checksum mismatch")
        extract(exact, dest)
        print("Exact native source prepared at", dest)
        return
    archive = ROOT / "vendor/XBMC-360-20658be.zip"
    lock = json.loads((ROOT/"vendor/UPSTREAM.json").read_text("utf-8"))
    expected = lock["archive_sha256"]
    if not archive.is_file():
        archive.parent.mkdir(exist_ok=True)
        temporary=archive.with_suffix(".download")
        try:
            print("Downloading pinned XBMC-360 source (about 106 MiB)...",flush=True)
            with urllib.request.urlopen(lock["source_archive_url"],timeout=30) as response, temporary.open("wb") as out:
                shutil.copyfileobj(response,out)
            if hashlib.sha256(temporary.read_bytes()).hexdigest()!=expected:
                raise ValueError("Downloaded source archive checksum mismatch")
            temporary.replace(archive)
        finally:
            temporary.unlink(missing_ok=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("Pinned source archive checksum mismatch")
    extract(archive, dest)
    module = dest / "xbmc360/jellyfin360"
    module.mkdir(exist_ok=True)
    for name in ("Protocol.h", "Protocol.cpp", "JellyfinDirectory.h", "JellyfinDirectory.cpp"):
        shutil.copyfile(ROOT/"native"/name, module/name)
    factory = dest / "xbmc360/filesystem/DirectoryFactory.cpp"
    replace_once(factory, '#include "DirectoryFactory.h"', '#include "DirectoryFactory.h"\n#include "jellyfin360/JellyfinDirectory.h"')
    replace_once(factory, 'if (strProtocol == "special") return new CSpecialProtocolDirectory();',
                 'if (strProtocol == "special") return new CSpecialProtocolDirectory();\n\tif (strProtocol == "jellyfin") return new CJellyfinDirectory();')
    app = dest / "xbmc360/Application.cpp"
    replace_once(app, '#include "Application.h"', '#include "Application.h"\n#include "jellyfin360/JellyfinDirectory.h"')
    replace_once(app, 'void CApplication::ProcessSlow()\n{',
                 'void CApplication::ProcessSlow()\n{\n\tJF360::PollPlayback(IsPlaying() ? m_itemCurrentFile->GetPath().c_str() : "", GetTime(), IsPlaying(), m_pPlayer && m_pPlayer->IsPaused());')
    builtins = dest / "xbmc360/interfaces/Builtins.cpp"
    replace_once(builtins, '#include "Builtins.h"', '#include "Builtins.h"\n#include "jellyfin360/JellyfinDirectory.h"')
    replace_once(builtins, 'const BUILT_IN commands[] = {',
                 'const BUILT_IN commands[] = {\n\t{ "JellyfinSearch", false, "Search the Jellyfin library" },\n\t{ "JellyfinSetup", false, "Configure the Jellyfin360 bridge" },')
    replace_once(builtins, 'if (execute.Equals("reboot") || execute.Equals("restart"))',
                 'if (execute.Equals("jellyfinsearch")) { JF360::Search(); }\n\telse if (execute.Equals("jellyfinsetup")) { JF360::Setup(); }\n\telse if (execute.Equals("reboot") || execute.Equals("restart"))')
    project = dest / "xbmc360/xbmc360.vcxproj"
    ET.register_namespace("", NS)
    tree = ET.parse(project)
    group = ET.SubElement(tree.getroot(), "{"+NS+"}ItemGroup")
    for name in ("Protocol.cpp", "JellyfinDirectory.cpp"):
        ET.SubElement(group, "{"+NS+"}ClCompile", Include="jellyfin360\\"+name)
    for name in ("Protocol.h", "JellyfinDirectory.h"):
        ET.SubElement(group, "{"+NS+"}ClInclude", Include="jellyfin360\\"+name)
    tree.write(project, encoding="utf-8", xml_declaration=True)
    # The evaluator uses C99 declarations and bool; the stock Xbox 360 C
    # frontend is C89. Its public header supplies the C linkage for callers.
    evaluator = dest/"sources/360MilkDrop2/360MilkDrop2.vcxproj"
    evaluator_tree = ET.parse(evaluator)
    for item in evaluator_tree.getroot().findall("{"+NS+"}ItemGroup/{"+NS+"}ClCompile"):
        name = item.get("Include", "")
        if name.startswith("projectm-eval\\") and name.endswith(".c"):
            ET.SubElement(item, "{"+NS+"}CompileAs").text = "CompileAsCpp"
    evaluator_tree.write(evaluator, encoding="utf-8", xml_declaration=True)
    autoinit = dest/"libraries/libmicrohttpd/include/autoinit_funcs.h"
    text = autoinit.read_text("utf-8")
    pragma = "  __pragma (section (S,long,read)) \\\n"
    if text.count(pragma) != 2:
        raise RuntimeError("Unexpected libmicrohttpd initializer macros")
    text = text.replace(pragma, "  W32_AUTOINIT_SECTION(S) \\\n")
    helper = (
        "/* Match Xbox 360 CRT table attributes so Xapi startup runs these callbacks. */\n"
        "#ifdef _XBOX\n#define W32_AUTOINIT_SECTION(S) __pragma (section (S,long,read,write))\n"
        "#else\n#define W32_AUTOINIT_SECTION(S) __pragma (section (S,long,read))\n#endif\n\n"
    )
    text = text.replace("#define W32_VFPTR_IN_SEG(S,F)", helper+"#define W32_VFPTR_IN_SEG(S,F)")
    autoinit.write_text(text, "utf-8")
    xex_settings = ET.parse(dest/"xbmc360/xex.xml")
    ET.SubElement(xex_settings.getroot(), "titleid", id="0x4A463336")
    xex_settings.write(dest/"xbmc360/xex.xml", encoding="utf-8", xml_declaration=True)
    # A dedicated home page; all playback, decoding and controller navigation stay native.
    keyboard = dest/"xbmc360/guilib/dialogs/GUIDialogKeyboard.cpp"
    replace_once(keyboard, 'if (action.GetID() == ACTION_BACKSPACE)',
        "if (action.GetButtonCode() == KEY_BUTTON_X) { Backspace(); }\n\telse if (action.GetButtonCode() == KEY_BUTTON_Y) { Character(L' '); }\n\telse if (action.GetButtonCode() == KEY_BUTTON_START) { OnOK(); }\n\telse if (action.GetButtonCode() == KEY_BUTTON_LEFT_SHOULDER) { OnShift(); }\n\telse if (action.GetID() == ACTION_BACKSPACE)")
    keymap = dest/"system/keymap.xml"
    replace_once(keymap, '</keymap>', '<VirtualKeyboard><gamepad><X>Left</X><Y>Right</Y><start>Select</start><leftshoulder>Info</leftshoulder><B>Back</B></gamepad></VirtualKeyboard></keymap>')
    home = (ROOT/"native/Home.xml").read_bytes()
    (dest/"skins/PM3.HD/Home.xml").write_bytes(home)
    shutil.copytree(ROOT/"native/skin", dest/"skins/PM3.HD", dirs_exist_ok=True)
    shutil.copyfile(ROOT/"native/jellyfin360.xml.example", dest/"jellyfin360.xml")
    settings = ET.parse(dest/"settings.xml")
    look = settings.getroot().find("lookandfeel")
    if look is None:
        look = ET.SubElement(settings.getroot(), "lookandfeel")
    element = look.find("skin")
    if element is None:
        element = ET.SubElement(look, "skin")
    element.text = "PM3.HD"
    settings.write(dest/"settings.xml", encoding="utf-8", xml_declaration=True)
    sources = ET.Element("sources")
    for category in ("video", "music", "files"):
        section = ET.SubElement(sources, category)
        ET.SubElement(section, "default").text = "Jellyfin"
        source = ET.SubElement(section, "source")
        ET.SubElement(source, "name").text = "Jellyfin"
        ET.SubElement(source, "path").text = "jellyfin://root/"
    ET.ElementTree(sources).write(dest/"sources.xml", encoding="utf-8", xml_declaration=True)
    (dest/"JELLYFIN360-CHANGES.txt").write_text(
        "Jellyfin360 additions to XBMC-360 source commit "+COMMIT+"\n"
        "Native directory provider, connection/search builtins, playback reporting, and Jellyfin TV-inspired home/poster browser.\n"
        "No Python GUI/plugin interfaces are used. Requires Xbox 360 XDK to build.\n")
    # Complete files are applied last so legacy patch anchors never overwrite 0.5 changes.
    shutil.copytree(ROOT/"native/patches", dest, dirs_exist_ok=True)
    print("Native source prepared at", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    prepare(args.destination.resolve())
