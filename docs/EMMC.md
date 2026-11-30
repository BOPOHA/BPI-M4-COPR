# Linux eMMC policy

The eMMC controller is at `0x98012000`. It is separate from SD and boot NOR.
The board configuration enables Linux eMMC reads. Writes are off by default.
SPI does not provide eMMC boot.

## Inspect

```sh
lsblk -o NAME,TYPE,SIZE,RO,FSTYPE,MOUNTPOINTS
findmnt /
```

Find the eMMC by controller, device type `MMC`, and its actual capacity.
Do not assume a fixed `/dev/mmcblkN` number.
Use SD as the operating-system root for the supported boot path.

## Write policy

The patched `emmc_rtd129x` driver requires explicit write settings.
Review the device identity and recovery method before enabling writes.

| Parameter | Requirement |
| --- | --- |
| `activate` | Enable the controller. |
| `write_enable` | Explicit write opt-in. |
| `scratch_cid` | Exact eMMC CID. |
| `user_sectors` | Exact user-area capacity, in 512-byte sectors. |
| `scratch_start`, `scratch_sectors` | Bound writes to the selected scratch range. |
| `full_user_write` | Enable the verified user area; scratch parameters must be unset. |

Boot areas, RPMB, discard, and erase-backed zeroing are not supported write targets.
The driver checks identity, capacity, bounds, transfer completion, and card state.
Keep card-specific settings in local configuration, not source defaults.

For mounting errors, check device enumeration, filesystem identity, and the
fstab device wait. A missing mount is not sufficient evidence of a controller error.
Do not format or change partitions to resolve a timing error.

Maintain the eMMC patches in `patches/linux/50*` through `63*`.
Run controller checks in COPR after changing clock or write policy.
See [build maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BUILD.md) and [boot contract](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BOOT-CONTRACT.md).
