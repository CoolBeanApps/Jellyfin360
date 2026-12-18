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
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit, quote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get("JF360_SOURCE_ROOT", ROOT / "work/native"))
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
    group_movies = False
    custom_css = ""
    subtitle_delay = 0
    vod_source = None
    camel = False
    unauthorized = False
    similar = []
    markers = None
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
    books = item("books", "CollectionFolder", CollectionType="books")
    book = item("book", "AudioBook", Name="An audiobook", UserData=dict(PlaybackPositionTicks=1230000000), MediaSources=[dict(Id="book-source",Container="m4b",MediaStreams=[dict(Type="Audio",Index=0,Codec="aac",Language="eng")],Chapters=[dict(Name="Opening",StartPositionTicks=0),dict(Name="Part two",StartPositionTicks=1000000000)])])
    movie_library = item("movie-library","CollectionFolder",CollectionType="movies")
    music = item("music", "CollectionFolder", CollectionType="music")
    album = item("album", "MusicAlbum", Name="Album")
    artist = item("artist", "MusicArtist", Name="Artist")
    playlist = item("playlist", "Playlist", Name="My playlist")
    channels = [item("channel1", "TvChannel", Name="News & Weather", ChannelNumber="2.1", MediaSources=[], CurrentProgram=dict(Name="Evening News", Overview="Tonight's headlines")),
                item("channel2", "TvChannel", Name="Movies", ChannelNumber="10", CurrentProgram=dict(Name="Movie night"))]
    live_open_required = False
    live_forbidden = False
    live_empty = False
    opened_streams = set()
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
        if local == "/System/Configuration":return self.respond(200,dict(EnableGroupingMoviesIntoCollections=self.group_movies))
        if local == "/Branding/Configuration":return self.respond(200,dict(CustomCss=self.custom_css))
        if local.startswith("/LiveTv/") and self.live_forbidden:
            return self.respond(403, {})
        if local == "/LiveTv/Channels":
            assert self.query.get("AddCurrentProgram") in {"true", "false"}
            assert self.query.get("SortBy") == "ChannelNumber,SortName"
            values = [] if self.live_empty else self.channels
            if self.query.get("IsFavorite") == "true": values = [c for c in values if c.get("UserData",{}).get("IsFavorite")]
            offset = int(self.query.get("StartIndex", "0"))
            limit = int(self.query.get("Limit", "80"))
            return self.respond(200, dict(Items=values[offset:offset+limit], TotalRecordCount=len(values)))
        if local == "/Items" and self.query.get("IncludeItemTypes") == "LiveTvChannel":
            values = [c for c in self.channels if self.query.get("SearchTerm", "").lower() in c["Name"].lower()]
            if self.query.get("IsFavorite") == "true": values = [c for c in values if c.get("UserData",{}).get("IsFavorite")]
            start, limit = int(self.query.get("StartIndex","0")), int(self.query.get("Limit","80"))
            return self.respond(200, dict(Items=values[start:start+limit],TotalRecordCount=len(values)))
        if local == "/LiveTv/Programs":
            ids=self.query.get("ChannelIds", "").split(",")
            return self.respond(200, dict(Items=[dict(ChannelId=x,Name="Guide & show " + str(n),StartDate="2026-11-30T03:00:00Z") for x in ids for n in range(3)]))
        if local.startswith("/LiveTv/Channels/"):
            value = next((x for x in self.channels if x["Id"] == local.split("/")[-1]), None)
            return self.respond(200, value) if value else self.respond(404, {})
        if local == "/LiveStreams/Close":
            stream = self.query.get("LiveStreamId")
            if stream not in self.opened_streams:
                return self.respond(404, {})
            self.opened_streams.remove(stream)
            return self.respond(204, None)
        if local == "/LiveStreams/Open":
            assert body["OpenToken"] == "fixture-open-token"
            assert body["ItemId"] in [c["Id"] for c in self.channels]
            stream = "opened-" + body["PlaySessionId"]
            self.opened_streams.add(stream)
            return self.respond(200, dict(MediaSource=dict(Id="native-source", RequiresClosing=True, LiveStreamId=stream, TranscodingUrl=self.transcode_url, MediaStreams=[dict(Type="Video", AverageFrameRate=59.94)])))
        if local.endswith("/PlaybackInfo"):
            type(self).counter += 1
            if local.split("/")[-2] in [c["Id"] for c in self.channels]:
                if body.get("MediaSourceId") not in [None, "native-source"]:
                    return self.respond(200, dict(PlaySessionId="stale-source", MediaSources=[]))
                if self.opened_streams:
                    return self.respond(503, dict(Error="Only one tuner"))
                session = f"session-{self.counter}"
                if self.live_open_required:
                    source = dict(Id="native-source", RequiresOpening=True, OpenToken="fixture-open-token")
                else:
                    stream = "live-" + session
                    self.opened_streams.add(stream)
                    source = dict(Id="native-source", RequiresOpening=True, RequiresClosing=True, LiveStreamId=stream, TranscodingUrl=self.transcode_url, MediaStreams=[dict(Type="Video", AverageFrameRate=59.94)])
                return self.respond(200, dict(PlaySessionId=session, MediaSources=[source]))
            return self.respond(200, dict(PlaySessionId=f"session-{self.counter}",
                MediaSources=[self.vod_source or dict(Id="source-movie", TranscodingUrl=self.transcode_url)]))
        if local.startswith("/Sessions/") or local == "/Videos/ActiveEncodings":
            return self.respond(204, None)
        if "/Subtitles/" in local:
            if self.subtitle_delay:time.sleep(self.subtitle_delay)
            return self.respond(200, "1\r\n00:00:01,000 --> 00:00:03,000\r\n<i>Hello & goodbye</i>\r\n\r\n2\r\n00:00:05,000 --> 00:00:06,500\r\nSecond line\r\n\r\n")
        if local.endswith("/Similar"):
            return self.respond(200, dict(Items=self.similar))
        if local.startswith("/MediaSegments/"):
            if getattr(self,'marker_delay',0):time.sleep(self.marker_delay)
            if self.markers is not None:return self.respond(200, dict(Items=self.markers))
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
            values = self.channels + self.movies + [self.series, self.music, self.album, self.artist, self.playlist,self.books,self.book,self.movie_library] + self.episodes + self.seasons + self.songs
            found = next((i for i in values if i["Id"] == identifier), None)
            return self.respond(200, found) if found else self.respond(404, {})
        if local == "/Artists":
            return self.respond(200, dict(Items=[self.artist]))
        if local.endswith("/Items"):
            if self.query.get("PersonIds"):
                return self.respond(200,dict(Items=[self.movies[0]],TotalRecordCount=1))
            kind = self.query.get("IncludeItemTypes")
            entries = dict(Movie=self.movies, Series=[self.series], MusicAlbum=[self.album], **{"AudioBook,Audio":[self.book]}, Audio=self.songs, Playlist=[self.playlist]).get(kind, [])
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
        host_native.write_text('#include "HostAdapters.h"\n#include "jellyfin360/DirectNative.h"\n#include "jellyfin360/Version.h"\n#include "jellyfin360/JellyfinUI.h"\n#include <cstdio>\n' + native)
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
        Fixture.marker_delay=0
        Fixture.group_movies=False;Fixture.custom_css="";Fixture.subtitle_delay=0;Fixture.vod_source=None
        Fixture.camel = False
        Fixture.unauthorized = False
        Fixture.failure = ""
        Fixture.similar = []
        Fixture.markers = None
        Fixture.live_open_required = False
        Fixture.live_forbidden = False
        Fixture.live_empty = False
        Fixture.opened_streams = set()
        Fixture.channels[0]["CurrentProgram"] = dict(Name="Evening News", Overview="Tonight's headlines")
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

    def test_resume_cards_and_details_use_different_jellyfin_artwork(self):
        original = copy.deepcopy(Fixture.episodes[1])
        try:
            episode = Fixture.episodes[1]
            episode["ImageTags"]["Thumb"] = "episode-thumb"
            episode["BackdropImageTags"] = ["episode-hero", "episode-alternate"]
            home = self.request("/v1/home.xml")
            card = home.find("section[@id='resume']/directory/item[id='e2']")
            thumb = urlsplit(card.findtext("thumb"))
            backdrop = urlsplit(card.findtext("backdrop"))
            self.assertTrue(thumb.path.endswith("/e2/Images/Thumb"))
            self.assertEqual(parse_qs(thumb.query)["Tag"], ["episode-thumb"])
            self.assertTrue(backdrop.path.endswith("/e2/Images/Backdrop"))
            detail = self.request("/v1/details.xml?id=e2")
            alternate = urlsplit(detail.findtext("backdrop"))
            self.assertTrue(alternate.path.endswith("/e2/Images/Backdrop/1"))
            self.assertEqual(parse_qs(alternate.query)["Tag"], ["episode-alternate"])
            self.assertTrue(urlsplit(detail.findtext("detailart")).path.endswith("/e2/Images/Primary"))
        finally:
            Fixture.episodes[1] = original

    def test_screensaver_requests_sharper_art_without_enlarging_home_images(self):
        home = self.request("/v1/home.xml")
        slide = home.find("showcase/slide[id='movie']")
        regular = parse_qs(urlsplit(slide.findtext("backdrop")).query)
        self.assertEqual((regular["MaxWidth"], regular["MaxHeight"]), (["960"], ["540"]))
        full_size = urlsplit(slide.findtext("screensaverart"))
        self.assertEqual(full_size.path, "/jellyfin/Items/movie/Images/Backdrop")
        query = parse_qs(full_size.query)
        self.assertEqual((query["MaxWidth"], query["MaxHeight"], query["jf360_image"]),
                         (["1920"], ["1080"], ["5"]))
        self.assertEqual(self.request("/v1/details.xml?id=movie").findtext("screensaverart"),
                         slide.findtext("screensaverart"))

        original = Fixture.movies[0]["BackdropImageTags"]
        try:
            Fixture.movies[0]["BackdropImageTags"] = []
            poster = urlsplit(self.request("/v1/details.xml?id=movie").findtext("screensaverart"))
            self.assertEqual(poster.path, "/jellyfin/Items/movie/Images/Primary")
            query = parse_qs(poster.query)
            self.assertEqual((query["MaxWidth"], query["MaxHeight"], query["jf360_image"]),
                             (["1280"], ["1920"], ["6"]))
        finally:
            Fixture.movies[0]["BackdropImageTags"] = original

    def test_title_logos_preserve_alpha_and_inherit_from_series(self):
        original = copy.deepcopy(Fixture.movies[0])
        episode = copy.deepcopy(Fixture.episodes[0])
        try:
            Fixture.movies[0]["ImageTags"]["Logo"] = "movie-logo-tag"
            Fixture.episodes[0].update(ParentLogoItemId="series", ParentLogoImageTag="series-logo-tag")
            movie = self.request("/v1/details.xml?id=movie")
            logo = urlsplit(movie.findtext("logo"))
            self.assertEqual(logo.path, "/jellyfin/Items/movie/Images/Logo")
            q = parse_qs(logo.query)
            self.assertEqual(q["Format"], ["Png"])
            self.assertEqual(q["Tag"], ["movie-logo-tag"])
            self.assertNotIn(TOKEN, logo.geturl())
            listing = self.listing("jellyfin://folder/s1/")
            inherited = listing.findtext("item/logo")
            self.assertIn("/Items/series/Images/Logo?", inherited)
            self.assertEqual(parse_qs(urlsplit(inherited).query)["Tag"], ["series-logo-tag"])
            detail = self.request("/v1/details.xml?id=e1")
            self.assertEqual(detail.findtext("logo"), inherited)
            art = urlsplit(detail.findtext("detailart"))
            self.assertEqual(art.path, "/jellyfin/Items/e1/Images/Primary")
            self.assertEqual(parse_qs(art.query)["MaxWidth"], ["960"])
            self.assertEqual(parse_qs(art.query)["MaxHeight"], ["540"])
            home = self.request("/v1/home.xml")
            self.assertTrue(any("/Items/movie/Images/Logo?" in e.findtext("logo", "") for e in home.findall("showcase/slide")))
        finally:
            Fixture.movies[0] = original
            Fixture.episodes[0] = episode

    def test_missing_title_logo_keeps_text_and_does_not_probe_images(self):
        detail = self.request("/v1/details.xml?id=e2")
        self.assertEqual(detail.findtext("logo"), "")
        self.assertEqual(detail.findtext("title"), "Second episode")
        self.assertFalse(any("/Images/Logo" in path for method, path, *_ in Fixture.records))

    def test_continue_watching_one_per_series(self):
        result = self.listing("jellyfin://resume/")
        self.assertEqual([i.findtext("id") for i in result.findall("item")], ["e2"])

    def test_seasons_deduplicate_and_short_names(self):
        result = self.listing("jellyfin://folder/series/")
        self.assertEqual([i.findtext("label") for i in result.findall("item")], ["Season 1", "Season 2"])
        self.assertEqual(result.findtext("item/id"), "s1")
        self.assertEqual(result.get("content"), "seasons")
        self.assertEqual(result.get("seriesid"), "series")

    def test_episode_titles_and_next_episode(self):
        result = self.listing("jellyfin://folder/s1/")
        self.assertEqual(result.get("layout"), "landscape")
        self.assertEqual(result.get("content"), "episodes")
        self.assertEqual(result.get("seriesid"), "series")
        self.assertEqual(result.get("seasonid"), "s1")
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
        for quality, width, height in [("360p", "640", "360"), ("480p", "854", "480"), ("720p", "1280", "720"), ("1080p", "1920", "1080")]:
            query = parse_qs(urlsplit(self.prepare(quality).findtext("url")).query)
            self.assertEqual((query["MaxWidth"][0], query["MaxHeight"][0]), (width, height))
            self.assertEqual(query["Profile"], ["baseline"])
            self.assertEqual(query["CopyTimestamps"], ["false"])
            self.assertNotIn("Framerate", query)
            self.assertNotIn("MaxFramerate", query)

    def test_custom_bitrate_preserves_requested_resolution(self):
        result = self.request("/v1/prepare.xml?id=movie&quality=1080p&bitrate=2750000")
        query = parse_qs(urlsplit(result.findtext("url")).query)
        self.assertEqual((query["MaxWidth"], query["MaxHeight"]), (["1920"], ["1080"]))
        self.assertEqual(query["VideoBitRate"], ["2750000"])
        self.assertEqual(result.findtext("videobitrate"), "2750000")
        request = next(r for r in Fixture.records if r[1].endswith("/PlaybackInfo"))
        self.assertEqual(request[3]["MaxStreamingBitrate"], 2942000)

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

    def test_requested_source_frame_rate_is_not_capped(self):
        for fps in [23.976, 25, 29.97, 50, 59.94]:
            Fixture.movies[0]["MediaSources"][0]["MediaStreams"][0]["AverageFrameRate"] = fps
            result = self.prepare("1080p")
            self.assertAlmostEqual(float(result.findtext("sourcefps")), fps, places=3)
            query = parse_qs(urlsplit(result.findtext("url")).query)
            self.assertNotIn("MaxFramerate", query)
            self.assertNotIn("Framerate", query)
            request = [r for r in Fixture.records if r[1].endswith("/PlaybackInfo")][-1]
            conditions = request[3]["DeviceProfile"]["CodecProfiles"][0]["Conditions"]
            self.assertNotIn("VideoFramerate", [x["Property"] for x in conditions])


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

    def test_cast_portraits_roles_and_server_similar_titles(self):
        original=copy.deepcopy(Fixture.movies[0])
        try:
            Fixture.movies[0]["People"]=[dict(Id="actor1",Name="Actor & One",Role="Lead",Type="Actor",PrimaryImageTag="portrait-tag"),dict(Id="actor1",Name="Duplicate",Type="Actor"),dict(Id="writer1",Name="A writer",Type="Writer")]
            other=item("related-movie",Name="Another movie")
            Fixture.similar=[Fixture.movies[0],other,other,Fixture.series,Fixture.songs[0]]
            related=self.request("/v1/related.xml?id=movie")
            people=related.findall("cast/directory/item")
            self.assertEqual([p.findtext("label") for p in people],["Actor & One","A writer"])
            self.assertEqual(people[0].findtext("plot"),"Lead")
            art=people[0].findtext("thumb");self.assertIn("/Items/actor1/Images/Primary",art)
            self.assertEqual(parse_qs(urlsplit(art).query)["Tag"],["portrait-tag"])
            self.assertNotIn(TOKEN,art);self.assertEqual(people[1].findtext("thumb"),"")
            items=related.findall("similar/directory/item")
            self.assertEqual([v.findtext("id") for v in items],[other["Id"],Fixture.series["Id"]])
            self.listing(people[0].findtext("path"))
            query=next(r[2] for r in Fixture.records if r[2].get("PersonIds"))
            self.assertEqual(query["PersonIds"],"actor1");self.assertEqual(query["IncludeItemTypes"],"Movie,Series")
        finally:Fixture.movies[0].clear();Fixture.movies[0].update(original)

    def test_unavailable_recommendations_do_not_break_detail_or_play(self):
        Fixture.failure="/Similar"
        self.assertEqual(self.request("/v1/related.xml?id=movie").findtext("available"),"false")
        self.assertEqual(self.request("/v1/details.xml?id=movie").findtext("id"),"movie")
        self.request("/v1/prepare.xml?id=movie&quality=480p&start=0&subtitle=-1")

    def test_unrelated_markers_keep_named_intro_chapter_fallback(self):
        original=copy.deepcopy(Fixture.episodes[0])
        try:
            Fixture.markers=[dict(Type="Recap",StartTicks=0,EndTicks=10000000),dict(Type="Intro",StartTicks=-1,EndTicks=20000000)]
            Fixture.episodes[0]["Chapters"]=[dict(Name="Opening",StartPositionTicks=0),dict(Name="Intro",StartPositionTicks=100000000),dict(Name="Episode",StartPositionTicks=400000000)]
            segments=self.request("/v1/details.xml?id=e1").findall("segments/segment")
            self.assertEqual([(m.get("type"),float(m.get("start")),float(m.get("end"))) for m in segments],[("recap",0.0,1.0),("intro",10.0,40.0)])
        finally:Fixture.episodes[0].clear();Fixture.episodes[0].update(original)

    def test_recap_metadata_and_named_chapter_fallback(self):
        original=copy.deepcopy(Fixture.episodes[0])
        try:
            Fixture.markers=[dict(Type="Recap",StartTicks=0,EndTicks=300000000),
                             dict(Type="Preview",StartTicks=300000000,EndTicks=400000000)]
            detail=self.request("/v1/details.xml?id=e1")
            self.assertEqual([(s.get("type"),float(s.get("end"))) for s in detail.findall("segments/segment")],[("recap",30.0)])
            Fixture.markers=[]
            Fixture.episodes[0]["Chapters"]=[dict(Name="Previously on",StartPositionTicks=0),
                dict(Name="Intro",StartPositionTicks=300000000),dict(Name="Episode",StartPositionTicks=600000000)]
            segments=self.request("/v1/details.xml?id=e1").findall("segments/segment")
            self.assertEqual([(s.get("type"),float(s.get("start")),float(s.get("end"))) for s in segments],[("recap",0.0,30.0),("intro",30.0,60.0)])
        finally:Fixture.episodes[0].clear();Fixture.episodes[0].update(original)

    def test_chapter_credits_preserve_opening_and_post_credit_boundaries(self):
        original=copy.deepcopy(Fixture.episodes[0])
        try:
            Fixture.markers=[]
            Fixture.episodes[0]["Chapters"]=[dict(Name="Opening credits",StartPositionTicks=0),
                dict(Name="Episode",StartPositionTicks=300000000),
                dict(Name="End Credits",StartPositionTicks=600000000),
                dict(Name="Post-Credits Scene",StartPositionTicks=900000000)]
            segments=self.request("/v1/details.xml?id=e1").findall("segments/segment")
            self.assertEqual([(s.get("type"),float(s.get("end"))) for s in segments],[("intro",30.0),("outro",90.0)])
            self.assertEqual(segments[-1].get("followingchapter"),"true")
            Fixture.markers=[dict(Type="Outro",StartTicks=600000000,EndTicks=900000000)]
            segments=self.request("/v1/details.xml?id=e1").findall("segments/segment")
            self.assertEqual(segments[0].get("followingchapter"),"true")
            Fixture.markers=[]
            del Fixture.episodes[0]["Chapters"][2]
            segments=self.request("/v1/details.xml?id=e1").findall("segments/segment")
            self.assertEqual([s.get("type") for s in segments],["intro"])
        finally:Fixture.episodes[0].clear();Fixture.episodes[0].update(original)

    def test_recap_falls_back_to_source_chapters_with_a_real_end(self):
        original = copy.deepcopy(Fixture.episodes[0])
        try:
            Fixture.markers = []
            episode = Fixture.episodes[0]
            episode["Chapters"] = [dict(Name="Chapter 1", StartPositionTicks=0)]
            source = dict(Id="fixture-source", Chapters=[
                dict(Name="  01 - Last time on", StartPositionTicks=0),
                dict(Name="Chapter 1", StartPositionTicks=0),
                dict(Name="Main story", StartPositionTicks=250000000),
            ])
            episode["MediaSources"] = [source]
            detail = self.request("/v1/details.xml?id=e1")
            self.assertEqual([(s.get("type"), s.get("end")) for s in detail.findall("segments/segment")],
                             [("recap", "25.000")])
            source["Chapters"].pop()
            self.assertEqual(self.request("/v1/details.xml?id=e1").findall("segments/segment"), [])
            source["Chapters"] = [dict(Name="Recapture", StartPositionTicks=0),
                                  dict(Name="Chapter 2", StartPositionTicks=250000000)]
            self.assertEqual(self.request("/v1/details.xml?id=e1").findall("segments/segment"), [])
        finally:
            Fixture.episodes[0].clear()
            Fixture.episodes[0].update(original)

    def test_next_preparation_buffers_the_first_unskipped_frame(self):
        Fixture.markers = [
            dict(Type="Intro", StartTicks=203750000, EndTicks=421250000),
            dict(Type="Recap", StartTicks=0, EndTicks=203750000),
        ]
        for flags, expected in [("&skipintro=true&skiprecap=true", 421250000),
                                ("&skiprecap=true", 203750000), ("&skipintro=true", 0)]:
            prepared = self.request("/v1/preload.xml?id=e2&quality=480p" + flags)
            self.assertEqual(float(prepared.findtext("start")), expected / 10000000)
            query = parse_qs(urlsplit(prepared.findtext("playback/url")).query)
            self.assertEqual(query["StartTimeTicks"], [str(expected)])
        Fixture.markers[0]["StartTicks"] += 10000000
        prepared = self.request("/v1/preload.xml?id=e2&quality=480p&skipintro=true&skiprecap=true")
        self.assertEqual(prepared.findtext("start"), "20.375")

    def test_next_preparation_is_not_reported_as_watching(self):
        prepared=self.request("/v1/preload.xml?id=e2&quality=720p")
        self.assertEqual(prepared.findtext("details/id"),"e2")
        playback=prepared.find("playback")
        self.assertTrue(playback.findtext("session"))
        query=parse_qs(urlsplit(playback.findtext("url")).query)
        self.assertEqual(query["StartTimeTicks"],["0"])
        self.assertEqual(query["MaxHeight"],["720"])
        self.assertFalse(any("/Sessions/Playing" in r[1] for r in Fixture.records))
        self.assertNotIn(TOKEN,playback.findtext("url"))
        self.request("/v1/event?session="+playback.findtext("session")+"&state=start&seconds=0")
        started=[r for r in Fixture.records if r[1].endswith("/Sessions/Playing")]
        self.assertEqual(len(started),1)
        self.assertEqual(started[0][3]["ItemId"],"e2")

    def test_next_preparation_rejects_movies_and_live_tv(self):
        for identifier in ["movie","channel1"]:
            result=self.command(op="request",route=f"/v1/preload.xml?id={identifier}&quality=480p")
            self.assertFalse(result["ok"])

    def test_cancelling_next_preparation_releases_only_unused_encoding(self):
        current=self.prepare()
        self.request("/v1/event?session="+current.findtext("session")+"&state=start&seconds=0")
        next=self.request("/v1/preload.xml?id=e2&quality=480p").find("playback")
        before=len(Fixture.records)
        self.assertTrue(self.command(op="discard-preload",session=next.findtext("session"))["ok"])
        deleted=[r for r in Fixture.records[before:] if r[0]=="DELETE"]
        self.assertEqual([r[2]["PlaySessionId"] for r in deleted],[next.findtext("session")])
        self.assertFalse(any("/Sessions/Playing" in r[1] for r in Fixture.records[before:]))

    def test_cancellation_cannot_release_next_after_it_started(self):
        next=self.request("/v1/preload.xml?id=e2&quality=480p").find("playback")
        self.request("/v1/event?session="+next.findtext("session")+"&state=start&seconds=0")
        before=len(Fixture.records)
        self.command(op="discard-preload",session=next.findtext("session"))
        self.assertFalse(any(r[0]=="DELETE" for r in Fixture.records[before:]))

    def test_next_preparation_does_not_block_foreground_playback_commands(self):
        Fixture.marker_delay=1.5
        result=self.command(op="concurrent-preload")
        self.assertTrue(result["ok"] and result["preload_ok"],result)
        self.assertLess(result["control_ms"],800,result)

    def test_channel_artwork_preserves_alpha_and_has_cache_revision(self):
        logo=self.request("/v1/channel.xml?id=channel1").findtext("channellogo")
        query=parse_qs(urlsplit(logo).query)
        self.assertEqual(query["Format"],["Png"]);self.assertEqual(query["jf360_image"],["3"])
        self.assertEqual(query["jf360_user"],[USER]);self.assertNotIn(TOKEN,logo)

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
        for suffix in ["quality=9999p&start=0&subtitle=-1", "quality=480p&start=-1&subtitle=-1", "quality=480p&start=0&subtitle=999"]:
            self.assertFalse(self.command(op="request", route="/v1/prepare.xml?id=movie&" + suffix)["ok"])

    def test_original_video_is_no_longer_an_available_playback_mode(self):
        result = self.command(op="request", route="/v1/prepare.xml?id=movie&quality=original&start=0&subtitle=-1")
        self.assertFalse(result["ok"])
        self.assertFalse(any(r[1].endswith("/PlaybackInfo") for r in Fixture.records))


    def test_live_tv_is_accessible_from_libraries(self):
        result = self.listing("jellyfin://views/")
        links = [i.findtext("path") for i in result.findall("item")]
        self.assertIn("jellyfin://livetv/", links)
        self.assertEqual(links.count("jellyfin://livetv/"), 1)

    def test_stop_retains_last_episode_and_final_position(self):
        result = self.prepare(identifier="e1")
        self.request(f"/v1/event?session={result.findtext('session')}&state=stop&seconds=42")
        resume = self.listing("jellyfin://resume/")
        self.assertEqual(resume.findtext("item/id"), "e1")
        self.assertEqual(resume.findtext("item/resume"), "420000000")

    def test_live_channel_browsing_has_numbers_programs_and_paging(self):
        result = self.listing("jellyfin://livetv/")
        self.assertEqual(result.get("content"), "livetv")
        channels = result.findall("item")
        self.assertEqual(channels[0].findtext("path"), "jellyfin://channel/channel1/")
        self.assertEqual(channels[0].findtext("label"), "2.1  News & Weather  -  Evening News")
        self.assertIn("/Items/channel1/Images/Primary?", channels[0].findtext("thumb"))
        self.assertEqual(self.listing("jellyfin://livetv/?start=1").findtext("item/id"), "channel2")

    def test_live_channel_header_metadata_and_missing_guide(self):
        result = self.request("/v1/channel.xml?id=channel1")
        self.assertEqual(result.findtext("title"), "Evening News")
        self.assertEqual(result.findtext("channelname"), "News & Weather")
        self.assertEqual(result.findtext("channelnumber"), "2.1")
        self.assertIn("/Items/channel1/Images/Primary?", result.findtext("channellogo"))
        self.assertEqual(result.findtext("resume"), "0")
        Fixture.channels[0]["CurrentProgram"] = {}
        self.assertEqual(self.request("/v1/channel.xml?id=channel1").findtext("title"), "News & Weather")
        self.assertFalse(any("MediaSegments" in r[1] for r in Fixture.records))

    def test_live_metadata_refresh_does_not_retune(self):
        playback = self.prepare(identifier="channel1")
        Fixture.channels[0]["CurrentProgram"]["Name"] = "Late News"
        self.assertEqual(self.request("/v1/channel.xml?id=channel1").findtext("title"), "Late News")
        self.assertEqual(len(Fixture.opened_streams), 1)
        self.assertEqual(len([r for r in Fixture.records if r[1].endswith("/PlaybackInfo")]), 1)

    def test_live_initial_tune_does_not_require_item_media_sources(self):
        result = self.prepare(identifier="channel1", start=999000000)
        query = parse_qs(urlsplit(result.findtext("url")).query)
        self.assertEqual(query["LiveStreamId"], ["live-" + result.findtext("session")])
        self.assertEqual(query["StartTimeTicks"], ["0"])
        self.assertEqual(query["jf360_live"], ["1"])
        self.assertIn("/Videos/channel1/stream.ts?", result.findtext("url"))
        self.assertAlmostEqual(float(result.findtext("sourcefps")), 59.94)
        body = [r[3] for r in Fixture.records if r[1].endswith("/PlaybackInfo")][-1]
        self.assertNotIn("MediaSourceId", body)
        self.assertTrue(body["AutoOpenLiveStream"])
        self.assertFalse(body["EnableDirectPlay"])
        self.assertFalse(body["AllowVideoStreamCopy"])
        self.assertNotIn(TOKEN, result.findtext("url"))

    def test_live_explicit_open_fallback(self):
        Fixture.live_open_required = True
        result = self.prepare(identifier="channel1")
        self.assertEqual(parse_qs(urlsplit(result.findtext("url")).query)["LiveStreamId"], ["opened-" + result.findtext("session")])
        body = [r[3] for r in Fixture.records if r[1].endswith("/LiveStreams/Open")][-1]
        self.assertEqual(body["ItemId"], "channel1")
        self.assertEqual(body["StartTimeTicks"], 0)
        self.assertFalse(body["EnableDirectStream"])

    def test_live_switch_releases_single_tuner_before_next_open(self):
        first = self.prepare(identifier="channel1")
        second = self.prepare(identifier="channel2")
        self.assertNotEqual(first.findtext("session"), second.findtext("session"))
        self.assertEqual(Fixture.opened_streams, {"live-" + second.findtext("session")})
        close_at = next(n for n,r in enumerate(Fixture.records) if r[1].endswith("/LiveStreams/Close"))
        next_at = next(n for n,r in enumerate(Fixture.records) if r[1].endswith("channel2/PlaybackInfo"))
        self.assertLess(close_at, next_at)
        self.request(f"/v1/event?session={first.findtext('session')}&state=stop&seconds=10")
        self.assertEqual(Fixture.opened_streams, {"live-" + second.findtext("session")})

    def test_live_stop_reports_id_and_releases_tuner(self):
        result = self.prepare(identifier="channel1")
        session = result.findtext("session")
        self.request(f"/v1/event?session={session}&state=start&seconds=10")
        self.request(f"/v1/event?session={session}&state=progress&seconds=50")
        self.request(f"/v1/event?session={session}&state=stop&seconds=60")
        events = [r[3] for r in Fixture.records if "/Sessions/Playing" in r[1]]
        self.assertTrue(all(x["LiveStreamId"] == "live-" + session for x in events))
        self.assertTrue(all(not x["CanSeek"] for x in events))
        self.assertFalse(Fixture.opened_streams)
        self.assertEqual(self.request("/v1/details.xml?id=channel1").findtext("resume"), "0")

    def test_live_stop_releases_tuner_even_if_report_fails(self):
        result = self.prepare(identifier="channel1")
        Fixture.failure = "/Sessions/Playing/Stopped"
        self.assertFalse(self.command(op="request", route=f"/v1/event?session={result.findtext('session')}&state=stop")["ok"])
        self.assertFalse(Fixture.opened_streams)

    def test_live_invalid_stream_and_no_transcoding_release_opened_tuner(self):
        for address in ["", "http://external.invalid/stream.ts", "//external.invalid/stream.ts"]:
            Fixture.transcode_url = address
            self.assertFalse(self.command(op="request", route="/v1/prepare.xml?id=channel1&quality=480p")["ok"])
            self.assertFalse(Fixture.opened_streams)

    def test_live_close_supports_failed_player_open_and_idempotence(self):
        result = self.prepare(identifier="channel1")
        session = result.findtext("session")
        self.request(f"/v1/live-close.xml?session={session}")
        self.assertFalse(Fixture.opened_streams)
        self.request(f"/v1/live-close.xml?session={session}")
        self.request("/v1/live-close.xml")
        self.assertFalse(Fixture.opened_streams)

    def test_live_channel_list_has_empty_and_permission_states(self):
        Fixture.live_empty = True
        self.assertEqual(self.listing("jellyfin://livetv/").findall("item"), [])
        Fixture.live_forbidden = True
        result = self.command(op="request", route="/v1/list.xml?path=jellyfin%3A%2F%2Flivetv%2F")
        self.assertFalse(result["ok"])
        self.assertIn("Live TV access", result["error"])

    def test_live_favorites_search_and_guide_are_scoped_and_paginated(self):
        saved=Fixture.channels
        try:
            Fixture.channels=[dict(c,UserData=dict(IsFavorite=(n==1))) for n,c in enumerate(saved)]
            d=self.request("/v1/list.xml?path="+quote("jellyfin://livetv/?favorites=true&view=guide"))
            self.assertEqual(d.attrib["layout"],"channels")
            self.assertEqual(len(d.findall("item")),1)
            self.assertIn("Movies",d.findtext("item/label"))
            self.assertIn("UTC",d.findtext("item/plot"))
            self.assertIn("Guide & show 1",d.findtext("item/credits"))
            d=self.request("/v1/list.xml?path="+quote("jellyfin://livetv/?term=Weather&favorites=false"))
            self.assertEqual(len(d.findall("item")),1)
            self.assertIn("News",d.findtext("item/label"))
            ids=self.request("/v1/live-channels.xml?favorites=true").findall("id")
            self.assertEqual([i.text for i in ids],["channel2"])
            Fixture.channels=[dict(saved[n%2],Id="tv"+str(n)) for n in range(10000)]
            d=self.request("/v1/list.xml?path="+quote("jellyfin://livetv/?favorites=false&view=guide&term="))
            self.assertEqual(len(d.findall("item")),81)
            more=d.findall("item")[-1].findtext("path")
            self.assertIn("view=guide",more);self.assertIn("favorites=false",more);self.assertIn("start=80",more)
        finally: Fixture.channels=saved

    def test_live_camel_case_api_and_channel_queue(self):
        Fixture.camel = True
        self.assertEqual([x.text for x in self.request("/v1/live-channels.xml?start=0").findall("id")], ["channel1", "channel2"])
        self.assertEqual(self.request("/v1/channel.xml?id=channel1").findtext("channelnumber"), "2.1")
        self.assertIn("LiveStreamId", self.prepare(identifier="channel1").findtext("url"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

    def test_movie_grouping_follows_server_disabled_preference(self):
        self.listing("jellyfin://folder/movie-library/")
        q=next(r[2] for r in reversed(Fixture.records) if r[1].endswith("/Items"))
        self.assertEqual(q["CollapseBoxSetItems"],"false");self.assertEqual(q["IncludeItemTypes"],"Movie")
        self.assertEqual(q["Recursive"],"true");self.assertEqual(q["SortBy"],"SortName")

    def test_movie_grouping_follows_server_enabled_preference(self):
        Fixture.group_movies=True;self.listing("jellyfin://movies/")
        q=next(r[2] for r in reversed(Fixture.records) if r[1].endswith("/Items"))
        self.assertEqual(q["CollapseBoxSetItems"],"true")

    def test_movie_alphabet_reaches_letter_and_preserves_library_scope(self):
        page=self.listing("jellyfin://folder/movie-library/?alpha=M")
        self.assertEqual(page.get("content"),"movies")
        q=next(r[2] for r in reversed(Fixture.records) if r[1].endswith("/Items"))
        self.assertEqual(q["NameStartsWithOrGreater"],"M");self.assertEqual(q["ParentId"],"movie-library")
        self.assertEqual(q["SortOrder"],"Ascending")
        self.listing("jellyfin://movies/?alpha=%23")
        q=next(r[2] for r in reversed(Fixture.records) if r[1].endswith("/Items"))
        self.assertEqual(q["NameLessThan"],"A")
        result=self.command(op="request",route="/v1/list.xml?path="+quote("jellyfin://movies/?alpha=bad",safe=""));self.assertFalse(result["ok"])

    def test_audiobook_library_chapters_resume_and_audio_transcode(self):
        rows=self.listing("jellyfin://folder/books/")
        self.assertEqual(rows.get("content"),"books");self.assertEqual(rows.findtext("item/id"),"book")
        detail=self.request("/v1/details.xml?id=book")
        self.assertEqual(detail.findtext("audiobook"),"true");self.assertEqual(detail.findtext("resume"),"1230000000")
        self.assertEqual(len(detail.findall("chapters/chapter")),2)
        p=self.prepare("audio",start=1230000000,identifier="book")
        self.assertIn("/Audio/",p.findtext("url"));self.assertEqual(p.findtext("quality"),"audio")
        body=next(r[3] for r in reversed(Fixture.records) if r[1].endswith("/PlaybackInfo"))
        self.assertEqual(body["StartTimeTicks"],1230000000)
        queue=self.request("/v1/music-queue.xml?id=book")
        self.assertEqual(queue.get("total"),"1");self.assertEqual(queue.find("track").get("id"),"book")

    def test_selected_audio_track_zero_is_valid_and_reported(self):
        before=copy.deepcopy(Fixture.movies[0])
        try:
            source=Fixture.movies[0]["MediaSources"][0];source["DefaultAudioStreamIndex"]=1
            source["MediaStreams"] += [dict(Type="Audio",Index=0,Language="eng",Codec="aac"),dict(Type="Audio",Index=1,Language="spa",Codec="aac")]
            Fixture.vod_source=copy.deepcopy(source);Fixture.vod_source["TranscodingUrl"]=Fixture.transcode_url
            detail=self.request("/v1/details.xml?id=movie");self.assertEqual([x.get("index") for x in detail.findall("audios/track")],["0","1"])
            p=self.request("/v1/prepare.xml?id=movie&quality=720p&start=6000000000&subtitle=-1&audio=0")
            self.assertEqual(p.findtext("audioindex"),"0");self.assertIn("AudioStreamIndex=0",p.findtext("url"))
            body=next(r[3] for r in reversed(Fixture.records) if r[1].endswith("/PlaybackInfo"));self.assertEqual(body["AudioStreamIndex"],0);self.assertEqual(body["StartTimeTicks"],6000000000)
            self.request("/v1/event?session="+p.findtext("session")+"&event=progress&seconds=630&paused=true")
            event=next(r[3] for r in reversed(Fixture.records) if r[1].endswith("/Progress"));self.assertEqual(event["AudioStreamIndex"],0);self.assertTrue(event["IsPaused"])
            for value in ["2","bogus","0x1","-2"]:
                bad=self.command(op="request",route="/v1/prepare.xml?id=movie&quality=480p&audio="+value);self.assertFalse(bad["ok"],value)
        finally:Fixture.movies[0]=before

    def test_server_custom_logo_is_same_server_png_only(self):
        for css,expected in [(".pageTitleWithLogo {background-image:url('/jellyfin/Brand/logo.png');}",self.url+"/Brand/logo.png"),(".splashLogo {background:url(logo.png);}",self.url+"/web/logo.png"),(".pageTitleWithLogo {background:url(https://elsewhere.invalid/logo.png);}",""),(".pageTitleWithLogo {background:url(//evil.invalid/logo.png);}",""),(".pageTitleWithLogo {background:url(../logo.png);}",""),(".pageTitleWithLogo {background:url(/jellyfin/logo.svg);}","")]:
            Fixture.custom_css=css;self.assertEqual(self.request("/v1/branding.xml").findtext("logo") or "",expected)

    def test_subtitle_extraction_does_not_hold_playback_request_lock(self):
        Fixture.subtitle_delay=1.0
        result=self.command(op="concurrent-captions")
        self.assertTrue(result["ok"],result);self.assertTrue(result["captions_ok"],result)
        self.assertLess(result["control_ms"],500,result)
        subtitle=next(n for n,r in enumerate(Fixture.records) if "/Subtitles/" in r[1])
        prepare=next(n for n,r in enumerate(Fixture.records) if r[1].endswith("/PlaybackInfo"))
        self.assertLess(subtitle,prepare)
