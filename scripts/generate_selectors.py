#!/usr/bin/env python3
"""Generate precise antialiased UI outlines without changing their bounds."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]

def build():
    media = ROOT / 'skins/PM3.HD/media'
    scale = 8
    for name, size, radius, stroke in [
        ('jf-selector.png', 64, 14, 5),
        ('jf-control-selector.png', 64, 12, 1.5),
        ('jf-music-row-focus.png', 128, 14, 5),
    ]:
        image = Image.new('RGBA', (size * scale, size * scale))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, size * scale - 1, size * scale - 1),
                               radius=radius * scale, outline='white',
                               width=round(stroke * scale))
        image.resize((size, size), Image.Resampling.LANCZOS).save(media / name)

    # Match the five-pixel outside frame's inner corner at every card size.
    # Full-size masks avoid scaling a large shared corner radius into a gap.
    for width, height in [(256,144),(136,204),(152,228),(172,172),(144,172),(216,120)]:
        mask = Image.new('RGBA', (width * scale, height * scale))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,width*scale-1,height*scale-1),
                                               radius=9*scale, fill='white')
        mask.resize((width,height), Image.Resampling.LANCZOS).save(
            media / ('jf-card-mask-%dx%d.png' % (width,height)))

if __name__ == '__main__':
    build()
