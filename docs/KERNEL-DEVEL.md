# External kernel modules

License: BPI-M4 As-Is Noncommercial License, version 1.
See [licenses/As-Is-Noncommercial.txt](../licenses/As-Is-Noncommercial.txt).

Native COPR kernel builds provide a development RPM for the exact kernel ABI.
Cross builds omit it because their executable helpers target the build host.

Install matching tools in the board root terminal:

```sh
dnf install "kernel-devel-uname-r = $(uname -r)" gcc make
```

From the external module source directory, build as a regular user:

```sh
make -C "/usr/lib/modules/$(uname -r)/build" M="$PWD" modules
```

Keep fallback kernels installed.
For release checks, request the native check after the kernel RPM appears in
COPR repository metadata:

```sh
make build PACKAGE=bpi-m4-module-checks
```

The source worker selects the newest published Server development RPM with DNF.
It checks the pinned signing key, RPM signature, package name, and architecture.
It gets the exact ABI from the RPM. No kernel version or RPM URL is fixed in Git.
`inputs.module-check.json` sets the repository and signing-key policy.

The source RPM contains the selected development RPM, its hash, and ABI.
The result RPM records those inputs in `module-check-input.json` and reports
the module version check in `result.txt`.
It builds a module against that exact tree without rebuilding Linux.
An older unpublished or failed kernel build does not change this selection.
See [build maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BUILD.md).

## Media driver updates

`bpi-m4-media-driver` builds only the ACPU module. It uses the current signed
`bpi-m4-kernel-media-devel` RPM selected by DNF. The source worker records its
hash and exact ABI. The driver RPM requires that same kernel release.
It installs the module under `updates/bpi-m4` and runs `depmod`.
Firmware startup stays explicit. The RPM contains no firmware binary.

Build the driver first. After it appears in repository metadata, build the
support package to make DNF install the driver on systems with a Media kernel:

```sh
make build PACKAGE=bpi-m4-media-driver
make build PACKAGE=bpi-m4-board-support
```

On the board, update with:

```sh
dnf update --refresh
```

Use a physical cold boot after a Media driver update.
Do not unload or retry firmware after an uncertain DMA or startup result.
Use a full kernel build for kernel configuration, core, or ABI changes.
Do not use a development RPM from a different target kernel release.
