# Kernel updates and fallback selection

Kernel packages own versioned sources in `/usr/lib/bpi-m4/kernels/RELEASE`
and matching modules. `bpi-m4-sd-boot` owns the initramfs and boot manager.
The manager creates complete bundles in `/boot/bpi-m4/RELEASE` before changing
`/boot/extlinux/extlinux.conf`.

## Update

Run package changes manually in the board root terminal:

```sh
dnf --refresh upgrade
bpi-m4-bootctl verify
bpi-m4-bootctl list
bpi-m4-mode status
```

Check DNF and scriptlet errors before rebooting.
Keep a working kernel fallback.
An update advances the selected mode to its newest complete bundle.
Selection compares the upstream version and numeric package revision.
Installing another mode does not change the selected mode.
Kernel transactions do not write SPI or repartition storage.

## Select a release

Use a release name reported by `list`:

```sh
bpi-m4-bootctl set-default RELEASE
bpi-m4-bootctl verify
```

Replace `RELEASE` with the selected complete bundle name.
Use [Server/Media selection](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/MODES.md) to change the mode.
After Media firmware activation, shut down and physically power-cycle the board.

## Remove unused kernels

DNF retains versions through `installonly_limit`.
Server and Media have separate retained sets.
Review the proposed transaction before removal:

```sh
dnf remove --oldinstallonly
bpi-m4-bootctl list
bpi-m4-bootctl verify
```

The boot manager protects the running kernel, the last bundle, and the last
Server kernel. Removal also removes that release's generated bundle.
Automatic rollback after a failed boot is not implemented.

## Maintain boot data

Each bundle retains its matching initramfs snapshot.
Changes to initramfs input locks require a new boot-support release.
`/etc/bpi-m4/kernel-args` supplies additional kernel arguments.
Keep the arguments consistent with the selected card and kernel.
An unmanaged extlinux configuration blocks automatic activation.

See [build maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BUILD.md), [boot contract](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BOOT-CONTRACT.md), and
[external modules](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/KERNEL-DEVEL.md).

Kernel releases use `VERSION-REVISION.bpi_m4` for Server and
`VERSION-REVISION.bpi_m4.media` for Media. Existing names remain valid.
The package provenance and kernel manifest retain the source recipe ID.
The upstream version takes priority over the numeric package revision.
