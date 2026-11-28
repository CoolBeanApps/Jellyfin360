# Jellyfin360 Direct validation

Status: native Xbox 360 compilation and host validation completed for Direct 0.14.0 on 2026-11-28. Physical console testing has not happened.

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

## Native Xbox build

The full Release build completed on x86-64 Linux using the Xbox 360 PowerPC compiler 16.00.11886.00, linker 10.00.11886.00, imagexex from XDK 21256.3 and the pinned patched Wibo toolchain described in docs/LINUX_BUILD.md.

- 1,840 native source units compiled across 22 projects, with zero compiler failures.
- 21 libraries archived; the application linked successfully with no unresolved-symbol errors.
- imagexex generated the new development image. configure_xex.py validated its header digest, development image and PowerPC PE header, removed development encryption and set this project's execution metadata and LAN socket flags.
- The newly built executable and exact source fingerprint are recorded in VERIFICATION.json and the install folder's build.json.
- The direct network adapter required an include-order correction discovered by the real Xbox compiler; the corrected source compiled successfully.

The 33 direct integration tests passed again after the native correction. Twelve production-source regression scripts passed: playfile, handoff, cold_start, audio_startup, renderer, music_controls, music_render, series, lock_ownership, music, music_loading and feedback. The older music handoff test was updated to use the direct stream URL/session marker and the current startup-state adapter; its queue probe is now included in tests/.

The local diagnostic clip was regenerated for Direct 0.14.0: 1280x720, 24 fps, H.264 Constrained Baseline level 3.1, yuv420p, AAC LC stereo at 48 kHz. Host FFmpeg decoded the full clip without errors. The optional test launcher is an identical copy of this newly compiled executable; its filename selects the existing local-test startup path.

Still untested: XEX boot on hardware, the user's live Jellyfin server, physical controller focus alignment, Xbox GPU presentation, audible/visible streaming, 360p/480p/720p/Original performance, reconnection and load times. The build host has no Xbox console or usable full-system Xbox emulator. A successful compile and host probes do not establish working console playback.
