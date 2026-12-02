# HDMI desktop and audio

Use the Media kernel and the checked firmware. Labwc provides a small Wayland
desktop. Foot provides a terminal. This setup uses software rendering.
It does not start an Xfce session. Hardware video decoding is not implemented.
The tested Falkon session also disables GPU rendering. YouTube playback uses
the CPU for decoding and rendering.

## Start at boot

Install `bpi-m4-media-support`, `labwc`, `foot`, `kbd`, and `dbus-daemon` first.
On a board that has these packages, update in the root terminal:

```sh
dnf update --refresh
systemctl enable bpi-m4-desktop@fedora.service
poweroff
```

Replace `fedora` with your regular user name. Do not use `root`.
Disconnect power and any USB cable that can supply power for at least five
seconds. Keep HDMI and the SD card connected. Restore power.

The service starts HDMI, loads its audio module, and waits for the DRM card.
It then starts Labwc and Foot on VT 2. Server mode skips these services.
The desktop service starts the named user's session without a login prompt.
Enable it only when this local access is suitable for your board.

To stop automatic desktop startup on future boots:

```sh
systemctl disable bpi-m4-desktop@fedora.service
```

Check startup with:

```sh
systemctl status bpi-m4-hdmi.service bpi-m4-desktop@fedora.service
journalctl -b -u bpi-m4-hdmi.service -u bpi-m4-desktop@fedora.service
```

A failed firmware start needs a physical power cycle. Do not unload the ACPU
module or retry startup in the same boot. Warm restart is not qualified.

## HDMI audio

The `snd-rtd129x-hdmi` module provides stereo PCM output through firmware RPC.
A short stereo tone test through PipeWire passes on the 2 GiB test board.
The user confirms sound on the TV and YouTube Shorts playback with audio.
Run these checks in the desktop terminal as your regular user:

```sh
cat /proc/asound/cards
aplay -l
wpctl status
```

ALSA must show the HDMI card. PipeWire must show an audio output device.
`Dummy Output` alone means that Linux has no usable audio output.
A playback test must also confirm sound on the TV. Firmware startup and a
moving PCM read pointer do not prove sound output.

Open a web page in Falkon from the desktop terminal:

```sh
falkon https://youtube.com
```
