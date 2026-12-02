"""Check desktop presets, user settings, and image setup failure handling."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DesktopSetup(unittest.TestCase):
    def test_preset_enables_only_the_default_desktop_instance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            units = root/'usr/lib/systemd/system'
            presets = root/'usr/lib/systemd/system-preset'
            units.mkdir(parents=True)
            presets.mkdir(parents=True)
            for name in ('bpi-m4-desktop@.service', 'bpi-m4-hdmi.service'):
                shutil.copyfile(ROOT/'packaging/files'/name, units/name)
            shutil.copyfile(ROOT/'packaging/files/10-bpi-m4-xfce.preset',
                            presets/'10-bpi-m4-xfce.preset')
            (presets/'99-default.preset').write_text('disable *\n')
            subprocess.run(['systemctl', '--root='+temporary, 'preset-all'],
                           check=True, capture_output=True, text=True)
            enabled = root/'etc/systemd/system/multi-user.target.wants'
            self.assertEqual([p.name for p in enabled.iterdir()],
                             ['bpi-m4-desktop@fedora.service'])
            self.assertEqual(os.readlink(enabled/'bpi-m4-desktop@fedora.service'),
                             '/usr/lib/systemd/system/bpi-m4-desktop@.service')

    def test_session_keeps_user_settings_and_uses_wayland(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            runtime, data, tools = (work/name for name in ('runtime', 'data', 'bin'))
            for path in (runtime, data, tools):
                path.mkdir()
            for name in ('rc.xml', 'environment'):
                (data/name).write_text('packaged '+name)
            settings = work/'settings'
            user = settings/'xfce4/labwc'
            user.mkdir(parents=True)
            (user/'rc.xml').write_text('personal settings')
            source = (ROOT/'scripts/bpi-m4-wayland-session').read_text()
            source = source.replace('(( EUID != 0 ))', 'true')
            source = source.replace('/run/user/$(id -u)', str(runtime))
            source = source.replace('/usr/share/bpi-m4/xfce', str(data))
            session = work/'session'
            session.write_text(source)
            command = tools/'dbus-run-session'
            command.write_text("""#!/usr/bin/bash
printf '%s\n' "$*" "$WLR_RENDERER" "$QT_QPA_PLATFORM" "$QTWEBENGINE_CHROMIUM_FLAGS" "$XDG_RUNTIME_DIR" >"$TEST_RESULT"
""")
            command.chmod(0o755)
            env = dict(os.environ, PATH=str(tools)+':'+os.environ['PATH'],
                       XDG_CONFIG_HOME=str(settings), TEST_RESULT=str(work/'result'))
            subprocess.run(['bash', session], env=env, check=True)
            self.assertEqual((user/'rc.xml').read_text(), 'personal settings')
            self.assertEqual((user/'environment').read_text(), 'packaged environment')
            self.assertEqual((work/'result').read_text().splitlines(),
                             ['startxfce4 --wayland', 'pixman', 'wayland', '--disable-gpu', str(runtime)])

    def test_image_setup_selects_media_only_after_checked_download(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            image = work/'image'
            tools = work/'bin'
            tools.mkdir()
            (image/'usr/bin').mkdir(parents=True)
            (image/'usr/sbin').mkdir(parents=True)
            (image/'usr/sbin/bpi-m4-fetch-media-firmware').touch()
            boot = image/'usr/bin/bpi-m4-bootctl'
            boot.write_text('#!/usr/bin/bash\nprintf "%s\\n" "$*" >>"$TEST_RESULT"\n')
            boot.chmod(0o755)
            chroot = tools/'chroot'
            chroot.write_text('#!/usr/bin/bash\nprintf "download\\n" >>"$TEST_RESULT"\nexit "$TEST_DOWNLOAD_EXIT"\n')
            chroot.chmod(0o755)
            source = (ROOT/'scripts/bpi-m4-image-setup').read_text().replace('$EUID == 0', '1 == 1')
            setup = work/'setup'
            setup.write_text(source)
            env = dict(os.environ, PATH=str(tools)+':'+os.environ['PATH'],
                       TEST_RESULT=str(work/'result'))
            failed = subprocess.run(['bash', setup, image],
                                    env=dict(env, TEST_DOWNLOAD_EXIT='7'))
            self.assertEqual(failed.returncode, 7)
            self.assertEqual((work/'result').read_text().splitlines(), ['download'])
            (work/'result').unlink()
            subprocess.run(['bash', setup, image], env=dict(env, TEST_DOWNLOAD_EXIT='0'), check=True)
            self.assertEqual((work/'result').read_text().splitlines(),
                             ['download', '--root '+str(image)+' set-mode media'])

    def test_service_units_have_valid_systemd_directives(self):
        with tempfile.TemporaryDirectory() as temporary:
            units = []
            for name in ('bpi-m4-desktop@.service', 'bpi-m4-hdmi.service'):
                source = (ROOT/'packaging/files'/name).read_text()
                source = source.replace('/usr/bin/bpi-m4-hdmi-start', '/bin/true')
                source = source.replace('/usr/bin/bpi-m4-wayland-session', '/bin/true')
                source = source.replace('/usr/bin/chvt 2', '/bin/true')
                path = Path(temporary)/name
                path.write_text(source)
                units.append(path)
            env = dict(os.environ, XDG_RUNTIME_DIR=temporary,
                       SYSTEMD_UNIT_PATH=temporary+':/usr/lib/systemd/user:/usr/lib/systemd/system')
            result = subprocess.run(['systemd-analyze', '--user', 'verify', '--man=no', *units],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('Unknown key', result.stderr)
