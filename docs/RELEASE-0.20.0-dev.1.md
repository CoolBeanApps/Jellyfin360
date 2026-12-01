Movie details now resume from the position just watched. Browse seasons uses a text season list on the left and episode thumbnails, titles, runtimes and descriptions in a vertical list on the right.

- Captures the latest absolute playback position before closing the player, refreshes detail screens and protects briefly against stale Jellyfin responses. Includes movie completion and account changes.
- Season changes load in the background. Right enters episodes, Left returns to seasons, A opens details and B goes back. Late replies cannot replace a newer season selection.
- Download reduced from 69,669,592 to 30,491,599 bytes (56.23% smaller) by packaging only the active PM3.HD skin. Its required Textures.xpr interface graphics remain included.
- Downloads calculate their checksum while saving and show MB/MB/s. After the confirmed download, the app restarts into its small local installer for unpacking and verification. Large-file checks show KB progress. Redundant reads are removed and healthy later boots skip full-file rescans.
- SHA-256, ZIP CRCs, TLS verification, recovery copies, separate Official/Developer channels and explicit download confirmation are retained. One launcher: default.xex. No server bridge.

Installation: an older running updater still uses its old preparation code. If it remains stuck, exit Jellyfin360 and copy the complete extracted Jellyfin360-Direct folder into the existing app folder. Keep your login/settings files and custom theme. Launch default.xex. Keep the console powered on during installation/recovery.

Validation: native Xbox client and installer built; 142 host tests, 13 player/render/music/series scripts and skin/layout checks passed. All 413 package files and ZIP CRCs verified. The complete upgrade was exercised with the actual 0.19 installer source, and the new queued installer was checked against the real package; login/preferences/themes were preserved. No physical Xbox is attached, so on-console rendering, USB speed/FATX durability and relaunch still require console verification. See VALIDATION.md and the package verification report in source.
