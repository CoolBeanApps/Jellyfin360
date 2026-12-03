#!/usr/bin/env python3
"""Test chapters, selected audio, captions and audiobooks against an isolated real Jellyfin.

Uses generated eight-second media and an ephemeral account. No saved/user server
is contacted. Host FFmpeg decoding does not verify Xbox GPU or console audio.
"""
import argparse,array,hashlib,json,math,os,secrets,socket,subprocess,sys,time,urllib.error,urllib.request
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as E
R=Path(__file__).resolve().parents[1]

def selected_tone(pcm):
 # Resolve the two known synthetic language tones after AAC's startup padding.
 samples=pcm[4800:28800]
 def power(hz):
  coeff=2*math.cos(2*math.pi*hz/48000);s1=s2=0
  for sample in samples:s0=sample+coeff*s1-s2;s2=s1;s1=s0
  return s1*s1+s2*s2-coeff*s1*s2
 energies={hz:power(hz) for hz in list(range(430,451))+list(range(870,891))}
 peak=max(energies,key=energies.get);assert 870<=peak<=890 and energies[peak]>100*max(energies[h] for h in range(430,451)),peak
 return peak

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--jellyfin',type=Path,required=True);p.add_argument('--work',type=Path,required=True);a=p.parse_args();w=a.work.resolve()
 if (w/'data').exists():p.error('Use a fresh directory for the isolated test server.')
 for n in ['data','config','cache','logs','movies/Integration Film (2026)','books/Test Author/Test Book']: (w/n).mkdir(parents=True,exist_ok=True)
 metadata=w/'chapters.txt';metadata.write_text(';FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=4000\ntitle=Opening\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=4000\nEND=8000\ntitle=Second part\n')
 subtitles=w/'test.srt';subtitles.write_text('1\n00:00:01,000 --> 00:00:03,000\nIntegration captions\n\n')
 movie=w/'movies/Integration Film (2026)/Integration Film.mkv';book=w/'books/Test Author/Test Book/Test Book.m4b'
 subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=24000/1001','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-f','lavfi','-i','sine=frequency=880:sample_rate=48000','-f','ffmetadata','-i',str(metadata),'-i',str(subtitles),'-map','0:v','-map','1:a','-map','2:a','-map','4:s','-map_metadata','3','-map_chapters','3','-t','8','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-c:s','srt','-metadata:s:a:0','language=eng','-metadata:s:a:1','language=spa',str(movie)],check=True)
 subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=frequency=660:sample_rate=48000','-f','ffmetadata','-i',str(metadata),'-map','0:a','-map_chapters','1','-t','8','-c:a','aac','-metadata','title=Test Book','-metadata','artist=Test Author',str(book)],check=True)
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 (w/'config/network.xml').write_text(f'<NetworkConfiguration><InternalHttpPort>{port}</InternalHttpPort><EnableHttps>false</EnableHttps><EnableIPv4>true</EnableIPv4><EnableIPv6>false</EnableIPv6><EnableUPnP>false</EnableUPnP><EnableRemoteAccess>false</EnableRemoteAccess><LocalNetworkAddresses><string>127.0.0.1</string></LocalNetworkAddresses></NetworkConfiguration>')
 log=(w/'server.log').open('w');server=subprocess.Popen([str(a.jellyfin.resolve()),'--datadir',str(w/'data'),'--configdir',str(w/'config'),'--cachedir',str(w/'cache'),'--logdir',str(w/'logs'),'--nowebclient','--nonetchange','--ffmpeg','/usr/bin/ffmpeg'],stdout=log,stderr=subprocess.STDOUT)
 base=f'http://127.0.0.1:{port}';token='';probe=None;harness=None
 def api(path,body=None,method=None):
  req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Content-Type':'application/json','Authorization':f'MediaBrowser Client="Integration", Device="Host", DeviceId="media-fixture", Version="1", Token="{token}"'})
  deadline=time.monotonic()+60
  while True:
   try:
    with urllib.request.urlopen(req,timeout=40) as r:data=r.read();return json.loads(data) if data else None
   except urllib.error.HTTPError as e:
    if e.code!=503 or time.monotonic()>deadline:raise
   except urllib.error.URLError:
    if server.poll() is not None or time.monotonic()>deadline:raise
   time.sleep(.25)
 def command(**value):
  probe.stdin.write(json.dumps(value)+'\n');probe.stdin.flush();line=probe.stdout.readline()
  if not line:raise RuntimeError('Production client exited. Check probe.stderr.')
  result=json.loads(line)
  if not result.get('ok'):raise RuntimeError(result.get('error'))
  return result
 def view(route):return E.fromstring(command(op='request',route=route)['response'])
 def media_bytes(prepared,name):
  url=prepared.findtext('url');auth=command(op='authorization',url=url)['value']
  with urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':auth}),timeout=40) as r:data=r.read(2*1024*1024)
  out=w/name;out.write_bytes(data);streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams']
  subprocess.run(['ffmpeg','-v','error','-i',str(out),'-t','2','-f','null','-'],stderr=subprocess.PIPE,check=True)
  return streams,hashlib.sha256(data).hexdigest()
 try:
  api('/System/Info/Public');pw=secrets.token_urlsafe(24)
  api('/Startup/Configuration',{'UICulture':'en-US','MetadataCountryCode':'US','PreferredMetadataLanguage':'en'},'POST');api('/Startup/User');api('/Startup/User',{'Name':'media-test','Password':pw},'POST');api('/Startup/RemoteAccess',{'EnableRemoteAccess':False,'EnableAutomaticPortMapping':False},'POST');api('/Startup/Complete',{},'POST')
  login=api('/Users/AuthenticateByName',{'Username':'media-test','Pw':pw},'POST');token=login['AccessToken'];user=login['User']['Id']
  config=api('/System/Configuration');config['EnableGroupingMoviesIntoCollections']=False;api('/System/Configuration',config,'POST')
  for kind,name,path in [('movies','Integration Movies',w/'movies'),('books','Integration Books',w/'books')]:
   api('/Library/VirtualFolders?name='+quote(name)+'&collectionType='+kind+'&paths='+quote(str(path),safe='')+'&refreshLibrary=false',{'LibraryOptions':{'EnableInternetProviders':False,'EnableRealtimeMonitor':False,'SaveLocalMetadata':False,'EnableChapterImageExtraction':False}},'POST')
  api('/Library/Refresh',{},'POST');until=time.monotonic()+90
  while True:
   values=api('/Users/'+user+'/Items?Recursive=true&Fields=MediaSources,MediaStreams,Chapters')['Items']
   movies=[i for i in values if i.get('Type')=='Movie'];books=[i for i in values if i.get('Type')=='AudioBook']
   if movies and books and movies[0].get('MediaSources') and books[0].get('MediaSources'):break
   if time.monotonic()>until:raise RuntimeError('Media scan did not expose a movie and audiobook: '+str([(i.get('Name'),i.get('Type')) for i in values]))
   time.sleep(.5)
  sys.path.insert(0,str(R/'tests'));from test_direct import DirectTests
  harness=DirectTests;harness.setUpClass();stderr=(w/'probe.stderr').open('w');probe=subprocess.Popen([str(harness.exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,text=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
  command(op='login',server=base,user='media-test',password=pw);report={'jellyfin_version':api('/System/Info/Public')['Version'],'physical_xbox_tested':False}
  listing=view('/v1/list.xml?path='+quote('jellyfin://movies/?alpha=I'));assert movies[0]['Id'] in [i.findtext('id') for i in listing.findall('item')];report['alphabet_and_flat_movies']=True
  d=view('/v1/details.xml?id='+movies[0]['Id']);assert len(d.findall('chapters/chapter'))==2;audios=d.findall('audios/track');assert len(audios)==2;report['movie_chapters']=2;report['audio_tracks']=[x.text for x in audios]
  source=d.findtext('sourceid');texttrack=next(x for x in d.findall('subtitles/track') if x.get('text')=='true');captions=view('/v1/captions.xml?id='+movies[0]['Id']+'&index='+texttrack.get('index'));assert 'Integration captions' in captions.findtext('cue');report['embedded_text_subtitles']=True
  chosen=audios[1].get('index');prepared=view('/v1/prepare.xml?id='+movies[0]['Id']+'&quality=480p&start=10000000&subtitle=-1&audio='+chosen);assert prepared.findtext('audioindex')==chosen
  streams,digest=media_bytes(prepared,'selected-audio.ts');video=next(s for s in streams if s['codec_type']=='video');audio=next(s for s in streams if s['codec_type']=='audio');assert video['codec_name']=='h264' and video['height']<=480 and video['r_frame_rate']=='24000/1001';assert audio['codec_name']=='aac'
  pcm=array.array('f',subprocess.check_output(['ffmpeg','-v','error','-i',str(w/'selected-audio.ts'),'-map','0:a:0','-t','1','-ac','1','-ar','48000','-f','f32le','pipe:1']))
  frequency=selected_tone(pcm)
  report['selected_audio_transcode']={'index':int(chosen),'video_codec':video['codec_name'],'audio_codec':audio['codec_name'],'frame_rate':video['r_frame_rate'],'selected_tone_hz':round(frequency,1),'sha256':digest}
  view('/v1/event?session='+prepared.findtext('session')+'&state=stop&seconds=3')
  d=view('/v1/details.xml?id='+books[0]['Id']);assert d.findtext('audiobook')=='true';assert len(d.findall('chapters/chapter'))==2
  prepared=view('/v1/prepare.xml?id='+books[0]['Id']+'&quality=audio&start=10000000&subtitle=-1');streams,digest=media_bytes(prepared,'audiobook.mp3');assert next(s for s in streams if s['codec_type']=='audio')['codec_name']=='mp3';report['audiobook_mp3_transcode']=True;report['audiobook_chapters']=2
  view('/v1/event?session='+prepared.findtext('session')+'&state=stop&seconds=3');report['passed']=True;(w/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)
 finally:
  if probe:probe.stdin.close();probe.wait(timeout=10);stderr.close()
  if harness:harness.tearDownClass()
  server.terminate()
  try:server.wait(timeout=10)
  except subprocess.TimeoutExpired:server.kill();server.wait()
  log.close()
if __name__=='__main__':main()
