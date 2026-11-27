from pathlib import Path
import sys
SRC=Path(sys.argv[1])
SKIN=SRC/'skins/PM3.HD'
import xml.etree.ElementTree as E
from PIL import Image
home=E.parse(SKIN/'Home.xml').getroot()
ids={c.get('id') for c in home.findall('.//control') if c.get('id')}
assert not {'1640','1641','1642'}&ids
for n in range(40):
 c=home.find('.//control[@id="%d"]'%(1600+n));assert float(c.findtext('width'))>=34 and c.findtext('textoffsetx')=='0' and c.findtext('font')=='fontKey'
back=next(c for c in home.find('controls').findall('control') if c.findtext('texture')=='$INFO[Window(Home).Property(jf.backdrop)]')
assert [back.findtext(k) for k in ['posx','posy','width','height']]==['0','0','1280','720']
buttons=home.find('.//control[@id="1400"]').findall('control[@type="button"]')
assert len(buttons)==17
rects=[]
for c in buttons:
 x,y,w,h=[float(c.findtext(k)) for k in ['posx','posy','width','height']];assert x>=128 and y+h<=720 and x+w<=1280;rects.append((c.get('id'),x,y,x+w,y+h))
for i,a in enumerate(rects):
 for b in rects[i+1:]:assert max(a[1],b[1])>=min(a[3],b[3]) or max(a[2],b[2])>=min(a[4],b[4]),(a,b)
assert home.find('.//control[@id="1320"]/autoscroll').get('delay')=='5000'
assert home.find('.//control[@id="1301"]/ondown').text=='1322'
player=E.parse(SKIN/'JellyfinControls.xml').getroot()
for n in range(30,94):
 c=player.find('.//control[@id="%d"]'%n)
 assert c is not None and c.findtext('width')=='5' and c.findtext('height')=='5' and c.findtext('texture')=='jf-dot.png'
assert {a.text for a in player.findall('animation')}=={'WindowOpen','WindowClose'}
for id in ['1304','1305']:
 c=home.find('.//control[@id="%s"]'%id);assert c is not None and c.find('visible') is not None
for focused in home.findall('.//focusedlayout'):
 for label in focused.findall('.//control[@type="label"]'):
  if 'ListItem.Label' in label.findtext('label',''):assert label.findtext('scroll')=='true'
fullscreen=E.parse(SKIN/'VideoFullScreen.xml')
for id in ['680','681']:
 c=fullscreen.find('.//control[@id="%s"]'%id);assert c is not None and '!Window.IsVisible(13700)' in c.findtext('visible')
assert {c.get('id') for c in player.findall('.//control[@type="button"]')}=={'1','2','3','4','5','6','20'}
assert 'jf.hasnext' in player.find('.//control[@id="4"]/visible').text
alltext=' '.join(c.text or '' for c in player.findall('.//label'));assert not any(s in alltext.lower() for s in ['stop','volume','seek to','available locally','hide controls','controlhint','seekpreview'])
assert 'jf.currenttime' in alltext and 'jf.totaltime' in alltext
music=E.parse(SKIN/'JellyfinMusic.xml').getroot();art=next(c for c in music.findall('.//control[@id="1710"]/control') if c.findtext('texture')=='$INFO[Window(Home).Property(jf.musiccover)]');assert art.findtext('width')==art.findtext('height')
assert E.parse(SKIN/'JellyfinLoading.xml').find('.//control[label="$INFO[Window(Home).Property(jf.phase)]"]/visible').text.endswith('true)')
assert E.parse(SKIN/'VideoFullScreen.xml').find('.//control[@id="670"]/animation[@effect="slide"]') is not None
for key in ['a','b','x','y']:assert (SKIN/'media'/('jf-pad-'+key+'.png')).is_file()
for name in ['jf-button-focus.png','jf-action-focus.png']:
 im=Image.open(SKIN/'media'/name).convert('RGBA');assert im.getpixel((im.width//2,im.height//2))[3]>240,name
print('0.13 layout checks passed: full-frame art, 17 nonoverlapping settings rows, roomy keys, raw-shortcut badges, 5-second description delay, focusable credits, minimal transport, conditional Next, rating slide and square music art.')
