# Roadmap

Use COPR Git builds for release packages. Keep a working Server kernel during tests.
A build pass does not prove that a feature works on the board.

| Item | Status | Complete when |
| --- | --- | --- |
| Fedora kernel features | Complete | ACL, file capabilities, audit, ZRAM, PSI, BPF, nftables, and NFS client support pass board checks. |
| Kernel release names | Complete | Short names work with existing boot bundles. RPM metadata retains the source ID. |
| Media firmware startup | Passed on the 2 GiB test board | ACPU starts after a cold boot. RPC checks pass. Linux creates the HDMI DRM card. |
| Driver-only Media RPM | Complete | COPR builds the module against the exact published Media ABI. DNF installs it. |
| HDMI and Wayland desktop | Passed on the 2 GiB test board | Display output, USB input, local seat access, and a Wayland compositor work together. |
| USB device enumeration | Partly tested | The reported hub port works with the test device, or the failure is isolated to hardware. |
| HDMI audio | Tone test passed; cold boot pending | Audio playback works after the display test and survives a cold boot. |
| Desktop startup at boot | In test | The optional Xfce metapackage starts the user session after HDMI on a physical cold boot. Server mode skips it. |
| eMMC boot and writes | Deferred | Boot without SD and storage integrity pass in separate tests. |

Media 23 passes the Fedora feature checks. The kernel and driver RPMs install
through DNF. The driver builds against the exact published Media kernel ABI.
USB mouse input works. The reported USB failure on hub port 6 remains open.

Driver 1-6 passes a cold boot test with Media 23. The board passes MD RAM
copy, completion, and clock readback checks. The ACPU verifies its low RAM
instructions before firmware entry. Firmware RPC starts and Linux creates the
HDMI DRM card. Labwc and Foot run in an active Wayland session with software
rendering at 1920x1080. The user confirms the TV image and mouse movement.
These results apply to the 2 GiB test board. Other boards need the same checks.

Firmware startup stays explicit during qualification. Do not unload or
restart ACPU firmware after failed startup. Use a physical cold boot.
Check firmware RPC, the HDMI DRM card, and Wayland output on each supported
board. Audio cold boot and long-term stability tests remain open. Record results without
private board identifiers.

The HDMI audio module must load after firmware startup. The Xfce desktop metapackage
is optional. See [desktop and audio instructions](DESKTOP.md).

The existing HDMI playback module passes the stereo tone test through
PipeWire. The user confirms sound on the TV and YouTube Shorts playback with audio. This test does not qualify
all sample formats, other boards, or long-term playback.
