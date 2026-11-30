Jellyfin360 Direct 0.17.0-dev.1 is a Developer preview for homebrew Xbox 360 consoles. It connects directly to Jellyfin. No bridge or GitHub sign-in on the Xbox is required.

Changes:
- Add Live TV under Your libraries, using the channels configured on your Jellyfin server.
- Display the channel logo at the top left, the current program title in the middle, and the channel number at the top right of the player.
- Use previous/next media controls and the left/right shoulder buttons to change channels, wrapping at the ends of the list.
- Refresh current-program metadata in the background, with the channel name as the fallback when guide data is unavailable.
- Negotiate dynamic tuner sources and carry the live-stream ID into playback and progress reports. Release the previous tuner before opening another channel.
- Clean up live sessions after stop, failed playback and orderly exit. Start Live TV at the live stream and disable remote DVR seeking in this iteration.
- Include the 0.16 USB diagnostic export, artwork loading, thinner selectors, FPS overlay, background subtitle loading, quality presets and address-keyboard improvements.
- Keep Official and Developer updates separate, with confirmation before each download.

Installation: exit the app and copy the complete extracted Jellyfin360-Direct folder contents. Launch default.xex. Keep the updater and runtime folders beside it. Existing updater-enabled clients can select Developer and check for updates in Settings.

Jellyfin must already have a working Live TV tuner/M3U source. Your user needs Live TV and transcoding permissions. Recording schedules and DVR management are not included in this iteration.

Validation: native Xbox client and helper compiled; 109 host tests and 13 player/UI regression scripts passed. An isolated Jellyfin 12.4 server test also passed three channel tunes with H.264/AAC output decoded by host FFmpeg. Physical Xbox video/audio, tuner behavior on your server, USB, GitHub TLS and updater relaunch remain unverified. 4K remains experimental.
