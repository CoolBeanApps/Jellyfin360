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

if __name__ == '__main__':
    build()
