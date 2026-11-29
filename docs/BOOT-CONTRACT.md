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

Kernel r9 enables CID/capacity-bound full-card SD writes and mounted-device
write opens by default. No IMAGE boot options are required for `growpart` or
`resize2fs`; existing SPI supplies the required card identity and capacity.
Media r8 passed online partition and filesystem growth with explicit test
options on 2026-11-29. Native r9 build and default-setting hardware verification
are pending. See [SD expansion](FIRST-BOOT.md).
