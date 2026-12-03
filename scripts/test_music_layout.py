"""Check the final music skin against native alignment and transport bounds."""
from pathlib import Path
import argparse
import xml.etree.ElementTree as E
from PIL import Image, ImageFont

p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--music-xml',type=Path);a=p.parse_args();S=a.source;K=S/'skins/PM3.HD';music=E.parse(a.music_xml or K/'JellyfinMusic.xml');home=E.parse(K/'Home.xml')
fonts={f.findtext('name'):int(f.findtext('size')) for f in E.parse(K/'Fonts.xml').find('fontset').findall('font')}
def box(c):return [float(c.findtext(k)) for k in ['posx','posy','width','height']]
ids=[c.get('id') for c in music.findall('.//control') if c.get('id')];assert len(ids)==len(set(ids))
buttons=music.findall('.//control[@type="button"]')
assert {c.get('id') for c in buttons}=={'20','25'}
assert not music.findall('.//control[texture="jf-control-selector.png"]')
assert not [c for c in music.findall('.//control[@type="image"]') if c.findtext('texture','').startswith('jf-icon-')]
assert not [c for c in music.findall('./controls/control') if c.get('type')!='group' and 540<=float(c.findtext('posy','-1'))<618]
for c in music.findall('.//control'):
    for tag in ['texture','texturebg','midtexture','texturefocus','texturenofocus']:
        value=c.findtext(tag,'')
        if value.startswith('jf-'):assert (K/'media'/value).is_file(),value
    if c.find('font') is not None:assert c.findtext('font') in fonts
for group in ['1710','1711']:
    art=music.find('.//control[@id="%s"]/control[@type="image"]'%group);assert box(art)[2]==box(art)[3]
duration=next(c for c in music.findall('.//control[@type="label"]') if 'jf.totaltime' in c.findtext('label',''));assert duration.findtext('align')=='right' and box(duration)[0]==1196 # native right-aligned labels use right-edge posx
progress=music.find('.//control[@id="21"]');assert box(progress)==[84,667,1112,5];assert Image.open(K/'media'/progress.findtext('texturebg')).size==Image.open(K/'media'/progress.findtext('midtexture')).size
assert music.find('.//control[@id="24"]') is not None
for id in ['614','615','616']:assert home.find('.//control[@id="%s"]'%id) is not None
rows=home.find('.//control[@id="613"]');assert rows.get('type')=='list' and rows.findtext('onup')=='614';assert rows.find('focusedlayout/control/texture').get('colordiffuse')=='$INFO[Window(Home).Property(jf.selector)]'
assert 'Control.HasFocus(613)'==rows.findtext('focusedlayout/control/visible')
print('Music layout passed: native transport ownership, no XML row decorations, square cover/split artwork, native right-edge duration, aligned timeline/seek thumb and focusable song rows.')
