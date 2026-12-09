#!/usr/bin/env python3
"""Publish matching Xbox assets with the correct GitHub release channel."""
import argparse,json,pathlib,subprocess
from make_update_manifest import make,NAME
p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=pathlib.Path);p.add_argument('--repo',default='CoolBeanApps/Jellyfin360');p.add_argument('--target',default='main');p.add_argument('--notes-file',type=pathlib.Path);p.add_argument('--publish',action='store_true',help='Publish now; otherwise create a draft for review');a=p.parse_args()
manifest=a.package.parent/NAME;m=make(a.package,manifest);tag='v'+m['version'];notes=a.notes_file or a.package.parent/'release-notes.txt'
if not a.notes_file:notes.write_text('Unofficial JFin 360 '+m['version']+'\n\nBridge-free Xbox 360 client with separate Official and Developer update channels. Copy the complete install folder for the initial installation. Use a manual install when upgrading from a build with the previous packaging. Later updates are available through Settings > Connection & updates.\n\nThis package contains a native Xbox client and installer. Physical console update/restart testing remains required; see VALIDATION.md in the package.\n')
if not notes.is_file():p.error('Release notes file does not exist.')
cmd=['gh','release','create',tag,str(a.package),str(manifest),'--repo',a.repo,'--target',a.target,'--title','Unofficial JFin 360 '+m['version'],'--notes-file',str(notes)]
if m['channel']=='developer':cmd.append('--prerelease')
else:cmd+=['--latest']
if not a.publish:cmd.append('--draft')
subprocess.run(cmd,check=True)
print('Published' if a.publish else 'Created draft',m['channel'],'release',tag)
