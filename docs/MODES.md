# Server and Media modes

The independent BPI-M4-IMAGE repository assembles a Server image from Fedora and COPR
RPMs. Server and Media share its ext4 root, accounts and application data.

| Mode | Kernel | Usable RAM on a 2 GiB board |
| --- | --- | --- |
| Server | bpi-m4-kernel | About 1.9 GiB |
| Media | bpi-m4-kernel-media | 1.7 GiB observed in the kernel-only reboot test |

The Media DTB reserves memory for firmware, heaps and video output before Linux
allocation. Installing players alone cannot change this layout or start ACPU.
Native kernel/codecs builds passed. HDMI activation requires an explicit local firmware
download; vendor firmware is not redistributed. Media RPC/display and reset
still need hardware qualification. See [MEDIA-FIRMWARE.md](MEDIA-FIRMWARE.md).

Install the minimal kernel bundle and select it without players or firmware:

```sh
sudo dnf upgrade bpi-m4-sd-boot
sudo dnf install bpi-m4-media
```

The operator then selects:

```sh
sudo bpi-m4-mode media
sudo reboot
```

A normal privileged reboot successfully switched Server to Media on the tested
board before ACPU firmware activation. `sudo bpi-m4-mode server` selects Server
again; a return reboot has not yet been tested in this run. `bpi-m4-mode status` reports current and
next selections without privilege. Selection changes extlinux's persistent
default; it does not reboot, write SPI or repartition SD.

The loader must advertise bananapi,spi-media-handoff = "v1", validate reserved
memory and inactive ACPU/RPC, and arm Media's EL3 handoff while keeping ACPU off.
Linux verifies and loads firmware from SD. Mode selection requires a complete kernel bundle and compatible SPI handoff,
not firmware or player packages. The Bash selector changes DEFAULT and the
matching kernel/DTB/initramfs entry in /boot/extlinux/extlinux.conf atomically.
Changing bpi_m4_mode alone does not select the correct kernel and DTB. Earlier loaders need a separately qualified SPI update.

Installing another mode preserves selection. Updates advance only the selected
mode; older entries remain for fallback and removal preserves one Server kernel.
Once Media firmware has been activated, warm reboot/reset is not yet qualified.
Keep the physical power-cycle procedure for that case: shut down, disconnect
power for at least five seconds, then reconnect.

HDMI startup remains an explicit operator hardware test using
`sudo bpi-m4-hdmi-start`. Hardware video decoding and automatic failed-boot
rollback are not implemented. See [KERNEL-UPDATES.md](KERNEL-UPDATES.md).

## Server-to-Media reboot checked on 2026-11-29

The operator selected Media and used sudo reboot, without disconnecting power.
Read-only SSH checks after the reboot confirmed:

| Check | Observed result |
| --- | --- |
| Running kernel | 7.3.5-bpi_m4_fc_p14_media.r7.0e43a596c119 |
| Boot selection | Running and next boot both Media |
| Online CPUs | 0-3 |
| RAM | MemTotal 1766136 kB; free -h reports 1.7 GiB |
| Root | /dev/mmcblk0p1, ext4, rw,noatime |
| Ethernet | DHCP 192.168.1.241/24; gateway 192.168.1.1 |
| Failed systemd units | None |
| SPI handoff | v1 |
| Media startup marker | secure-armed-linux-test |
| ACPU activation / start_rings | Both N |
| Media firmware file | Not installed |
| DRM card | None |

Boot ID: 82f8b701-575d-4c55-99f3-bad81b355856. Installed boot support was
bpi-m4-sd-boot-2-3.5b72d557059e.bpi_m4.fc45.aarch64, with the minimal
bpi-m4-media-2-3.0d193ff157a0.bpi_m4.fc45.noarch package.

This establishes one successful kernel-only Server-to-Media reboot, including
reserved memory and working SSH. It does not establish HDMI/audio operation,
repeated mode switches, a Media-to-Server reboot or reset after ACPU activation.
