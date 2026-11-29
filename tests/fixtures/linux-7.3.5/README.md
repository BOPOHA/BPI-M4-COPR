These unmodified Linux 7.3.5 files come from the kernel.org source archive
`https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.5.tar.xz` used by the
native kernel RPM build. `sha256.json` records the extracted file hashes.

The capability test applies the production core/header patch and executes its
actual functions against stubbed hardware dependencies. The fixtures let the
small COPR regression package test these functions without downloading or
building a kernel. Refresh the fixtures from the authenticated source archive
when changing the kernel base version. Upstream SPDX notices are preserved.
