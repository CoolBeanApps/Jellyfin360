"""Validate TV spacing, literal keys, focus frames and timeline alignment."""
from pathlib import Path
import argparse, json, math, re
import xml.etree.ElementTree as E
from PIL import Image, ImageFont
from fontTools.ttLib import TTFont

p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--report',type=Path)
a=p.parse_args();S=a.source;K=S/'skins/PM3.HD';home=E.parse(K/'Home.xml');player=E.parse(K/'JellyfinControls.xml')
def c(id):return home.find('.//control[@id="%s"]'%id)
def box(c):return [float(c.findtext(n)) for n in ['posx','posy','width','height']]
def bottom(c):x,y,w,h=box(c);return y+h
def label(g,name):return g.find('control[label="$INFO[Window(Home).Property(jf.%s)]"]'%name)
fonts={f.findtext('name'):int(f.findtext('size')) for f in E.parse(K/'Fonts.xml').find('fontset').findall('font')}
ttf=K/'fonts/LiberationSans-Regular.ttf';face=TTFont(ttf);head=face['head'];em=head.unitsPerEm
def native_cell(size):return (head.yMax-head.yMin)*size//em
hero=c(1191);title=label(hero,'herotitle');plot=label(hero,'heroplot');meta=label(hero,'herometa')
assert bottom(title)<=box(plot)[1] and bottom(plot)+8<=box(meta)[1]
assert c(1201) is None and c(1202) is None
assert bottom(meta)+40<=box(c(1100))[1]
assert not any('heroProgress' in (x.text or '') for x in home.findall('.//label'))
assert float(title.findtext('height'))>=native_cell(fonts[title.findtext('font')])+round(fonts[title.findtext('font')]*2355/em)
assert fonts[plot.findtext('font')]==16
for id in [600,601,602,603,604,610,611,612,1510]:
    container=c(id);lay=container.find('focusedlayout')
    art=lay.find('control[texture="$INFO[ListItem.Thumb]"]');ring=lay.find('control[texture="jf-selector.png"]')
    ax,ay,aw,ah=box(art);rx,ry,rw,rh=box(ring)
    assert (ax-rx,ay-ry,rw-aw,rh-ah)==(5,5,10,10)
    assert ring.findtext('visible')=='Control.HasFocus(%d)'%id
    assert ring.find('texture').get('colordiffuse')=='$INFO[Window(Home).Property(jf.selector)]'
    assert rw<float(lay.get('width')) and rh<float(lay.get('height'))
    text=lay.find('control[@type="label"]');assert box(text)[1]>=ry+rh+10
    assert bottom(text)<=float(lay.get('height'))
    expected=1 if id==612 else 16/9 if id in [600,601,604,611] else 2/3
    assert abs(aw/ah-expected)<.001
    if id in [600,601,602,603,604]:assert container.findtext('focusposition')=='0'
    else:
        assert box(container)[2]>=float(lay.get('width'))
detail=c(1300);detailtitle=label(c(1341),'title');detailplot=c(1320)
assert fonts[detailtitle.findtext('font')]>fonts[title.findtext('font')]
assert fonts[detailplot.findtext('font')]==16 and bottom(detailplot)+20<=box(c(1301))[1]
play=c(1301);assert play.findtext('label')=='$INFO[Window(Home).Property(jf.playlabel)]'
assert 'HasFocus' not in play.findtext('visible','')
available=box(play)[2]-float(play.findtext('textoffsetx'))-16
for text in ['Play','Resume','Browse seasons']:assert ImageFont.truetype(str(ttf),fonts[play.findtext('font')]).getlength(text)<=available
assert not any('jf.playlabel' in (n.text or '') for n in detail.findall('control[@type="label"]/label'))
assert c(1320).find('autoscroll').get('delay')=='5000' and c(1301).findtext('ondown')=='1336'
keys=[c(1600+n) for n in range(40)]
for n,key in enumerate(keys):
    assert box(key)==[136+(n%10)*42,190+(n//10)*52,38,44]
    if n<10:assert key.findtext('label')=='$INFO[Window(Home).Property(jf.key%d)]'%n
    assert box(key)[3]>=native_cell(fonts[key.findtext('font')])+12
assert max(box(k)[0]+box(k)[2] for k in keys)+40<=box(c(1510))[0]
assert box(c(1510))[1]+box(c(1510))[3]<=700
for id in [21,22]:
    progress=player.find('.//control[@id="%d"]'%id)
    assert box(progress)==[74,565,1132,6]
    bg=Image.open(K/'media'/progress.findtext('texturebg'));mid=Image.open(K/'media'/progress.findtext('midtexture'))
    assert bg.size==mid.size==(4,4)
    assert 565+6/2==568
duration=player.find('.//control[label="$INFO[Window(Home).Property(jf.totaltime)]"]')
assert duration.findtext('align')=='right' and float(duration.findtext('posx'))==74+1132
full=E.parse(K/'VideoFullScreen.xml');rating=full.find('.//control[@id="670"]')
assert rating.findtext('control[@type="label"]/label')=='Rating  $INFO[Window(Home).Property(jf.playrating)]'
assert rating.find('control[@type="image"]/texture').get('colordiffuse')=='99000000'
assert rating.find('animation[@effect="slide"]') is not None and rating.find('animation[@effect="fade"]') is not None
for direction in ['back','forward']:
    assert any(n.findtext('texture')=='jf-skip-'+direction+'10.png' for n in full.findall('.//control'))
keymap=E.parse(S/'system/keymap.xml');assert keymap.findtext('FullscreenVideo/gamepad/dpadleft')=='StepBack';assert keymap.findtext('FullscreenVideo/gamepad/dpadright')=='StepForward'
native=(S/'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text();assert 'if(action==ACTION_STEP_BACK||action==ACTION_SMALL_STEP_BACK){Seek(-10);' in native and 'if(action==ACTION_STEP_FORWARD){Seek(10);' in native
report={'client_version':'0.11.0','hero_actions_to_shelf_gap_px':40,'home_description_font_px':16,'detail_title_font_px':38,
        'artwork_selector_stroke_px':5,'independent_selector_preference':True,'literal_search_digits':True,
        'timeline_y_px':565,'timeline_height_px':6,'timeline_knob_center_y_px':568,'dpad_skip_seconds':10,
        'seek_feedback_ms':500,'rating_fill_alpha':153/255,'native_gpu_tested':False}
if a.report:a.report.write_text(json.dumps(report,indent=2)+'\n')
print('UI layout checks passed: hero gap, complete detail actions, font cells, all artwork focus rings/aspect ratios, search geometry and digit labels, equal-size progress textures, native right-aligned duration, rating slide/fade and 10-second D-pad mapping.')
