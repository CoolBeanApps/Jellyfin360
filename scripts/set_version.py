#!/usr/bin/env python3
"""Select the compiled version and its separate GitHub update channel."""
import argparse,pathlib,re
p=argparse.ArgumentParser(description=__doc__);p.add_argument('version');p.add_argument('--channel',choices=['official','developer'],required=True);p.add_argument('--source',type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[1]);a=p.parse_args()
version=a.version.removeprefix('v');match=re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?',version)
if not match or len(version)>=96 or any(int(x)>999999 for x in match.groups()[:3]):p.error('Use a valid three-part semantic version.')
pre=match.group(4)
if bool(pre)!=(a.channel=='developer'):p.error('Developer versions need a prerelease suffix; Official versions must have none.')
if pre and any(x.isdigit() and len(x)>1 and x[0]=='0' for x in pre.split('.')):p.error('Prerelease numbers cannot have leading zeros.')
path=a.source/'xbmc360/jellyfin360/Version.h';path.write_text('// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.\n#pragma once\n#define JF360_APP_NAME "Unofficial JFin 360"\n#define JF360_VERSION "'+version+'"\n#define JF360_BUILD_CHANNEL "'+a.channel+'"\n#define JF360_UPDATER_FORMAT 1\n');print('Compiled release:',a.channel,version)
