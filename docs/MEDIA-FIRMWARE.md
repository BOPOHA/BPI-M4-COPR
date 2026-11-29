# Media firmware source and startup

The media profile uses the RTD1395 BSP's `bluecore.audio` on the audio CPU
(ACPU), which also controls the output mixer and HDMI transmitter used by the
DRM driver. Server includes no copy and does not launch it. This blob supplies
display RPC, not an implemented Linux hardware video decoder.

The common image installs no media firmware by default. `dnf install
bpi-m4-media` installs only the Media kernel and required boot support;
`bpi-m4-mode media` selects that boot bundle for the next boot. A normal Server-to-Media reboot
was tested before ACPU firmware activation; see [MODES.md](MODES.md).
The profile-aware SPI candidate performs the early secure handoff and leaves
firmware loading to Linux. See [MODES.md](MODES.md). The new path still requires
Media hardware qualification.

## Exact download

- Repository: [BPI-SINOVOIP/BPI-M4-bsp](https://github.com/BPI-SINOVOIP/BPI-M4-bsp).
- Commit: `25f5b88ec4ba34029f964693dc34028b26e6c67c`.
- [bluecore.audio](https://raw.githubusercontent.com/BPI-SINOVOIP/BPI-M4-bsp/25f5b88ec4ba34029f964693dc34028b26e6c67c/rtk-pack/rtk/bpi-m4/configs/default/linux/bluecore.audio).
- Size: 4,319,769 bytes.
- SHA-256: `774832da0a18c1ba837ff41926502fb8444e83397562c7170c71435416aff4df`.

[config/media-firmware.json](../config/media-firmware.json) pins the source URL,
size and digest. The COPR package contains a GPL downloader and metadata only;
it contains no vendor firmware in either the RPM or SRPM. No license grant for
redistributing bluecore.audio was located in the pinned BSP. Public availability
of the vendor download does not establish redistribution rights.

Install the Media packages and explicitly download the firmware on the board:

```sh
sudo dnf upgrade bpi-m4-sd-boot
sudo dnf install bpi-m4-media bpi-m4-media-firmware bpi-m4-media-support drm-utils
sudo bpi-m4-fetch-media-firmware
sudo bpi-m4-bootctl set-mode media
```

Then power off, disconnect power for at least five seconds and cold boot.
The downloader fetches directly from the vendor over HTTPS, verifies the pinned
size and SHA-256, and installs bluecore.audio and SHA256SUMS. Concurrent downloads
are serialized; failed downloads leave any installed firmware unchanged.
It neither starts firmware nor changes the boot mode. Firmware is an unmanaged
local download and is not removed by uninstalling the downloader RPM. Server
images do not fetch it. Media display and audio still require hardware testing.

The vendor `.enc.A01`, `uInitrd`, `uEnv.txt` and U-Boot binary are not build
inputs. The SD loader, kernel and initramfs are source-built here. Existing
onboard SPI/DDR initialization remains a separate required dependency.

## Startup contract

The common SPI loader verifies inactive media state and reserved-memory layout,
arms/readbacks the EL3 secure startup flag, leaves the ACPU clock off, and
records a fresh handoff in `/chosen`. Linux verifies the exact firmware size/hash
when explicitly loading it. One-step boot display is deferred. Ordinary Fedora boot keeps
ACPU loading blacklisted and activation parameters false.

```sh
sudo bpi-m4-hdmi-start
```

Explicit activation validates the handoff, firmware size/hash, reserved-memory
layout and inactive RPC state. Linux loads firmware and prepares bounded rings
and IRQ handling before releasing the ACPU clock. Bounded RPC
readiness and the RTD1395 RGB/SDR HDMI configuration precede VO creation.
The helper waits for the asynchronous DRM probe and refuses to relaunch an
already loaded firmware driver. Startup follows the pinned RTD1395 BSP's
`common/cmd_boot.c:do_go_audio_fw()`, `system.h`, `rtk_ipc_shm.h` and logo/RPC
TV-system structures; no newer SoC register sequence is assumed.

The firmware and owned ring/scanout resources remain pinned while running.
After a failed or uncertain launch, physically cold boot before retrying;
module unloading cannot reset the independent processor. Successful RPC,
DRM creation, command consumption and visible output are distinct checks.
