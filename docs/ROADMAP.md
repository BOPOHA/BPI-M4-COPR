# Roadmap

Use COPR Git builds for release packages. Keep a working Server kernel during tests.
A build pass does not prove that a feature works on the board.

| Item | Status | Complete when |
| --- | --- | --- |
| Fedora kernel features | Complete | ACL, file capabilities, audit, ZRAM, PSI, BPF, nftables, and NFS client support pass board checks. |
| Kernel release names | Complete | Short names work with existing boot bundles. RPM metadata retains the source ID. |
| Media firmware startup | Blocked by MD readback | ACPU starts after a cold boot. RPC checks pass. Linux creates the HDMI DRM card. |
| Driver-only Media RPM | Complete | COPR builds the module against the exact published Media ABI. DNF installs it. |
| HDMI and Wayland desktop | Board test pending | Display output, USB input, local seat access, and a Wayland compositor work together. |
| USB device enumeration | Partly tested | The reported hub port works with the test device, or the failure is isolated to hardware. |
| HDMI audio | Pending | Audio playback works after the display test and survives a cold boot. |
| eMMC boot and writes | Deferred | Boot without SD and storage integrity pass in separate tests. |

Media 22 passes the Fedora feature checks. Both kernel RPMs and the boot
manager update install on the test board. USB mouse input works. The reported
failure on hub port 6 remains open.
Media 23 builds and source checks pass. On the board, MD consumed the command
queue but the ACPU instruction readback returned zero. Firmware startup stopped.
The next driver checks the completed counter and a RAM copy before writing ACPU
instructions. It submits instruction writes and readbacks separately.
COPR built the separate driver against the signed Media 23 development RPM.
DNF installed it with the support package update. Module loading selects the
updated driver and its ABI matches the running kernel. The MD and HDMI changes
still require a test after a physical cold boot.
Media startup remains explicit until the board tests pass. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Record test results without board identities or private storage data.
