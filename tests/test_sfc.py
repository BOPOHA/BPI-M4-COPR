"""Execute the actual SFC PIO callbacks with fault-injecting MMIO."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SfcTests(unittest.TestCase):
    def test_actual_controller_io_and_faults(self):
        source = (ROOT / 'src/linux/spi-nor/rtd1395-sfc.c').read_text()
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            actual = source[source.index('#define SFC_OPCODE'):source.index('static int sfc_sync')]
            functions = ('sfc_sync', 'sfc_command', 'sfc_read_mode', 'sfc_range',
                         'sfc_status', 'sfc_wait_ready', 'sfc_prepare', 'sfc_unprepare',
                         'sfc_read_reg', 'sfc_write_reg', 'sfc_read', 'sfc_write', 'sfc_erase')
            for name in functions:
                match = re.search(r'^static [^\n]*\b' + name + r'\([^;]*?\)\n\{', source, re.M)
                self.assertIsNotNone(match, name)
                end = source.index('\n}', match.start()) + 2
                actual += source[match.start():end] + '\n'
            (work / 'sfc-functions.h').write_text(actual)
            executable = work / 'sfc'
            subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-parameter', '-I', str(work),
                            str(ROOT / 'tests/sfc-harness.c'), '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
