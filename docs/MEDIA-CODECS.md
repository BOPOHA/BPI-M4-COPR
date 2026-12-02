# Software video decoding

`bpi-m4-native-codecs` provides a private FFmpeg decoder library and
`bpi-m4-play`. It uses Cortex-A53 software decoding and the DRM display output.
H.264 and HEVC decoders are included. Hardware video decoding is not implemented.

## Install and play

Run package installation and display startup in the board root terminal:

```sh
dnf --setopt=install_weak_deps=False install bpi-m4-media-support bpi-m4-native-codecs mpv kbd
bpi-m4-hdmi-start
openvt -c 7 -s -w -- bpi-m4-play /path/to/video.mp4
```

Select an unused VT and an actual video file. Stop another player first.
The helper uses four decoder threads and disables audio and OSD by default.
Additional mpv options can change those defaults.
Scaling and colour conversion use CPU time.

## Build and update

```sh
make build PACKAGE=bpi-m4-native-codecs
```

`inputs.media-codecs.lock.json` pins FFmpeg sources, signature, signer, and
signed Fedora library inputs. COPR verifies them and builds natively.
The recipe enables NEON and shared decoders. It disables encoders and networking.
Keep the ELBG object setting and ABI checks when changing Fedora inputs.

The RPM owns `/usr/lib64/bpi-m4-codecs/libavcodec.so.63` and `/usr/bin/bpi-m4-play`.
It does not replace Fedora codec files. The player selects the private library.
Other libraries and mpv remain Fedora packages.
A changed libavutil ABI requires updated inputs and a matching rebuild.

## Verify

```sh
rpm -V bpi-m4-native-codecs
rpm -qf /usr/bin/bpi-m4-play /usr/lib64/bpi-m4-codecs/libavcodec.so.63
cat /usr/share/doc/bpi-m4-native-codecs/provenance.json
```

Keep the LGPL-2.1-or-later license and source identity with the package.
See [build maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BUILD.md) and [Media firmware](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MEDIA-FIRMWARE.md).
