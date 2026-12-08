# 0.23.0-dev.1 source validation

Native Xbox compilation is pending restoration of the external Xbox 360 XDK tools.
No executable, install ZIP, update manifest or GitHub release for this version exists.
The prior 0.22.0-dev.2 native verification remains recorded in VERIFICATION.json.

## Changes

- Read valid Recap media segments and explicit Recap/Previously on chapter ranges.
- Preserve independent intro and outro metadata/chapter fallbacks.
- Add saved automatic-intro, automatic-recap and automatic-outro preferences.
  Defaults are off; the manual X skip action remains available.
- Keep normal end-of-file autoplay independent from early automatic credit skipping.
  Early terminal-credit transitions retain the ten-second countdown and Y cancellation.
- Seek over a bounded nonterminal outro without dropping post-credit story scenes.
- Prepare one next-episode session and opening video buffer in the background.
  The HTTP reader transfers its existing connection, state and unconsumed bytes to
  the player. It does not open a second request for a ready stream.
- Bind preparation to account, device, current session, next item and quality.
  Cancel unused conversions when preparation fails, expires or becomes stale.
- Keep preloading optional, default on. Do not mark the next episode watched until
  actual playback starts. Keep failures quiet and preserve normal-play fallback.

## Checks completed

- 177 automated host tests passed, including direct REST authentication, markers,
  chapter fallback, session adoption and cleanup, nonblocking background preparation,
  saved settings, UI navigation, captions, diagnostics and updater checks.
- 13 production playback/UI regression probes passed. The affected handoff, series,
  music and feedback probes were repeated after their final changes.
- The production next-preload worker ran with real host threads under address and
  undefined-behavior sanitizers. Twelve scenarios covered readiness, first-frame/
  paused/buffering gates, metadata/buffer failure, in-flight cancellation, account,
  quality and current-session changes, stop, seek-back and expiry.
- The production CurlFile and upstream ring buffer ran against a real local HTTP
  server under the same sanitizers. Six scenarios covered ready-connection reuse,
  explicit discard, changed authorization, expiry, URL mismatch and cancellation.
  All 2 MiB were checked byte-for-byte; the ready case used one HTTP request.
  Warm-buffer storage and overflow bounds were checked.
- Production Play-body checks verified that prepared playback bypasses the metadata
  request and leaves the connection available until the player opens it.
- Segment checks covered all automatic switches, manual recap skipping, paused and
  buffering transitions, one deferred seek per visit, stale-seek rejection,
  post-credit scenes, preload timing, cancellation and clock wrap.
- Skin IDs, fonts, artwork geometry, controller navigation and generated dashboard/
  embedded-player resources passed validation. The patch passed git diff --check.
- No live credential-format matches were found in the changes. Saved console login
  files and the external SDK are excluded from source/release publication.

## Required before an installable release

Compile the full client and updater with the external Xbox 360 XDK and regenerate
build.json, the complete runtime ZIP and its matching update manifest. Validate
those actual artifacts with the existing release-package checks before publication.

Physical Xbox testing remains necessary for playback cadence, resource contention,
connection handoff on the console, decoder startup and observed transition time.
The host checks establish correct buffering and reuse, not zero-delay console output.
Jellyfin must supply usable segment/chapter metadata for recap or intro skipping.
