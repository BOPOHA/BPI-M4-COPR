# Support status

These results apply to the BPI-M4 with 2 GiB DDR4 RAM.

| Function | Status |
| --- | --- |
| Fedora boot from SD and kernel updates | Tested. |
| ACPU firmware startup after a cold boot | Tested. |
| HDMI display at 1920x1080 and USB mouse input | Tested with a Wayland session. |
| Stereo HDMI audio through PipeWire | Tested with a tone and browser video. |
| Desktop rendering and video decoding | Software only. |

Open work:

- Test Xfce desktop and audio startup from a physical cold boot.
- Test long playback and other board variants.
- Check the reported USB hub port 6 failure.
- Implement hardware video decoding.
- Test eMMC boot and writes. The supported root filesystem remains on SD.

Use [desktop and audio](DESKTOP.md) for installation.
Keep a working Server kernel. Repeat the board tests after startup changes.
