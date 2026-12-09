#!/usr/bin/env python3
"""Check release bytes; optionally exercise the production host installer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from make_update_manifest import ARCHIVE_ROOT


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(package, manifest, probe=None, previous=None, queued=False):
    metadata = json.loads(manifest.read_text())
    assert package.name == metadata['package_name']
    assert package.stat().st_size == metadata['package_size']
    assert sha(package.read_bytes()) == metadata['package_sha256']
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None, 'ZIP CRC error'
        prefix = ARCHIVE_ROOT
        entries = {name[len(prefix):]: archive.read(name) for name in archive.namelist()
                   if name.startswith(prefix) and not name.endswith('/')}
    assert set(entries) == {item['path'] for item in metadata['files']}
    for item in metadata['files']:
        data = entries[item['path']]
        assert len(data) == item['size'] and sha(data) == item['sha256'], item['path']
    assert [p for p in entries if p.lower().endswith('.xex')] == ['default.xex']
    build = json.loads(entries['build.json'])
    assert build['version'] == metadata['version'] and build['channel'] == metadata['channel']
    assert sha(entries['default.xex']) == build['xex_sha256']
    assert sha(entries['system/jf360-installer.bin']) == build['helper_sha256']
    for name in entries:
        assert not name.startswith('theme/')
        assert name not in {'jellyfin360-direct.xml', 'jellyfin360-settings.xml',
                            'jellyfin360-updates.json', 'system/mediasources.xml'}
    result = dict(version=metadata['version'], channel=metadata['channel'],
                  package_sha256=metadata['package_sha256'], package_bytes=package.stat().st_size,
                  manifest_sha256=sha(manifest.read_bytes()), files=len(entries),
                  all_file_hashes_verified=True, zip_crc_verified=True,
                  xex_sha256=build['xex_sha256'], helper_sha256=build['helper_sha256'],
                  actual_package_host_install=False, console_tested=False)
    if build.get('dashboard_resource_sha256'):
        from dashboard_branding import resource_from_xex, entries as spa_entries, title_from_spa
        spa = resource_from_xex(entries['default.xex'])
        assert spa == entries['media/branding/dashboard.spa']
        icon = spa_entries(spa)[2, 0x8000]
        assert icon == entries['media/branding/dashboard-64.png']
        assert sha(spa) == build['dashboard_resource_sha256']
        assert sha(icon) == build['dashboard_icon_sha256']
        assert title_from_spa(spa) == build['dashboard_title']
        result.update(dashboard_resource_verified=True, dashboard_title=build['dashboard_title'],
                      dashboard_icon_sha256=build['dashboard_icon_sha256'])
    if probe:
        with tempfile.TemporaryDirectory(prefix='jf360-real-package-') as temp:
            root = Path(temp)
            if previous:
                with zipfile.ZipFile(previous) as old:
                    old.extractall(root)
                    previous_app = next(name for name in old.namelist() if name.count('/') == 1 and name.endswith('/default.xex'))
                root = root / previous_app.split('/')[0]
            state = root / 'jf360-update'
            state.mkdir(parents=True, exist_ok=True)
            shutil.copy2(package, state / 'package.zip')
            shutil.copy2(manifest, state / 'manifest.json')
            private = {'jellyfin360-direct.xml': b'fixture-private-login',
                       'jellyfin360-settings.xml': b'fixture-private-preferences',
                       'jellyfin360-updates.json': b'fixture-private-channel-preferences',
                       'theme/background.png': b'fixture-private-theme',
                       'theme/logo.png': b'fixture-private-logo',
                       'theme/logo.enabled': b'1'}
            for name, data in private.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
            old_main = (root / 'default.xex').read_bytes() if (root / 'default.xex').exists() else None
            if not previous:
                # A bootstrap install still needs a running, validated helper.
                # Real upgrades use the already installed payload/build report.
                for name in ['system/jf360-installer.bin', 'build.json']:
                    path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(entries[name])
            commands = ['queue', 'prepare-installer', 'install', 'finalize'] if queued else ['stage', 'ready', 'prepare-installer', 'install', 'finalize']
            for command in commands:
                ran = subprocess.run([str(probe.resolve()), command, str(root)],
                                     env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'),
                                     capture_output=True, text=True)
                if command == 'queue' and not ran.returncode:
                    assert not (state / 'stage').exists(), 'Queued download staged files before restart'
                if ran.returncode:
                    raise ValueError('Installer ' + command + ' failed: ' + ran.stderr.strip())
            assert not (root / 'Jellyfin360-Updater.xex').exists()

            for name, data in entries.items():
                assert (root / name).read_bytes() == data, name
            for name, data in private.items():
                assert (root / name).read_bytes() == data, name
            if old_main and old_main != entries['default.xex']:
                assert (state / 'backup/default.xex').read_bytes() == old_main
            result.update(actual_package_host_install=True, private_files_preserved=True,
                          deferred_helper_finalized=True, previous_main_backed_up=bool(old_main and old_main != entries['default.xex']),
                          queued_installer=queued)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--probe', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--queued', action='store_true', help='Download now, stage only inside InstallReady after restart')
    args = parser.parse_args()
    record = verify(args.package, args.manifest, args.probe, args.previous, args.queued)
    text = json.dumps(record, indent=2) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text)
    print(text)
