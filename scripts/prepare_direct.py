#!/usr/bin/env python3
"""Reproduce the full source from a verified upstream archive and this overlay."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def prepare(destination, archive=None):
    destination = destination.resolve()
    if destination == ROOT or (destination.is_relative_to(ROOT) and destination.relative_to(ROOT).parts[0] != "work"):
        raise ValueError("Inside the repository, use an output directory beneath work/.")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Choose a new or empty source output directory.")
    lock = json.loads((ROOT / "UPSTREAM-SOURCE.json").read_text())
    archive = archive or ROOT / ".cache/XBMC-360-source.zip"
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        temporary = archive.with_suffix(".download")
        try:
            with urllib.request.urlopen(lock["archive_url"], timeout=45) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != lock["archive_sha256"]:
                raise ValueError("Upstream source archive checksum mismatch.")
            temporary.replace(archive)
        finally:
            temporary.unlink(missing_ok=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != lock["archive_sha256"]:
        raise ValueError("Upstream source archive checksum mismatch.")
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        total = sum(i.file_size for i in source.infolist())
        if total > 2 * 1024**3:
            raise ValueError("Unexpected source archive size.")
        for info in source.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
                raise ValueError("Unsafe source archive path.")
            relative = Path(*path.parts[1:])
            if relative.suffix.lower() in {".xex", ".exe", ".user", ".suo"}:
                continue
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(info))
    # Repository content is the reviewed overlay. Never copy caches, output, git
    # metadata or a previous executable into the prepared build source.
    excluded = {".git", ".github", ".cache", "work", "build", "__pycache__"}
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in excluded for part in relative.parts) or not path.is_file():
            continue
        if path.suffix.lower() in {".xex", ".exe", ".log", ".pyc", ".user", ".suo"}:
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.output, args.archive))
    except (ValueError, OSError) as error:
        parser.exit(2, str(error) + "\n")
