#!/usr/bin/env python3
"""Generate a small original 720p/24 FPS motion-and-tone diagnostic, with host FFmpeg."""
import argparse
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'diagnostics/playback-test.ts')
a = p.parse_args()
a.output.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
                '-f', 'lavfi', '-i', 'smptebars=size=1280x720:rate=24:duration=8',
                '-f', 'lavfi', '-i', 'color=red:size=160x90:rate=24:duration=8',
                '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=8',
                '-filter_complex', '[0:v][1:v]overlay=x=mod(t*160\\,1120):y=315:shortest=1[v]',
                '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-profile:v', 'baseline',
                '-level:v', '3.2', '-preset', 'medium', '-crf', '30', '-pix_fmt', 'yuv420p',
                '-g', '48', '-bf', '0', '-c:a', 'aac', '-ac', '2', '-b:a', '32000',
                '-f', 'mpegts', str(a.output)], check=True)
print(a.output)
