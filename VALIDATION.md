# Jellyfin360 Direct validation

Status: source implementation and host validation. Native Xbox compilation is blocked; physical console testing has not happened.

## Integration checks

`JF360_SOURCE_ROOT=work/native python3 -m unittest discover -s tests -v` compiles production C++03 code and runs 33 tests against a real local HTTP fixture. The actual DirectNative curl transport and GUI Fetch body are compiled with host lock/socket-factory/time adapters; the request, authentication and response logic is unchanged. No custom bridge is running. The fixture rejects custom `/v1/` network routes and access tokens in URL queries.

Coverage includes direct login, failed/expired login, server base paths, Pascal/camel-case DTOs, Unicode/surrogates, malformed/deep JSON, large tick values, fresh playback at zero, resume/seek offsets, 360p/480p/720p profiles, Original without transcoding, MP3 music, subtitle metadata/cues/burn-in, intro/outro markers, next/continue episodes, one resume entry per series, short/deduplicated season labels, ordered playlist duplicates, queue pagination, artwork account scope, same-server authorization and explicit API errors. Saved-login tests cover atomic replacement, backup recovery and refusing old bridge keys.

ASan and UBSan are enabled for the direct HTTP/client probe. LeakSanitizer is disabled in this execution environment. The portable direct client also compiles as C++03 with `-Wall -Wextra -Werror`.

## Existing native player and UI checks

The following production-source probes passed with host adapters:

- Complete Application::PlayFile: fresh/Resume wait for a presented frame, failure paths reject no-frame/audio-only startup, callbacks and graphics-lock ownership.
- Native Play/fullscreen/pause/recovery: bounded compatibility retry, unchanged resume point, explicit failures and no unnecessary stop/start handoff.
- Audio-first transport stream fixture: old probe lacks video dimensions; current probe identifies and decodes an H.264 video frame. Direct stream URL shapes exercise the actual startup guard and timeout.
- Native audio startup: music does not wait for a video frame.
- Application/RenderManager/RGB renderer: menu/video exclusion, synchronization, allocation/upload failures and 14 texture cases through 1080p.
- Music transport: all eight button bounds and navigation cycles, exact embedded/runtime XML match.
- Music draw path: 108 focus/repeat/shuffle combinations at 720p and 1080p, using production button/nine-slice/quad code; ASan/UBSan.
- Episode metadata/return/Next/Stop/pause, skip bounds, autoplay countdown/cancellation, stale callbacks and deferred handoff.

These checks do not rasterize on the Xbox GPU, exercise actual controller input, or prove audible/visible media playback on the console. Higher-resolution playback remains unverified on the Xbox.

## Native build attempt

`python3 scripts/build_native.py --source work/native --diagnose` exits 2:

- Xbox 360 XDK path/compiler is unavailable.
- Patched Wibo loader and the isolated Xbox linker are unavailable for the Linux build route.
- No default.xex was generated.

No new XDK compilation is claimed. The packaging command also exits 2 when no native build is present. Old executable files are removed from this branch so they cannot be mistaken for the direct client.

The compiler/linker, XEX boot, live user Jellyfin server, console GPU/controller, A/V timing, reconnection behavior and load times still need native/device validation. The new native build and package workflows are prepared but have not been run on an XDK-equipped runner.
