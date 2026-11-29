# Native build validation

The following COPR Git pull builds passed on fedora-45-aarch64:

| Package | COPR build |
| --- | --- |
| Regression checks | 11401218 |
| SD boot | 11401220 |
| Server kernel/devel | 11400871 |
| Media kernel/devel | 11400872 |
| Native codecs | 11401221 |
| Board support | 11401219 |
| Exact r7 devel external-module check | 11400987 |
| Explicit firmware downloader (no vendor blob) | 11405703 |
| Minimal Media metapackage and board support | 11405746 |
| Kernel-only Media selection / SD boot | 11405747 |
| r8 Server kernel/devel, full-card SD option | 11406237 |
| r8 Media kernel/devel, full-card SD option | 11406239 |
| r8 native regression checks (21 tests) | 11406240 |
| r9 Server kernel/devel, SD expansion defaults | 11406373 |
| r9 Media kernel/devel, SD expansion defaults | 11406375 |
| r9 native regression checks (21 tests) | 11406382 |

The suite passed 20 Python regressions and the compiled eMMC clock guard.
Both kernels passed ABI, DTB and native module smoke checks. The signed Server
devel pin was verified and the external-module check passed with matching
vermagic and the internal MMC header, without ARCH/CROSS/LOCALVERSION overrides.
See [validation.json](validation.json) for exact public API states and pins.

Only COPR Git pull is supported. Local upload/Mock builders and unversioned
kernel builds are retired. The firmware downloader is published; redistribution rights for the vendor blob
and HDMI/audio hardware qualification remain unresolved. The downloader passed six focused tests and fetched the pinned vendor bytes.
The updated local suite passed 20/21 tests; the existing kernel RPM-hook test
failed to create its temporary RPM transaction lock (Permission denied).
The eMMC clock guard passed. No laptop kernel build or hardware write was performed.
[Historical kernel lifecycle evidence](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-cpu-flash-2026-11-26.md)
and [eMMC clock investigation](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/emmc-clock-2026-11-27.md)
remain in the frozen fc repository.

The minimal Media RPM requires only bpi-m4-kernel-mode(media). Nine boot-update
tests passed with player/firmware requirements removed from mode selection.
Both updated RPMs are present in repository metadata. A kernel-only
Server-to-Media reboot passed on the board; HDMI activation still needs an
explicit firmware download.
See [MODES.md](MODES.md) for the observed RAM, CPU, root, network and handoff
checks. Reboot after ACPU activation remains unqualified.

The r8 full-card SD write change passed 129 actual-driver C harness executions.
COPR build 11406240 passed all 21 regressions, including the RPM hook test that
fails locally on its temporary transaction lock. Both r8 kernels passed native
compilation, DTB/ABI checks and matching devel external-module smoke checks.

On 2026-11-29, the operator upgraded Media to
`7.3.5-bpi_m4_fc_p14_media.r8.047e87301fb7`, rebooted and enabled the two test
options `bpi_m4_sd_cmd18.full_card_write=1 bdev_allow_write_mounted=1`.
Partition growth passed online, preserving start sector 2048 and expanding from
2095104 to 61140992 sectors. After enabling the mounted-write option, ext4 grew
online to 7642624 4 KiB blocks. `df -h /` reported 29G total, 501M used and 27G
available. Root stayed mounted read/write during each operation. A reboot between steps
applied the r8 mounted-write override; partition-size refresh itself needed no
reboot. A read-only SSH check confirmed the grown root and zero ext4 errors.

The initial `resize2fs` attempt returned EBUSY before resizing because the
kernel disabled mounted-device write opens. The boot override fixed it.

Kernel r9 makes both settings defaults. The base and required configuration
set `CONFIG_BLK_DEV_WRITE_MOUNTED=y`, and the SD driver initializes
`full_card_write=true`. Five additional actual-driver scenarios verify the
source's default initialization, for 134 harness executions total. Both native r9
kernel builds and their matching devel module checks passed. Build 11406382
passed all 21 regressions and the eMMC clock guard. Server
`7.3.5-9.d081cfd88630.bpi_m4.fc45` and Media
`7.3.5-9.d0f2b348dea1.bpi_m4.fc45`, with matching devel RPMs, are published
and present in COPR repository metadata. Hardware verification of the defaults
without explicit boot options remains pending; the measured expansion used r8.

Both r10 eMMC kernel builds (11406490/11406491) and their matching devel checks
passed. Regression build 11406489 passed all 22 tests and the clock guard.
Media r10 booted from SD and passed default-RO write rejection plus repeated
first/last 16 MiB direct reads. Its first scratch CMD24 transferred 512/512
bytes but lacked wrapper DMA_DONE; the driver returned EIO and froze the host.
SD remained RW, and physical reset was requested before further eMMC tests.
The r11 candidate uses write byte count/FIFO completion followed by CMD13
programming readiness, adds explicit full-user-area opt-in, and passes 104
actual-driver harness executions. R11 regression build 11406594 passed all
22 native tests and the clock guard; Server/Media builds 11406595/11406596
passed kernel/module, DTB/profile and matching devel package checks. Both
ARM64 kernel/devel pairs are published in COPR metadata. Media r11 installed
on SD and passed RPM and boot-bundle verification before the default-RO tests. R8 recovery remains installed. After an owner-confirmed
power cycle, r11 default-RO rejection and repeated first/last reads passed.
Scratch one-, two-, eight-block and 16 MiB random writes passed direct readback
at 0.51 MB/s write and 2.2 MB/s read. The scratch hash persisted after
shutdown/operator restart. Full-area MBR creation passed, but ext4 metadata
writes returned EIO without a driver DMA-fault/frozen-host report; SD stayed RW.
R12 handles the advisory MMC metadata flag and passes 120 local driver
scenarios. Its native builds 11406844/11406845/11406846 and all 22 regressions
passed. Installed r12 passed default-RO checks, but ext4 initialization failed:
the first rejection was CMD35 from erase-backed zeroing, after which core
recovery cleared write qualification. R13 suppresses unsupported erase/trim/
zeroing queue capabilities and passes the actual-driver and new actual-core
capability tests locally. Native r13 Server/Media builds 11406913/11406914
passed module ABI, DTB/profile
and matching devel checks; all four ARM64 RPMs are in COPR metadata. Installed
Media r13 passed default-RO rejection/repeated reads and reports zero discard
and write-zeroes limits. MBR/ext4 creation, 32 MiB direct random write/readback,
two RW mounts, fsync, create/delete and clean fsck passed. `/mnt/emmc` is deployed
by distinct UUID and mounted automatically RW after reboot. The same random
hash persisted across two further direct-read/RW-mount cycles; fsck passed and
shutdown/boot logs contain no eMMC faults. SD root remains RW and r8 recovery is
retained. After clean poweroff and operator restart, boot
`138b0076-d6e4-4105-89f2-f6e350ba5be9` automatically mounted eMMC RW. Cold
32 MiB direct persistence reads, two RW mounts/create-delete cycles, clean fsck
and a fresh 64 KiB normal-user direct write/readback passed. Poweroff and boot
logs contain no eMMC faults; volatile cache remains disabled. Native r13
regression build 11406912 passed all 23 tests and the clock guard. Local Python checks pass
22/23; the existing host RPM-lock failure remains, while its native
counterpart passed. See
[EMMC-RW.md](EMMC-RW.md) for evidence and qualification status.


## RTD1395 boot NOR / MTD r14

Source `6a13cd4` adds the original BPI-M4 boot SFC through current SPI-NOR,
with whole-chip character MTD, preserved chip protection, bounded PIO
completion and the separate NOR DT aperture translation. Native regressions
11407232 passed all 24 tests and the eMMC clock guard. Server/Media kernel/devel
11407233/11407234 passed resolved configuration, SFC compilation/module ABI,
DTB/profile/aperture checks and matching devel external-module compilation.
Both exact r14 kernel/devel pairs are published in COPR.

Local checks pass 23/24 tests and the clock guard; the existing RPM-hook test
fails its temporary RPM transaction lock even outside filesystem restrictions,
while its native counterpart passes. No local kernel build was performed.
The user installed/verified Media r14 and rebooted. Boot
`40369e03-1439-4269-9e08-522564123b6c` exposed `/dev/mtd0`, whole-chip
`bpi-m4-boot-nor`, JEDEC `ef4018`, 16,777,216 bytes, 4,096-byte erase and
writesize 1. Two complete captures matched SHA256
`f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651`.
Normal 0600 root:root permissions were preserved. Complete images remain private.

The first boot's eMMC mount missed its existing five-second UUID device wait.
The user raised only that fstab timeout to 30 seconds, mounted eMMC RW and
rebooted. Boot `896b5c56-8ea9-4cb3-bd6e-cbdee6a66afb` automatically mounted
eMMC RW and retained NOR enumeration, SD root RW, CPUs 0-3 and Ethernet/SSH.
Media profile/reserved regions are present; HDMI/audio playback was not retested.
No SPI erase/program or privileged agent operation was performed. Erase/write,
rollback and bootloader cold boot remain unqualified. See [SPI-NOR.md](SPI-NOR.md)
for the pinned BSP audit, actual mapping/geometry and remaining tests.
