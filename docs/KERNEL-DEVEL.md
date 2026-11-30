# External kernel modules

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
For release checks, update `inputs.module-check.lock.json` with the selected
signed development RPM, hash, and exact ABI. Then request the native check:

```sh
make build PACKAGE=bpi-m4-module-checks
```

The COPR check verifies the locked RPM and builds against its prepared tree.
It checks module version data without rebuilding Linux.
See [build maintenance](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BUILD.md).
