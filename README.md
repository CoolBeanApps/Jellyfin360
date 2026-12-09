# Unofficial JFin 360 0.23.0-dev.2

Unofficial native Xbox 360 Jellyfin client. It connects directly to Jellyfin and checks GitHub directly for app updates. No bridge or companion service is required on ZimaOS.

[Download Developer 0.23.0-dev.2 for Xbox 360](https://github.com/CoolBeanApps/Jellyfin360/releases/tag/v0.23.0-dev.2)

## Screenshots

These screenshots were captured in 0.21.0-dev.2 and show that build's interface.

![Home screen with the Continue watching row](docs/screenshots/home.png)

| Movie library | Episode browser |
| --- | --- |
| ![Movies with alphabet navigation and posters](docs/screenshots/movies.png) | ![Series browser with seasons, episode thumbnails, and descriptions](docs/screenshots/episode-browser.png) |

| Episode details | Movie details |
| --- | --- |
| ![Episode details with playback controls and cast](docs/screenshots/episode-details.png) | ![Movie details with resume and cast](docs/screenshots/movie-details.png) |

| Playback controls | Live TV |
| --- | --- |
| ![Player seek bar, chapter markers, and subtitle controls](docs/screenshots/player.png) | ![Live TV channel list, guide, and favorites controls](docs/screenshots/live-tv.png) |

| Saved server | Application updates |
| --- | --- |
| ![Welcome screen with a saved Jellyfin server](docs/screenshots/saved-server.png) | ![Application update screen with release notes and download controls](docs/screenshots/application-updates.png) |

## Dashboard title and cover

The Xbox executable declares the title **Jellyfin 360**. Its square icon carries
the circular power logo. The portrait cover uses that emblem and the title
Jellyfin 360 with an unofficial label. The app and install ZIP use the name
**Unofficial JFin 360**.

See INSTALL.txt for applying the portrait artwork or the bundled Aurora cover.
Install this branding update by copying the full app folder. Subsequent releases
use the package and update asset names listed below.

## Recap skipping and next-episode preparation in 0.23

Settings > Playback has independent checkboxes for automatically skipping intros,
recaps and outros. All three default off, so an upgrade keeps the manual skip
buttons. A recap is read from Jellyfin's MediaSegments API, or from a named
chapter such as Episode recap or Previously on with a following chapter boundary.
Chapter names can come from the episode or its media source. Intros and credits
use their own metadata and chapter fallbacks.
See [Jellyfin media segments](https://jellyfin.org/docs/general/server/metadata/media-segments/).

Intro/recap skips wait for video playback and do not fire while paused or buffering.
Each visit to a segment causes one seek. A nonterminal outro seeks to its end so
post-credit scenes can play. Check all three boxes and leave Autoplay next episode
on to start the next episode immediately when the terminal outro begins. If only
some boxes are checked and automatic outro skipping is enabled, the next-episode
countdown gives you ten seconds to press Y and keep watching. With automatic outro
skipping off, the manual button remains and autoplay waits until the episode ends.

Prepare next episode defaults on and can be disabled separately. Up to 45 seconds
before the terminal outro, or before the episode ends when autoplay waits until then,
the client fetches next-episode metadata and negotiates its playback session using
an independent worker. It starts the Jellyfin conversion and buffers at least 512
KiB when available, with a 1.5 MiB ring and a paused connection to bound storage.
The client requests the next stream from the end of contiguous, enabled opening
recap and intro markers. The player adopts that HTTP connection and buffer.
An unmarked cold open still plays from the start. Adjacent recap and intro markers
encountered during playback can be skipped in one seek. The app reports the next
episode as playing only after it opens the prepared stream.

Prepared data is bound to the account, current playback session, next item and
quality. Stopping, seeking back, account/quality changes, cancellation and expiry
release unused preparation. Failures fall back to normal playback. Metadata and
buffer preparation have time limits; ready data expires after 60 seconds. Only one
next episode is prepared at a time. With all skip boxes enabled, a pending
preparation can finish while the credits keep playing. A prepared handoff holds
the last frame and gives the Xbox decoder a short grace period before showing
the spinner. A slow or unavailable preparation uses normal playback startup.

## Dashboard logo update in 0.22.0-dev.2

The new circular JFIN 360 power logo is embedded inside default.xex as the title's
SPA/XDBF dashboard resource, with 64 x 64 and 128 x 128 PNGs and the display name
Unofficial JFIN 360. The database uses the existing title ID, 4A463336, and supplies
the same brand name for all twelve dashboard language IDs. The complete approved
artwork is also included in media/branding/jfin360-logo.png.

The SDK's image converter embeds the resource in the native image. Build and package
checks extract it through the XEX resource table and verify both PNGs and the title
against the source assets. This is dashboard artwork, separate from the app's custom
startup-logo preference. Existing server settings and custom in-app branding remain.

Source and release development now use main, brought forward from direct-jellyfin
without discarding its history. Main has the same complete CI checks. The release
remains on the Developer update channel; moving source branches does not change
Official/Developer update selection.

If your dashboard still shows an old cached icon, refresh/rescan this app entry after
updating. Dashboards can keep their own artwork cache or manually assigned covers.
The embedded artwork is verified in the release XEX; physical dashboard rendering
has not been tested on an attached Xbox.

## 0.22 developer update

Episode details use the episode's own artwork in the upper right, feathered into a
dark background. Playback information and resume/restart/next/browse controls stay
on the left. Season browsing keeps its blurred backdrop with a soft fullscreen
vignette instead of a hard panel. More like this uses the same 2:3 poster geometry
as Recently Added Movies.

Jellyfin title-logo PNGs replace text headings on home heroes, detail screens,
player headers and the artwork screensaver. Episodes inherit the server's parent
series logo. Aspect ratios and transparency are preserved. Missing logo metadata
keeps a readable text title; no additional logo service or bridge is required.
The episode name appears beneath the logo in the player.

Settings use plain text rows and narrow focus indicators, without persistent tiles.
The route into XBMC's settings is removed. XBMC's own screensaver is forced Off with
its timeout at 60 minutes after loading existing profiles. The app's separate paused
artwork screensaver preferences remain unchanged.

The video Chapters button is removed; chapter dots, chapter labels and skip-intro
metadata remain. Audiobook chapters remain available. The audio-track control uses
a waveform icon and retains its existing playback-state handling. Both visible
version labels use the compiled version. User-facing branding is Jellyfin 360;
existing installation-folder, package and update identifiers remain compatible.

## FATX installer correction in 0.21.0-dev.2

The old extractor appended `.part` to valid 39-42 byte filenames, exceeding FATX's
42-byte component limit. In 0.21 dev.1 the first such file followed five small images
after jf-square-fallback.png. This was missed by the original host filesystem checks.

Long names now use short hash-based temporary names in a separate staging directory.
All updater storage paths enforce the FATX component limit on both console and host.
Cleanup/retry uses the same safe naming. File-creation errors include the failing path.

The release omits six unused upstream Apple Movie Trailers Python-plugin XML panels,
so the already-installed old helper can unpack this corrective release too. Packaging
and manifest generation reject filenames that would exceed 42 bytes with the old
helper's suffix. Jellyfin features and UI files remain included.

If the old installer is already stuck with dev.1 downloaded, the separate FATX recovery
installer can finish that existing package: exit to the dashboard, put the supplied
Jellyfin360-Updater.xex beside default.xex in the existing app folder,
and launch it from that folder. Keep jf360-update and the update log. It finishes the
already-downloaded version; afterward use the Developer channel to install dev.2.
Do not launch the recovery XEX from a separate USB folder without the queued update.

## 0.21 developer update

Browse episodes uses a dark, blurred backdrop, text seasons and vertical episode rows.
Scrollbars and the instruction footer are removed. Selecting an episode starts it at
its current resume position. Cast portraits and More like this appear inline below
the detail page's playback actions; the redundant section-tab buttons are removed.

In 0.21 Chapters were available from the video player and audiobooks. In 0.22 the video button is removed; audiobook navigation remains. Chapter
metadata is read from the item and its media source. Audiobook items open as audio,
keep their resume position, and do not queue the entire music library.

The player has an Audio menu for titles with multiple audio tracks. Switching keeps
the absolute position, paused state, video quality and subtitle selection. One preferred
text subtitle track preloads quietly after video starts; selecting it reuses the cache
or in-flight extraction. Other tracks load on demand. Image subtitles still require
server rendering. Subtitle extraction no longer shares the playback-command lock.

Movie libraries read the server collection-grouping preference and offer All, # and
A–Z navigation. Settings show only the selected category's options, with distinct
category and option font sizes. The redundant settings heading/instructions are gone.

No built-in Jellyfin startup or navigation logo is displayed. Appearance > App logo
can use a server logo, import a USB/local PNG, or hide it. Jellyfin's standard branding
API exposes web CSS rather than a logo field: this client reads same-server PNG URL
references for pageTitleWithLogo/pageTitleWithDefaultLogo/splashLogo/headerLogo. It
never executes CSS or downloads a logo from another origin. PNG limits remain 1024 x
1024, 2 MB, RGB/RGBA, non-interlaced. Servers without a usable logo show no logo.

The existing anonymous GitHub updater, separate Official/Developer channels,
confirmation before downloads, and restart installer are retained. No intro plugin is
required for existing Jellyfin media segments or named intro chapters; no additional
plugin-specific API is added in this version.

## 0.20 developer update

Movie details refresh after leaving playback. The most recent absolute position is
captured before the player closes and briefly overrides stale Jellyfin watch data.
The same handling covers episodes, explicit restarts, stream time bases and normal
completion. Local snapshots are bounded and scoped to the signed-in account.

Browse seasons now opens a two-pane screen: text seasons on the left, vertical episode
rows on the right. Each row has the episode thumbnail, title, runtime and synopsis.
Highlighting a season loads its episodes in the background; late replies cannot replace
a newer selection. Right enters episodes, Left returns to seasons, A opens episode
details, and B goes back. Season selection and episode pages survive a detail/back trip.

The updater hashes downloaded bytes while saving them, then restarts into the small
installer to unpack and verify the archive without the full media UI competing for
CPU and storage. Large-file checks show byte progress, and the download shows MB and
average MB/s. Archive/file checksums, TLS verification, recovery copies and explicit
user confirmation remain required. Redundant file reads are removed, and completed
updates no longer trigger a complete texture/font scan on every later boot.

Only the active PM3.HD skin is included. `Textures.xpr` is the skin's packed interface
graphics, not a movie or video codec; the required PM3.HD copy remains. The three unused
legacy skins are omitted from downloads. Existing unrelated files are left untouched.

**Upgrading from an older client:** it still uses its old updater until this version
is installed. If it stays stuck, exit the app and copy the entire extracted runtime
folder manually. Keep your login/settings and custom theme. Subsequent updates use
the new restart-and-install path. Keep the console on during installation/recovery.

## 0.19 developer update

Live TV preserves station-logo transparency and uses the actual resized image bounds.
Press Down while watching TV to open a favorite-channel rail below the video. Selecting
another favorite tunes it; Back or Up closes the rail without stopping playback.
Favorites and logos come from your Jellyfin server. Speech-generated live captions are
not included in this release.

Settings now have category shortcuts and a scrolling list with uniform rows. Subtitle
appearance has a clearer preview, immediate color changes, an RGB color picker and
Regular, Bold and Monospace fonts. Settings > Appearance > App logo imports a local
PNG for the next startup, or restores the Jellyfin logo. PNG limits: RGB/RGBA, 8-bit,
non-interlaced, up to 1024 x 1024 and 2 MB. Custom files stay in your theme folder.

Home cards have a rounded focus stroke touching the picture edge; the hero no longer
shows Play/More info controls. Detail pages offer Overview, Cast & crew with portraits
and roles, and More like this from Jellyfin. Selecting a person opens their filmography.
Missing photos or recommendations show a placeholder or empty state. Discovery loads
separately from playback. Skip intro uses server segments, with named intro chapters
as a fallback even when the server only has recap/preview markers.

The release contains one launcher, default.xex, plus the full runtime folder. Install
through Application updates or copy the complete extracted folder while the app is
closed. A client with a broken HTTPS updater needs the manual copy. No bridge is used.

## 0.18 developer update

The Xbox package now contains one launcher, `default.xex`, and no server bridge.
Copy the complete runtime folder manually for this update because 0.17's TLS build
could not load its CA bundle. The local installer is stored as
`system/jf360-installer.bin` and becomes a temporary XEX only during an update.
Obsolete product launcher aliases are validated and removed on startup.

USB exports guard against stale folder selections and failed file closes. Repeated
exports beside the app preserve existing logs and reports. Quality chooser text uses
one white focus color on a dark row; font batches restore their own blend/sampler state.
Live TV has compact channels, a page-scoped three-hour guide, saved favorites filtering,
and TV-only channel search. Guide times are labeled UTC. No guide data is invented.
Chapters have an explicit selection button, and item requests explicitly include chapter fields.

The video decoder now uses at most five workers on hardware threads 1 through 5.
Separate upload/display textures allow frame copies before their display deadline.
Routine player-property refreshes are capped at 20 Hz and debug text at 4 Hz.
The debug overlay distinguishes stream metadata from measured decoder output,
presented frames, and dropped frames. Smooth physical-console 1080p is unverified.

The TLS build loads CA roots and checks certificate dates and hostnames. Entropy uses
`XNetRandom`; HTTPS connections no longer share an unsynchronized entropy context.
TLS errors are retained in the updater log. Verification is never disabled.

## Install this version once

Exit the app and copy the complete extracted Unofficial JFin 360 folder contents into your Xbox app folder. Launch default.xex. Keep all runtime files, skins, language, media and cacert.pem beside it. An Xbox 360 uses XEX executables.

Version 0.14.0 has no updater, so this first upgrade requires a manual copy. The package contains no saved login, preferences or custom theme files. Your existing saved connection, preferences, theme folder and system/mediasources.xml are preserved when copying over an existing Direct installation. Jellyfin itself must remain running for media playback.

## Live TV

Open Live TV in Your libraries. Channels come from your existing Jellyfin Live TV setup, ordered by channel number. Select a channel to tune it. Jellyfin must have a working tuner or M3U source, and your user must have Live TV and transcoding access. No additional bridge is needed.

The player displays the channel logo at the top left, the current program title in the middle, and the channel number at the top right. If guide data is missing, the channel name is used as the title. The name also appears below the logo. The header appears briefly when tuning and when opening player controls. Guide metadata refreshes in the background without retuning.

Previous/next media controls and the left/right shoulder buttons select the previous/next channel, wrapping at the ends of the channel list. The left/right transport buttons in player controls switch channels. Movie and episode seek controls retain their usual behavior. Live TV starts at the live stream, ignores saved resume positions, and has no remote DVR seeking in this iteration. Pause remains available.

The client negotiates a live source, carries LiveStreamId into its progressive H.264/AAC stream and playback reports, and releases the previous tuner before opening another. Stop, failed preparation/open and orderly exit release the live session. A server or console power loss can still require Jellyfin's own cleanup. Recordings, guide scheduling and DVR management are outside this iteration.

## Application updates

Open Settings > Application updates.

- Official selects published full releases with a stable version number. This means stable releases of this unofficial Cool Bean Apps project.
- Developer selects published prereleases with a prerelease version, such as 0.18.0-dev.2. Developer releases are never offered in Official.
- Automatic checks are on by default. They run in the background after startup.
- Update now downloads and verifies the selected package, then restarts the app when playback has stopped.
- Every update download requires confirmation. Background checks never download or install a package. There is no automatic-install toggle, and old automatic-install preferences are ignored.
- Each newly installed build starts in its compiled channel. Developer builds start with Developer selected; Official builds start with Official. A manual channel choice persists for that installed version.
- A new version produces one brief corner notice. Rechecking the same release does not repeat it. Settings retains the available update and provides Check for updates.
- Cancel download prevents installer handoff, including cancellation at the end of preparation.

The Xbox updater runs locally. It stages files, checks SHA-256 and ZIP contents, records a recovery plan, swaps managed app files and retains previous files in jf360-update/backup. Interrupted swaps are recovered before the client loads its UI. The helper itself is replaced by the new client after relaunch so it never overwrites its running executable. Keep jellyfin360-update.log and the jf360-update folder if recovery reports an error.

The update package excludes login files, settings, custom themes and saved network sources. Do not remove the updater state folder while an installation or recovery is in progress.

## Diagnostics, artwork and playback in 0.16

Settings > Export diagnostics to USB opens a storage-device and folder chooser inside the app. Select a mounted USB drive or normal writable data storage. The app creates a separate Jellyfin360-Reports folder and saves recent playback/updater logs, available crash text, previous-session status, build information, memory use and playback metrics. It excludes saved login/configuration and memory dumps, and removes recognized credentials and server authorities from exported text. Review files before posting them publicly. No GitHub sign-in is added to the Xbox.

The debug overlay distinguishes the source/target nominal FPS, the decoded stream FPS and the measured rate of unique video frames actually presented. Presented FPS is a recent sample, not the GUI refresh rate or the server encoder's processing speed. Missing source metadata is shown as not reported. A previous running session indicates an unclean exit, power-off or freeze; it does not prove a crash, and a fully frozen console cannot export until restarted.

Jellyfin image endpoints have no filename extension. The loader now recognizes those endpoints, uses JPEG decoding for requested JPEG art and keeps remote requests alive through transient failures. Poster and backdrop requests still use Jellyfin and retain same-server authentication scoping. Selector artwork is approximately half as thick without changing control positions.

Video quality options are server-converted 4K (2160p), 1080p, 720p, 480p and 360p, in that order. Original-file video is removed; existing Original preferences migrate to 480p. The compatibility profile no longer imposes 30 FPS or a fixed level-3.1 limit on every resolution. The client sends no Framerate or MaxFramerate override, allowing Jellyfin to preserve source cadence. Variable-rate or interlaced sources may still be processed according to the server's transcoder settings. 4K is experimental and requires an additional selection confirmation. No real-time high-resolution performance is claimed for the Xbox's software decoder.

Text subtitles load in the background while video continues, and recently loaded tracks are cached. Turning subtitles off, switching tracks/items, or changing accounts invalidates pending results. Bitmap subtitles still require server burn-in and a stream restart. The current chapter label is centered above the timeline. Server-address entry has persistent http://, https://, dot, slash, colon and port shortcuts below the QWERTY keyboard.

## Publishing updates on GitHub

A source-code commit alone is not an installable update. Every supported release needs these two attached assets:

1. Unofficial-JFin-360-VERSION-Xbox360.zip, compiled with that exact version/channel.
2. Unofficial-JFin-360-Update.json, generated for that exact ZIP by scripts/make_update_manifest.py.

Use a new semantic version for each update. Mark Developer releases as GitHub prereleases; leave that option off for Official. Drafts, missing assets, bridge packages, mismatched channels and unverified downloads are ignored or rejected. No GitHub account/token is required on the console for this public repository.

The publishing helper creates a draft by default:

```bash
python3 scripts/publish_update.py build/Unofficial-JFin-360-0.23.0-dev.2-Xbox360.zip
```

It uses an already authenticated GitHub CLI on the developer's computer. Add --publish only when ready to publish. The Xbox does not need this tool. See docs/UPDATES.md for build and publication details.

## Source and builds

Source: https://github.com/CoolBeanApps/Jellyfin360/tree/direct-jellyfin

The unchanged XBMC-360 source is pinned in UPSTREAM-SOURCE.json. Prepare it with python3 scripts/prepare_direct.py --output work/native. The overlay includes direct Jellyfin APIs, native UI/player changes, updater code and regression tests. No proprietary SDK tools are distributed.

See docs/LINUX_BUILD.md for the tested Linux/XDK/Wibo build route. The manual Windows XDK workflow also takes separate version and channel inputs; that Windows runner route has not been exercised in this environment.

The integration tests compile production code with host adapters and use controlled HTTP fixtures. They exercise update downloads, checksums, archive limits, settings preservation, worker cancellation, file swaps and simulated interruptions. These checks do not prove physical Xbox GPU/audio, FATX power-loss durability, TLS compatibility or homebrew launch behavior.

Based on XBMC-360 and the existing Jellyfin360 prototype. Copyright and dependency licenses are retained in COPYING and the source tree. Unofficial project, not affiliated with Jellyfin or Microsoft.
