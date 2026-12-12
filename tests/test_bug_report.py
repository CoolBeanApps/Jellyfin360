"""Exercise the native QR link and TXT transport with a local receiver fixture."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import unittest
from urllib.parse import parse_qs, urlsplit

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "xbmc360/jellyfin360"
REPORT_ID = "2b6112089c714578b849a56b02a7a1dc"
REPORT_DATE = "2026-12-11"
BASE = "/api/bug-reports/" + REPORT_ID
PROBE = r'''
#include "BugReport.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <string>
using namespace JF360::BugReport;
int main(int argc,char** argv) {
  assert(argc==4);
  Report report;
  report.id="2b6112089c714578b849a56b02a7a1dc";
  report.date="2026-12-11";
  Report invalid=report;
  invalid.id+="\\query";
  assert(PhoneUrl(invalid).empty()&&QrPng(invalid).empty());
  std::cout<<PhoneUrl(report);
  const std::string png=QrPng(report);
  assert(!png.empty());
  std::ofstream image(argv[1],std::ios::binary);
  image.write(png.data(),png.size());
  image.close();

  const Response before=Request(CheckReport,report,"",NULL);
  assert(before.error.empty()&&before.detailsSaved&&!before.txtSaved);
  assert(PreviousSessionState(argv[3])=="unclean_exit");
  const std::string events=SafeLogExcerpt(argv[2]);
  assert(events=="Next episode reused its buffered HTTP connection\n");
  const std::string text="Unofficial JFin 360 diagnostic report\n"+events;
  const Response limited=Request(UploadDiagnostics,report,text,NULL);
  assert(limited.httpStatus==429&&limited.retryAfterSeconds==43&&!limited.error.empty());
  const Response sent=Request(UploadDiagnostics,report,text,NULL);
  assert(sent.error.empty()&&sent.detailsSaved&&sent.txtSaved);
  const Response retried=Request(UploadDiagnostics,report,text,NULL);
  assert(retried.error.empty()&&retried.detailsSaved&&retried.txtSaved);
  const Response invalidAck=Request(CheckReport,report,"",NULL);
  assert(invalidAck.httpStatus==200&&!invalidAck.error.empty());
  const Response expired=Request(CheckReport,report,"",NULL);
  assert(expired.httpStatus==410&&!expired.error.empty());
  assert(Request(UploadDiagnostics,report,std::string(65537,'a'),NULL).httpStatus==0);
}
'''


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, code, body, retry_after=None):
        payload = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        if retry_after:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.server.records.append(("GET", self.path, dict(self.headers), b""))
        self.server.polls += 1
        if self.server.polls == 3:
            return self.respond(410, {"error": {"code": "LINK_EXPIRED"}})
        return self.respond(200, {
            "reportId": REPORT_ID if self.server.polls == 1 else "0" * 32,
            "detailsSaved": True, "txtSaved": False,
        })

    def do_PUT(self):
        payload = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.records.append(("PUT", self.path, dict(self.headers), payload))
        self.server.puts += 1
        if self.server.puts == 1:
            return self.respond(429, {"error": {"code": "RATE_LIMITED"}}, 43)
        return self.respond(200, {"reportId": REPORT_ID, "detailsSaved": True, "txtSaved": True})


class BugReportTests(unittest.TestCase):
    def test_qr_metadata_and_retry_keep_the_same_id_and_text(self):
        with tempfile.TemporaryDirectory(prefix="jfin360-report-") as folder:
            folder = Path(folder)
            cpp = folder / "probe.cpp"
            cpp.write_text(PROBE)
            probe = folder / "probe"
            subprocess.run([
                "g++", "-std=c++03", "-O2", "-Wno-deprecated-declarations", "-DJF360_REPORT_TEST_HTTP",
                "-I" + str(SOURCE), str(cpp), str(SOURCE / "BugReport.cpp"), str(SOURCE / "DirectClient.cpp"),
                str(SOURCE / "vendor/qrcodegen.cpp"), "-lcurl", "-lz", "-o", str(probe),
            ], check=True)
            png = folder / "pair.png"
            log = folder / "app.log"
            log.write_text(
                "100 [2] Prepare playback: Sample private movie\n"
                "110 [2] Next episode reused its buffered HTTP connection\n"
                "120 [3] Error UserName=ExampleViewer token=example_secret\n"
            )
            session = folder / "last-session.txt"
            session.write_text("State: running\nVersion: test\n")
            with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
                server.records, server.puts, server.polls = [], 0, 0
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    env = dict(os.environ, JF360_REPORT_TEST_ENDPOINT=f"http://127.0.0.1:{server.server_port}")
                    phone_link = subprocess.check_output([probe, png, log, session],
                                                         env=env, text=True, timeout=20)
                finally:
                    server.shutdown()
                    thread.join()
                records = server.records

            version = re.search(r'JF360_VERSION "([^"]+)"', (SOURCE / "Version.h").read_text()).group(1)
            metadata = {"application": ["Jellyfin360"], "version": [version], "date": [REPORT_DATE]}
            phone = urlsplit(phone_link)
            self.assertEqual((phone.scheme, phone.netloc, phone.path),
                             ("https", "coolbeanapps.lol", "/bug-report/"))
            self.assertEqual(parse_qs(phone.query), dict(metadata, id=[REPORT_ID]))
            self.assertEqual(len(records), 6)
            self.assertTrue(all("Authorization" not in headers for _, _, headers, _ in records))
            self.assertTrue(all(path == BASE for method, path, _, _ in records if method == "GET"))
            uploads = [(urlsplit(path), headers, payload) for method, path, headers, payload in records
                       if method == "PUT"]
            self.assertEqual(len(uploads), 3)
            for path, headers, payload in uploads:
                self.assertEqual(path.path, BASE + "/upload.txt")
                self.assertEqual(parse_qs(path.query), metadata)
                self.assertEqual(headers["Content-Type"], "text/plain; charset=utf-8")
                self.assertEqual(headers["Content-Disposition"], 'attachment; filename="jfin360-report.txt"')
                self.assertEqual(headers["Accept-Encoding"], "identity")
                self.assertEqual(int(headers["Content-Length"]), len(payload))
                self.assertEqual(payload, b"Unofficial JFin 360 diagnostic report\n"
                                          b"Next episode reused its buffered HTTP connection\n")
            with Image.open(png) as qr:
                self.assertEqual(qr.mode, "RGB")
                self.assertEqual(qr.width, qr.height)
                self.assertEqual(qr.getpixel((0, 0)), (255, 255, 255))
                self.assertEqual(qr.getpixel((24, 24)), (0, 0, 0))
