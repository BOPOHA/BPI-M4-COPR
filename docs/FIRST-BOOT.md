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

Kernel revision r8 adds the immutable boot parameter
`bpi_m4_sd_cmd18.full_card_write=1`. It permits writes to the partition table
and newly allocated space, while still requiring the exact SD CID and full
capacity supplied by SPI. Without it, writes remain limited to the selected
root partition's boot-time boundaries. No SPI update is needed for this option.
Both Server and Media use the same driver.

New images enable it through `system-config/etc/bpi-m4/kernel-args`; the image
builder regenerates the extlinux menu after applying configuration. Older r7
kernels ignore the option and still reject partition-table writes.

On an existing installation, install the r8 kernel for your selected mode,
then add the option to the single line in `/etc/bpi-m4/kernel-args`. Preserve
any other arguments. Regenerate the menu with `sudo bpi-m4-bootctl set-mode
server` (or `media`), then reboot. The mode selector changes extlinux only.

Before expansion, confirm the new driver is running:

```sh
uname -r
cat /sys/module/bpi_m4_sd_cmd18/parameters/full_card_write
```

The parameter must print `Y`. With Fedora `cloud-utils-growpart` and
`e2fsprogs` installed, run manually:

```sh
sudo growpart /dev/mmcblk0 1
sudo resize2fs /dev/mmcblk0p1
lsblk
df -h /
```

`growpart` preserves the partition start while expanding it to the remaining
card space. It also updates Linux's partition size; check `lsblk` before
`resize2fs`. If the kernel cannot refresh the size while root is mounted,
reboot after successful partition-table growth, then run `resize2fs`.
The ext4 filesystem UUID stays unchanged. The operation is manual, not automatic.

The driver regressions cover MBR writes, space beyond the original partition,
card limits, identity mismatches and uncertain-transfer failures. On-board
partition expansion with this revision still needs hardware validation.

## Updates

`sudo dnf update` installs Fedora userspace and matched COPR kernel/DTB/initramfs
packages. Keep a working kernel fallback. SPI updates remain independent manual
operations. eMMC is read-only; Media HDMI/audio needs explicit firmware download
and activation. See [firmware dependencies](MEDIA-FIRMWARE.md).
