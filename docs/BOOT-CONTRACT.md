# Boot contract

License: BPI-M4 As-Is Noncommercial License, version 1.
See [licenses/As-Is-Noncommercial.txt](../licenses/As-Is-Noncommercial.txt).

The board is a Banana Pi BPI-M4 / RTD1395 with 2 GiB RAM.
BOPOHA SPI runs one U-Boot. It loads Linux, DTB, and initramfs from SD.
Linux runs the initramfs and mounts the SD root filesystem.
The vendor two-stage SD setup loads a second U-Boot from SD.

## SD bundle

SPI scans SD partitions for `/boot/extlinux/extlinux.conf`.
The selected partition must have a PARTUUID.
Each kernel bundle contains matching `Image`, `board.dtb`, `initramfs.img`,
and `SHA256SUMS` files under `/boot/bpi-m4/RELEASE`.

The loader supplies root PARTUUID, SD CID, capacity, and write bounds.
It sets a local, unicast Ethernet MAC address from the SHA256 of the SD CID.
The same card gives the same MAC address. A different card can change the address.
The initramfs verifies those inputs and matching modules before mounting ext4.
Do not copy a kernel or DTB from another release into a bundle.
Kernel updates that preserve this contract do not require a SPI rebuild.

## CPU and Media handoff

FSBL enters CPU0 at `0x100000`.
Secondary CPUs enter at `0x30000` through the waiting loop.
The 32-bit mailbox at `0x98007f30` and EL3-to-EL2 entry must match the kernel.

Server uses memory without Media firmware reservations.
Media requires compatible reserved memory and
`bananapi,spi-media-handoff = "v1"` in `/chosen`.
SPI leaves ACPU/RPC inactive. Linux starts Media firmware explicitly.
Use a physical power cycle after firmware activation or a failed startup.

## Storage

Linux SD writes are bound to the selected card CID and capacity.
The kernel permits partition-table and mounted-device writes for SD expansion.
The SPI SD driver is read-only and has no persistent environment writes.
SPI eMMC boot is not implemented. Linux eMMC access has a separate write policy.
See [eMMC policy](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/EMMC.md) and [SD expansion](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/FIRST-BOOT.md).
