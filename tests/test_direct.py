"""Exercise production C++ against an HTTP Jellyfin fixture, with no bridge.

These are API/client tests. They do not verify an XEX boot, GPU, or console A/V.
"""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit, quote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get("JF360_SOURCE_ROOT", ROOT))
TOKEN = "fixture-token-0123456789"
USER = "fixture-user"


def item(identifier, kind="Movie", **extra):
    value = dict(Id=identifier, Type=kind, Name=identifier, RunTimeTicks=36000000000,
                 UserData=dict(PlaybackPositionTicks=0, Played=False),
                 ImageTags=dict(Primary="image-tag"), BackdropImageTags=["backdrop-tag"],
                 MediaSources=[dict(Id="source-" + identifier, Container="mkv", MediaStreams=[
                     dict(Type="Video", Codec="h264"),
                     dict(Type="Subtitle", Index=2, Codec="subrip", DisplayTitle="English"),
                     dict(Type="Subtitle", Index=4, Codec="pgssub", DisplayTitle="Picture")])])
    value.update(extra)
    return value


class Fixture(BaseHTTPRequestHandler):
    records = []
    camel = False
    unauthorized = False
    failure = ""
    transcode_url = "/Videos/movie/stream.ts?VideoCodec=h264"
    counter = 0
    movies = [item("movie", Name="New movie & Unicode \u00e9 \U0001f3ac")]
    series = item("series", "Series", Name="The Show")
    episodes = [item("e1", "Episode", Name="Pilot", SeriesId="series", SeasonId="s1", SeriesName="The Show", IndexNumber=1, ParentIndexNumber=1),
                item("e2", "Episode", Name="Second episode", SeriesId="series", SeasonId="s1", SeriesName="The Show", IndexNumber=2, ParentIndexNumber=1)]
    seasons = [item("s1", "Season", Name="The Show Season 01", SeriesId="series", IndexNumber=1, ChildCount=3),
               item("s1virtual", "Season", Name="Season 1 of The Show", SeriesId="series", IndexNumber=1, IsVirtualItem=True),
               item("s2", "Season", Name="The Show Season 2", SeriesId="series", IndexNumber=2)]
    music = item("music", "CollectionFolder", CollectionType="music")
    album = item("album", "MusicAlbum", Name="Album")
    artist = item("artist", "MusicArtist", Name="Artist")
    playlist = item("playlist", "Playlist", Name="My playlist")
    songs = [item("track1", "Audio", Name="Track one", AlbumId="album", Artists=["Artist"], Album="Album", IndexNumber=1),
             item("track2", "Audio", Name="Track two", AlbumId="album", Artists=["Artist"], Album="Album", IndexNumber=2)]

    def log_message(self, *_):
        pass

    def dispatch(self):
        path = urlsplit(self.path)
        self.query = {k: v[0] for k, v in parse_qs(path.query).items()}
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(data) if data else None
        self.records.append((self.command, path.path, self.query, body, dict(self.headers)))
        assert "/v1/" not in path.path, "A custom bridge request reached the network"
        if path.path == "/jellyfin/Users/AuthenticateByName":
            if body != dict(Username="chris", Pw="password & \u00e9"):
                return self.respond(401, {})
            return self.respond(200, dict(AccessToken=TOKEN, User=dict(Id=USER)))
        auth = self.headers.get("Authorization", "")
        if TOKEN not in auth or self.unauthorized:
            return self.respond(401, {})
        assert "api_key" not in self.query and "key" not in self.query
        local = path.path.removeprefix("/jellyfin")
        if self.failure and self.failure in local:
            return self.respond(500, {})
        if local == "/System/Info/Public":
            return self.respond(200, dict(ServerName="Fixture Jellyfin"))
        if local.endswith("/PlaybackInfo"):
            type(self).counter += 1
            return self.respond(200, dict(PlaySessionId=f"session-{self.counter}",
                MediaSources=[dict(Id="source-movie", TranscodingUrl=self.transcode_url)]))
        if local.startswith("/Sessions/") or local == "/Videos/ActiveEncodings":
            return self.respond(204, None)
        if "/Subtitles/" in local:
            return self.respond(200, "1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>Hello & goodbye</i>\r\n\r\n2\r\n00:00:05,000 --> 00:00:06,500\r\nSecond line\r\n\r\n")
        if local.startswith("/MediaSegments/"):
            return self.respond(200, dict(Items=[dict(Type="Intro", StartTicks=10000000, EndTicks=900000000),
                                                  dict(Type="Outro", StartTicks=35000000000, EndTicks=36000000000)]))
        if local.endswith("/Views"):
            return self.respond(200, dict(Items=[self.music, item("tv", "CollectionFolder")]))
        if local.endswith("/Resume"):
            older = copy.deepcopy(self.episodes[0])
            newer = copy.deepcopy(self.episodes[1])
            older["UserData"].update(PlaybackPositionTicks=100000000, LastPlayedDate="2026-11-25")
            newer["UserData"].update(PlaybackPositionTicks=300000000, LastPlayedDate="2026-11-26")
            return self.respond(200, dict(Items=[newer, older], TotalRecordCount=2))
        if local == "/Shows/NextUp":
            return self.respond(200, dict(Items=[self.episodes[1]]))
        if local.endswith("/Seasons"):
            return self.respond(200, dict(Items=self.seasons, TotalRecordCount=3))
        if local.endswith("/Episodes"):
            return self.respond(200, dict(Items=self.episodes, TotalRecordCount=2))
        if local.startswith("/Playlists/"):
            return self.respond(200, dict(Items=[self.songs[1], self.songs[0], self.songs[1]], TotalRecordCount=3))
        prefix = f"/Users/{USER}/Items/"
        if local.startswith(prefix):
            identifier = local[len(prefix):]
            values = self.movies + [self.series, self.music, self.album, self.artist, self.playlist] + self.episodes + self.seasons + self.songs
            found = next((i for i in values if i["Id"] == identifier), None)
            return self.respond(200, found) if found else self.respond(404, {})
        if local == "/Artists":
            return self.respond(200, dict(Items=[self.artist]))
        if local.endswith("/Items"):
            kind = self.query.get("IncludeItemTypes")
            entries = dict(Movie=self.movies, Series=[self.series], MusicAlbum=[self.album], Audio=self.songs, Playlist=[self.playlist]).get(kind, [])
            return self.respond(200, dict(Items=entries, TotalRecordCount=len(entries)))
        return self.respond(404, {})

    def respond(self, status, body):
        def camel(value):
            if isinstance(value, dict):
                return {k[:1].lower() + k[1:]: camel(v) for k, v in value.items()}
            if isinstance(value, list):
                return [camel(v) for v in value]
            return value
        if isinstance(body, str):
            data = body.encode()
        elif body is None:
            data = b""
        else:
            data = json.dumps(camel(body) if self.camel else body, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = dispatch
    do_POST = dispatch
    do_DELETE = dispatch


class DirectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="jf360-direct-")
        out = Path(cls.temp.name)
        tiny = SOURCE / "xbmc360/guilib/tinyxml"
        for p in tiny.iterdir():
            if p.is_file():
                shutil.copy2(p, out / p.name)
        p = out / "tinyxml.cpp"
        p.write_text(p.read_text().replace("#define USE_XBMC_FILESYSTEM", "// Host uses stdio"))
        # Only replace platform headers. Compile the actual Xbox HTTP adapter's
        # function bodies against host libcurl and pthread lock/factory adapters.
        native = (SOURCE / "xbmc360/jellyfin360/DirectNative.cpp").read_text()
        native = "\n".join(line for line in native.splitlines() if not line.startswith("#include "))
        host_native = out / "DirectNativeHost.cpp"
        host_native.write_text('#include "HostAdapters.h"\n#include "jellyfin360/DirectNative.h"\n' + native)
        home = (SOURCE / "xbmc360/guilib/windows/GUIWindowHome.cpp").read_text()
        job = home[home.index("struct FetchJob {"):home.index("FetchJob* searchJob=")]
        fetch = home[home.index("size_t Receive("):home.index("void CancelSearch(){")]
        host_fetch = out / "GUIFetchHost.cpp"
        host_fetch.write_text('''#include "HostAdapters.h"
#include "jellyfin360/DirectNative.h"
#include <sys/time.h>
typedef unsigned long DWORD;typedef long LONG;typedef void* LPVOID;
#define WINAPI
DWORD GetTickCount(){timeval t;gettimeofday(&t,NULL);return t.tv_sec*1000UL+t.tv_usec/1000;}
LONG InterlockedExchange(volatile LONG* p,LONG v){return __sync_lock_test_and_set(p,v);}
extern "C" int xbmc_curl_sockopt_cb(void*,curl_socket_t,curlsocktype);
''' + job + fetch + '''
JF360::DirectResponse HostFetch(const std::string& url){FetchJob j;j.url=url;Fetch(&j);JF360::DirectResponse r;r.status=j.status;r.body=j.response;r.error=j.ok?"":j.failure;return r;}
''')
        cls.exe = out / "direct-probe"
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "libcurl"], text=True).split()
        command = ["g++", "-std=c++03", "-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-Wno-deprecated-declarations", "-pthread",
                   "-I" + str(SOURCE / "xbmc360"), "-I" + str(ROOT / "tests"), str(ROOT / "tests/direct_probe.cpp"), str(host_native), str(host_fetch),
                   str(SOURCE / "xbmc360/jellyfin360/DirectClient.cpp"),
                   str(SOURCE / "xbmc360/jellyfin360/Protocol.cpp"),
                   str(out / "tinyxml.cpp"), str(out / "tinyxmlparser.cpp"), str(out / "tinyxmlerror.cpp"),
                   "-o", str(cls.exe)] + flags
        subprocess.run(command, check=True)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/jellyfin"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def setUp(self):
        Fixture.records = []
        Fixture.camel = False
        Fixture.unauthorized = False
        Fixture.failure = ""
        Fixture.transcode_url = "/Videos/movie/stream.ts?VideoCodec=h264"
        env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0")
        self.process = subprocess.Popen([str(self.exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, env=env)
        result = self.command(op="login", server=self.url, user="chris", password="password & \u00e9")
        self.assertTrue(result["ok"], result)

    def tearDown(self):
        self.process.stdin.close()
        code = self.process.wait(timeout=10)
        error = self.process.stderr.read()
        self.process.stdout.close()
        self.process.stderr.close()
        self.assertEqual(code, 0, error)
        self.assertNotIn("runtime error:", error)
        self.assertNotIn("AddressSanitizer", error)

    def command(self, **command):
        self.process.stdin.write(json.dumps(command) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError("Production probe exited unexpectedly: " + self.process.stderr.read())
        return json.loads(line)

    def request(self, route):
        result = self.command(op="request", route=route)
        self.assertTrue(result["ok"], result)
        return ET.fromstring(result["response"])

    def listing(self, path):
        return self.request("/v1/list.xml?path=" + quote(path, safe=""))

    def prepare(self, quality="480p", start=0, subtitle=-1, identifier="movie"):
        return self.request(f"/v1/prepare.xml?id={identifier}&quality={quality}&start={start}&subtitle={subtitle}")

    def test_login_uses_jellyfin_and_no_bridge(self):
        method, path, _, body, _ = Fixture.records[0]
        self.assertEqual((method, path), ("POST", "/jellyfin/Users/AuthenticateByName"))
        self.assertEqual(body["Username"], "chris")

    def test_bad_login(self):
        self.assertFalse(self.command(op="login", server=self.url, user="wrong", password="wrong")["ok"])

    def test_camel_case_and_unicode(self):
        Fixture.camel = True
        self.assertTrue(self.command(op="login", server=self.url, user="chris", password="password & \u00e9")["ok"])
        result = self.listing("jellyfin://movies/")
        self.assertEqual(result.findtext("item/title"), "New movie & Unicode \u00e9 \U0001f3ac")

    def test_home_has_existing_sections_and_hero(self):
        home = self.request("/v1/home.xml")
        self.assertEqual(home.findtext("server"), "Fixture Jellyfin")
        self.assertEqual([s.get("id") for s in home.findall("section")], ["views", "resume", "movies", "shows", "nextup"])
        self.assertTrue(home.findall("showcase/slide"))

    def test_continue_watching_one_per_series(self):
        result = self.listing("jellyfin://resume/")
        self.assertEqual([i.findtext("id") for i in result.findall("item")], ["e2"])

    def test_seasons_deduplicate_and_short_names(self):
        result = self.listing("jellyfin://folder/series/")
        self.assertEqual([i.findtext("label") for i in result.findall("item")], ["Season 1", "Season 2"])
        self.assertEqual(result.findtext("item/id"), "s1")

    def test_episode_titles_and_next_episode(self):
        result = self.listing("jellyfin://folder/s1/")
        self.assertEqual(result.get("layout"), "landscape")
        self.assertEqual(result.findtext("item/label"), "Pilot")
        detail = self.request("/v1/details.xml?id=e1")
        self.assertEqual(detail.findtext("next"), "e2")

    def test_series_continue(self):
        detail = self.request("/v1/details.xml?id=series")
        self.assertEqual(detail.findtext("continueid"), "e2")

    def test_fresh_movie_start_zero(self):
        result = self.prepare()
        url = result.findtext("url")
        self.assertTrue(url.startswith(self.url + "/Videos/movie/stream.ts?"))
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["StartTimeTicks"], ["0"])
        self.assertNotIn(TOKEN, url)
        request = next(r for r in Fixture.records if r[1].endswith("/PlaybackInfo"))
        self.assertEqual(request[3]["StartTimeTicks"], 0)
        self.assertFalse(request[3]["EnableDirectPlay"])

    def test_quality_profiles(self):
        for quality, width, height in [("360p", "640", "360"), ("480p", "854", "480"), ("720p", "1280", "720")]:
            query = parse_qs(urlsplit(self.prepare(quality).findtext("url")).query)
            self.assertEqual((query["MaxWidth"][0], query["MaxHeight"][0]), (width, height))
            self.assertEqual(query["Profile"], ["baseline"])
            self.assertEqual(query["CopyTimestamps"], ["false"])

    def test_resume_and_seek_report_absolute_time(self):
        result = self.prepare(start=1200000000)
        session = result.findtext("session")
        self.request(f"/v1/event?session={session}&state=start&seconds=3&paused=0")
        self.request(f"/v1/event?session={session}&state=progress&seconds=8&paused=1")
        self.request(f"/v1/event?session={session}&state=stop&seconds=10&paused=0")
        events = [r for r in Fixture.records if "/Sessions/Playing" in r[1]]
        self.assertEqual([r[3]["PositionTicks"] for r in events], [1230000000, 1280000000, 1300000000])
        self.assertTrue(events[1][3]["IsPaused"])
        self.assertTrue(any(r[0] == "DELETE" and r[1].endswith("ActiveEncodings") for r in Fixture.records))

    def test_original_position_not_added_twice(self):
        result = self.prepare("original", 1200000000)
        self.assertEqual(result.findtext("method"), "DirectPlay")
        self.request(f"/v1/event?session={result.findtext('session')}&state=start&seconds=121&paused=0")
        event = next(r for r in Fixture.records if "/Sessions/Playing" in r[1])
        self.assertEqual(event[3]["PositionTicks"], 1210000000)

    def test_playlist_preserves_order_and_duplicates(self):
        result = self.request("/v1/music-queue.xml?id=playlist&start=0")
        self.assertEqual([t.get("id") for t in result.findall("track")], ["track2", "track1", "track2"])
        query = next(r[2] for r in Fixture.records if r[1].endswith("/Playlists/playlist/Items"))
        self.assertNotIn("SortBy", query)

    def test_music_library_and_album(self):
        self.assertEqual(self.listing("jellyfin://folder/music/").findtext("item/id"), "album")
        tracks = self.listing("jellyfin://folder/album/")
        self.assertEqual(tracks.get("tracks"), "true")
        self.assertEqual([i.findtext("id") for i in tracks.findall("item")], ["track1", "track2"])

    def test_audio_profile(self):
        result = self.prepare("audio", identifier="track1")
        self.assertIn("/Audio/track1/stream.mp3?", result.findtext("url"))
        query = parse_qs(urlsplit(result.findtext("url")).query)
        self.assertEqual(query["AudioCodec"], ["mp3"])

    def test_subtitle_metadata_and_cues(self):
        detail = self.request("/v1/details.xml?id=movie")
        self.assertEqual([(t.get("index"), t.get("text")) for t in detail.findall("subtitles/track")], [("-1", None), ("2", "true"), ("4", "false")])
        cues = self.request("/v1/captions.xml?id=movie&index=2")
        self.assertEqual(cues.find("cue").text, "Hello & goodbye")
        self.assertEqual(cues.findall("cue")[1].get("end"), "6.500")

    def test_picture_subtitle_requests_burn_in(self):
        result = self.prepare(subtitle=4)
        query = parse_qs(urlsplit(result.findtext("url")).query)
        self.assertEqual(query["SubtitleMethod"], ["Encode"])

    def test_intro_and_outro_markers(self):
        detail = self.request("/v1/details.xml?id=e1")
        self.assertEqual([m.get("type") for m in detail.findall("segments/segment")], ["intro", "outro"])

    def test_external_stream_rejected(self):
        Fixture.transcode_url = "http://other.invalid/Videos/movie/stream.ts"
        self.assertFalse(self.command(op="request", route="/v1/prepare.xml?id=movie&quality=480p&start=0&subtitle=-1")["ok"])

    def test_no_transcode_permission(self):
        Fixture.transcode_url = ""
        result = self.command(op="request", route="/v1/prepare.xml?id=movie&quality=480p&start=0&subtitle=-1")
        self.assertFalse(result["ok"])
        self.assertIn("transcoding permissions", result["error"])

    def test_expired_login_is_actionable(self):
        Fixture.unauthorized = True
        result = self.command(op="request", route="/v1/details.xml?id=movie")
        self.assertFalse(result["ok"])
        self.assertIn("Sign in again", result["error"])

    def test_json_rejects_malformed_trailing_and_deep_input(self):
        for text in ['{"a":1,}', '{"a":1} extra', '[01]', '{"a":NaN}', '"\\ud800"', '[' * 60 + '0' + ']' * 60]:
            self.assertFalse(self.command(op="parse", text=text)["ok"], text)

    def test_large_ticks_and_unicode_surrogates(self):
        result = self.command(op="parse", text='{"ticks":864000000000,"title":"\\ud83c\\udfac"}')
        self.assertEqual(result["result"], dict(ticks=864000000000, title="\U0001f3ac"))

    def test_bridge_config_cannot_be_misused(self):
        self.assertFalse(self.command(op="config", xml="<jellyfin360><bridge>http://127.0.0.1:8098</bridge><key>old-pair-key</key></jellyfin360>")["ok"])

    def test_generated_directory_accepted_by_native_parser(self):
        result = self.command(op="request", route="/v1/list.xml?path=jellyfin%3A%2F%2Fmovies%2F")
        self.assertTrue(result["ok"])
        self.assertTrue(self.command(op="directory", xml=result["response"])["ok"])

    def test_media_authentication_stays_on_configured_server(self):
        good = self.command(op="authorization", url=self.url + "/Videos/movie/stream.ts")
        self.assertIn(TOKEN, good["value"])
        for url in [self.url + "-other/Videos/movie/stream.ts", "http://elsewhere.invalid/Items/movie/Images/Primary"]:
            self.assertEqual(self.command(op="authorization", url=url)["value"], "")

    def test_artwork_urls_are_account_scoped_without_token(self):
        listing = self.listing("jellyfin://movies/")
        artwork = listing.findtext("item/thumb")
        self.assertNotIn(TOKEN, artwork)
        self.assertEqual(parse_qs(urlsplit(artwork).query)["jf360_user"], [USER])

    def test_latest_played_episode_updates_series_and_resume(self):
        prepared = self.prepare(identifier="e1")
        self.request(f"/v1/event?session={prepared.findtext('session')}&state=start&seconds=42&paused=0")
        result = self.listing("jellyfin://resume/")
        self.assertEqual(result.findtext("item/id"), "e1")
        self.assertEqual(result.findtext("item/resume"), "420000000")
        detail = self.request("/v1/details.xml?id=series")
        self.assertEqual(detail.findtext("continueid"), "e1")

    def test_paged_music_queue_uses_requested_offset(self):
        self.request("/v1/music-queue.xml?id=track1&context=jellyfin%3A%2F%2Fsongs%2F&start=500")
        query = [r[2] for r in Fixture.records if r[1].endswith("/Items")][-1]
        self.assertEqual((query["StartIndex"], query["Limit"]), ("500", "500"))

    def test_jellyfin_failures_surface_as_errors(self):
        Fixture.failure = "/Items/movie"
        result = self.command(op="request", route="/v1/details.xml?id=movie")
        self.assertFalse(result["ok"])
        self.assertIn("HTTP 500", result["error"])

    def test_invalid_subtitle_and_quality_are_rejected(self):
        for suffix in ["quality=2160p&start=0&subtitle=-1", "quality=480p&start=-1&subtitle=-1", "quality=480p&start=0&subtitle=999"]:
            self.assertFalse(self.command(op="request", route="/v1/prepare.xml?id=movie&" + suffix)["ok"])

    def test_original_does_not_start_transcoding(self):
        result = self.prepare("original")
        query = parse_qs(urlsplit(result.findtext("url")).query)
        self.assertEqual(query["Static"], ["true"])
        request = next(r for r in Fixture.records if r[1].endswith("/PlaybackInfo"))
        self.assertTrue(request[3]["EnableDirectPlay"])
        self.assertFalse(request[3]["EnableTranscoding"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
