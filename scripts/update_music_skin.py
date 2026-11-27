"""Build the native music controls and library rows from the existing skin."""
from pathlib import Path
import copy
import xml.etree.ElementTree as E
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SKIN = ROOT / 'native/skin'

def sub(parent, tag, text, **attrs):
    n=E.SubElement(parent,tag,attrs);n.text=str(text);return n

def control(parent, kind, x, y, w, h, id=None, visible=None):
    c=E.SubElement(parent,'control',{'type':kind,**({'id':str(id)} if id is not None else {})})
    for k,v in [('posx',x),('posy',y),('width',w),('height',h)]:sub(c,k,v)
    if visible:sub(c,'visible',visible)
    return c

def label(parent,x,y,w,h,value,font='fontSmall',align=None):
    c=control(parent,'label',x,y,w,h);sub(c,'label',value);sub(c,'font',font);sub(c,'textcolor','fff4f4f7');sub(c,'shadowcolor','ff000000');sub(c,'aligny','center')
    if align:sub(c,'align',align)
    sub(c,'scroll','true');return c

ACCENT='$INFO[Window(Home).Property(jf.accent)]'
INK='$INFO[Window(Home).Property(jf.accentText)]'
SELECTOR='$INFO[Window(Home).Property(jf.selector)]'
P=lambda key:'$INFO[Window(Home).Property(jf.%s)]'%key

def button(parent,id,x,y,w,h,text,left,right,up,down,visible=None,icon=None):
    c=control(parent,'button',x,y,w,h,id,visible);sub(c,'label',text);sub(c,'font','fontSmall');sub(c,'textcolor','ffffffff');sub(c,'focusedcolor',INK);sub(c,'disabledcolor','ff666673');sub(c,'aligny','center');sub(c,'textoffsetx',48 if icon and text else 16 if text else 0)
    for k,v in [('onleft',left),('onright',right),('onup',up),('ondown',down)]:sub(c,k,v)
    sub(c,'texturefocus','jf-button-focus.png',border='8',colordiffuse=ACCENT);sub(c,'texturenofocus','jf-button.png',border='8')
    outline=control(parent,'image',x-2,y-2,w+4,h+4,visible='Control.HasFocus(%d)'%id + (' + ['+visible+']' if visible else ''))
    sub(outline,'texture','jf-control-selector.png',border='10',colordiffuse=SELECTOR)
    if icon:
        for focused in [False,True]:
            check=('' if focused else '!')+'Control.HasFocus(%d)'%id
            if visible:check='['+visible+'] + '+check
            i=control(parent,'image',x+16,y+(h-28)//2,28,28,visible=check)
            sub(i,'texture',icon,**({'colordiffuse':INK} if focused else {}))
    return c

def build():
    if E.parse(ROOT/'native/Home.xml').find('.//control[@id="613"]') is not None:
        print("Music skin migration already applied; edit the generated XML directly.");return
    music=E.parse(SKIN/'JellyfinMusic.xml');controls=music.getroot().find('controls')
    old=list(controls)
    for c in old:
        if c.get('id') in ('1710','1711','1712'):continue
        if c.findtext('posy') and float(c.findtext('posy'))>=552:controls.remove(c)
    cover=controls.find('control[@id="1710"]')
    art=cover.find('control[@type="image"]')
    for k,v in [('posx',480),('posy',88),('width',320),('height',320)]:art.find(k).text=str(v)
    for c in cover.findall('control[@type="label"]'):
        text=c.findtext('label') or ''
        if 'musictitle' in text:c.find('posy').text='420';c.find('height').text='42'
        elif 'musicartist' in text:c.find('posy').text='466';c.find('height').text='28'
        else:c.find('posy').text='498';c.find('height').text='26'
    label(controls,360,22,520,32,P('musicqueue'),align='center')
    label(controls,84,56,1112,24,P('musicnext'))
    button(controls,4,84,552,180,56,P('musicshufflelabel'),8,1,20,20,icon='jf-icon-shuffle.png')
    button(controls,1,350,552,64,56,'',4,2,20,20,icon='jf-icon-previous.png')
    button(controls,2,438,552,72,56,'',1,3,20,20)
    for paused,icon in [(True,'play'),(False,'pause')]:
        for focus in [False,True]:
            visible=('' if paused else '!')+'StringCompare(Window(Home).Property(jf.paused),1) + '+('' if focus else '!')+'Control.HasFocus(2)'
            c=control(controls,'image',460,564,28,32,visible=visible);sub(c,'texture','jf-icon-%s.png'%icon,**({'colordiffuse':INK} if focus else {}))
    button(controls,3,534,552,64,56,'',2,5,20,20,icon='jf-icon-next.png')
    button(controls,5,652,552,180,56,P('musicrepeatlabel'),3,6,20,20,icon='jf-icon-repeat.png')
    button(controls,6,856,552,104,56,'Queue',5,7,20,20)
    button(controls,7,984,552,100,56,'View',6,8,20,20)
    button(controls,8,1108,552,104,56,'Browse',7,4,20,20)
    label(controls,84,618,230,30,P('currenttime'))
    label(controls,966,618,230,30,P('totaltime'),align='right')
    label(controls,320,618,640,30,'LB / RB  Previous / Next   |   Y  View',align='center')
    # The controller badges use their physical face-button colors.
    for x,texture in [(998,'jf-pad-y.png')]:
        c=control(controls,'image',x,568,24,24);sub(c,'texture',texture)
    # Do not print a second Y hint over the View label.
    controls.remove(list(controls)[-1])
    timeline=control(controls,'button',84,650,1112,40,20)
    sub(timeline,'label','');sub(timeline,'font','fontSmall')
    for key,value in [('onleft',20),('onright',20),('onup',2),('ondown',2)]:sub(timeline,key,value)
    sub(timeline,'texturefocus','jf-clear.png');sub(timeline,'texturenofocus','jf-clear.png')
    c=control(controls,'image',84,667,1112,5);sub(c,'texture','jf-white.png',colordiffuse='ff44444c')
    c=control(controls,'progress',84,667,1112,5,21);sub(c,'texturebg','jf-track-clear.png');sub(c,'midtexture','jf-white.png',colordiffuse=ACCENT)
    c=control(controls,'image',84,663,12,12,24);sub(c,'texture','jf-dot.png',colordiffuse=ACCENT)
    E.indent(music,space='  ');music.write(SKIN/'JellyfinMusic.xml',encoding='utf-8',xml_declaration=True)

    home=E.parse(ROOT/'native/Home.xml');browse=home.find('.//control[@id="1200"]')
    browse.find('control[@type="label"]/width').text='580'
    square=browse.find('control[@id="612"]');square.find('visible').text+=' + !StringCompare(Window(Home).Property(jf.musictracks),1)'
    rows=control(browse,'list',128,202,1112,490,613,'StringCompare(Window(Home).Property(jf.musictracks),1)')
    sub(rows,'orientation','vertical');sub(rows,'onleft',101);sub(rows,'onright',613);sub(rows,'onup',614);sub(rows,'ondown',613);sub(rows,'scrolltime',180);sub(rows,'pagecontrol',0)
    for tag,focused in [('itemlayout',False),('focusedlayout',True)]:
        layout=E.SubElement(rows,tag,{'width':'1112','height':'74'})
        if focused:
            c=control(layout,'image',0,0,1096,70,visible='Control.HasFocus(613)');sub(c,'texture','jf-music-row-focus.png',border='10',colordiffuse=SELECTOR)
        c=control(layout,'image',12,12,46,46);sub(c,'texture','$INFO[ListItem.Thumb]',background='true',fallback='jf-square-fallback.png');sub(c,'aspectratio','keep')
        label(layout,78,7,980,30,'$INFO[ListItem.Label]','fontDetail')
        c=label(layout,78,39,980,24,'$INFO[ListItem.Property(jf.meta)]','fontSmall');c.find('textcolor').text='ffb7b7c3'
    visible='StringCompare(Window(Home).Property(jf.musictracks),1)'
    button(browse,614,740,120,132,44,'Play all',101,615,101,613,visible)
    button(browse,615,888,120,132,44,'Shuffle',614,616,101,613,visible)
    button(browse,616,1036,120,176,44,'Now playing',615,101,101,613,'StringCompare(Window(Home).Property(jf.musiclibrary),1) + StringCompare(Window(Home).Property(jf.music),1)')
    E.indent(home,space='  ');home.write(ROOT/'native/Home.xml',encoding='utf-8',xml_declaration=True)
    media=SKIN/'media';scale=4
    for name,repeat in [('shuffle',False),('repeat',True)]:
        im=Image.new('RGBA',(64*scale,64*scale));d=ImageDraw.Draw(im)
        line=lambda xy:d.line([(x*scale,y*scale) for x,y in xy],fill='white',width=5*scale,joint='curve')
        poly=lambda xy:d.polygon([(x*scale,y*scale) for x,y in xy],fill='white')
        if repeat:
            line([(14,22),(14,15),(48,15),(53,20),(53,30)]);poly([(45,25),(53,34),(61,25)])
            line([(50,42),(50,49),(16,49),(11,44),(11,34)]);poly([(3,39),(11,30),(19,39)])
        else:
            line([(6,16),(17,16),(44,48),(54,48)]);poly([(48,39),(60,48),(48,57)])
            line([(6,48),(17,48),(44,16),(54,16)]);poly([(48,7),(60,16),(48,25)])
        im.resize((64,64),Image.Resampling.LANCZOS).save(media/('jf-icon-'+name+'.png'))
    im=Image.new('RGBA',(64*scale,64*scale));d=ImageDraw.Draw(im);d.ellipse((0,0,64*scale-1,64*scale-1),fill='white');im.resize((64,64),Image.Resampling.LANCZOS).save(media/'jf-dot.png')
    im=Image.new('RGBA',(128*scale,128*scale));d=ImageDraw.Draw(im);d.rounded_rectangle((0,0,128*scale-1,128*scale-1),radius=14*scale,outline='white',width=10*scale);im.resize((128,128),Image.Resampling.LANCZOS).save(media/'jf-music-row-focus.png')
    print('Built queue controls, independent selectors, square music art, song rows and aligned seek thumb.')

if __name__=='__main__':build()
