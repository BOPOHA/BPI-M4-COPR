# Roadmap

Use COPR Git builds for release packages. Keep a working Server kernel during tests.
A build pass does not prove that a feature works on the board.

| Item | Status | Complete when |
| --- | --- | --- |
| Fedora kernel features | Complete | ACL, file capabilities, audit, ZRAM, PSI, BPF, nftables, and NFS client support pass board checks. |
| Kernel release names | Complete | Short names work with existing boot bundles. RPM metadata retains the source ID. |
| Media firmware startup | Passed on the test board | ACPU starts after a cold boot. RPC checks pass. Linux creates the HDMI DRM card. |
| Driver-only Media RPM | Complete | COPR builds the module against the exact published Media ABI. DNF installs it. |
| HDMI and Wayland desktop | DRM and Wayland active; TV check pending | Display output, USB input, local seat access, and a Wayland compositor work together. |
| USB device enumeration | Partly tested | The reported hub port works with the test device, or the failure is isolated to hardware. |
| HDMI audio | Pending | Audio playback works after the display test and survives a cold boot. |
| eMMC boot and writes | Deferred | Boot without SD and storage integrity pass in separate tests. |

Media 23 passes the Fedora feature checks. The kernel and driver RPMs install
through DNF. The driver builds against the exact published Media kernel ABI.
USB mouse input works. The reported USB failure on hub port 6 remains open.

Driver 1-6 passes a cold boot test with Media 23. The board passes MD RAM
copy, completion, and clock readback checks. The ACPU verifies its low RAM
instructions before firmware entry. Firmware RPC starts and Linux creates the
HDMI DRM card. Labwc and Foot run in an active Wayland session with software
rendering at 1920x1080. TV output and local desktop input need user confirmation.

Firmware startup stays explicit until the board tests pass. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Confirm firmware RPC, the HDMI DRM card, and Wayland output before marking
Media startup complete. Record results without private board identifiers.
