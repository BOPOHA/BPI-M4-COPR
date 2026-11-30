# BPI-M4-COPR

OS RPM sources for native ARM64 COPR Git pull builds and repository hosting.
No sibling checkout or submodule is required.

Use `make configure` to reconcile COPR sources, `make build PACKAGE=bpi-m4-kernel`
to request a native build, and `make checks` to run the regression package on
COPR. These commands require an authenticated COPR CLI and jq. `make test` runs
local regressions when their compiler and RPM tooling are already installed.
No script starts sudo or authentication prompts.

See [boot contract](docs/BOOT-CONTRACT.md) and [source provenance](docs/PROVENANCE.md).
Native ARM64 pull builds and hardware results are recorded in [validation](docs/VALIDATION.md).

Licensing: extracted code retains GPL/LGPL and imported notices. Selected new
standalone files use [As-Is Noncommercial terms](licenses/As-Is-Noncommercial.txt).
See [license scope](LICENSE.md).

[COPR build workflow and SPEC toggles](docs/BUILD-PATHS.md).


[COPR Git pull builds](docs/COPR-PULL.md) use the checked-in `.copr/Makefile`
with source method `make_srpm`; COPR prepares SRPMs from this repository itself.

Kernel r9 enables SD expansion settings by default in Server and Media; IMAGE
needs no extra boot arguments. With `cloud-utils-growpart` and `e2fsprogs`
installed, run on the board:

```sh
sudo growpart /dev/mmcblk0 1
sudo resize2fs /dev/mmcblk0p1
df -h /
```

Media r8 passed both operations with explicit test options, producing a 29G
root filesystem on a 32 GB card. See [first boot and expansion](docs/FIRST-BOOT.md)
for the measured output and r8-to-r9 upgrade instructions.

[Writable eMMC implementation TODO](docs/EMMC-RW.md) records the current
read-only driver, authorized development-board tests and the steps to an
internal-eMMC OS root. SPI reader and IMAGE installation are separate work.

`make clean` removes `cache/`, `work/`, `out/` and Python bytecode caches in
`bpi_packaging/` and `tests/`. The existing RPM cleanup helper handles read-only
extracted directories. Personal configuration and local settings are preserved.
