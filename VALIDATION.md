# Dashboard artwork validation for 0.22.0-dev.2

The release adds the approved circular power emblem as an SDK-embedded SPA/XDBF
resource named 4A463336, matching the executable's existing title ID. The database
contains the exact 64/128 PNG assets, a default-language record and the brand name
in all twelve dashboard language tables. Format references are the primary readers
in FreeStyle Dash's Freestyle/Tools/XEX/SPA.{h,cpp} and Xenia's kernel/util/xdbf_utils.

Host tests cover PNG dimensions, complete-lockup downscaling without cropping,
language tables, resource addressing in raw/basic XEX images, zero-fill holes,
truncation and malformed-entry rejection. A real SDK image-conversion probe checks
the embedded resource before compiling the full client. Build/package verification
then extracts the resource from the final native executable and checks its bytes.

The existing playback/UI/updater regression suite remains required. Results and
binary/source fingerprints are recorded in VERIFICATION.json, build.json and the
release package report. Source updates go to main and trigger the full CI workflow.

Physical FSD3/Aurora/XeXMenu rendering and their artwork-cache refresh behavior are
not tested here. No console is attached. A dashboard with old or manually assigned
artwork may need its app entry refreshed. No playback performance claim is made.

# Validation for 0.22.0-dev.1

This release changes presentation and branding. It does not claim improved decoder
performance or Xbox frame rates. No physical Xbox is attached.

Production C++ API tests cover own-title and inherited-series logos, transparent PNG
requests, logo metadata in home/showcase/episode lists/details, text fallback without
extra image probes, and episode-specific 960 x 540 artwork requests. Skin checks cover
aspect-ratio-preserving logos, alpha-mask endpoints, recommendation poster geometry,
settings navigation and removal of the legacy settings route and video chapter button.
Embedded player XML is regenerated from the same reviewed skin source.

The complete existing media, renderer, audio/music, subtitle, series, diagnostics, TLS,
update verification, FATX path and interrupted-installer regressions remain required.
Native compile and final package results are recorded in VERIFICATION.json and
build.json. The final ZIP is checked against its manifest and through the production
queued installer, including the previous release's package as an upgrade baseline.

Console checks still required: title-logo loading and GPU alpha compositing, long
synopsis scrolling, controller focus in the revised layouts, screenshots, boot with
an existing plasma-screensaver profile, artwork saver transitions, playback A/V,
GitHub HTTPS and installer restart. Previous real Jellyfin 12.4 integration reports
are retained as historical evidence; those server tests were not repeated for this
presentation update.

## Prior FATX validation for 0.21.0-dev.2

The 0.21 dev.1 ZIP reproduces a staging failure with a 42-byte filesystem adapter:
script-Apple_Movie_Trailers-chooser.xml.part is 44 bytes. Five tiny files separate
this entry from jf-square-fallback.png. The progress display is throttled, so the
last displayed filename need not identify the failing operation. This reproduces a
filesystem compatibility failure, not a measurement of a physical console freeze.

Production Store::Full now enforces 42-byte components on host and Xbox. Tests cover
long final filenames up to 42 bytes, short reserved temporary paths, installation,
cleanup, interrupted staging retry, package omission of unused legacy panels and
rejection of unsafe package names. Existing fault-injection and rollback tests remain.
The fixed production updater stages the original 0.21 dev.1 archive under those limits.
The corrective package is also installed with the actual 0.20 source plus a 42-byte
host filesystem adapter, proving old-helper package compatibility in that model.

Native client and standalone installer compile; host tests and clean GitHub CI pass.
No physical Xbox is attached. The user's actual console freeze has not been replayed
on hardware. The updater remains synchronous for local disk operations; this change
repairs the reproduced filename bug and does not claim to solve all storage stalls.

# Validation for 0.21.0-dev.1

The native PowerPC client (1,847 source units) and standalone installer (13 units)
compile with the external XDK. No physical Xbox is attached.

Host regressions execute the actual chapter picker, audio selector, subtitle worker,
episode selection and metadata/resume handlers. Checks cover audio index 0, retained
position/pause/quality/subtitles, VOD/audiobook chapter seeking, missing chapter metadata,
quiet preferred-text preload after first-frame startup, adopting an in-flight preload,
cache reuse, switching/off/account changes and failures. A delayed real HTTP subtitle
extraction runs concurrently with playback preparation to verify lock independence.

Layout checks verify no season scrollbars/footer, a separate captured blur background,
inline scrollable cast/recommendations, selected-category-only settings, all alphabet
controls, and absence of built-in logo references. These are layout/control checks,
not screenshots rendered by an Xbox GPU. Existing player/music/focus/font/diagnostic,
TLS and updater recovery tests are retained.

docs/MEDIA-VALIDATION-0.21.0-dev.1.json records an isolated real Jellyfin 12.4.0 server
with generated two-audio-track MKV, embedded SRT, chapters and an M4B audiobook. The
production client listed a flat movie library with an alphabet query, retrieved chapter
and caption metadata, selected Spanish audio and downloaded/decoded H264/AAC output.
The selected 880 Hz test tone was confirmed over the alternate 440 Hz track. Output
preserved 24000/1001 FPS. Audiobook MP3 transcoding and two chapters were verified.

docs/LIVE-TV-VALIDATION-0.21.0-dev.1.json repeats real-server favorites, TV-only search,
XMLTV guide, transparent channel-logo data and three single-tuner changes. Host FFmpeg
decoded H264/AAC output at 24 FPS. Both integration servers used ephemeral accounts
and synthetic media. No saved user credentials, libraries or diagnostics were accessed.

The actual package is checked against every manifest size/hash and ZIP CRC, then
installed over the previous 0.20 package through the queued restart/install path.
Private login, preferences, update settings and theme files are preserved. Package
facts are recorded in docs/PACKAGE-VALIDATION-0.21.0-dev.1.json. These host checks do
not prove Xbox USB/FATX durability or on-console installer relaunch.

Physical-console checks remain: blur/focus/text rendering, controller navigation,
console video/audio/FPS, subtitle startup timing, Xbox GitHub HTTPS and relaunch.
No hardware playback guarantee or measured Xbox speedup is claimed.

# Validation for 0.20.0-dev.1

Both the native PowerPC client (1,847 source units) and standalone installer (13 units)
compile with the external XDK. There is no attached physical Xbox.

Production movie/episode handlers reproduce resuming a three-hour movie at one hour,
watching to 2:30, stopping and re-reading a stale server response. Resume remains 2:30.
Checks also cover absolute stream time bases, a closed player clock, completion,
account changes, expiry of the short local snapshot and existing episode/autoplay flows.
The actual detail-return refresh method is executed with a host UI adapter.

The production two-pane season coordinator is executed with deterministic platform
adapters: background-load debounce, rapid season changes, late/stale replies, account
changes, leaving the screen, controller left/right actions, retry, and restoring a
season/episode page. XML checks verify text season rows and vertical episode rows
with thumbnail, title, runtime and synopsis. Direct API tests check series/season
context attributes and continue to cover season deduplication and episode-only titles.
These are host control/layout checks, not screenshots rendered by an Xbox GPU.

Update tests exercise the format-2 queued archive through download and installation,
legacy format-1 ready data, within-file checksum progress and cancellation, damaged
archives, same-size network corruption and redirect-body exclusion. Forty-nine new
simulated interruption boundaries cover staging/install/recovery; the existing legacy
swap/helper/recovery tests remain. Committed updates finalize once and healthy later
boots skip full-file rescans. Packaging tests retain PM3.HD and omit unused skins.
The release verification report checks the actual ZIP, all file hashes and CRCs,
and a complete upgrade using the previous 0.19 installer source with private files
preserved. Host fault injection does not prove FATX power-loss/cache durability.

All existing direct playback, music, diagnostics, subtitle, Live TV, rendering and TLS
host regressions are retained. The previous real Jellyfin 12.4 Live TV report remains
at docs/LIVE-TV-VALIDATION-0.19.0-dev.1.json; that integration was not repeated for this
UI/updater change. Archive/source fingerprints are recorded in VERIFICATION.json and
build.json. docs/PACKAGE-VALIDATION-0.20.0-dev.1.json records the final package checks.

Physical-console checks still required: visual list/focus/text rendering, controller
scrolling, exact USB throughput, FATX durability, GitHub HTTPS on the Xbox, and installer
relaunch. An older running updater must install this version before it can use the
new preparation path. If stuck, use a complete manual-folder copy. No measured Xbox
speedup or hardware playback guarantee is claimed.

# Validation for 0.19.0-dev.1

The native PowerPC client and installer compile with the external XDK. All 133
host tests, 13 player/render/music/series scripts and skin/layout checks pass.
No physical Xbox is attached.

New tests execute the production text-color update without changing cue text,
the PNG image loader with resized texture bounds, direct image retry logic,
settings navigation for every row/category, and favorite-drawer close/selection
handlers. Closing the drawer cancels its request without waiting or stopping TV.
Custom startup logos are checked for bounded dimensions, complete PNG chunks and
CRCs; tests cover enabled/default selection. RGB color controls are checked for
all component values and boundary clamps. Host rendering/platform adapters are
used; these are not screenshots or measurements from an Xbox GPU.

Direct API tests cover cast portraits/roles and person filmographies, deduplicated
similar titles, a missing recommendations endpoint without breaking playback,
transparent channel-logo URLs and intro chapter fallback alongside recap markers.
The existing playback, music, updater recovery, diagnostics and TLS tests pass.

docs/LIVE-TV-VALIDATION-0.19.0-dev.1.json records an isolated real Jellyfin 12.4.0
server with synthetic M3U channels and XMLTV data. Favorites, TV search, guide data,
PNG station-logo alpha and three single-tuner switches passed. H264/AAC output
was downloaded and decoded with host FFmpeg and preserved the 24 FPS cadence.
No saved user server, credentials, library or diagnostic reports were accessed.

The complete package is verified against its compiled source and update manifest,
including a simulated update from the previous release preserving user files.
Executable hashes and the source fingerprint are in VERIFICATION.json/build.json.

Physical-console checks remain: visual station logos and focus corners, controller
scrolling, subtitle appearance, custom boot logos, USB behavior, output FPS/audio
sync, Xbox GitHub HTTPS and installer relaunch. Native compilation and host tests
do not prove these behaviors. Automatic speech captions are not included. Skip
intro requires actual Jellyfin segments or a named intro chapter. 4K remains an
experimental requested conversion.

# Validation for 0.18.0-dev.1

The native PowerPC application and local installer compile with the external XDK.
The complete host suite passes 122 tests. The 13 player/render/music/series scripts
and UI layout checks pass. No physical Xbox is attached.

New checks execute the production folder browser with a stale selection after a
folder-list shrink, and the production font batch after incompatible GPU states.
Address/undefined sanitizers cover repeated report exports into the app's own
folder and a failed fclose that must not close the handle twice.

The Xbox mbedTLS configuration is compiled on the host for TLS 1.2 handshakes.
Trusted CA-file/hostname verification passes; missing CA files, untrusted roots,
wrong hostnames and expired certificates fail. This checks the actual crypto
configuration with host sockets/RNG adapters, not Xbox networking or GitHub itself.

The single-launcher package validates the installer payload as a PowerPC XEX.
Host tests create the temporary helper, install/finalize it, reject payload tampering,
and exercise 39 simulated interruption points with settings preserved.
Legacy helper recovery coverage is retained.

`docs/LIVE-TV-VALIDATION-0.18.0-dev.1.json` records real Jellyfin 12.4 tests using
synthetic M3U channels and XMLTV schedule: favorites, TV-only search, current/upcoming
guide data, three channel tunes on one tuner, and decoded H264/AAC output at 24 FPS.

Renderer adapters exercise upload/display separation, no early buffer publication,
repeated flips, failed locks, exact/padded textures through 1080p, main-thread
presentation, pause/seek and music focus behavior. These are not Xbox rasterization
or performance benchmarks. Source cadence is preserved in transcode requests.

Remaining physical-console checks: boot, output FPS/audio sync, focus/text appearance,
USB hot-plug and same-device writes, Xbox GitHub HTTPS, FATX power-loss durability,
and installer-to-client relaunch. 4K remains an experimental requested conversion.

# Direct 0.17.0-dev.1 validation

The release uses the real Xbox 360 PowerPC XDK compiler, the pinned patched Wibo loader, and the same native runtime as the existing Direct client. It builds 1,847 client units across 22 projects and 21 native libraries, plus 13 units for the standalone updater. No Windows executable or older Xbox binary is substituted.

Exact test totals, native executable hashes and the prepared-source fingerprint are recorded in VERIFICATION.json and build.json. The release package is generated only from a matching native build. Its manifest contains exact package and per-file hashes.

Host integration checks cover direct Jellyfin APIs and saved login, USB report writing to the chosen destination, credential removal, bounded log excerpts, write/disconnection failures, existing-report protection and last-session state. They also exercise unique-frame FPS measurement, the full descending quality ladder and removal of forced frame-rate limits.

The production asynchronous subtitle worker is exercised with real host threads and the production XML parser. Scenarios cover delayed loading, cache reuse, track changes, subtitles off, extraction failure, item changes and account changes. Video rendering, the server network and Xbox thread APIs use host adapters in these tests.

Updater checks cover separate public Official/Developer releases, build-channel defaults, ignored legacy automatic-install preferences, a once-per-release notification and zero downloads after repeated background polls. Every tested download begins with the explicit install entry point. Existing checksum, archive-safety, storage-preservation, cancellation, helper handoff and recovery checks remain, including simulated cuts at 44 install, 11 recovery and 8 helper-finalization boundaries.

Player/UI regression checks include playfile, handoff, cold_start, audio_startup, renderer, music_controls, music_render, series, lock_ownership, music, music_loading, feedback and artwork. The artwork check includes extensionless direct Jellyfin image URLs; URL keyboard clicks execute the production input handler. Layout checks confirm the new shortcut controls, thinner selector pixels and chapter-label position. Existing rendering adapters retain 108 music draw combinations and 14 video texture cases through 1080p.

## Live TV checks

The controlled HTTP suite includes channel browsing and paging, fresh/missing guide data, channel logo/name/number metadata, tuning without preloaded media sources, stale stored media-source IDs, automatic and explicit live-stream opening, LiveStreamId propagation, single-tuner switching, stale stop notifications, stop-report failures, rejected playback preparation, idempotent cleanup and permission/empty states.

The production native input and playback bodies are exercised for previous/next channel wrapping, left/right shoulders, media buttons, suppression while busy, starts at zero, failed decoder opens and unexpected EOF returning to browsing. Both the embedded and on-disk player layouts use a left channel logo, centered program title, and right channel number. Long program titles scroll. These tests use host player/rendering adapters.

scripts/test_live_tv_server.py can additionally provision an isolated real Jellyfin server with two original synthetic M3U channels. It compiles the production C++ client, negotiates live sessions, downloads its progressive transcodes, checks H.264/AAC and decodes frames with host FFmpeg while switching channels. The test uses fresh local data and does not access saved user servers. docs/LIVE-TV-VALIDATION-0.17.0-dev.1.json records the completed Jellyfin 12.4 run: channels 2.1, 10 and 2.1 were tuned in sequence, their 480p H.264/AAC output downloaded, and at least 12 frames per stream decoded by host FFmpeg. The source was 720p/24 FPS and all three transcodes retained 24 FPS. This run found and corrected stale media-source IDs in channel metadata.

## Physical console limits

There is no attached physical Xbox. Console video/audio performance, the image decoder/GPU path, controller focus, USB hot-plug/write behavior, GitHub TLS from the Xbox, FATX power-loss durability and helper-to-client relaunch remain unverified. A native compile and host tests do not prove those behaviors. 4K is an experimental requested transcode preset, not a claim of smooth 4K playback.

Text subtitles can still take time for Jellyfin to extract the first time; playback continues while the result loads. Bitmap subtitle burn-in requires a stream replacement. Presented FPS is a recent count of distinct drawn frames after successful presentation, not GUI redraws or server encoder processing speed. Source metadata may be absent or approximate for variable-rate/interlaced files.

A report includes only logs and session state already written by the app. It cannot invent a crash dump or export while the console is completely frozen. Host fault injection does not establish physical FATX rename/cache durability.
