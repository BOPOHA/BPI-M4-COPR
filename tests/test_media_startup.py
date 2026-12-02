"""Run the HDMI helper against firmware state and module failures."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MediaStartup(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.card = self.work/'card0'
        self.acpu = self.work/'acpu'
        self.marker = self.work/'marker'
        self.calls = self.work/'calls'
        self.bin = self.work/'bin'
        self.bin.mkdir()
        source = (ROOT/'scripts/bpi-m4-hdmi-start').read_text()
        source = source.replace('(( EUID == 0 ))', 'true')
        source = source.replace('/dev/dri/card0', str(self.card))
        source = source.replace('/sys/module/rtd129x_acpu', str(self.acpu))
        source = source.replace('/proc/device-tree/chosen/bananapi,media-startup', str(self.marker))
        self.script = self.work/'start'
        self.script.write_text(source)
        probe = self.bin/'modprobe'
        probe.write_text("""#!/usr/bin/bash
printf '%s\n' "$*" >>"$TEST_CALLS"
case $1 in
    rtd129x_acpu) : >"$TEST_CARD";;
    snd-rtd129x-hdmi) exit "${TEST_AUDIO_EXIT:-0}";;
esac
""")
        probe.chmod(0o755)
        sleep = self.bin/'sleep'
        sleep.write_text('#!/usr/bin/bash\nexit 0\n')
        sleep.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.bin)+':'+os.environ['PATH'],
                        TEST_CALLS=str(self.calls), TEST_CARD=str(self.card))

    def run_helper(self, audio_exit=0):
        return subprocess.run(['bash', self.script], capture_output=True, text=True,
                              env=dict(self.env, TEST_AUDIO_EXIT=str(audio_exit)))

    def test_unchecked_handoff_does_not_start_firmware(self):
        for marker in (None, 'wrong-handoff'):
            if marker is not None:
                self.marker.write_text(marker)
            result = self.run_helper()
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.calls.exists())

    def test_checked_handoff_starts_firmware_then_audio(self):
        self.marker.write_bytes(b'secure-armed-linux-test\0')
        self.assertEqual(self.run_helper().returncode, 0)
        self.assertEqual(self.calls.read_text().splitlines(),
                         ['rtd129x_acpu activate=1 start_rings=1', 'snd-rtd129x-hdmi'])

    def test_running_display_loads_audio_without_restarting_firmware(self):
        self.card.touch()
        self.assertEqual(self.run_helper().returncode, 0)
        self.assertEqual(self.calls.read_text().splitlines(), ['snd-rtd129x-hdmi'])

    def test_failed_firmware_is_not_retried(self):
        self.acpu.mkdir()
        self.marker.write_text('secure-armed-linux-test')
        result = self.run_helper()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('physical cold boot', result.stderr)
        self.assertFalse(self.calls.exists())

    def test_audio_load_failure_is_reported(self):
        self.card.touch()
        result = self.run_helper(audio_exit=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('available', result.stdout)
