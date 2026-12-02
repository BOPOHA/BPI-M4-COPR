# Roadmap

Use COPR Git builds for release packages. Keep a working Server kernel during tests.
A build pass does not prove that a feature works on the board.

| Item | Status | Complete when |
| --- | --- | --- |
| Fedora kernel features | Complete | ACL, file capabilities, audit, ZRAM, PSI, BPF, nftables, and NFS client support pass board checks. |
| Kernel release names | Complete | Short names work with existing boot bundles. RPM metadata retains the source ID. |
| Media firmware startup | Startup verification incomplete | ACPU starts after a cold boot. RPC checks pass. Linux creates the HDMI DRM card. |
| Driver-only Media RPM | Complete | COPR builds the module against the exact published Media ABI. DNF installs it. |
| HDMI and Wayland desktop | Board test pending | Display output, USB input, local seat access, and a Wayland compositor work together. |
| USB device enumeration | Partly tested | The reported hub port works with the test device, or the failure is isolated to hardware. |
| HDMI audio | Pending | Audio playback works after the display test and survives a cold boot. |
| eMMC boot and writes | Deferred | Boot without SD and storage integrity pass in separate tests. |

Media 23 passes the Fedora feature checks. The kernel and driver RPMs install
through DNF. The driver builds against the exact published Media kernel ABI.
USB mouse input works. The reported USB failure on hub port 6 remains open.

The board passes the MD RAM copy and completion checks. The ACPU clock write
passes readback. The fixed vendor RAM entry reaches the startup program in
reserved firmware RAM. The program has not completed instruction verification.
Driver 1-6 adds load delays and uncached readback. A cold boot test is pending.

Firmware startup stays explicit until the board tests pass. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Confirm firmware RPC, the HDMI DRM card, and Wayland output before marking
Media startup complete. Record results without private board identifiers.
