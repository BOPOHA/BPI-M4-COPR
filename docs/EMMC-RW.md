# Writable eMMC and an internal-eMMC OS root

Status: RW eMMC block storage deployed and verified after cold restart,
2026-11-29.
Media r13 boots from the preserved SD root and automatically mounts the eMMC
ext4 filesystem RW at `/mnt/emmc`. Default-RO rejection, scratch writes and
scratch cold persistence, full-area MBR/ext4 creation, 32 MiB direct readback,
repeated RW mounts, fsync, create/delete, clean fsck and reboot persistence
passed, including filesystem persistence after clean poweroff and operator
restart. All 23 native regressions and both kernel/devel profiles passed.
Booting an OS from eMMC is separate future work.
Start here with a fresh context. This plan belongs to BPI-M4-COPR, which owns
the Linux driver, kernel RPMs and early root mounting. SPI installation and
rollback are a separate task in [BPI-M4-SPI](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/SPI-UPDATE.md).

## Current implementation

`patches/linux/60-emmc-bounded-write.patch` is registered as Patch71 for both
kernel profiles; Patch72, `61-emmc-write-completion.patch`, is the r11 follow-up.
They leave the authenticated import
unchanged and add CMD24/CMD25 transfers of up to one 4 KiB page. Writes copy
the scatterlist into the coherent bounce buffer before DMA publication;
completion waits for DTO, auto-stop when required, the exact byte count and
error-free CMD13 READY_FOR_DATA/TRAN. Reads also require DMA_DONE; writes require
an empty FIFO because the measured CMD24 did not assert the read-side wrapper
signal. Failed controller transfers
freeze subsequent I/O and retain DMA storage until physical reset.

The immutable module parameters are `write_enable`, `scratch_cid`,
`user_sectors`, `scratch_start`, `scratch_sectors` and `full_user_write`. All default to disabled
or unset. Write qualification requires an exact lower-case 32-digit CID, the
measured EXT_CSD capacity, a nonzero scratch interval within the user area,
512-byte sector addressing, the user partition and disabled volatile cache.
The card remains RO until EXT_CSD confirms those conditions. Every write
rechecks identity, capacity and range. Scratch mode excludes sector zero.
`full_user_write=1` permits the entire verified user area, including its MBR,
only when both scratch parameters are unset; this mode is qualified after
scratch writes and persistence pass.
Reinitialization clears write qualification; resume support is not qualified.
Module unload gates the controller clock, and immediate reload fails its
pre-clock identity check with `-22`. Activate a changed immutable policy by
rebooting through the firmware clock handoff rather than reloading the module.

A new `MMC_QUIRK_NO_MMC_CACHE` keeps the MMC core from enabling this host's
volatile cache. Cache enable/flush switches, partition switches, reliable-write
CMD23 flags, erase and permanent changes remain rejected. Bounded power-on,
short and long power-off notifications are accepted, with busy polling left
to the MMC core. R13 clean reboot logs contain no power-off notification errors;
filesystem data also passed persistence after clean poweroff/operator restart.

`tests/test_emmc_rw.py` compiles the actual patched functions with
`tests/emmc-rw-harness.c`. Its 120 scenarios cover both transfer directions,
single/multiple blocks, CMD23/STOP, SG validation, identity and capacity
mismatches, scratch boundaries, R1/CRC/DMA failures, programming state and
timeouts, stale callbacks and frozen-host reuse. Local validation passes the
clock guard and 22 of 23 Python tests. The existing RPM-hook test still reports
temporary transaction-lock `Permission denied`, including outside the sandbox.
R10 native builds 11406490/11406491 and regression build 11406489 passed; the
native RPM-hook regression also passed. Media r13 is installed and selected;
the r10 failure below is historical.

R11 source `73a79c8` is published. Regression build 11406594 passed all 22
tests and the clock guard. Native Server/Media builds 11406595/11406596
passed module ABI, DTB/profile and matching devel package external module
checks. Their kernel/devel pairs are published in COPR metadata: Server
`7.3.5-11.acc9f7b4fbed.bpi_m4.fc45`, Media
`7.3.5-11.a0e0c0fc5014.bpi_m4.fc45`. Media r11 installed from COPR without
removing any fallback. RPM verification and boot-bundle checks passed; packaged
config confirms modular eMMC, 4 KiB pages and mounted block writes enabled.
The r8 recovery bundle remains present. On the owner-confirmed cold boot, r11
ran with SD root RW and eMMC RO. Hardware results are recorded below.

R10 RO tests rejected a write and compared two direct reads of both the first
and last 16 MiB. Hashes matched the r8 baseline. After scratch opt-in and reboot,
the first 512-byte CMD24 at sector 32776 reached DTO and 512/512 transferred
bytes, but wrapper ISR was `0000000c` without DMA_DONE. The driver returned EIO,
froze the host and retained DMA storage; later block-layer recovery attempts
also failed closed. SD remained mounted RW. A physical power cycle was requested
before any further eMMC tests; this transfer has not been claimed successful.

## R11 hardware qualification

The confirmed power cycle booted Media
`7.3.5-bpi_m4_fc_p14_media.r11.a0e0c0fc5014`, boot ID
`a525e8d9-e8ea-4cd8-964d-9f5796654d97`. Default-RO checks rejected a write and
matched two direct reads each of the first and last 16 MiB against the r8/r10
baseline. SD root remained `/dev/mmcblk0p1`, ext4 RW.

Restoring the scratch policy and rebooting produced boot ID
`0cbe34e2-e1d4-4b2b-a7dd-9f32cd434f7e`, eMMC RO=0. One-, two- and eight-block
writes passed direct readback, followed by a 16 MiB random transfer covering
sectors 32768 through 65535. Its source and direct readback both hash to
`50dbb650f7e951c19897a47de3125831e2e6a33ef19ff1ad87072a2e5c7aec6b`.
The measured bulk write/read rates were 0.51/2.2 MB/s. No test operation returned
an I/O error. The board was then told to shut down cleanly; the operator restarted it, and boot
`1e772d5b-c400-4910-a381-0e21002d7c42` read back the same 16 MiB hash.
The saved scratch kernel log contains no I/O failures; it does report the
deprecated `system_wq` API for the programming poll, corrected in r12.

## R12 metadata-write follow-up

Full-area r11 boot `5c1c87c6-61b6-434c-9cfb-171318ac471b` enabled
`full_user_write=1`, with both scratch parameters zero. Sfdisk successfully
created MBR disk ID `ee4c2026` and a Linux partition at sector 2048 for
15,267,840 sectors. Ext4 initialization then returned EIO while closing the
filesystem, with many failed metadata writes. There was no driver DMA-fault or
frozen-host report; SD root remained RW. The partial filesystem is not qualified.

Linux 7.3.5 `mmc_blk_data_prep()` adds `MMC_DATA_DAT_TAG` to metadata writes
based on the card's tag unit size, even without host CMD23 support. R11's strict
`MMC_DATA_WRITE` comparisons reject that combination. Patch73,
`62-emmc-metadata-writes.patch`, accepts this advisory flag for ordinary writes
and uses one direction helper for validation, bounce copying and completion.
It does not issue tag/CQE/reliable-write commands; protocol CMD23 tag bits and
all other extra data flags remain rejected. Request rejections now include
ratelimited command/flag diagnostics. It also replaces deprecated `system_wq`
with the equivalent `system_percpu_wq` for timeout and programming callbacks.
The actual-function harness passes 120 scenarios, including metadata hints,
wrong directions, bounds, copy failure and forbidden CQE/reliable flags.
Source `c10792f` is published. Regression build 11406844 and native
Server/Media builds 11406845/11406846 passed native kernel/module ABI,
DTB/profile and matching devel checks. All 22 native regressions and the clock
guard passed. Both ARM64 kernel/devel pairs are published: Server
`7.3.5-12.cfce75fada0a.bpi_m4.fc45`, Media
`7.3.5-12.3c016c0f4f61.bpi_m4.fc45`. A read-only EXT_CSD
command succeeded after the failure and reported DATA_TAG_SUPPORT=1,
TAG_UNIT_SIZE=2, CACHE_CTRL=0, an 8192 KiB cache, and PARTITION_CONFIG=0. This
confirms the metadata-hint capability and that the host remains responsive;
no DMA reset was required for software request rejection.

Media r12 installed and passed RPM/boot-bundle verification. Default-RO boot
`407a5f18-774d-4c9c-9685-c31e7ca8f89b` rejected writes and matched repeated
first/last 16 MiB direct reads. Full-area boot
`28754117-4dd1-4d47-ae2d-6b5bafd1723c` created the MBR again, but mkfs still
returned EIO. Its first rejected request was CMD35 with argument 15269760,
`failed=0`, `qualified=1`. MMC recovery then cleared write qualification and
subsequent writes were rejected. The metadata flag fix remains necessary, but
it was not the first cause of this format failure. The partial filesystem UUID
`430083dc-522f-459a-9b5a-5835ffffb47f` is not qualified.

## R13 erase capability follow-up

Even with `mkfs.ext4 -E nodiscard`, the zeroing ioctl used during initialization
can invoke the MMC core's erase-backed write-zeroes path. R12 advertised both
`discard_max_bytes` and `write_zeroes_max_bytes` as 51904512, although the host
rejects erase commands. Patch74, `63-emmc-no-erase-queues.patch`, sets a
host-specific `MMC_QUIRK_NO_MMC_ERASE`. Core erase, trim, discard, secure erase
and sanitize capability checks return false; maximum discard is zero and the
erase entry point rejects requests before hardware. The block layer can then
fall back to ordinary zero writes. Other cards retain their existing behavior.

The 120 actual-driver scenarios and a new actual-core capability/erase test
pass locally. The latter applies production patches to hash-checked pristine
Linux 7.3.5 fixtures, checks capability suppression and verifies that no erase
hardware or alignment call occurs for this quirk. The complete patch stack
applies without fuzz and all 19 imported driver receipt hashes match. The board
helper now checks that both queue limits are zero before any filesystem work.
Source `e466253` is published. Native regression build 11406912 passed all 23
tests and the clock guard. Server/Media builds 11406913/11406914 passed
kernel/module ABI, DTB/profile
and matching devel external-module checks. All four ARM64 RPMs are published:
Server `7.3.5-13.e62c236f385e.bpi_m4.fc45`, Media
`7.3.5-13.a687672b495c.bpi_m4.fc45`. Media r13 is installed, selected and
running; its RPM and boot bundle verify.

## R13 hardware and persistent RW mount

Default-RO boot `c2dd8398-adcf-45c9-98ae-613a2312634e` rejected a write and
matched repeated first/last 16 MiB direct reads. Both unsupported queue limits
were zero. Full-user boot `0fa0879b-c69b-4fed-8b2f-4f809314999f` successfully
created the MBR and ext4, including explicit inode/journal initialization.
Filesystem UUID is `422967ac-c273-4a96-88f3-317e4291cc3d`; PARTUUID is
`ee4c2026-01`. Partition start/count are 2048/15267840 sectors, distinct from SD.

A 32 MiB random file passed direct write/readback and a second RW mount/read.
Fsync, create/read/delete, clean unmount and `e2fsck -fn` passed. Source/readback
SHA256 is `40ce8343f3029c6d194dde9dfc54e65a138485fbb697634bfe863c1148071702`.
Measured direct write/read rates were 0.48/2.2 MB/s. No driver request rejection,
DMA fault, frozen-host, workqueue deprecation or eMMC I/O error was logged.
Read-only EXT_CSD inspection after writes confirmed CACHE_CTRL=0 and user
partition/512-byte sectors.

R13 qualification used this `/etc/fstab` entry:

```fstab
UUID=422967ac-c273-4a96-88f3-317e4291cc3d /mnt/emmc ext4 defaults,nodiscard,nofail,x-systemd.device-timeout=5s 0 2
```

The mounted root directory belongs to `fedora`, whose create/read/delete test
passed without privileges. `df -h` reports 7.1G total, 34M used and 6.7G available.
The fstab check passed. Reboot `8b4333d2-5615-400f-8aca-824908ade351` automatically
mounted `/mnt/emmc` RW; direct persistence reads across two further RW mounts
matched the same 32 MiB hash, and fsck passed again. Prior shutdown and current
boot logs contain no eMMC I/O or power-off notification errors. SD root stayed
`/dev/mmcblk0p1` RW throughout; the r8 recovery bundle remains installed.

The board was cleanly unmounted and powered off from boot
`8b4333d2-5615-400f-8aca-824908ade351`. After the operator restart, boot
`138b0076-d6e4-4105-89f2-f6e350ba5be9` automatically mounted `/mnt/emmc` RW.
Two further direct reads matched the same 32 MiB hash; RW create/delete,
clean unmount and `e2fsck -fn` passed. Previous poweroff and current boot logs
contain no eMMC I/O, DMA, request-rejection or power-off notification errors.
EXT_CSD still reports CACHE_CTRL=0, PARTITION_CONFIG=0 and 512-byte sectors.
A fresh 64 KiB direct write/readback as `fedora` also passed after the cold
restart. The board remains online with `/mnt/emmc` mounted RW and SD root RW.

## R14 boot NOR coexistence

The user installed Media r14
`7.3.5-bpi_m4_fc_p14_media.r14.55a3836da892` to qualify the new boot NOR
controller. Boot `40369e03-1439-4269-9e08-522564123b6c` enumerated eMMC
successfully with the same CID/capacity and full-area RW policy, but the
existing five-second UUID device wait expired before its mount dependencies
were ready. The selected boot-log extract had no eMMC I/O error.

The user changed only `x-systemd.device-timeout=5s` to
`x-systemd.device-timeout=30s` in that eMMC fstab entry, reloaded systemd,
mounted eMMC RW and rebooted. The original fstab is saved privately at
`/var/tmp/bpi-m4-r14-fstab.i1XjMTXR`. Boot
`896b5c56-8ea9-4cb3-bd6e-cbdee6a66afb` automatically mounted
`/dev/mmcblk1p1` ext4 RW at `/mnt/emmc`; SD root RW, CPUs 0-3,
Ethernet/SSH and whole-chip NOR enumeration also passed. The existing 32 MiB
`/mnt/emmc/persist.bin` matched the r13 hash on an unprivileged read:
`40ce8343f3029c6d194dde9dfc54e65a138485fbb697634bfe863c1148071702`.
This was a board fstab timing correction; no eMMC driver or kernel RPM change
was required. See [SPI-NOR.md](SPI-NOR.md) for the two matching complete NOR
captures and the separate, still unqualified SPI erase/write/rollback tests.

For future helper verification, stop `mnt-emmc.mount` first, run
`bpi-m4-emmc-test fs-verify`, then start the mount again. The helper intentionally
refuses an already mounted eMMC. Evidence and random source data live on SD in
`/var/tmp/bpi-m4-emmc-rw`.

To recover to the retained r8 bundle, the user runs these commands manually
from the board administrator terminal:

```sh
cp /var/tmp/bpi-m4-emmc-rw/r11-ro-policy.conf /etc/modprobe.d/bpi-m4-emmc-rw-test.conf
bpi-m4-bootctl set-default 7.3.5-bpi_m4_fc_p14_media.r8.047e87301fb7
systemctl reboot
```

The eMMC mount is optional (`nofail`); the SD root identity and SPI contents
remain preserved. Suspend/resume, higher speeds and booting from eMMC have not
been qualified.

## Development-board qualification commands

The helper `scripts/bpi-m4-emmc-test` is installed on the SD root as
`/usr/local/sbin/bpi-m4-emmc-test`. It resolves this board's eMMC by type,
controller, CID and capacity, and verifies the recovery SD identity before I/O.
It stops on the first failed write or checksum mismatch. Evidence files remain
on SD under `/var/tmp/bpi-m4-emmc-rw`.

The selected 16 MiB scratch interval is sectors 32768 through 65535. Its
immutable module policy in `/etc/modprobe.d/bpi-m4-emmc-rw-test.conf` is:

```text
options emmc_rtd129x activate=1 write_enable=1 scratch_cid=150100384754463452067cbd8cc79813 user_sectors=15269888 scratch_start=32768 scratch_sectors=32768
```

First boot r11 with the test policy disabled and run `sudo -n bpi-m4-emmc-test ro`.
After RO checks pass, restore
`/var/tmp/bpi-m4-emmc-rw/scratch-policy-r11.conf` to the modprobe policy and
reboot. Execute on the board through the authorized noninteractive sudo exception:

```sh
sudo -n bpi-m4-emmc-test scratch-write
# Reboot through the firmware handoff, then verify the same 16 MiB again.
sudo -n bpi-m4-emmc-test scratch-verify
```

Only after scratch qualification passes, replace the policy with:

```text
options emmc_rtd129x activate=1 write_enable=1 scratch_cid=150100384754463452067cbd8cc79813 user_sectors=15269888 full_user_write=1
```

Reboot to apply it, then run `sudo -n bpi-m4-emmc-test fs-create`. This destroys
the disposable eMMC user area, creates a DOS partition with PARTUUID
`ee4c2026-01`, formats ext4 without discard, and verifies 32 MiB of random data
across two RW mounts. After reboot or a confirmed power cycle, use
`sudo -n bpi-m4-emmc-test fs-verify` to check persistence and repeated RW mounts.
These filesystem commands have not yet been run. Never repeat I/O after a
frozen-host error until the required physical reset is confirmed.

## Decisions and authorization

- Target: original Banana Pi M4, Realtek RTD1395, 2 GiB RAM; Fedora 45 aarch64.
- On 2026-11-29 the owner confirmed the current internal eMMC contains only
  disposable data and authorized RO/RW tests, partitioning and mounts without
  an eMMC backup. This authorization applies to this development board only.
  A user migration guide must handle other users' existing data separately.
- Keep the working SD OS and modern SPI loader as recovery while qualifying
  eMMC. Do not change SPI firmware as part of Linux-driver testing.
- Follow AGENTS.md: agents never execute sudo or start authentication prompts.
  Provide exact privileged commands to the operator, wait for completion, then
  inspect results. Hardware-write authorization does not override this rule.
- Development-board exception confirmed on 2026-11-29: the owner explicitly
  authorized agents to run noninteractive `sudo -n` through SSH on this board
  for RPM installation, reboot and eMMC RO/RW qualification. No password prompts
  or privileged workstation commands are authorized by this exception.
- Build kernels on native ARM64 COPR through Git pull; do not build a kernel
  on the laptop, upload a local SRPM, or compile on the board. Preserve working
  versioned kernel bundles for fallback. Changes remain independent of IMAGE.

## Measured baseline

| Item | Observation |
| --- | --- |
| Board access | `ssh fedora@192.168.1.241`; operator has sudo/root UART access |
| UART | 115200 baud, 8N1, `/dev/ttyUSB0` on the workstation |
| Current root | SD `/dev/mmcblk0p1`, ext4, grown from 1 GiB to 29G |
| Development eMMC | `/dev/mmcblk1`, `8GTF4R`, 7,818,182,656 bytes / 15,269,888 sectors |
| eMMC CID | `150100384754463452067cbd8cc79813` |
| Current eMMC access | Read-only user area; no boot partitions exposed |
| Host controller | RTD1395 DesignWare MSHC, registers at `0x98012000` |
| Controller IDs | VERID `5342290a`, HCON `00c46d41` |
| Firmware clock | 80 MHz inherited PLL; card uses one-bit legacy mode, at most 20 MHz |

Device numbering can change; resolve eMMC by MMC type, controller, CID and
capacity before any write. Do not select a target solely by `/dev/mmcblk1`.

The November 27 packaged driver passed repeated direct reads of the first and
last 16 MiB, around 2.2 MB/s. This establishes bounded reads, not writable or
bootable eMMC. The later r8 Media boot still enumerates eMMC read-only.
[Clock investigation and hardware evidence](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/emmc-clock-2026-11-27.md)
are preserved in the frozen historical repository; do not restart its retired
build workflow.

SD expansion passed on 2026-11-29 with Media r8 and explicit test options.
Kernel r9 source (`34335f3`) makes `full_card_write=true` and
`CONFIG_BLK_DEV_WRITE_MOUNTED=y` defaults. Native Server/Media builds
11406373/11406375 and regression build 11406382 passed and are published;
hardware verification without explicit test arguments is still pending. These
SD changes do not enable eMMC writes. Use [VALIDATION.md](VALIDATION.md) for
current build and hardware states.

Read-only SSH inspection on 2026-11-29 reconfirmed Media
`7.3.5-bpi_m4_fc_p14_media.r8.047e87301fb7`, SD root ext4 RW, and unmounted
MMC-type eMMC with the CID and capacity above, RO=1. `/proc/swaps` and
`/proc/config.gz` were unavailable on that boot. Installed r10 configuration
subsequently confirmed modular eMMC, 4 KiB pages, mounted block writes enabled,
swap disabled and no `/dev/mem`. Privileged r10 kernel diagnostics were collected
through the explicitly authorized board-only `sudo -n` exception.

## Files and actual blockers

| File | Work required |
| --- | --- |
| `src/linux/peripherals/drivers/drivers/mmc/host/emmc-rtd129x.c` | Pristine imported driver; use a new patch rather than altering its hash receipt |
| `patches/linux/50-emmc-clock-handoff.patch` | Keep inherited 80/100/200 MHz validation and unchanged PLL/pad phases |
| `patches/linux/60-emmc-bounded-write.patch`, `patches/linux/61-emmc-write-completion.patch`, `packaging/bpi-m4-kernel.spec` | Scratch writes qualified; completion, metadata and erase capability fixes registered through Patch74 |
| `src/linux/peripherals/fc.config`, `config/kernel.required.config` | Both currently require modular eMMC; resolve early-boot requirements deliberately |
| `config/kernel.config` | Base says eMMC=y, but fc.config overrides it to m; inspect the final packaged config |
| `src/linux/peripherals/board-fc.dtsi` | Existing eMMC node, compatible `bananapi,bpi-m4-emmc-test`, bus-width=1, max-frequency=20000000 |
| `packaging/files/bpi-m4-peripherals.conf` | Current userspace module option `emmc_rtd129x activate=1` |
| `src/linux/peripherals/mmc-readonly-core.patch` | Pristine RO cache guard, extended by Patch71 with an explicit no-cache quirk |
| `src/initramfs/init-sd`, `src/initramfs/sd-root.bash` | Root PARTUUID discovery is reusable, but policy validation is SD-specific |
| `bpi_packaging/initramfs.py`, `bpi_packaging/sd_boot.py` | Generic initramfs has no kernel eMMC modules/modprobe closure |
| `scripts/bpi-m4-bootctl` | Extlinux currently passes `${bpi_sd_args}` for both modes |
| `tests/check-emmc-clock.bash`, `tests/emmc-clock-harness.c` | Existing actual-function clock regression; retain it |

The pristine imported driver has more than a read-only device flag. Patch71
addresses the following original write-path blockers; r13 RW block storage
hardware qualification is recorded above:

- `em_allowed()` only accepts read data, CMD17/CMD18, bounded CMD23 and CMD12;
  CMD24/CMD25 writes are rejected. CMD6 permits only ERASE_GROUP_DEF=1 and
  POWER_OFF_NOTIFICATION=1, not arbitrary EXT_CSD changes.
- `em_prepare_data()` rejects write buffers. Its coherent one-page bounce
  buffer and two-descriptor chain need direction-aware copying.
- `em_start_cmd()` contains a dormant write-direction bit. This does not
  establish a functioning write path.
- `em_end_data()` copies bounce data into caller scatterlists for every
  successful transfer. Writes need the opposite copy before submission and
  must never overwrite the caller's buffer on completion.
- `em_wait_dma()` returns immediately for writes. The currently tested read
  completion uses DMA_DONE and the transferred byte count; write completion
  and card programming/busy handling need actual validation.
- `em_ro()` returns 1; `em_init_card()` separately marks MMC cards read-only.
  Both need a consistent qualified-write policy. `blockdev --setrw` is not a
  substitute for implementing these command/DMA paths.
- `em_set_ios()` freezes on unsupported bus width or clock. Keep this limit.
  Error paths freeze the host and retain uncertain DMA storage until physical
  reset; preserve this protection and report zero transferred bytes on failure.

## Ordered implementation

### 1. Reconfirm the board using read-only inspection

Read the repository instructions and `git status` before edits. On the board,
inspect without changing storage:

```sh
uname -r
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -b -o NAME,SIZE,RO,TYPE,MOUNTPOINTS
cat /sys/class/block/mmcblk1/device/type
cat /sys/class/block/mmcblk1/device/cid
cat /sys/class/block/mmcblk1/size
cat /sys/class/block/mmcblk1/ro
```

Confirm type MMC, the recorded CID/capacity and that eMMC is not mounted or
used as swap. Record final kernel config and relevant kernel messages; obtain
privileged diagnostics through the operator if journal access is restricted.
No new general design question is needed to start implementation.

### 2. Implement bounded user-area writes

Add a patch after the clock-handoff patch; leave the pristine import and
`import-sha256.json` unchanged. Initially use immutable opt-in write parameters
bound to this card's CID, actual user-area capacity and an explicit scratch
sector interval. Reject wrong identity, zero count, overflow, out-of-range
requests and unsupported command/data combinations before touching hardware.
After scratch tests pass, qualify full user-area writes including the MBR.
The eMMC contents are disposable; the SD root and SPI contents are not.

Implement CMD24/CMD25 at 512-byte blocks with the existing one-page limit.
Check scatterlist copy lengths, DMA barriers/SB2 synchronization, descriptor
lifetime, transfer byte counts and error propagation. Validate CMD23 count,
CMD12 stop and CMD13 programming-ready polling. Do not acknowledge success
while card programming or controller DMA is incomplete. Handle R1 errors and
timeouts; uncertain DMA must freeze subsequent I/O until physical reset.

Keep volatile eMMC write cache disabled initially. Writable cards will enter
MMC-core paths previously skipped for read-only cards: audit cache switches,
flush behavior and power-off notifications before enabling writes. The old
driver rejects short/long POWER_OFF_NOTIFICATION values during shutdown,
causing `error -74`; fix and test these bounded volatile operations. Do not
enable boot/RPMB partitions, partition switching, permanent EXT_CSD changes,
erase/sanitize/discard, higher widths or HS200 as part of initial OS support.

### 3. Prove the driver and publish test RPMs

Add a native C harness compiling the actual patched driver functions, following
the existing clock and SD harness pattern. Cover reads and writes, single and
multi-block requests, SG errors, boundaries, wrong CID/capacity, CMD23/STOP,
busy/programming completion, CRC/R1/DMA faults, timeouts and frozen-host reuse.
Do not replace the controller path with a duplicate model of its logic.

Increment `packaging/kernel-update-release`. Run focused local regressions
without a laptop kernel build. Publish the approved source to
`https://github.com/BOPOHA/BPI-M4-COPR` and request native builds:

```sh
make checks
make build PACKAGE=bpi-m4-kernel
make build PACKAGE=bpi-m4-kernel-media
```

COPR is `vorona/bpi-m4`, chroot `fedora-45-aarch64`, SCM main, method make_srpm
through `.copr/Makefile`. Monitor to completion, inspect native regression and
kernel/devel checks, and verify RPMs appear in repository metadata. Provide
exact resulting NEVRA install and fallback commands to the operator.

### 4. Qualify writes while still booting from SD

Prepare exact operator commands only after the new parameter names and RPM
versions exist. Use an unmounted eMMC scratch range first. Exercise one-block
and multi-block writes, random/aligned patterns, readback, sync and cold-boot
persistence. Then create a user-area MBR and one ext4 partition starting at
sector 2048; format, mount RW, create/read/delete files, fsync and unmount.
Record bytes, sector ranges, identities and kernel logs for each operation.
Test repeated mounts and clean reboot/shutdown, including power-off notices.
Do not propose running an unimplemented write flag or a guessed scratch range.

SD must keep booting and remain writable throughout. After a DMA failure,
collect evidence, stop writes and request a physical reset; do not repeatedly
reload the driver over uncertain DMA buffers.

### 5. Make the root mount storage-aware

The current initramfs checks `/sys/module/bpi_m4_sd_cmd18/parameters` even for
another mmcblk root, so an eMMC image will fail early boot. Add explicit MMC
storage-type dispatch with exact PARTUUID, CID, capacity and write-policy
checks; retain the SD checks unchanged. Resolve a unique PARTUUID and fail to
the diagnostic shell on ambiguity or mismatched media.

Resolve early driver availability. The simplest kernel-independent-initramfs
approach is built-in eMMC and required dependencies: change fc.config and the
required config consistently, and handle `activate` before root discovery.
An `/etc/modprobe.d` option in the unmounted root cannot activate a built-in
driver or load a module before root. If using modules instead, package the
matching kernel modules, loader and dependencies in each versioned boot bundle.
Document the choice and test both Server and Media.

Coordinate the loader argument contract with
[SPI's eMMC boot TODO](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/EMMC-BOOT-TODO.md).
Keep older SD loaders/packages working during rollout. If adding a neutral
storage-argument variable, provide a compatibility path for `${bpi_sd_args}`.
Test RPM updates, fallback selection and root resolution on both storage types.

### 6. Install an image and boot from internal eMMC

Linux RW tests precede actual eMMC OS qualification. The modern SPI loader
currently reads SD only; a writable Linux driver alone cannot boot from eMMC.
SPI owns the read-only boot reader and device-selection policy; COPR owns the
kernel/initramfs; IMAGE owns assembling and installing the OS filesystem.

Use the current independent IMAGE output: 1 GiB, one ext4 partition, boot files
under `/boot`, no FAT stage or raw eMMC U-Boot stage. When SD and eMMC coexist,
assign the eMMC copy a distinct disk/PARTUUID and filesystem UUID, and update
its fstab. Never clone identical root identities onto both devices and rely on
enumeration order. Install from an offline image or a consistent file copy;
do not copy a live block filesystem as an image.

After a separately verified SPI update, cold boot without SD and confirm root
is the intended eMMC partition. Then qualify DNF kernel updates/reboot, ext4
growth to eMMC capacity, sustained filesystem I/O, clean shutdown and SD
recovery. Performance tuning is a later task.

## Completion evidence

- Both native kernel profiles and their devel checks pass; new driver tests
  cover the real write/completion/error paths.
- Scratch writes, partitioning and mounted ext4 writes persist across cold
  boots, with no unexpected I/O errors or false success acknowledgements.
- Cache/flush and power-off notifications are qualified; DMA faults retain
  recovery protections and stop further writes.
- The initramfs mounts the correct storage RW and rejects duplicate identities.
- SPI boots the eMMC OS with SD absent; SD recovery still works.
- A package upgrade selects the new kernel after reboot; filesystem expansion
  succeeds. Record exact source/RPM/loader identities and observed output in
  `docs/VALIDATION.md` and `docs/validation.json` without claiming untested work.

The initial deliverable is a tested Linux RW driver. It can be completed and
used from the SD OS before the separate SPI reader and eMMC OS boot are ready.
