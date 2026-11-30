Jellyfin360 Direct 0.16.0-dev.1 is a Developer preview for homebrew Xbox 360 consoles. No Jellyfin bridge or GitHub sign-in on the Xbox is required.

Changes:
- Export diagnostic reports directly to a chosen USB/storage folder from Settings.
- Recognize extensionless Jellyfin artwork URLs and retain retryable poster/background loads.
- Reduce selector outlines by approximately 50%.
- Add source/target, decoded-stream and measured presented FPS to debug mode.
- Offer converted 4K, 1080p, 720p, 480p and 360p presets, highest first. Remove Original video and the forced 30 FPS ceiling.
- Load text subtitles in the background and cache recent tracks.
- Move the chapter title above the timeline and add persistent server-address keyboard shortcuts.
- Default Developer builds to Developer releases. Notify once per release and require confirmation before every package download.

Installation: exit the app and copy the complete extracted Jellyfin360-Direct folder contents. Launch default.xex. Keep the updater and runtime folders beside it. Existing updater-enabled clients can select Developer and check for updates in Settings.

Validation: real Xbox PowerPC client and helper compiled; 94 host integration tests and 13 player/UI regression scripts passed. Physical Xbox GPU/audio, USB, GitHub TLS and updater relaunch remain unverified. 4K is experimental; smooth high-resolution playback is not promised.
