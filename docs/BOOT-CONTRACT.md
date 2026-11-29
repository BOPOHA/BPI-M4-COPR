# Boot contract

Original Banana Pi M4 (RTD1395, 2 GiB). SPI loads SD root extlinux versioned
kernel/DTB/generic initramfs bundles. Server uses full RAM; Media requires
`bananapi,spi-media-handoff = "v1"` and compatible reserved memory.
FSBL CPU0 entry is 0x100000; secondary entry is 0x30000 with the verified
112-byte waiting loop. Kernel mailbox and EL3-to-EL2 patches must match.
Kernel updates do not require SPI rebuilds. A normal Server-to-Media reboot was
tested with the kernel-only package before ACPU activation; see MODES.md.
After firmware activation, use physical power cycling until warm reset is
qualified. Media HDMI/audio and eMMC boot remain unqualified.

Kernel r8 supports optional CID/capacity-bound full-card SD writes, including
sector zero, through `bpi_m4_sd_cmd18.full_card_write=1`. The default remains
partition-bound. Existing SPI supplies the required card identity and capacity;
no SPI reflash is needed. See [SD expansion](FIRST-BOOT.md). Hardware expansion
validation is pending.
