from pathlib import Path
import sys
SRC=Path(sys.argv[1])
SKIN=SRC/'skins/PM3.HD'
import xml.etree.ElementTree as E
fonts={f.findtext('name') for f in E.parse(SKIN/'Fonts.xml').findall('.//font')}
for name in ['JellyfinMusic.xml','JellyfinIntro.xml','JellyfinDebug.xml']:
 r=E.parse(SKIN/name).getroot();ids={c.get("id") for c in r.findall(".//control") if c.get("id")}
 if name=="JellyfinMusic.xml":ids.update(str(i) for i in range(1,9))
 for c in r.findall('.//control'):
  if c.find('font') is not None:assert c.findtext('font') in fonts
  if c.get('type')=='button':
   for k in ['onleft','onright','onup','ondown']:assert c.findtext(k) in ids,(name,c.get('id'),k)
  for k in ['texture','texturefocus','texturenofocus']:
   t=c.findtext(k,'')
   if t.startswith('jf-'):assert (SKIN/'media'/t).is_file(),t
 for t in r.findall('.//texture'):
  for k in ['fallback','diffuse']:
   value=t.get(k,'')
   if value.startswith('jf-'):assert (SKIN/'media'/value).is_file(),(name,k,value)
 print(name,'native font, assets and navigation checked')
