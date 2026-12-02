# BPI-M4-COPR

RPM sources and COPR build configuration for the Banana Pi BPI-M4 / RTD1395.
Packages target Fedora 45 aarch64 and the BOPOHA Linux 7.x SD boot path.

HDMI display, USB mouse input, and HDMI audio work on the 2 GiB DDR4 board.
Desktop rendering and video decoding use the CPU.

| Repository | Product |
| --- | --- |
| [COPR](https://github.com/BOPOHA/BPI-M4-COPR) | Kernel, initramfs, board support, and optional Media packages. |
| [IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE) | Fedora SD image from published RPMs. |
| [SPI](https://github.com/BOPOHA/BPI-M4-SPI) | SPI firmware and programming instructions. |
| [SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools) | Static SPI updater. |
| [SPI-recovery](https://github.com/BOPOHA/BPI-M4-SPI-recovery) | USB SPI recovery tool for the host computer. |
| [binaries](https://github.com/BOPOHA/BPI-M4-binaries) | Vendor recovery inputs and source records. |

## Supported configuration

- Board: Banana Pi BPI-M4 / RTD1395 with 2 GiB DDR4.
- OS: Fedora 45 aarch64, Server or Media profile.
- Boot: compatible BOPOHA SPI and the IMAGE SD layout.
- Update path: versioned kernel bundles with a manual fallback.

## Install

Run commands manually in the board root terminal:

```sh
dnf copr enable vorona/bpi-m4
dnf install bpi-m4-kernel bpi-m4-sd-boot bpi-m4-board-support
```

Use a compatible BOPOHA SPI and extlinux SD layout.
The [IMAGE repository](https://github.com/BOPOHA/BPI-M4-IMAGE) prepares that layout.
RPM installation does not program SPI.

## Packages

| Package | Purpose |
| --- | --- |
| `bpi-m4-kernel` | Server kernel, DTB, and modules. |
| `bpi-m4-kernel-media` | Media kernel with reserved firmware memory. |
| `bpi-m4-sd-boot` | Generic initramfs and `bpi-m4-bootctl`. |
| `bpi-m4-board-support` | Board configuration and support files. |
| `bpi-m4-media-support` | HDMI firmware and audio startup service. |
| `bpi-m4-media` | Media kernel bundle and boot mode selection. |
| `bpi-m4-meta-xfce` | Optional Xfce Wayland desktop, audio, and browser dependencies. |
| `bpi-m4-media-driver` | ACPU module update for the exact Media kernel ABI. |
| `bpi-m4-media-firmware` | Verified vendor firmware downloader. |
| `bpi-m4-native-codecs` | Private software decoder library and player. |
| `bpi-m4-module-checks` | Native external-module build check. |
| `bpi-m4-build-checks` | Automated package and controller checks. |

Native kernel builds also provide development RPMs for the exact kernel ABI.

## Build

Use an authenticated `copr-cli`, Git, Make, and `jq`:

```sh
make configure
make build PACKAGE=bpi-m4-kernel
make build PACKAGE=bpi-m4-kernel-media
make checks
```

Commit and push before requesting a build.
COPR pulls Git `main`, creates an SRPM in its source worker, and builds in
`fedora-45-aarch64`. Do not build or upload a local SRPM.
See [build and release maintenance](docs/BUILD.md).

## Use and support

See [support status](docs/ROADMAP.md) for tested functions and open work.

- [First boot and SD expansion](docs/FIRST-BOOT.md).
- [Kernel updates and fallback selection](docs/KERNEL-UPDATES.md).
- [Server and Media selection](docs/MODES.md).
- [Vendor Media firmware](docs/MEDIA-FIRMWARE.md).
- [HDMI desktop and audio](docs/DESKTOP.md).
- [Software video decoding](docs/MEDIA-CODECS.md).
- [External modules](docs/KERNEL-DEVEL.md).
- [eMMC policy](docs/EMMC.md).
- [Boot NOR interface](docs/SPI-NOR.md).
- [Boot contract](docs/BOOT-CONTRACT.md).

## Upgrade and rollback

- [Kernel updates](docs/KERNEL-UPDATES.md) keep the previous versioned bundle.
  Select it from the extlinux menu if a new kernel fails.
- Return to the Server profile with `bpi-m4-mode server`.
- Remove the optional desktop with `dnf remove bpi-m4-meta-xfce`.
  This does not remove the Media kernel or firmware.

Report faults through [GitHub Issues](https://github.com/BOPOHA/BPI-M4-COPR/issues).
Include the running kernel, package versions, selected mode, device mapping,
and error messages. Run `make test` before you submit a code change.
Do not publish private chip captures or storage identities.

`make clean` removes `cache/`, `work/`, `out/`, `.pytest_cache`, and Python
bytecode.
Keep personal files outside generated directories.
See [license scope](LICENSE.md) and [source provenance](docs/PROVENANCE.md).
