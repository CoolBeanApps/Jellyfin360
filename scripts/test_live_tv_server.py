#!/usr/bin/env python3
"""Run the production C++ client against an isolated real Jellyfin server and two synthetic TV channels.

Requires a self-contained Jellyfin Linux binary and host FFmpeg. Never connects
to a saved/user server. This verifies server negotiation and host decoding, not Xbox output.
"""
import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
import io
from PIL import Image
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import quote
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jellyfin', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if (work / 'data').exists():
        parser.error('Choose a fresh work directory for an isolated test server.')
    for name in ['data', 'config', 'cache', 'logs']:
        (work / name).mkdir()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    (work / 'config/network.xml').write_text(
        '<NetworkConfiguration><InternalHttpPort>' + str(port) +
        '</InternalHttpPort><EnableHttps>false</EnableHttps><EnableIPv4>true</EnableIPv4>'
        '<EnableIPv6>false</EnableIPv6><EnableUPnP>false</EnableUPnP>'
        '<EnableRemoteAccess>false</EnableRemoteAccess><LocalNetworkAddresses>'
        '<string>127.0.0.1</string></LocalNetworkAddresses></NetworkConfiguration>')
    source_processes = []

    class Source(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == '/logo.png':
                image=Image.new('RGBA',(32,16),(0,0,0,0))
                for x in range(8,24):
                    for y in range(4,12):image.putpixel((x,y),(16,24,32,255))
                buffer=io.BytesIO();image.save(buffer,format='PNG');data=buffer.getvalue()
                self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            if self.path == '/channels.m3u':
                base = 'http://127.0.0.1:' + str(self.server.server_port)
                data = ('#EXTM3U\n#EXTINF:-1 tvg-id="test-one" tvg-chno="2.1" tvg-logo="' + base + '/logo.png",News Test\n' +
                        base + '/one.ts\n#EXTINF:-1 tvg-id="test-two" tvg-chno="10" tvg-logo="' + base + '/logo.png",Movie Test\n' +
                        base + '/two.ts\n').encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if self.path == '/guide.xml':
                now=datetime.now(timezone.utc);parts=['<?xml version="1.0"?><tv>']
                for key,name in [('test-one','News Test'),('test-two','Movie Test')]:
                    parts.append('<channel id="'+key+'"><display-name>'+name+'</display-name></channel>')
                    for n in range(3):
                        start=(now+timedelta(minutes=-20+n*40)).strftime('%Y%m%d%H%M%S +0000')
                        end=(now+timedelta(minutes=20+n*40)).strftime('%Y%m%d%H%M%S +0000')
                        parts.append('<programme channel="'+key+'" start="'+start+'" stop="'+end+'"><title>Integration Guide '+str(n)+'</title></programme>')
                data=(''.join(parts)+'</tv>').encode();self.send_response(200);self.send_header('Content-Type','application/xml');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            if self.path not in ['/one.ts', '/two.ts']:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'video/mp2t')
            self.end_headers()
            process = subprocess.Popen([
                'ffmpeg', '-v', 'error', '-re', '-stream_loop', '-1', '-i',
                str(ROOT / 'diagnostics/playback-test.ts'), '-c', 'copy',
                '-f', 'mpegts', 'pipe:1'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            source_processes.append(process)
            try:
                while True:
                    data = process.stdout.read(16384)
                    if not data:
                        break
                    self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                process.terminate()
                process.wait(timeout=10)
                process.stdout.close()

    tv = ThreadingHTTPServer(('127.0.0.1', 0), Source)
    thread = threading.Thread(target=tv.serve_forever, daemon=True)
    thread.start()
    server_log = (work / 'server.log').open('w')
    server = subprocess.Popen([
        str(args.jellyfin.resolve()), '--datadir', str(work / 'data'),
        '--configdir', str(work / 'config'), '--cachedir', str(work / 'cache'),
        '--logdir', str(work / 'logs'), '--nowebclient', '--nonetchange',
        '--ffmpeg', '/usr/bin/ffmpeg'], stdout=server_log, stderr=subprocess.STDOUT)
    base = 'http://127.0.0.1:' + str(port)
    token = ''
    probe = None
    harness = None

    def api(path, body=None, method=None):
        headers = {'Content-Type': 'application/json', 'Authorization':
                   'MediaBrowser Client="Jellyfin360 Integration", Device="Host", DeviceId="isolated-live-test", Version="1", Token="' + token + '"'}
        request = urllib.request.Request(base + path, headers=headers,
                                         data=json.dumps(body).encode() if body is not None else None,
                                         method=method)
        deadline = time.monotonic() + 60
        while True:
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    data = response.read()
                    return json.loads(data) if data else None
            except urllib.error.HTTPError as error:
                # The real server exposes its setup listener while core startup
                # is still running; 503 explicitly asks clients to wait.
                if error.code != 503 or time.monotonic() > deadline:
                    raise
                time.sleep(0.25)
            except urllib.error.URLError:
                if server.poll() is not None or time.monotonic() > deadline:
                    raise
                time.sleep(0.25)

    def command(**value):
        probe.stdin.write(json.dumps(value) + '\n')
        probe.stdin.flush()
        line = probe.stdout.readline()
        if not line:
            raise RuntimeError('Production direct client exited during integration.')
        result = json.loads(line)
        if not result.get('ok'):
            raise RuntimeError(result.get('error', 'Direct request failed'))
        return result

    def view(route):
        return ET.fromstring(command(op='request', route=route)['response'])

    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                info = api('/System/Info/Public')
                break
            except (urllib.error.URLError, TimeoutError):
                if server.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError('Isolated Jellyfin server did not start. See server.log.')
                time.sleep(0.25)
        password = secrets.token_urlsafe(24)
        api('/Startup/Configuration', {'UICulture': 'en-US', 'MetadataCountryCode': 'US',
                                      'PreferredMetadataLanguage': 'en'}, 'POST')
        api('/Startup/User')  # Initializes the first account on current Jellyfin.
        api('/Startup/User', {'Name': 'live-test', 'Password': password}, 'POST')
        api('/Startup/RemoteAccess', {'EnableRemoteAccess': False,
                                     'EnableAutomaticPortMapping': False}, 'POST')
        api('/Startup/Complete', {}, 'POST')
        login = api('/Users/AuthenticateByName', {'Username': 'live-test', 'Pw': password}, 'POST')
        token = login['AccessToken']
        api('/LiveTv/TunerHosts', {'Type': 'm3u', 'Url': 'http://127.0.0.1:' + str(tv.server_port) +
                                  '/channels.m3u', 'FriendlyName': 'Synthetic integration TV',
                                  'TunerCount': 1, 'EnableStreamLooping': False}, 'POST')
        deadline = time.monotonic() + 45
        while True:
            channels = api('/LiveTv/Channels?AddCurrentProgram=true&SortBy=ChannelNumber,SortName')['Items']
            if len(channels) == 2:
                break
            if time.monotonic() > deadline:
                raise RuntimeError('Jellyfin did not import the two synthetic channels.')
            time.sleep(0.5)
        info = api('/System/Info/Public')  # Replace the early startup-listener DTO.
        print('Real Jellyfin', info['Version'], 'imported two channels', flush=True)
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_direct import DirectTests
        harness = DirectTests
        harness.setUpClass()
        probe = subprocess.Popen([str(harness.exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=(work / 'probe.stderr').open('w'), text=True,
                                 env=dict(__import__('os').environ, ASAN_OPTIONS='detect_leaks=0'))
        command(op='login', server=base, user='live-test', password=password)
        report = {'jellyfin_version': info['Version'], 'channel_count': len(channels),
                  'physical_xbox_tested': False, 'streams': []}
        api('/LiveTv/ListingProviders',{'Type':'xmltv','Path':'http://127.0.0.1:'+str(tv.server_port)+'/guide.xml','EnableAllTuners':True},'POST')
        for task in api('/ScheduledTasks'):
            if task.get('Key')=='RefreshGuide':api('/ScheduledTasks/Running/'+task['Id'],{},'POST')
        until=time.monotonic()+60
        while True:
            epg=api('/LiveTv/Programs?ChannelIds='+','.join(c['Id'] for c in channels))
            if len(epg.get('Items',[]))>=4:break
            if time.monotonic()>until:raise RuntimeError('Synthetic XMLTV schedule was not imported.')
            time.sleep(.25)
        api('/Users/'+login['User']['Id']+'/FavoriteItems/'+channels[1]['Id'],{},'POST')
        favorites=view('/v1/list.xml?path='+quote('jellyfin://livetv/?favorites=true'))
        assert [i.findtext('id') for i in favorites.findall('item')]==[channels[1]['Id']]
        search=view('/v1/list.xml?path='+quote('jellyfin://livetv/?term=Movie&favorites=false'))
        assert [i.findtext('id') for i in search.findall('item')]==[channels[1]['Id']]
        guide=view('/v1/list.xml?path='+quote('jellyfin://livetv/?view=guide&favorites=true'))
        assert guide.get('layout')=='channels' and len(guide.findall('item'))==1
        assert 'Integration Guide' in guide.findtext('item/plot') and 'Integration Guide' in guide.findtext('item/credits')
        report.update(favorites_filter_verified=True,tv_only_search_verified=True,xmltv_guide_verified=True)
        print('Real-server favorites, TV search and guide fallback verified',flush=True)
        for channel in [channels[0], channels[1], channels[0]]:
            details = view('/v1/channel.xml?id=' + channel['Id'])
            assert details.findtext('channelnumber') == channel['ChannelNumber']
            logo=details.findtext('channellogo')
            logoRequest=urllib.request.Request(logo,headers={'Authorization':'MediaBrowser Token="'+login['AccessToken']+'"'})
            with urllib.request.urlopen(logoRequest,timeout=20) as response:
                logoBytes=response.read()
            logoImage=Image.open(io.BytesIO(logoBytes)).convert('RGBA')
            assert logoBytes[:8]==b'\x89PNG\r\n\x1a\n'
            assert logoImage.getextrema()[3]==(0,255)
            report['channel_logo_png_alpha_verified']=True
            prepared = view('/v1/prepare.xml?id=' + channel['Id'] + '&quality=480p&start=900000000&subtitle=-1')
            stream = prepared.findtext('url')
            assert 'LiveStreamId=' in stream and 'StartTimeTicks=0' in stream
            authorization = command(op='authorization', url=stream)['value']
            request = urllib.request.Request(stream, headers={'Authorization': authorization})
            with urllib.request.urlopen(request, timeout=35) as response:
                data = response.read(96 * 1024)
            output = work / ('stream-' + str(len(report['streams'])) + '.ts')
            output.write_bytes(data)
            media = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                                       '-of', 'json', str(output)]))['streams']
            video = next(s for s in media if s['codec_type'] == 'video')
            audio = next(s for s in media if s['codec_type'] == 'audio')
            assert video['codec_name'] == 'h264' and video['height'] <= 480
            assert audio['codec_name'] == 'aac' and audio['channels'] == 2
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(output), '-frames:v', '12',
                            '-f', 'null', '-'], check=True, stderr=subprocess.PIPE)
            view('/v1/event?session=' + prepared.findtext('session') + '&state=start&seconds=1')
            view('/v1/event?session=' + prepared.findtext('session') + '&state=progress&seconds=2')
            report['streams'].append({'channel_number': channel['ChannelNumber'], 'bytes': len(data),
                                      'video_codec': video['codec_name'], 'width': video['width'],
                                      'height': video['height'], 'frame_rate': video['r_frame_rate'],
                                      'audio_codec': audio['codec_name'], 'audio_channels': audio['channels'],
                                      'decoded_frames_checked': 12, 'sha256': hashlib.sha256(data).hexdigest()})
            print('Tuned and decoded channel', channel['ChannelNumber'], flush=True)
        view('/v1/event?session=' + prepared.findtext('session') + '&state=stop&seconds=3')
        view('/v1/live-close.xml')
        report['passed'] = True
        (work / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
        print('Real-server Live TV integration passed', flush=True)
    finally:
        if probe:
            probe.stdin.close()
            probe.wait(timeout=10)
        if harness:
            harness.tearDownClass()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
        tv.shutdown()
        tv.server_close()
        for process in source_processes:
            if process.poll() is None:
                process.kill()
                process.wait()
        server_log.close()


if __name__ == '__main__':
    main()
