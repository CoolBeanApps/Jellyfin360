from pathlib import Path
import sys,xml.etree.ElementTree as E
from PIL import Image
source=Path(sys.argv[1]) if len(sys.argv)>1 else Path('client')
root=source/'skins/PM3.HD'
actual=E.parse(root/'Fonts.xml');assert (root/'Fonts.xml').read_bytes()==(root/'Font.xml').read_bytes()
fonts={f.findtext('name') for f in actual.findall('.//font')}
for fs in actual.findall('fontset'):
 for f in fs.findall('font'):
  assert f.findtext('filename') in {'LiberationSans-Regular.ttf','LiberationMono-Regular.ttf'};assert f.findtext('aspect')=='1'
  assert (root/'fonts'/f.findtext('filename')).is_file()
manager=(source/'xbmc360/guilib/GUIFontManager.cpp').read_text();assert 'GetSkinPath("Fonts.xml"' in manager
names=['Home.xml','JellyfinControls.xml','JellyfinLoading.xml','JellyfinOptions.xml','JellyfinArtwork.xml','JellyfinCaptionStyle.xml','JellyfinCaptionColor.xml','JellyfinLiveFavorites.xml','JellyfinBugReport.xml','VideoFullScreen.xml','DialogOK.xml','DialogKeyboard.xml','DialogSelect.xml','DialogVolumeBar.xml','DialogSeekBar.xml']
for name in names:
 r=E.parse(root/name).getroot();ids=[c.get('id') for c in r.findall('.//control') if c.get('id')];assert len(ids)==len(set(ids)),name
 for font in r.findall('.//font'):assert font.text in fonts,(name,font.text)
 for c in r.findall('.//control[@type="button"]'):
  for key in ['onleft','onright','onup','ondown']:assert c.findtext(key) in ids,(name,c.get('id'),key,c.findtext(key))
 for texture in r.findall('.//texture')+r.findall('.//texturefocus')+r.findall('.//texturenofocus'):
  if (texture.text or '').startswith('jf-'):assert (root/'media'/texture.text).is_file(),(name,texture.text)
  for key in ['diffuse','fallback']:
   value=texture.get(key,'')
   if value.startswith('jf-'):assert (root/'media'/value).is_file(),(name,key,value)
 print(name,'IDs, font roles, navigation targets and custom texture files checked')
home=E.parse(root/'Home.xml')
for id in range(600,605):
 c=home.find('.//control[@id="%d"]'%id);assert c.get('type')=='fixedlist' and c.findtext('focusposition')=='0' and c.findtext('movement')=='0'
 for layout in ['itemlayout','focusedlayout']:
  image=next(n for n in c.findall(layout+'/control[@type="image"]') if n.findtext('texture')=='$INFO[ListItem.Thumb]')
  aspect=float(image.findtext('width'))/float(image.findtext('height'));assert abs(aspect-(16/9 if id in [600,601,604] else 2/3))<.001
  if layout=='focusedlayout':assert c.findtext(layout+'/control/visible')=='Control.HasFocus(%d)'%id
assert home.find('.//control[@id="1510"]') is not None
assert len([c for c in home.findall('.//control[@type="button"]') if 1600<=int(c.get('id'))<1640])==40
assert home.findtext('.//control[@id="1301"]/width')=='218'
assert home.findtext('.//control[@id="1302"]/width')==home.findtext('.//control[@id="1302"]/height')=='56'
assert home.find('.//control[@id="1403"]') is None
for name in ['jf-background.png','jf-sidebar.png','jf-panel.png']:
 im=Image.open(root/'media'/name).convert('RGB');assert all(max(p)<45 for p in im.getdata())
for name in ['jf-player-vignette.png','jf-hero-shade.png','jf-rail-shade.png']:
 im=Image.open(root/'media'/name).convert('RGBA');assert im.getextrema()[3][1]>=200 and im.getextrema()[3][0]<100
mask=Image.open(root/'media/jf-rounded-wide-mask.png').convert('RGBA');assert mask.getpixel((0,0))[3]==0
pans = []
for control in E.parse(root/'JellyfinArtwork.xml').findall('.//control[@type="image"]'):
 pan = control.find('animation[@effect="slide"]')
 if pan is None:
  continue
 pans.append(pan)
 assert control.find('texture').get('pixelalign') == 'false'
 assert pan.get('tween') == 'linear'
 x, y = (float(control.findtext(axis)) for axis in ('posx', 'posy'))
 width, height = (float(control.findtext(axis)) for axis in ('width', 'height'))
 for endpoint in ('start', 'end'):
  dx, dy = (float(value) for value in pan.get(endpoint).split(','))
  assert x + dx <= 0 and y + dy <= 0 and x + dx + width >= 1280 and y + dy + height >= 720
assert len(pans) == 2
for name in ['JellyfinControls.xml','JellyfinOptions.xml']:
 assert any(t.text=='jf-player-vignette.png' for t in E.parse(root/name).findall('.//texture'))
style=E.parse(root/'JellyfinCaptionStyle.xml').find('controls/control/texture');assert style.text=='jf-white.png' and style.get('colordiffuse')=='ff101014'
assert E.parse(root/'DialogSeekBar.xml').findtext('visible')=='false'
full=E.parse(root/'VideoFullScreen.xml');assert len([n for n in full.findall('.//font') if (n.text or '').startswith('caption')])==27
keys=E.parse(source/'system/keymap.xml')
assert [keys.findtext('Home/gamepad/'+k) for k in ['X','Y','start']]==['Backspace','Shift','Enter']
for k in ['leftthumbstickleft','leftthumbstickright','leftthumbstickup','leftthumbstickdown','dpadup','dpaddown']:assert keys.findtext('FullscreenVideo/gamepad/'+k)=='OSD'
shader=(source/'xbmc360/guilib/GUITextureD3D.cpp').read_text();assert shader.count('color *= InputColor;')==2 and 'SetPixelShaderConstantF(10,inputColor,1)' in shader
app=(source/'xbmc360/Application.cpp').read_text();assert 'XEnableScreenSaver(hold?FALSE:TRUE)' in app and 'g_fontManager.LoadFonts("Default")' in app
print('Runtime Fonts.xml and bundled TTF, single active fixed shelf border, 16:9/portrait card geometry, compact QWERTY search, dark assets, player vignettes, caption size/style previews, screensaver pans, controller mappings and GPU tint contract checked')

assert keys.findtext("FullscreenVideo/gamepad/dpadleft")=="StepBack"
assert keys.findtext("FullscreenVideo/gamepad/dpadright")=="StepForward"
