"""Downloader success and failure must not leave corrupt installed firmware."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest import TestCase
from bpi_packaging.common import ROOT


class FirmwareDownloadTests(TestCase):
    def test_verified_download_and_failed_replacement(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            tools = work/'bin'
            tools.mkdir()
            fixture = work/'vendor.audio'
            fixture.write_bytes(b'test firmware')
            curl = tools/'curl'
            curl.write_text('#!/bin/bash\nwhile (( $# )); do\n'
                            'if [[ $1 == --output ]]; then cp "$FIXTURE" "$2"; exit; fi\n'
                            'shift\ndone\nexit 1\n')
            curl.chmod(0o755)
            config = work/'config.json'
            metadata = {'url':'https://example.invalid/firmware',
                        'sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),
                        'bytes':fixture.stat().st_size}
            config.write_text(json.dumps(metadata))
            target = work/'installed'
            command = [ROOT/'scripts/bpi-m4-fetch-media-firmware',
                       '--config',config,'--directory',target]
            env = dict(os.environ, PATH=str(tools)+':'+os.environ['PATH'], FIXTURE=str(fixture))
            subprocess.run(command, env=env, check=True, capture_output=True)
            self.assertEqual((target/'bluecore.audio').read_bytes(), b'test firmware')
            self.assertEqual((target/'bluecore.audio').stat().st_mode & 0o777, 0o644)
            checksum = (target/'SHA256SUMS').read_bytes()
            fixture.write_bytes(b'corrupt download')
            result = subprocess.run(command, env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((target/'bluecore.audio').read_bytes(), b'test firmware')
            self.assertEqual((target/'SHA256SUMS').read_bytes(), checksum)
            self.assertEqual([p for p in target.glob('.download.*') if p.is_dir()], [])
