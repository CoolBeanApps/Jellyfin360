#!/usr/bin/env python3
"""Reproduce the UI's alpha masks and audio waveform. Requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

MEDIA = Path(__file__).resolve().parents[1] / "skins/PM3.HD/media"


def smooth(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def generate():
    # Alpha fades the episode art into the detail screen's uniform dark base.
    mask = Image.new("RGBA", (832, 468))
    mask.putdata([(255, 255, 255, round(255 * smooth(x / 370) *
                  (1 - smooth((y - 265) / 202))))
                  for y in range(468) for x in range(832)])
    mask.save(MEDIA / "jf-detail-fade.png")
    shade = Image.new("RGBA", (640, 360))
    shade.putdata([(8, 10, 16, round(110 * max(
                  smooth(abs(x - 320) / 320), smooth(abs(y - 180) / 180))))
                  for y in range(360) for x in range(640)])
    shade.save(MEDIA / "jf-season-shade.png")
    icon = Image.new("RGBA", (144, 144))
    draw = ImageDraw.Draw(icon)
    for x, height in [(16, 40), (40, 80), (64, 112), (88, 64), (112, 32)]:
        draw.rounded_rectangle((x, 72 - height // 2, x + 12, 72 + height // 2),
                               radius=6, fill="white")
    icon.resize((36, 36), Image.Resampling.LANCZOS).save(MEDIA / "jf-icon-waveform.png")


if __name__ == "__main__":
    generate()
