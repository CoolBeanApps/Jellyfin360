#!/usr/bin/env python3
"""Package only this variant's freshly built, source-matched Xbox executable."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from build_native import BUILD_VARIANT, CLIENT_XEX, source_fingerprint
from make_update_manifest import ARCHIVE_ROOT, PRODUCT


def package(source, build, output):
    from generate_embedded_skin import generate
    if (source / "xbmc360/jellyfin360/EmbeddedSkin.h").read_text() != generate(source):
        raise ValueError("Embedded player XML differs from the packaged skin. Regenerate and rebuild.")
    report_path = build / "build.json"
    executable = build / CLIENT_XEX
    if not report_path.is_file() or not executable.is_file():
        raise ValueError("Native build is missing. No install package can be created.")
    report = json.loads(report_path.read_text())
    if report.get("dashboard_resource_sha256") or (source / "media/branding/dashboard.spa").exists():
        from dashboard_branding import verify
        for key, value in verify(source, executable).items():
            if report.get(key) != value:
                raise ValueError("Dashboard artwork does not match the native build report")
    data = executable.read_bytes()
    if report.get("variant") != BUILD_VARIANT or data[:4] != b"XEX2":
        raise ValueError("Expected this variant's native XEX build.")
    if report.get("xex_sha256") != hashlib.sha256(data).hexdigest():
        raise ValueError("Executable does not match its native build report.")
    if report.get("source_sha256") != source_fingerprint(source):
        raise ValueError("Source changed after compilation. Rebuild before packaging.")
    helper = build / "Jellyfin360-Updater.xex"
    if not helper.is_file() or helper.read_bytes()[:4] != b"XEX2":
        raise ValueError("The freshly compiled Xbox updater is missing.")
    if report.get("helper_sha256") != hashlib.sha256(helper.read_bytes()).hexdigest():
        raise ValueError("Xbox updater does not match the native build report.")
    version, channel = report.get("version"), report.get("channel")
    if not version or channel not in {"official", "developer"} or report.get("updater_format") != 1:
        raise ValueError("Native build has no valid updater version/channel metadata.")
    output.parent.mkdir(parents=True, exist_ok=True)
    prefix = ARCHIVE_ROOT
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(prefix + "default.xex", data)
        archive.write(report_path, prefix + "build.json")
        archive.write(helper, prefix + "system/jf360-installer.bin")
        info = {"product": PRODUCT, "version": version,
                "channel": channel, "updater_format": 1}
        archive.writestr(prefix + "release-info.json", json.dumps(info, indent=2) + "\n")
        # Application::LoadSkin forces PM3.HD. Other upstream skins are never reachable.
        for folder in ["skins/PM3.HD", "language", "system", "media", "diagnostics"]:
            root = source / folder
            if root.exists():
                for path in sorted(root.rglob("*")):
                    if path.is_file() and path.suffix.lower() not in {".xex", ".log"} and path.relative_to(source).as_posix() not in {"system/mediasources.xml", "system/jf360-installer.bin", "media/splash.png", "skins/PM3.HD/media/jf-mark.png"}:
                        relative=path.relative_to(source).as_posix()
                        # These upstream Python-plugin panels are never used by the Jellyfin UI.
                        # Omit them so already-installed helpers can stage this corrective release.
                        if relative.startswith("skins/PM3.HD/script-Apple_Movie_Trailers-"):
                            continue
                        if len(path.name.encode('utf-8'))+5>42:
                            raise ValueError("Filename cannot be staged by previous Xbox installers: "+relative)
                        archive.write(path, prefix + relative)
        for name in ["cacert.pem", "CERTIFICATES-LICENSE.txt", "COPYING", "README.md", "VALIDATION.md", "INSTALL.txt", "VERIFICATION.json"]:
            path = source / name
            if path.is_file():
                archive.write(path, prefix + name)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(package(args.source.resolve(), args.build.resolve(), args.output.resolve()))
    except (ValueError, OSError) as error:
        parser.exit(2, str(error) + "\n")
