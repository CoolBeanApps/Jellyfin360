# Xbox 360 bug reports

Unofficial JFin 360 0.23.0-dev.9 uses the Cool Bean Apps Cloudflare receiver
API v2. Open **Settings → Controls & diagnostics → Report a bug** to generate
the QR code on the console. The receiver health endpoint is at
`https://coolbeanapps.lol/api/bug-reports/health`.

## QR link

The Xbox uses `XNetRandom` to generate 16 random bytes as a 32-character
hexadecimal report ID. It uses the UTC calendar date from the console and the
app's compiled version. The QR link contains these four query parameters.

```text
https://coolbeanapps.lol/bug-report/?application=Jellyfin360&version=0.23.0-dev.9&date=2026-12-11&id=<random-32-character-hex-id>
```

The website also understands UTM-style aliases for these fields. The Xbox
uses the ordinary parameter names. The QR contains the link. The report ID is
the key for both parts and should be treated as private. The link expires 24
hours after the first successful phone or Xbox submission.

## Xbox TXT upload

The console sends raw UTF-8 diagnostic text after the tester selects
**Send Xbox diagnostics**. It submits to this route using PUT.

```text
https://coolbeanapps.lol/api/bug-reports/<same-id>/upload.txt?application=Jellyfin360&version=0.23.0-dev.9&date=2026-12-11
```

Headers include `Content-Type: text/plain; charset=utf-8`,
`Content-Disposition: attachment; filename="jfin360-report.txt"`, and
`Accept-Encoding: identity`. The maximum payload is 64 KiB. HTTPS uses TLS 1.2
and certificate verification. The client declines redirects for report requests.

The Xbox builds the TXT itself. It includes the app version and UTC report
date, optional quality, update channel, and previous-session state, and
optional recent log event names selected from an allowlist. The separate
USB export is available for a fuller report.

The console keeps the same ID, date, and TXT bytes while retrying an upload.
The receiver returns the same receipt for identical retries and rejects a
conflicting submission with HTTP 409. HTTP 429 delays a retry according to
the receiver's Retry-After header.

## Phone details and receipt

The phone page posts written details to `/api/bug-reports/<same-id>/details`.
The parts can arrive in either order. The console checks
`GET /api/bug-reports/<same-id>` for `detailsSaved` and `txtSaved`. After both are
saved, download the combined TXT from the phone receipt or
`/api/bug-reports/<same-id>/download.txt` while the link is active.

The live receiver stores reports in Cloudflare D1. Its health response reports
that GitHub publishing is disabled.

## QR component

The QR encoder is Project Nayuki's MIT-licensed C implementation at commit
`9a217d443937f60cc56c1458c39a211d7f2d3af5`, compiled as C++ on Xbox.
