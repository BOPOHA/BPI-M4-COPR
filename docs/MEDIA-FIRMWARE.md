# Vendor Media firmware

The Media profile uses `bluecore.audio` on the RTD1395 audio CPU (ACPU).
That firmware provides display RPC and HDMI support.
Linux hardware video decoding is not implemented.

## Source

[config/media-firmware.json](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/config/media-firmware.json)
pins the vendor repository, commit, file path, size, and SHA256.
The RPM and SRPM contain the downloader and metadata only.
Vendor firmware redistribution terms are not established by the pinned BSP.
The downloader retrieves the file directly from the vendor over HTTPS.

## Install and select Media

Run commands manually in the board root terminal:

```sh
dnf upgrade bpi-m4-sd-boot
dnf install bpi-m4-media bpi-m4-media-firmware bpi-m4-media-support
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
