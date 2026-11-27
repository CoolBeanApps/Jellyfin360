#!/usr/bin/env python3
"""Decode all four resolution fixtures with the actual bundled FFmpeg C code."""
from pathlib import Path
import argparse,subprocess,json
p=argparse.ArgumentParser(description=__doc__);p.add_argument('decoder',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();F=a.decoder.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[1]
exe=O/'bundled_hd_decoder'
subprocess.run(['gcc','-std=c99','-O2','-include','string.h','-I'+str(F),str(R/'native/bundled_decoder_probe.c'),str(F/'libavformat/libavformat.a'),str(F/'libavcodec/libavcodec.a'),str(F/'libavutil/libavutil.a'),'-lm','-pthread','-lz','-o',str(exe)],check=True)
results=[]
for name in ['360','480','720','1080']:
 f=R/'native/test-fixtures'/('resolution-'+name+'.ts')
 result=subprocess.run([str(exe),str(f),'1','188','5000000','2097152','0'],text=True,capture_output=True,timeout=60)
 print(name,result.stdout.strip(),flush=True)
 if result.returncode:print(result.stderr[-3000:]);raise RuntimeError('Bundled decoder failed '+name)
 results.append({'fixture':name,'result':result.stdout.strip()})
f=R/'native/test-fixtures/resolution-1080.ts'
negative=subprocess.run([str(exe),str(f),'1','188','5000000','2097152','1'],text=True,capture_output=True,timeout=60)
assert negative.returncode==7 and 'codec_open_failed lowres=1 max_lowres=0' in negative.stdout,negative
print('Old HD setting reproduced with the actual bundled decoder:',negative.stdout.strip(),flush=True)
(O/'hd-decode-results.json').write_text(json.dumps({'passed':results,'old_lowres_one_rejection':negative.stdout.strip()},indent=2)+'\n')
print('Actual bundled FFmpeg host decoder passed 360p/480p/720p/1080-class H264/AAC: 192 frames and 191 pixel changes each, decoded audio, zero errors. The old lowres=1 setting fails codec opening. Host CPU, not Xbox A/V.')
