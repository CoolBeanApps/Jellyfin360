# Unofficial JFin 360

A Jellyfin client for modded Xbox 360 consoles. It connects directly to your Jellyfin server.

[Download for Xbox 360](https://github.com/CoolBeanApps/Jellyfin360/releases) · [Watch the overview video](https://youtu.be/EaXzOX92huE)

## Install from USB

You’ll need an Xbox 360 that can run homebrew, a FAT32 USB drive, and access to a Jellyfin server.

1. On your computer, open [GitHub Releases](https://github.com/CoolBeanApps/Jellyfin360/releases) and download the `Unofficial-JFin-360-…-Xbox360.zip` file under the release’s **Assets**.
2. Extract the ZIP and copy the entire **Unofficial JFin 360** folder onto the USB drive.
3. Plug the USB drive into your Xbox 360. Use your dashboard’s file manager to copy the folder to your Xbox’s **Applications** folder.
4. Open the copied folder on your Xbox and run **`default.xex`**. Keep the other files and folders from the ZIP alongside it.
5. Enter your Jellyfin server address, such as `http://192.168.1.50:8096`, and sign in with your Jellyfin account.

## Features

- Play movies and episodes with resume, subtitles, audio-track selection, and chapter markers.
- Browse seasons and episodes, and see artwork, descriptions, and cast for movies and shows.
- Watch Live TV and browse the guide when Live TV is configured on your Jellyfin server.
- Skip intros, recaps, and outros when Jellyfin supplies media segment metadata or named chapters. Enable each auto-skip option separately in **Settings → Playback**. The app can buffer the next episode ahead of autoplay.
- Customize the app’s appearance, subtitle styling, and app logo on the Xbox.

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

## Updates and help

On your Xbox, go to **Settings → Connection & updates → Application updates**. Use the **Developer** channel for prereleases and choose **Check for updates**. The app asks before downloading an update.

For a manual update, exit the app, then copy the full contents of the extracted folder over your existing installation. This keeps your saved connection, settings, and theme. See [installation and dashboard cover notes](INSTALL.txt) and [updater and rollback documentation](docs/UPDATES.md).

Version-by-version changes are listed on [GitHub Releases](https://github.com/CoolBeanApps/Jellyfin360/releases).

## Source and builds

Based on XBMC-360 and the Jellyfin360 prototype. See the [Linux build guide](docs/LINUX_BUILD.md) and [license notices](COPYING). This project is independent of Jellyfin and Microsoft.
