# Jellyfin360 Direct

Experimental native Xbox 360 client that connects directly to Jellyfin. No companion bridge is required by this source variant.

**Native Xbox 360 build completed: Jellyfin360 Direct 0.14.0. Physical console playback remains untested.** The install package contains a newly compiled `default.xex`, runtime assets and a local 720p test launcher. Source and executable hashes are recorded in VERIFICATION.json. Host tests are not proof of working Xbox playback.

This variant is developed separately from CoolBeanApps/Jellyfin360 main. It includes the modified source files, runtime assets, direct integration, tests and build scripts. The unchanged XBMC-360 source is pinned in UPSTREAM-SOURCE.json; preparation downloads its verified archive and applies this repository as an overlay. This avoids duplicating millions of unchanged upstream lines.

## Direct connection

The Xbox app asks for the Jellyfin server URL, username and password. It obtains and saves an access token, user ID and device ID in `jellyfin360-direct.xml`. It never saves the password. Old bridge keys are not Jellyfin tokens and are not migrated. Normal watch history remains on the same Jellyfin server/account.

The client calls Jellyfin directly for authentication, libraries, movies, episodes, music, images, playback negotiation, subtitles and progress. Jellyfin still performs transcoding on the server. Neither ZimaOS nor a custom bridge is part of the client protocol.

Existing screens and controller behavior are retained. An internal XML view model preserves the UI's data contract; its historical `/v1/*.xml` names are resolved inside the executable. They are never HTTP requests and no local server/listener is introduced. The HTTP tests reject any `/v1/` request reaching the network.

Compatibility streaming requests H.264 baseline, AAC stereo, at most 30 fps, and the selected 360p/480p/720p bounds. Music uses MP3 stereo. Original requests the source unchanged. These are requested output constraints, not evidence that every source/resolution plays smoothly on Xbox hardware.

Image and media requests use the normal Jellyfin Authorization header, scoped to the configured server. HTTPS validates the bundled Mozilla roots from certifi; custom private roots may need an appropriate replacement bundle. The client does not silently downgrade authenticated HTTPS or follow authenticated redirects. Enter the final server URL, including its configured base path when applicable.

## Build and test status

See [INSTALL.txt](INSTALL.txt) for installation and [VALIDATION.md](VALIDATION.md) for the checks actually run. The complete install ZIP is distributed separately; compiler tools and generated executable files are not checked into this source branch.

Run host integration tests on Linux:

```bash
sudo apt-get install g++ pkg-config libcurl4-openssl-dev python3-pil ffmpeg
python3 scripts/prepare_direct.py --output work/native
JF360_SOURCE_ROOT="$PWD/work/native" python3 -m unittest discover -s tests -v
```

Tests compile the production direct client, its actual curl transport, the GUI fetch function, the saved-login functions, and the native XML parser with host-only platform adapters. They use a controlled HTTP Jellyfin fixture and ASan/UBSan. Rendering checks use host device adapters, not Xbox GPU emulation.

The `Direct client host tests` GitHub workflow repeats the integration and selected player/UI regression checks. A green host job does not produce an Xbox executable.

## Native Xbox build

An existing Xbox 360 XDK installation and compatible build environment are required. No proprietary compiler, SDK, or SDK headers are included.

Prepare the complete source once with `python scripts/prepare_direct.py --output work/native`. On a Windows machine with the XDK and its MSBuild integration installed:

```powershell
python scripts/build_native.py --source work/native --xdk "$env:XEDK" --diagnose
python scripts/build_native.py --source work/native --xdk "$env:XEDK" --output build/native
python scripts/package_direct.py --source work/native --build build/native --output build/Jellyfin360-Direct-Install.zip
```

The manual `Direct client Xbox build` workflow requires an owner-managed Windows runner labeled `xbox360-xdk`, with `XEDK` configured and Python/cryptography available. It is intentionally not triggered by pull requests. The Linux route uses the same external XDK through patched Wibo; see [docs/LINUX_BUILD.md](docs/LINUX_BUILD.md).

Packaging requires a new native build report, a matching executable hash and matching source fingerprint. It refuses to package the old bridge executable or an absent build. If compilation succeeds, the result is a complete Xbox app folder; copy the entire folder and launch `default.xex`. Do not mix it with a previous release.

Console tests still needed: login/relaunch, fresh Play, Resume, 360p/480p/720p/Original, seeking, visible A/V, subtitles, music focus/control alignment, queue transitions, episode transitions, watch progress, reconnect and account changes. No hardware reliability or performance claim is made yet.

## Attribution

Based on XBMC-360 and the existing Jellyfin360 prototype. Original authors and dependency license files are retained. See COPYING, UPSTREAM-XBMC.md, dependency notices, and CERTIFICATES-LICENSE.txt. Unofficial project, not affiliated with Jellyfin or Microsoft.
