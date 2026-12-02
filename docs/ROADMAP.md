# Roadmap

Use COPR Git builds for release packages. Keep a working Server kernel during tests.
A build pass does not prove that a feature works on the board.

| Item | Status | Complete when |
| --- | --- | --- |
| Fedora kernel features | In progress | ACL, file capabilities, audit, ZRAM, PSI, BPF, nftables, and NFS client checks pass on the board. |
| Kernel release names | In progress | Short names select correctly with existing boot bundles. RPM metadata retains the source identity. |
| Media firmware startup | In progress | The source-defined entry code starts ACPU after a cold boot, RPC replies pass, and Linux creates the HDMI DRM card. |
| HDMI and Wayland desktop | In progress | Display output, USB input, local seat access, and a Wayland compositor work together. |
| USB device enumeration | In progress | The reported hub port works with the test device, or the failure is isolated to hardware. |
| HDMI audio | Pending | Audio playback works after the display test and survives a cold boot. |
| eMMC boot and writes | Deferred | Boot without SD and storage integrity pass in separate tests. |

Media startup remains explicit until the board tests pass. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Record test results without board identities or private storage data.
