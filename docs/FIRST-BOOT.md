# First boot and SD expansion

Prepare the SD image with [BPI-M4-IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE).
Add an SSH public key through `user-config/` before building.
The default image uses the Server kernel and DHCP Ethernet.

Use UART at 115200 baud, 8N1 to find the address:

```sh
nmcli device show end0
```

BOPOHA SPI sets the Ethernet MAC address from the SD card identity (CID).
The MAC address stays the same when you use the same card.
A different card can give the board a different MAC address and DHCP address.
The MAC address can differ from the address used with BPI-SINOVOIP SPI.
Check the router's DHCP list or use UART to find the current address.
Do not publish your MAC address, card CID, or network details in a support report.

Connect as `fedora` with an SSH key.
UART root autologin and passwordless sudo for `fedora` are default image settings.
See [IMAGE configuration](https://github.com/BOPOHA/BPI-M4-IMAGE/blob/main/docs/CONFIGURATION.md)
to change them. Root and user passwords are locked by default.

## Expand the SD root

The default image has one ext4 root partition, starting at 1 MiB.
Check the actual root and card before changing the partition:

```sh
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
```

The commands below require root on `/dev/mmcblk0p1` and the SD card at
`/dev/mmcblk0`. Run them manually in the board root terminal:

```sh
growpart /dev/mmcblk0 1
resize2fs /dev/mmcblk0p1
lsblk
df -h /
```

Keep the partition start unchanged.
If Linux cannot refresh the mounted partition size, restart after successful
partition-table growth. Then run `resize2fs`.
The filesystem UUID stays unchanged. Expansion does not run automatically.
The matching kernel and SPI supply the required SD identity and capacity.

## Support checks

```sh
uname -r
bpi-m4-mode status
bpi-m4-bootctl verify
systemctl --failed
findmnt /
```

Use [kernel updates](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/KERNEL-UPDATES.md) for DNF and fallback selection.
Use [Media firmware](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MEDIA-FIRMWARE.md) for display startup.
