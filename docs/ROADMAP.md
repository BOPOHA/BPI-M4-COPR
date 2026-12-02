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

Media 22 passes the Fedora feature checks. Both kernel RPMs and the boot
manager update install on the test board. USB mouse input works. The reported
failure on hub port 6 remains open.
Media 23 and the driver-only RPM pass COPR builds and source checks. DNF installs
the updated module for the exact kernel ABI. The MD RAM copy and completion
check pass on the board. Low instruction readback through MD still returns zero.
The next driver uses a checked MIPS startup program in reserved firmware RAM.
The ACPU must verify the low instructions before Linux permits firmware entry.
Driver 1-2 passes Linux startup-program readback, but the ACPU status stays zero
after clock enable. Driver 1-4 stops at the assumed reset release check before clock enable. The RTD1395 Linux reset binding does not
define this bit. Driver 1-5 uses the vendor clock startup command, without that
reset write. It retains the fixed RAM entry and the MIPS verification program.
Driver 1-5 passes clock readback. The ACPU publishes its first startup marker,
but it does not finish the instruction copies. Driver 1-6 adds MIPS load delays,
uses uncached readback, and reports the current copy address on failure.
HDMI and RPC checks remain pending.
Media startup remains explicit until the board tests pass. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Record test results without board identities or private storage data.
