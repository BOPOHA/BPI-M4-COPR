# Original BPI-M4 boot NOR / MTD

The RTD1395 SFC implementation targets Linux 7.3.5 and both normal Server and
Media COPR kernel RPMs, starting with r14. Hardware qualification is pending.
The existing Media r13 board has no `/proc/mtd` or `/dev/mtd*`; its SD root,
RW eMMC mount and networking work. No SPI erase or write was performed for
this implementation. Enumeration and matching reads alone cannot establish
safe bootloader installation or rollback.

## Pinned BSP audit

Reference: [BPI-SINOVOIP/BPI-M4-bsp at 25f5b88](https://github.com/BPI-SINOVOIP/BPI-M4-bsp/tree/25f5b88ec4ba34029f964693dc34028b26e6c67c).
Audited files and their SHA256 receipts are recorded in
[provenance.json](../src/linux/spi-nor/provenance.json): Linux `rtk_sfc.c`,
`rtk_sfc.h`, RTD139x/board DT and U-Boot `cmd_rtkspi.c`. The implementation is
local GPL-2.0-only code; the legacy driver is not imported.

| Item | Audited behavior and implementation |
| --- | --- |
| Boot controller | SB2 SFC registers `0x9801a800` through `0x9801a828`; NOR aperture starts at `0x88100000`. |
| Header SPI | Separate DW SPI at `0x9801bd00`, with GSPI clock/reset and header pinmux. Enabling it does not expose the boot NOR. |
| Legacy discovery | Linux creates its own `RtkSFC` platform device and uses hardcoded resources; there is no SFC DT node to enable. |
| Initialization | Preserve boot clock/reset handoff. Set SCK `0x13`, latch `1`, CE `0x00090101`, and only bit 0 of SYS_MUXPAD5 (`0x9801a914`). Preserve other mux bits. |
| Synchronization | Memory barriers and SB2 write to `0x9801a020`, as in the BSP. No shared MD DMA or wrapper initialization. |
| Commands | Changing opcode/CTL prepares the transaction; the NOR window access starts it. CTL bit 4 enables data, bit 3 address, low bits count dummy bytes. |
| Identity | One 32-bit RDID access returns the three JEDEC bytes; separate accesses restart RDID. Only `ef4018` is accepted; unused core ID-buffer bytes are padded with `ff`. |
| Protection | BSP writes status register zero during attach/write, clearing chip protection. This implementation rejects status/protection, OTP, QE and address-mode writes. SPI-NOR SWP_KEEP prevents automatic unlock. |
| Completion | BSP has unbounded busy/DMA loops and auto-WREN/auto-poll modes. Hardware auto bits remain off (`EN_WR=6`, `WAIT_WR=5`); software polls WIP with deadlines. |
| Programming | Audited PIO byte-program path, one byte per positive short write. SPI-NOR advances the buffer and sends WREN for every chunk; no page wrap or DMA dependency. |
| Erasing | Addressed 4 KiB `20`, 32 KiB `52` and 64 KiB `d8` commands; core selects detected erase types. Whole-chip requests use sectors, never chip-erase. |

The board DT provides register and 16 MiB aperture resources plus the SB2
syscon. Upstream `/soc@0` ranges did not translate the NOR address; the board
adds that identity range while retaining ROM and rbus translations. Existing
SD/eMMC, networking and Media nodes are unchanged.

## Linux interface and safeguards

`CONFIG_MTD`, `CONFIG_MTD_PARTITIONED_MASTER`, SPI master/memory and SPI-NOR
are enabled. `CONFIG_MTD_SPI_NOR_RTD1395_SFC=m` provides the actual controller.
MTD character support follows CONFIG_MTD; MTD block support stays disabled.
Both profiles build and package `rtd1395-sfc.ko` with the corresponding DTB.

The observed bootloader ID `00ef4018` means Winbond's `ef 40 18` W25Q128 family.
The driver reads it independently, lets current SPI-NOR identify the part and
parse SFDP, and rejects any scanned capacity other than 16,777,216 bytes,
three-byte addressing or minimum erase size other than 4,096 bytes. SFDP may
identify a more specific variant; the ID alone does not distinguish every
W25Q128 revision. It publishes one complete NOR master named
`bpi-m4-boot-nor`, without automatic partition parsing. Expected geometry is
16 MiB, 4 KiB minimum erase, writesize 1; actual hardware output must confirm it.

Find the character node by `/proc/mtd` and `/sys/class/mtd`, then verify its
controller, size, type and device numbers. **Never assume `/dev/mtd0`.**
Neither `/dev/mtdblock*` nor `/dev/mmcblk*` is an installer target. No permission
rules, device modes or ownership are relaxed. The controller's read-only
`jedec_id` sysfs attribute reports the ID captured during probe.

Callbacks check protocol, opcode, bounds and erase alignment before starting
transactions. Per-controller locking serializes commands. WEL must latch;
programming must read back correctly and erased sectors must be entirely
blank before success is returned. Program timeout is 1 s, erase timeout 10 s,
and initial ready timeout 1 s. A busy timeout or failed SB2 synchronization
disables subsequent I/O until controller reinitialization. Protected or
ignored operations return errors. Chip unlocking is deliberately unsupported;
the user must inspect protection before any later flashing qualification.
MMIO bus faults cannot be made recoverable by software deadlines.

Byte programming favors the audited path over throughput; a complete chip
rewrite can take hours. Suspend/resume, alternate chips, four-byte addressing,
quad modes and concurrent external flash access are not qualified.

## Manual read-only hardware qualification

The user performs privileged operations from the board administrator terminal.
Agents never run sudo, authenticate, erase or program the SPI flash.

After native builds pass, install the exact Media kernel/devel RPM versions
from COPR with weak dependencies disabled and installonly_limit=0, verify RPM
files, and use `bpi-m4-bootctl set-default RELEASE` followed by `status` before
rebooting manually. Retain the working r13 and r8 recovery bundles and SD card.
The build report will supply exact NEVRA and release commands; do not infer
versions from this pending document.

Stage [bpi-m4-nor-capture](../scripts/bpi-m4-nor-capture) on the board and run
it manually after booting the candidate:

```sh
bash /var/tmp/bpi-m4-nor-capture /var/tmp/bpi-m4-nor-user-r14
```

That directory must be new. The helper checks the whole-chip character node,
controller driver and measured JEDEC ID/geometry, takes an advisory NOR lock,
and reads the complete chip twice. It requires exactly 16,777,216 bytes in
each capture and matching SHA256 hashes. All device opens are read-only.
It records `/proc/mtd`, sysfs mapping/geometry, permissions, kernel/boot ID,
CPU availability and SD/eMMC mounts. The captures stay private (directory
0700, files 0600), outside source checkouts. A separate 0644 report contains
metadata/hashes only and can be retrieved over unprivileged SSH. Keep both
complete captures privately; never commit or publish them.

Coordinate the measured `/dev/mtdN`, full size and minimum erase geometry with
[the SPI installer guide](../../BPI-M4-SPI/docs/SPI-INSTALL.md). Its static
`spi-mtd capture` helper already accepts whole NOR character devices and
4–64 KiB erase geometry; it does not provide this controller driver.

## Validation and outstanding work

The actual PIO callbacks pass a userspace MMIO fault harness covering JEDEC
and SFDP reads, unaligned/end-of-chip reads, overflow bounds, byte/page-edge
programming, erase alignment and sizes, protection/ignored commands,
readback/blank checks, bus errors, busy timeouts, locking and jiffies wrap.
This validates software behavior against the model, not the physical bus.

Local validation passed the clock guard and 23 of 24 regressions. The existing
RPM-hook test fails creating a temporary RPM transaction lock even outside
filesystem restrictions; its native COPR result is required. The SFC Kbuild
patch applies to Linux 7.3.5 with zero fuzz, helper Bash syntax and whitespace
checks pass.

Native regression and Server/Media kernel/devel builds, board enumeration,
two complete captures and preservation of boot/SD/eMMC/network/Media behavior
remain pending in this revision. Build checks require the SFC module, correct
DT resources and aperture translation, resolved configuration, module ABI,
profile DTB and matching devel external-module compilation.

Later hardware qualification requires a user-selected recoverable erase span,
protected-range/error tests, erase blank checks, page/boundary writes and full
readback, installer failure/rollback tests and a UART-observed bootloader cold
boot. Keep stable power, UART and a proven recovery method. No automatic SPI
write test is included, and this driver is not yet a qualified flashing path.
