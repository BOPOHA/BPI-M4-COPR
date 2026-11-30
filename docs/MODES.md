# Server and Media selection

Server and Media share the SD root filesystem, accounts, and application data.
They use different kernel and DTB bundles.

| Mode | Kernel | Memory policy |
| --- | --- | --- |
| Server | `bpi-m4-kernel` | No Media firmware reservations. |
| Media | `bpi-m4-kernel-media` | Reserved memory for ACPU firmware and display. |

## Select Media

Run commands manually in the board root terminal:

```sh
dnf upgrade bpi-m4-sd-boot
dnf install bpi-m4-media
bpi-m4-mode media
bpi-m4-mode status
bpi-m4-bootctl verify
```

`bpi-m4-media` installs the Media kernel bundle.
It does not download firmware or install a player.
Mode selection changes the persistent extlinux default. It does not reboot.

Media requires `bananapi,spi-media-handoff = "v1"` from the matching SPI loader.
The selected kernel and DTB must contain the matching reserved-memory layout.

## Select Server

```sh
bpi-m4-mode server
bpi-m4-mode status
bpi-m4-bootctl verify
```

Keep at least one working Server bundle.
After Media firmware activation, shut down, disconnect power, wait five seconds,
and reconnect power. Use the same procedure after uncertain firmware startup.

See [firmware installation](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MEDIA-FIRMWARE.md) and [kernel updates](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/KERNEL-UPDATES.md).
