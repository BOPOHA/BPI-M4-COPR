"""Execute the patched Linux MMC capability and erase-entry functions."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/linux-7.3.5'


class EmmcCapabilityTests(unittest.TestCase):
    def test_actual_core_capabilities_and_erase_guard(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            receipt = json.loads((FIXTURE / 'sha256.json').read_text())
            for name, digest in receipt.items():
                original = FIXTURE / name
                self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), digest)
                target = work / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, target)
            # Patch71 supplies the cache quirk definition; only its header
            # portion is needed. Patch74's actual core/header hunks follow it.
            prefix = '--- a/include/linux/mmc/card.h'
            patch = (ROOT / 'patches/linux/60-emmc-bounded-write.patch').read_text()
            subprocess.run(['patch', '--silent', '--fuzz=0', '-p1'], cwd=work,
                           input=prefix + patch.split(prefix, 1)[1], text=True, check=True)
            prefix = '--- a/drivers/mmc/core/core.c'
            patch = (ROOT / 'patches/linux/63-emmc-no-erase-queues.patch').read_text()
            subprocess.run(['patch', '--silent', '--fuzz=0', '-p1'], cwd=work,
                           input=prefix + patch.split(prefix, 1)[1], text=True, check=True)
            header = (work / 'include/linux/mmc/card.h').read_text()
            names = ('MMC_QUIRK_NO_MMC_ERASE', 'MMC_QUIRK_NO_MMC_CACHE',
                     'MMC_QUIRK_TRIM_BROKEN', 'MMC_QUIRK_SEC_ERASE_TRIM_BROKEN')
            defines = '\n'.join(re.search(r'^#define ' + name + r'\b[^\n]*', header, re.M).group()
                                for name in names)
            source = (work / 'drivers/mmc/core/core.c').read_text()
            functions = ('mmc_card_can_erase', 'mmc_card_can_trim', 'mmc_card_can_discard',
                         'mmc_card_can_sanitize', 'mmc_card_can_secure_erase_trim',
                         'mmc_calc_max_discard', 'mmc_erase')
            actual = defines + '\n'
            for name in functions:
                match = re.search(r'^(?:bool|int|unsigned int) ' + name + r'\([^;]*?\)\n\{',
                                  source, re.M)
                self.assertIsNotNone(match, name)
                end = source.index('\n}', match.start()) + 2
                actual += source[match.start():end] + '\n'
            (work / 'emmc-capabilities-functions.h').write_text(actual)
            executable = work / 'emmc-capabilities'
            subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-I', str(work), str(ROOT / 'tests/emmc-capabilities-harness.c'),
                            '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
