# Single-launcher update layout (0.18+)

The ZIP ships `default.xex` and a verified installer payload at
`system/jf360-installer.bin`. The client copies the current payload to a temporary
root helper only after the user confirms an update and downloads it.
The running helper can replace all managed app files, including the payload.
The restarted client verifies the committed files and removes the temporary helper.
Interrupted swaps retain that helper for recovery. Legacy manifests with a permanent
root helper remain supported by the new client. Versions with the broken TLS build
need a manual complete-folder copy to reach 0.18.

Official and Developer selection remain separate. No background check downloads
an update without confirmation, and the Xbox never signs into GitHub.

# Bridge-free application updates

The Xbox contacts api.github.com for release metadata and github.com for matching public release assets. Downloads follow a bounded set of HTTPS redirects to GitHub's release asset hosts. These requests use independent curl handles with no Jellyfin Authorization, cookies or account information.

## Separate channels

Official accepts non-draft, non-prerelease releases with a stable semantic version. Developer accepts non-draft prereleases with a prerelease suffix. Each release must provide a versioned Xbox 360 ZIP plus Unofficial-JFin-360-Update.json, with GitHub SHA-256 asset digests. Releases are selected by semantic version within the selected channel, not by an unrelated repository's latest asset or a lexical tag comparison.

The selected channel and automatic checks preference are saved in jellyfin360-updates.json with backup recovery. Changing channels clears the candidate. On the first launch of each new build version, the channel defaults to that build's compiled channel; a manual choice persists for that version. Every package download requires explicit user confirmation. Old automatic-install preferences are ignored. A manual channel switch may offer the newest release in that channel even if its version is lower, with an explicit Download, install and restart confirmation.

Automatic check failures stay in the update status and do not block Jellyfin login or playback. A background check never downloads or stages a package. A release is announced once, and manual download retry is available after a failure. Cancellation is checked during download and at the ready-to-launch boundary. Once the standalone installer starts, keep the console powered on until installation or recovery completes.

## Previous versions

Check for updates, then open **Previous versions** to select and confirm an older release in the selected channel. Only releases with validated update assets and the TLS updater introduced in 0.18.0-dev.1 are listed. The same installer verifies and swaps managed app files while keeping saved connection, settings, and theme files.

When returning from 0.22.0-dev.2, install 0.23.0-dev.3 from the Developer channel first. Check for updates again to get the current build.

## Faster preparation in 0.20

Only PM3.HD, the skin forced by the app, is packaged. The unused Confluence,
Confluence Lite and Project Mayhem III runtimes are omitted. The PM3.HD Textures.xpr
remains required interface artwork. Old unrelated skin files are not deleted.

The download uses 64 KB receive/write buffering and calculates its SHA-256 from the
accepted response bytes while saving. Redirect bodies never enter that checksum.
The saved package is checked again from storage before extraction in the installer.
Download progress shows bytes and average throughput; large-file checks report
within-file KB and support cancellation where the caller permits it. GUI progress
updates are throttled to 100 ms while cancellation remains checked on every callback.

A format-2 ready record contains the verified manifest digest and transaction nonce.
It queues a downloaded archive for the standalone installer. The client waits for
idle playback, then restarts before decompression and file verification. A restart
before handoff resumes the confirmed request at boot. The installer verifies the
archive, extracts with SHA-256 and ZIP CRC, reads back staged files, writes a durable
recovery plan, swaps files, and verifies installed files before committing. It does
not immediately re-read the staged set a second time in the same operation, or hash
the old files twice when checking for unchanged files.

Format-1 ready records and legacy permanent helpers remain supported. A finalized
transaction records its manifest digest and nonce, avoiding full-file rescans on
every healthy subsequent boot. The first post-install finalization still verifies
the committed set. Failed/interrupted installs retain the recovery checks.

An old client continues to execute its old updater until the new version is installed.
A stuck old updater may therefore require one complete manual folder copy. Native
compilation and host tests do not establish Xbox USB or GitHub transfer speeds.

## Transaction and helper

Files are streamed to disk in bounded chunks. The package and per-file hashes, compressed/uncompressed limits, ZIP local/central headers, duplicate/case-colliding paths, path traversal, symlinks, archive overlap and the PowerPC XEX launch metadata are checked before use. The package version/channel must match its selected GitHub release. Private configuration and theme paths cannot enter a manifest.

After preparation, the main client waits for idle playback, shuts down and launches Jellyfin360-Updater.xex from the same application directory. This keeps the Xbox application directory mapping unchanged. The helper has its own small D3D progress screen and needs no skin, server, network connection or login.

Before replacing live files, the helper writes a complete recovery plan and backup copy. Each existing file moves into backup before its staged replacement moves into place. Recovery can run repeatedly after interrupted swaps. Changed unrelated local files are left untouched rather than silently deleted. A commit marker is written only after the installed files verify. The running helper is deferred; the new main client replaces it during early startup. Finalized transactions keep their backup until another update begins staging.

Host fault injection exercises filesystem operation boundaries. It is not a physical console power-loss test and cannot establish FATX rename/disk-cache durability. Actual Xbox TLS and process handoff also remain unverified.

## Build and publish

Choose the compiled version before preparing the full source:

```bash
python3 scripts/set_version.py 0.16.0-dev.2 --channel developer
python3 scripts/prepare_direct.py --output work/native
python3 scripts/build_native.py --source work/native --xdk /path/to/xdk --wibo /path/to/wibo --linker /path/to/isolated/link.exe --output work/native-build
python3 scripts/package_direct.py --source work/native --build work/native-build --output build/Unofficial-JFin-360-0.16.0-dev.2-Xbox360.zip
python3 scripts/make_update_manifest.py build/Unofficial-JFin-360-0.16.0-dev.2-Xbox360.zip --output build/Unofficial-JFin-360-Update.json
```

For an Official version, use a stable version such as 0.16.0 and --channel official. The compiler produces both the main app and the standalone helper. Packaging requires their matching hashes and the exact prepared source fingerprint. Update metadata is generated from the contents of the final ZIP, not hand-written checksums.

Upload the versioned ZIP and generated JSON as assets of the same public GitHub release. Developer must have the GitHub prerelease flag; Official must not. Publish a new version for changed executables instead of reusing an existing version tag. The desktop publisher requires the owner's authenticated gh CLI and creates a draft unless --publish is explicitly passed. It is a developer publication tool, not a server bridge.

The Windows manual build workflow exposes version and channel choices and exports both assets for release upload. Its owner-managed SDK runner must be configured separately. The Linux route above was used for the delivered native build.
