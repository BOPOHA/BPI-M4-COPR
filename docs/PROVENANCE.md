# Source provenance and licenses

New code is GPL-2.0-or-later unless a file states otherwise.
Keep imported copyright, license notices, authorship, and sign-offs.
See [LICENSE.md](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/LICENSE.md), `licenses/GPL-2.0.txt`, and `licenses/Linux-COPYING`.
Upstream sources and Fedora RPMs retain their own licenses.

## Board sources

| Path | Source and notice |
| --- | --- |
| `src/linux/mmc` | Local GPL-2.0-only SD driver; pinned BPI-SINOVOIP protocol reference. |
| `src/linux/spi-nor` | Local GPL-2.0-only SFC driver; reference hashes in `provenance.json`. |
| `src/linux/ethernet` | GPL-2.0-or-later r8169-derived port; contributor notices retained. |
| `src/linux/peripherals` | Adapted clock, interrupt, eMMC, USB, and ACPU sources. |
| `patches/linux/10-secondary-cpus.patch` | RTD1395 CPU entry adaptation. |
| `patches/linux/20-sb2-barriers.patch` | JalenLin and Igor Pecovnik barrier changes. |
| `patches/linux/30-watchdog-restart.patch` | Upstream RTD129x watchdog protocol extension. |
| `src/linux/media/acpu-start.h` | GPL-2.0-or-later MIPS entry and exception code, adapted from the sources in `startup-provenance.json`. |
| `src/linux/media/firmware-display.patch` | Adaptations to the attributed ACPU driver. |

Retained import revisions, hashes, and vendor notices are stored beside the sources.
`import-sha256.json` verifies the imports during source preparation.
Both USB reference patches are required build inputs.
Automated controller harnesses are maintained in `tests/`.

The Media startup code keeps the vendor entry at `0xa0002000`.
MD installs the entry jump. A MIPS program in reserved firmware RAM copies
and checks the low DDR instructions before Linux permits firmware entry.
Startup enables CRT clock bit 4 at offset `0x10` after the secure handoff.
The reference files and hashes are in `src/linux/media/startup-provenance.json`.

## Release inputs

Linux sources and signatures are pinned in `inputs.kernel.lock.json`.
Initramfs RPMs and codec inputs have separate locks.
The module check uses a pinned signing key to select the current published
development RPM. Its source RPM records the exact package, hash, and ABI.
Keep the trust anchors and signature checks when updating them.
The private FFmpeg decoder is LGPL-2.1-or-later.
See [codec maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MEDIA-CODECS.md) and [vendor firmware](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MEDIA-FIRMWARE.md).
