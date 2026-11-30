# Boot NOR interface

The `rtd1395-sfc` driver exposes the BPI-M4 boot NOR through Linux MTD.
The controller registers start at `0x9801a800`.
The NOR aperture starts at `0x88100000`.
This controller is separate from header SPI and eMMC.

## Required configuration

Use `CONFIG_MTD`, `CONFIG_MTD_PARTITIONED_MASTER`, SPI memory, SPI-NOR,
and `CONFIG_MTD_RTD1395_SFC` in the matching Server or Media kernel.
The board DTB must provide the controller resources and address translation.
Source: `src/linux/spi-nor/rtd1395-sfc.c`.
Registration: `patches/linux/80-rtd1395-sfc.patch`.

## Inspect the device

```sh
cat /proc/mtd
for mtd_sysfs in /sys/class/mtd/mtd[0-9]*; do
  [ -d "$mtd_sysfs" ] || continue
  printf '\n%s\n' "$mtd_sysfs"
  cat "$mtd_sysfs/name" "$mtd_sysfs/type" "$mtd_sysfs/size" \
    "$mtd_sysfs/erasesize" "$mtd_sysfs/writesize"
  readlink -f "$mtd_sysfs"
done
```

The expected name is `bpi-m4-boot-nor`, type NOR, capacity 16 MiB,
JEDEC `ef4018`, erase size 4096 bytes, and writesize 1.
Find the character node from the actual mapping. Do not assume `/dev/mtd0`.
Never use `/dev/mtdblock*` or `/dev/mmcblk*` as a SPI updater target.
Keep device access restricted to the board administrator.

## Programming support

The driver uses bounded PIO operations and SPI-NOR command handling.
It checks WIP/WEL state and rejects protection, OTP, QE, and address-mode writes.
Chip protection is retained. Writes fail if the device is protected.

Use [BPI-M4-SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools) for inspection,
complete-image preparation, programming, and verification.
Use the [SPI guide](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/SPI-INSTALL.md)
for backup, vendor restoration, and recovery.

For a support report, include kernel release, MTD mapping, geometry, controller
messages, and updater errors. Do not publish full-chip captures.
Run the SFC fault checks in COPR after changes to programming or resource handling.
