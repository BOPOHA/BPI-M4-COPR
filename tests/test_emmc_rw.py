"""Compile the patched eMMC request path against a fault-injecting controller."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class EmmcWriteTests(unittest.TestCase):
    def test_actual_driver_requests_and_faults(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            driver = work / 'drivers/mmc/host/emmc-rtd129x.c'
            driver.parent.mkdir(parents=True)
            driver.write_bytes((ROOT / 'src/linux/peripherals/drivers/drivers/mmc/host/emmc-rtd129x.c').read_bytes())
            for name in ('50-emmc-clock-handoff.patch', '60-emmc-bounded-write.patch',
                         '61-emmc-write-completion.patch', '62-emmc-metadata-writes.patch',
                         '63-emmc-no-erase-queues.patch'):
                patch = (ROOT / 'patches/linux' / name).read_text()
                # Only the controller file is needed for this harness. The core
                # cache quirk is applied and compiled by both native RPM builds.
                patch = patch.split('--- a/drivers/mmc/core/')[0]
                subprocess.run(['patch', '--silent', '-p1'], cwd=work,
                               input=patch, text=True, check=True)
            source = driver.read_text()
            registers = source[source.index('/* DesignWare core */'):source.index('static bool activate;')]
            (work / 'emmc-rw-registers.h').write_text(registers)
            functions = ['em_write_identity', 'em_write_card', 'em_qualify_ext_csd',
                         'em_write_data', 'em_data_valid', 'em_response_is_r1', 'em_allowed',
                         'em_release_dma', 'em_read', 'em_write', 'em_reset',
                         'em_prepare_data', 'em_start_cmd', 'em_read_resp', 'em_finish',
                         'em_unlock_and_report', 'em_end_data', 'em_wait_dma', 'em_r1_error',
                         'em_start_program_poll', 'em_advance', 'em_timeout', 'em_program_poll',
                         'em_request', 'em_ro', 'em_init_card']
            actual = 'static void em_finish(struct em_host *h);\n'
            for name in functions:
                match = re.search(r'^static [^\n]*\b' + name + r'\([^;]*?\)\n\{', source, re.M)
                self.assertIsNotNone(match, name)
                end = source.index('\n}', match.start()) + 2
                actual += source[match.start():end] + '\n'
            (work / 'emmc-rw-functions.h').write_text(actual)
            executable = work / 'emmc-rw'
            subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-I', str(work), str(ROOT / 'tests/emmc-rw-harness.c'),
                            '-o', str(executable)], check=True)
            for scenario in range(120):
                with self.subTest(scenario=scenario):
                    subprocess.run([str(executable), str(scenario)], check=True)
