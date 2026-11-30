# Vendor Media firmware

The Media profile uses `bluecore.audio` on the RTD1395 audio CPU (ACPU).
That firmware provides display RPC and HDMI support.
Linux hardware video decoding is not implemented.

## Source

[config/media-firmware.json](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/config/media-firmware.json) defines the download:

| Field | Value |
| --- | --- |
| Repository | `BPI-SINOVOIP/BPI-M4-bsp`. |
| Commit | `25f5b88ec4ba34029f964693dc34028b26e6c67c`. |
| File | `rtk-pack/rtk/bpi-m4/configs/default/linux/bluecore.audio`. |
| Size | 4,319,769 bytes. |
| SHA256 | `774832da0a18c1ba837ff41926502fb8444e83397562c7170c71435416aff4df`. |

The RPM and SRPM contain the downloader and metadata only.
Vendor firmware redistribution terms are not established by the pinned BSP.
The downloader retrieves the file directly from the vendor over HTTPS.

## Install and select Media

Run commands manually in the board root terminal:

```sh
dnf upgrade bpi-m4-sd-boot
dnf install bpi-m4-media bpi-m4-media-firmware bpi-m4-media-support drm-utils
bpi-m4-fetch-media-firmware
bpi-m4-mode media
bpi-m4-bootctl verify
```

The downloader checks size and SHA256 before installing the file.
A failed download keeps any installed firmware unchanged.
It does not start firmware or change the boot mode.
Removing the downloader RPM does not remove the downloaded firmware.

Shut down Linux. Disconnect power for at least five seconds. Reconnect power.
Use the compatible SPI loader and Media kernel/DTB bundle.

## Start HDMI

```sh
bpi-m4-hdmi-start
```

The helper checks the secure Media handoff and starts the driver explicitly.
Linux checks firmware identity, reserved memory, and inactive RPC state.
It then prepares the rings and releases ACPU.
The helper waits for the DRM device.

After failed or uncertain startup, physically power-cycle before another attempt.
Do not unload and restart the independent processor in the same boot.
Server does not load this firmware. Display and audio behavior must be checked
on the target board after related changes.
