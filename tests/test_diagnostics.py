"""Production USB export, sanitization, artwork classification and frame metrics."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

R = Path(__file__).resolve().parents[1]
S = Path(os.environ.get('JF360_SOURCE_ROOT', R / 'work/native')).resolve()
FOLDER = 'Jellyfin360-Reports-20261129-155000'


class DiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = R / 'work/diagnostic-tests'
        out.mkdir(parents=True, exist_ok=True)
        cls.exe = out / 'probe'
        inc = '-I' + str(S / 'libraries/libcurl/mbedTLS/include')
        flags = ['-O1', '-g', '-fsanitize=address,undefined']
        for name in ['sha256', 'platform_util']:
            subprocess.run(['gcc', '-std=c99', *flags, inc, '-c',
                            str(S / 'libraries/libcurl/mbedTLS/library' / (name + '.c')),
                            '-o', str(out / (name + '.o'))], check=True, capture_output=True)
        cmd = ['g++', '-std=c++03', *flags, inc, '-I' + str(R / 'xbmc360'),
               str(R / 'tests/diagnostics_probe.cpp')]
        cmd += [str(R / 'xbmc360/jellyfin360' / (name + '.cpp'))
                for name in ['Diagnostics', 'UpdateFiles', 'UpdateCore']]
        cmd += [str(out / 'sha256.o'), str(out / 'platform_util.o'), '-Wl,--wrap=fclose', '-o', str(cls.exe)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)

    def run_probe(self, *args, text='', code=0):
        result = subprocess.run([str(self.exe), *map(str, args)], input=text,
                                capture_output=True, text=True,
                                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn('runtime error:', result.stderr)
        return result

    def test_credentials_and_server_authorities_are_removed(self):
        text = ('Authorization: MediaBrowser Token="header-secret"\n'
                'X-Emby-Token: header-two\n'
                'GET https://alice:password@private.example:8920/Items/a?api_key=query-secret&x=1\n'
                '{"AccessToken": "json-secret", "Password": "json-pass"}\n'
                'PASSWORD=upper-secret token=lower-secret pairing=pair-secret pw=short-secret\n'
                'codec=h264 quality=720p error=decoder_failed\n')
        out = self.run_probe('sanitize', text=text).stdout
        for secret in ['header-secret', 'header-two', 'alice', 'private.example', 'query-secret',
                       'json-secret', 'json-pass', 'upper-secret', 'lower-secret', 'pair-secret', 'short-secret']:
            self.assertNotIn(secret, out)
        self.assertIn('codec=h264 quality=720p error=decoder_failed', out)
        self.assertIn('[redacted]', out)

    def test_existing_logs_and_build_information_export_to_chosen_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'app', Path(tmp) / 'usb/folder'
            source.mkdir(); target.mkdir(parents=True)
            (source / 'jellyfin360.log').write_text('error=decoder_failed token=private-token\n')
            (source / 'jellyfin360-update.log').write_text('update finished\n')
            (source / 'build.json').write_text('{"version":"0.16.0-dev.1"}')
            for name in ['jellyfin360-direct.xml', 'jellyfin360-settings.xml', 'crash.dmp']:
                (source / name).write_text('private-configuration')
            self.run_probe('export', source, target, FOLDER)
            files = {p.name: p.read_text() for p in (target / FOLDER).iterdir()}
            self.assertEqual(set(files), {'report.txt', 'README.txt', 'jellyfin360.log',
                                         'jellyfin360-update.log', 'build.json'})
            self.assertIn('decoder_failed', files['jellyfin360.log'])
            self.assertNotIn('private-token', ''.join(files.values()))
            self.assertNotIn('report-secret', files['report.txt'])
            self.assertIn('quality=720p', files['report.txt'])

    def test_log_export_has_bounded_recent_excerpts(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'app', Path(tmp) / 'usb'
            source.mkdir(); target.mkdir()
            (source / 'jellyfin360.log').write_text('old-first-entry\n' + 'normal log line\n' * 60000 + 'recent-final-entry\n')
            self.run_probe('export', source, target, FOLDER)
            data = (target / FOLDER / 'jellyfin360.log').read_text()
            self.assertLess(len(data), 513 * 1024)
            self.assertNotIn('old-first-entry', data)
            self.assertIn('recent-final-entry', data)

    def test_export_does_not_overwrite_a_previous_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'app', Path(tmp) / 'usb'
            source.mkdir(); target.mkdir()
            self.run_probe('export', source, target, FOLDER)
            old = (target / FOLDER / 'report.txt').read_bytes()
            self.run_probe('export', source, target, FOLDER, code=1)
            self.assertEqual(old, (target / FOLDER / 'report.txt').read_bytes())

    def test_repeated_exports_beside_running_app_preserve_logs_and_earlier_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);log=root / 'jellyfin360.log';log.write_text('live log token=secret\n')
            for n in range(12):
                folder=FOLDER+'-'+str(n)
                self.run_probe('export',root,root,folder)
                self.assertIn('live log', (root/folder/'jellyfin360.log').read_text())
                self.assertNotIn('secret',(root/folder/'jellyfin360.log').read_text())
            self.assertEqual(log.read_text(),'live log token=secret\n')
            self.assertEqual(len(list(root.glob('Jellyfin360-Reports-*'))),12)

    def test_unsafe_report_folder_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ['../escape', FOLDER + '/../escape', FOLDER + '/child', 'Jellyfin360-Reports-' + 'x' * 60]:
                self.run_probe('export', tmp, tmp, folder, code=1)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_failed_close_cannot_double_close_and_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_probe('close-failure',tmp)

    def test_device_write_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'app', Path(tmp) / 'usb'
            source.mkdir(); target.mkdir()
            out = self.run_probe('disconnect', source, target, FOLDER, code=1)
            self.assertIn('disconnected', out.stderr)

    def test_completion_dialog_can_run_another_frame(self):
        source = (R / 'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        start = source.index('void PollReport(){')
        end = source.index(' VECSOURCES mounted,drives;', start)
        code = r'''
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
#define _snprintf snprintf
typedef long LONG;
const int WAIT_OBJECT_0=0, WAIT_TIMEOUT=258;
struct ReportJob {
    LONG done, percent, cancel;
    std::string error, destination, folder;
};
ReportJob* reportJob=NULL;
struct ThreadHandle {} worker;
ThreadHandle* reportThread=NULL;
int notifications=0, closed=0;
bool exited=false;
std::string setting, title, details;
LONG InterlockedCompareExchange(LONG* value, LONG, LONG) {return *value;}
LONG InterlockedExchange(LONG* value, LONG next) {LONG old=*value;*value=next;return old;}
int WaitForSingleObject(ThreadHandle* thread, unsigned delay) {
    assert(thread==&worker&&delay==0);
    return exited?WAIT_OBJECT_0:WAIT_TIMEOUT;
}
void CloseHandle(ThreadHandle* thread) {assert(thread==&worker);++closed;}
void Prop(const char*, const char* label) {setting=label;}
void PollReport();
int Select(const char*, const std::vector<std::string>&) {PollReport();return 1;}
namespace JF360 {
void NoticeUI(const char* message, const std::string& info) {
    assert(!reportThread&&!reportJob&&setting=="Export diagnostics to USB...");
    ++notifications;title=message;details=info;
    PollReport(); // Modal processing calls FrameMove again.
}
}
''' + source[start:end] + r'''
}
int main() {
    reportJob=new ReportJob();reportThread=&worker;
    reportJob->percent=42;reportJob->destination="Usb0:";reportJob->folder="report";
    PollReport();assert(notifications==0&&setting=="Exporting diagnostics: 42%");
    reportJob->done=1;PollReport();assert(notifications==0&&closed==0);
    exited=true;PollReport();PollReport();
    assert(notifications==1&&closed==1&&title=="Diagnostic report saved."&&details=="Usb0:\\report");

    reportJob=new ReportJob();reportThread=&worker;reportJob->done=1;reportJob->error="Device disconnected";
    SaveReport(); // The worker can finish while the cancellation prompt is open.
    assert(notifications==2&&closed==2&&title=="Could not finish exporting diagnostics."&&details=="Device disconnected");
}
'''
        with tempfile.TemporaryDirectory(prefix='jf360-report-ui-') as folder:
            cpp = Path(folder) / 'report.cpp'
            exe = Path(folder) / 'report'
            cpp.write_text(code)
            subprocess.run(['g++', '-std=c++03', str(cpp), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=5)

    def test_last_session_records_unclean_exit_without_inventing_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_probe('session', tmp, 'start')
            self.run_probe('session', tmp, 'start')
            prior = (Path(tmp) / 'jellyfin360-last-session.txt').read_text()
            self.assertIn('State: running', prior)
            self.assertIn('does not prove a crash', prior)
            self.run_probe('session', tmp, 'stop')
            self.run_probe('session', tmp, 'start')
            self.assertIn('closed normally', (Path(tmp) / 'jellyfin360-last-session.txt').read_text())

    def test_extensionless_jellyfin_art_is_accepted(self):
        self.run_probe('artwork')

    def test_quality_presets_are_all_transcodes_in_descending_order(self):
        self.run_probe('quality')

    def test_actual_video_fps_does_not_count_repeated_gui_draws(self):
        self.run_probe('fps')
