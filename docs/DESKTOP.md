# Xfce desktop and HDMI audio

`bpi-m4-meta-xfce` provides the Xfce Wayland desktop for the Media profile.
It installs Labwc, Xfce, PipeWire, and Falkon. It enables desktop startup for
the existing `fedora` account. It does not create accounts.
The HDMI service belongs to `bpi-m4-media-support`.

## Install on the board

Use compatible BOPOHA SPI. Run these commands in the board root terminal:

```sh
dnf install bpi-m4-meta-xfce --setopt=install_weak_deps=False
bpi-m4-fetch-media-firmware
bpi-m4-mode media
poweroff
```

Disconnect power and any USB cable that can supply power for at least five
seconds. Keep HDMI and the SD card connected. Restore power.
The desktop starts as `fedora` on VT 2, without a login prompt.
Server mode skips the HDMI and desktop services.

For package updates:

```sh
dnf update --refresh
```

If your account has another name, change the desktop service instance:

```sh
systemctl disable bpi-m4-desktop@fedora.service
systemctl enable bpi-m4-desktop@YOUR_USER.service
```

Use a regular user account. Do not use `root`.
To stop desktop startup on future boots, disable that service instance.

## Include the desktop in an IMAGE build

Add `bpi-m4-meta-xfce` to the image's package list. The package supplies the
desktop service, preset, dependencies, and image setup helper.
Build a new desktop image with:

```sh
make build IMAGE=out/fedora-bpi-m4-xfce.img IMAGE_SIZE=8G EXTRA_PACKAGES=bpi-m4-meta-xfce
```

IMAGE runs the helper to download checked firmware and select Media.
It applies presets after it creates the `fedora` account.
COPR RPMs contain the downloader and metadata; they contain no vendor firmware.
A local Media image contains the downloaded firmware.

## Support

```sh
systemctl status bpi-m4-hdmi.service bpi-m4-desktop@fedora.service
journalctl -b -u bpi-m4-hdmi.service -u bpi-m4-desktop@fedora.service
```

A failed firmware start needs a physical power cycle. Do not unload the ACPU
module or retry startup in the same boot. Warm restart is not qualified.
Xfce Wayland support is experimental. This setup uses software rendering.
Falkon GPU rendering is disabled. Hardware video decoding is not implemented.
YouTube playback uses the CPU for decoding and rendering.

## HDMI audio

The `snd-rtd129x-hdmi` module provides stereo PCM output through firmware RPC.
A tone test and YouTube Shorts playback pass on the 2 GiB test board.
The user confirms sound on the TV. Other boards and long-term playback need tests.

Run these commands in the desktop terminal as your regular user:

```sh
cat /proc/asound/cards
aplay -l
wpctl status
falkon https://youtube.com
```

ALSA must show the HDMI card. PipeWire must show an audio output device.
`Dummy Output` alone means that Linux has no usable audio output.
