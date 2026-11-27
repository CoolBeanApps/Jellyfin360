#!/usr/bin/env python3
"""Decode real start/resume/late-video fixtures using host-built bundled FFmpeg."""
from pathlib import Path
import argparse,subprocess,json
p=argparse.ArgumentParser(description=__doc__);p.add_argument('decoder',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();F=a.decoder.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[1]
exe=O/'bundled_decoder_probe'
subprocess.run(['gcc','-std=c99','-O2','-include','string.h','-I'+str(F),str(R/'native/bundled_decoder_probe.c'),str(F/'libavformat/libavformat.a'),str(F/'libavcodec/libavcodec.a'),str(F/'libavutil/libavutil.a'),'-lm','-pthread','-lz','-o',str(exe)],check=True)
clip=R/'native/diagnostics/playback-test.ts';late=O/'audio-first.ts';mp4=O/'original.mp4';resume=O/'resume.ts'
base=['ffmpeg','-hide_banner','-v','error','-y']
subprocess.run(base+['-i',str(clip),'-c','copy','-movflags','+faststart',str(mp4)],check=True)
subprocess.run(base+['-ss','3','-i',str(clip),'-c','copy','-f','mpegts',str(resume)],check=True)
subprocess.run(base+['-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=8','-itsoffset','2','-f','lavfi','-i','testsrc2=size=640x360:rate=24:duration=6','-map','0:a','-map','1:v','-c:a','aac','-c:v','libx264','-profile:v','baseline','-pix_fmt','yuv420p','-preset','ultrafast','-bf','0','-f','mpegts',str(late)],check=True)
results=[]
for fixture,stream,chunk in [(clip,0,32768),(clip,1,37),(clip,1,188),(clip,1,4096),(resume,1,188),(late,1,188),(mp4,0,4096)]:
 r=subprocess.run([str(exe),str(fixture),str(stream),str(chunk),'5000000','2097152'],text=True,capture_output=True)
 print(fixture.name,stream,chunk,r.stdout.strip(),flush=True)
 if r.returncode:print(r.stderr);raise RuntimeError('Bundled decoder failed: '+str(r.returncode))
 results.append(dict(fixture=fixture.name,stream=stream,chunk=chunk,result=r.stdout.strip()))
(O/'bundled-decoder-results.json').write_text(json.dumps(results,indent=2)+'\n')
print('Bundled H264/AAC decoder and demuxer passed fresh start, three nonseekable read sizes, resume, delayed-video start and original MP4; moving decoded pixels and audio verified. Host CPU build, not Xbox A/V.')
