# First boot and SD expansion

The current [IMAGE builder](https://github.com/BOPOHA/BPI-M4-IMAGE) creates a
1 GiB image with one ext4 root partition (`/dev/mmcblk0p1`). It installs the
Server kernel, DHCP networking and SSH. Put your public key under
`user-config/home/fedora/.ssh/authorized_keys` before building. Personal files
are copied after packages and account creation. No private key belongs in the image.

Find the DHCP address over UART at 115200 8N1 with `nmcli device show end0`,
then connect with `ssh fedora@ADDRESS`. UART root autologin is enabled by default;
set `UART_AUTOLOGIN=0` when building to disable it. Root and user passwords are
locked; SSH accepts public keys and the `fedora` user has passwordless sudo.
Use `sudo passwd fedora` to set a local console password if needed.

## Expand root on the running board

Kernel r9 and later enable whole-card SD writes and mounted-device write opens
by default, in both Server and Media. The SD driver still requires the exact
card CID and full capacity supplied by SPI. New images need no extra boot
arguments or SPI update for expansion.

With Fedora `cloud-utils-growpart` and `e2fsprogs` installed, run on the board
over SSH or UART:

```sh
sudo growpart /dev/mmcblk0 1
sudo resize2fs /dev/mmcblk0p1
lsblk
df -h /
```

`growpart` expands partition 1 while preserving its start; `resize2fs` grows
ext4 online. If Linux cannot refresh the mounted partition size, reboot after
successful table growth, then run `resize2fs`. The filesystem UUID is unchanged.
Expansion is manual and does not run automatically at boot.

On 2026-11-29, Media r8 passed both steps with explicit test boot options:
`bpi_m4_sd_cmd18.full_card_write=1 bdev_allow_write_mounted=1`. The observed
result was:

```text
CHANGED: partition=1 start=2048 old: size=2095104 end=2097151 new: size=61140992 end=61143039
The filesystem on /dev/mmcblk0p1 is now 7642624 (4k) blocks long.
Filesystem      Size  Used Avail Use% Mounted on
/dev/mmcblk0p1   29G  501M   27G   2% /
```

The first r8 `resize2fs` attempt failed with EBUSY because mounted-device write
opens were disabled. The boot override fixed it; r9 enables the corresponding
`CONFIG_BLK_DEV_WRITE_MOUNTED=y` setting and defaults `full_card_write` to true.
The 134 actual-driver harness executions cover default MBR writes, new space,
card limits, identity mismatches, explicit partition-bound opt-out and transfer
faults. Both native r9 kernel builds and all 21 regression tests passed; the kernel
and devel RPMs are published. Hardware verification of the defaults remains
pending. See [VALIDATION.md](VALIDATION.md).

## Upgrade an existing r8 test installation

The published r9 packages are:

| Mode | Exact kernel package |
| --- | --- |
| Server | `bpi-m4-kernel-7.3.5-9.d081cfd88630.bpi_m4.fc45.aarch64` |
| Media | `bpi-m4-kernel-media-7.3.5-9.d0f2b348dea1.bpi_m4.fc45.aarch64` |

For the current Media test installation, the operator runs:

```sh
sudo dnf --refresh --setopt=install_weak_deps=False install bpi-m4-kernel-media-7.3.5-9.d0f2b348dea1.bpi_m4.fc45.aarch64
```

Install the r9 kernel for the selected mode. Remove the two temporary test
options from `/etc/bpi-m4/kernel-args`, preserving any other custom arguments,
and regenerate the menu with `sudo bpi-m4-bootctl set-mode server` (or `media`).
Then reboot. The r9 command line does not need either option, and this should
still print `Y`:

```sh
uname -r
cat /sys/module/bpi_m4_sd_cmd18/parameters/full_card_write
cat /proc/cmdline
```

Older r7 kernels cannot change the partition table. r8 needs both explicit
options for online expansion. Keep a working kernel fallback.

## Updates

`sudo dnf update` installs Fedora userspace and matched COPR kernel/DTB/initramfs
packages. Keep a working kernel fallback. SPI updates remain independent manual
operations. eMMC is read-only; Media HDMI/audio needs explicit firmware download
and activation. See [firmware dependencies](MEDIA-FIRMWARE.md).
