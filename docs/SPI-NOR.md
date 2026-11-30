# Original BPI-M4 boot NOR / MTD

The RTD1395 SFC implementation targets Linux 7.3.5 and both normal Server and
Media COPR kernel RPMs, starting with r14. Native builds, read-only NOR captures
and one user-performed Linux firmware update with complete target readback
passed. The board exposes a complete 16 MiB Winbond NOR character device with
4 KiB erase geometry. UART-observed cold boot into Media r14 and two complete
post-boot target captures also passed. Physical fault handling and rollback
remain pending. The pre-deployment r13 board had no MTD.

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
`bpi-m4-boot-nor`, without automatic partition parsing. Hardware confirmed
16 MiB, 4 KiB minimum erase and writesize 1; see the measured evidence below.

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

Both exact r14 kernel/devel pairs are published in COPR. For the board's
existing Media profile, run these commands manually in its administrator
terminal. Retain the working r13 and r8 recovery bundles and SD card.

```sh
dnf -y --refresh --setopt=install_weak_deps=False --setopt=installonly_limit=0 install \
  bpi-m4-kernel-media-7.3.5-14.55a3836da892.bpi_m4.fc45.aarch64 \
  bpi-m4-kernel-media-devel-7.3.5-14.55a3836da892.bpi_m4.fc45.aarch64
rpm -V bpi-m4-kernel-media-7.3.5-14.55a3836da892.bpi_m4.fc45.aarch64 \
  bpi-m4-kernel-media-devel-7.3.5-14.55a3836da892.bpi_m4.fc45.aarch64
bpi-m4-bootctl set-default 7.3.5-bpi_m4_fc_p14_media.r14.55a3836da892
bpi-m4-bootctl status
systemctl reboot
```

The Server pair is `bpi-m4-kernel` / `bpi-m4-kernel-devel`, version
`7.3.5-14.80bb4eeca964.bpi_m4.fc45.aarch64`, with boot release
`7.3.5-bpi_m4_fc_p10.r14.80bb4eeca964`. Installing r13 does not add SFC;
installation also preserves selection until set-default is run.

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

The measured mapping and geometry are coordinated with
[the SPI installer guide](https://github.com/BOPOHA/BPI-M4-SPI-tools/blob/main/docs/SPI-INSTALL.md). The current
installer uses native distribution `mtd-utils` (`mtd_debug`, `flashcp -p`) and
accepts whole NOR character devices with 4–64 KiB erase geometry. Those
userspace tools do not provide this controller driver.

## Validation and outstanding work

The actual PIO callbacks pass a userspace MMIO fault harness covering JEDEC
and SFDP reads, unaligned/end-of-chip reads, overflow bounds, byte/page-edge
programming, erase alignment and sizes, protection/ignored commands,
readback/blank checks, bus errors, busy timeouts, locking and jiffies wrap.
This validates software behavior against the model, not the physical bus.

Local validation passed the clock guard and 23 of 24 regressions. The existing
RPM-hook test fails creating a temporary RPM transaction lock even outside
filesystem restrictions; its native COPR counterpart passed. The SFC Kbuild
patch applies to Linux 7.3.5 with zero fuzz, helper Bash syntax and whitespace
checks pass.

Native COPR regression build 11407232 passed all 24 tests and the clock guard,
including the RPM install/erase hook and SFC harness. Server/Media kernel/devel
builds 11407233/11407234 passed native compilation, the SFC module check,
resolved configuration, module ABI, profile DTB, NOR resources/aperture
translation and matching devel external-module compilation. The SFC compiled
without compiler diagnostics in both profiles. Both exact kernel/devel pairs
are published in repository metadata. No local kernel build was performed.

The user installed and verified Media r14 and its matching devel RPM, selected
the versioned bundle and rebooted manually. Read-only enumeration and two full
captures passed on boot `40369e03-1439-4269-9e08-522564123b6c`. No SPI
erase/program occurred during that read-only qualification. The later manual
firmware update is recorded separately below; agents ran no privileged commands.

## Read-only hardware evidence

Measured kernel: `7.3.5-bpi_m4_fc_p14_media.r14.55a3836da892`.
The [metadata-only report](hardware/spi-nor-r14-read-only-2026-11-30.txt) records:

```text
dev:    size   erasesize  name
mtd0: 01000000 00001000 "bpi-m4-boot-nor"
```

| Field | Measured value |
| --- | --- |
| Character device on this boot | `/dev/mtd0`, major/minor `90:0` |
| Read-only companion | `/dev/mtd0ro`, major/minor `90:1` |
| Driver/controller | `rtd1395-sfc`, `9801a800.flash-controller` |
| JEDEC / family | `ef4018`, Winbond W25Q128 |
| Type / size | NOR / 16,777,216 bytes |
| Erase / writesize | 4,096 / 1 byte |
| Flags / permissions | `0xc00` / `0600`, root:root |

Sysfs mapping:
`/sys/devices/platform/soc@0/9801a800.flash-controller/mtd/mtd0`.
The captured JEDEC attribute is on the controller, at
`/sys/bus/platform/devices/9801a800.flash-controller/jedec_id`.
This observed mtd number must still be discovered on each installation;
`/dev/mtdblock*` and `/dev/mmcblk*` are never SPI installer targets.

The user ran the capture helper manually. Each image contains exactly
16,777,216 bytes; both SHA256 hashes are:

```text
f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651
```

The reads took 22.1623 and 22.0502 seconds, approximately 757–761 kB/s.
Complete captures remain private under `/var/tmp/bpi-m4-nor-user-r14`, with
0700 directory and 0600 files. The retrieved report contains metadata/hashes
only. Probe logs independently confirm the JEDEC ID, size and erase geometry.
SD root remained `/dev/mmcblk0p1` ext4 RW, CPUs `0-3`, and Ethernet/SSH worked.
Media DT profile and reserved regions are present; HDMI/audio playback was
not retested by this NOR qualification.

The first r14 boot missed `/mnt/emmc` because its existing five-second UUID
device wait expired, causing fsck/mount dependency failures. The eMMC itself
enumerated with the expected CID/capacity, RO=0 and the existing write policy;
the selected boot-log extract had no eMMC I/O error. The user changed only
that fstab device wait to 30 seconds, successfully mounted eMMC RW and rebooted.
Boot `896b5c56-8ea9-4cb3-bd6e-cbdee6a66afb` automatically mounted
`/dev/mmcblk1p1` ext4 RW at `/mnt/emmc`; NOR enumeration, SD root, CPUs and
Ethernet/SSH also passed again. This is a board fstab timing fix; no kernel
source or RPM change was needed. The existing 32 MiB `/mnt/emmc/persist.bin`
also matched the r13 persistence hash on an unprivileged read:
`40ce8343f3029c6d194dde9dfc54e65a138485fbb697634bfe863c1148071702`.

## Manual Linux firmware update

On 2026-11-30 the user installed and verified firmware RPM
`bpi-m4-spi-2027.01~rc3-8.git93a920c2ec8f.fc45.aarch64` (COPR 11408134) and tools
RPM `bpi-m4-spi-tools-1.0-5.gita613001a66b3.fc45.aarch64` (COPR 11408141).
Fresh matching complete captures produced a private 2 GiB stage. Exact original
and target images were verified on another device, and the user confirmed UART
availability and verified the existing private recovery bundle before writing.

The user ran the guarded manual apply script on Media r14 boot
`896b5c56-8ea9-4cb3-bd6e-cbdee6a66afb`. Its two complete preflight reads matched
the original, then `flashcp -p -v` updated 72 differing 4 KiB blocks. The bounding
erase span was offset 196,608, length 315,392 bytes (`0x30000` through `0x7d000`,
77 blocks); the actual 72 changed blocks total 294,912 bytes. The complete
16,777,216-byte readback matched the target byte for byte. Apply and logging
both returned zero, from 02:12:37Z to 02:17:02Z (4 minutes 25 seconds).

| Complete image | SHA256 |
| --- | --- |
| Original | `f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651` |
| Target | `4a1b373eba4051767e9446e6494814bbbd558bcaa5aeb3012f1386fd5fb51dc8` |

The [metadata-only apply record](hardware/spi-nor-r14-linux-update-2026-11-30.txt)
contains no flash contents. Immediately after apply, unprivileged inspection
confirmed four CPUs, SD root and eMMC RW, Ethernet/SSH, unchanged root:root 0600
MTD permissions, and the unchanged eMMC persistence hash recorded above. No
reboot was performed by the update.

The user then performed the requested power cycle with UART connected. The
UART banner identifies `BOPOHA/BPI-M4-SPI 93a920c2ec8f (COPR vorona/bpi-m4)`,
reports 2 GiB DRAM, and shows extlinux loading the selected Media r14 kernel
and initramfs from SD. The manual read-only check on new boot
`50524310-4a79-4c65-aaa6-961d768657e2` captured the entire chip twice in
21.2762 and 22.7023 seconds. Both 16,777,216-byte captures matched the target
SHA256 above. NOR geometry, sysfs mapping and root:root 0600 permissions were
unchanged. SD root and eMMC mounted RW automatically; the existing eMMC
persistence file matched its original hash. Ethernet/SSH and four CPUs passed,
and the selected/running profile remained Media r14. The selected boot-log
report independently shows all CPUs entering at EL2, retained Media memory
reservations, SFC identity/geometry and an eMMC RW mount without storage I/O
errors. Wi-Fi/Bluetooth firmware files are missing on this image; those paths
and HDMI/audio playback were not qualified by this test.

This demonstrates one successful physical erase/program/readback path on the
development board. Protected-range/error tests, explicit erase/page-boundary
qualification, physical timeout/error behavior, installer failure and original
restoration, Server cold boot with this loader, 1 GiB hardware and recovery
qualification remain pending. Keep stable power,
UART and a proven recovery method. No automatic SPI write test is included;
this result does not establish safe flashing or rollback for other failures.
