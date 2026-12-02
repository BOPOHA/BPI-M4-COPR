# Build and release maintenance

COPR is the release build service for this repository.
It pulls Git and creates the SRPM internally with method `make_srpm`.
The native build chroot is `fedora-45-aarch64` in `vorona/bpi-m4`.
The same project also builds the host recovery CLI for `x86_64`.
`make configure` excludes `*-x86_64` for each board package.
Keep this package limit when you change COPR source settings.
A separate COPR project is not needed.

## Configure sources

Use an authenticated COPR CLI, Git, Make, and `jq`:

```sh
make configure
```

[packaging/copr-scm.json](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/packaging/copr-scm.json) defines each package and SPEC.
The source settings are:

| Field | Value |
| --- | --- |
| Source type | SCM repository. |
| SCM | Git. |
| URL | `https://github.com/BOPOHA/BPI-M4-COPR.git`. |
| Commit | `main`, or an exact commit for a reproducible rebuild. |
| SPEC | Package path from `copr-scm.json`. |
| SRPM method | `make_srpm`. |
| Webhook builds | Off; request a build explicitly. |

The source worker runs `.copr/Makefile` and `scripts/copr-srpm.bash`.
It installs source-preparation tools, verifies inputs, and prepares source archives.
Do not run that Makefile for host setup or upload a local SRPM.

## Request builds

Commit and push the source change first:

```sh
make build PACKAGE=bpi-m4-kernel
make build PACKAGE=bpi-m4-kernel-media
make build PACKAGE=bpi-m4-sd-boot
make checks
```

Use any package name listed in `copr-scm.json`.
The Media SPEC selects the Media profile from the shared kernel recipe.
The resulting source RPM contains the selected profile.
`make checks` runs the automated regression package in COPR.

## SPI package builds

SPI packages use the separate [SPI repository](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/BUILD.md)
and [tools repository](https://github.com/BOPOHA/BPI-M4-SPI-tools).
Build and publish `bpi-m4-spi-devel` before `bpi-m4-spi`.
The firmware SPEC uses the development RPM as a build dependency.
Board users install only `bpi-m4-spi` and `bpi-m4-spi-tools`.
The updater retains required early boot components from the board.

The separate [recovery repository](https://github.com/BOPOHA/BPI-M4-SPI-recovery)
provides `bpi-m4-spi-recovery` for the recovery computer.
It uses Git `main` and `make_srpm` in the same project.
Its native Fedora 45 builds use both `x86_64` and `aarch64`.
The RPM includes a udev rule. It contains no vendor firmware or board backups.

## Update inputs

| File | Input |
| --- | --- |
| `inputs.kernel.lock.json` | Linux archive, signature, and signer. |
| `inputs.initramfs.lock.json` | Signed runtime RPMs for the initramfs. |
| `inputs.media-codecs.lock.json` | FFmpeg sources and signed Fedora library inputs. |
| `inputs.module-check.json` | Repository and signing-key policy for the current development RPM. |
| `config/media-firmware.json` | Vendor download URL, size, and hash. |
| `packaging/kernel-update-release` | Numeric kernel package revision. |

Verify signatures and hashes before changing locks.
For Fedora RPMs, use a fixed signed Koji path when an update mirror removes a file.
Use `data/signed/KEYID/ARCH/FILENAME`. Keep the pinned hash and signer unchanged
when only the download URL changes.
Keep source notices and imported file manifests.
Keep `CONFIG_EXT4_FS_SECURITY=y` in the kernel and required settings.
Fedora RPMs need `security.capability` attributes on the ext4 root filesystem.
Increment `kernel-update-release` for each changed kernel release recipe.
Increment the SPEC `Release` for other package changes, including documentation.
Run the module check after the kernel RPM appears in repository metadata.
The source worker selects the current development RPM and records its exact ABI.
Check the IMAGE boot requirements before releasing a kernel.

The SPECs retain a cross-build option for source maintenance.
Release builds use native AArch64 tools. Native builds provide kernel-devel RPMs;
cross builds omit them because their executable helpers target the build host.

## Check a release

Check the COPR build log, source commit, package version, and `%check` result.
Check that the RPM appears in repository metadata.
Keep a working kernel fallback during board testing.
A successful build does not establish hardware behavior after a code change.

`make test` runs local regressions when development tools are available.
Run compilation and release checks in COPR.
`make clean` removes generated files and bytecode.

Do not reuse a kernel revision after changing its recipe. Short kernel release
names use that revision as the ABI identity. The manifest and package provenance
retain the recipe ID. Keep the required Fedora options in both kernel profiles.

The Media driver puts a MIPS startup program in the last 8 KiB of the reserved
5 MiB firmware region. This area is beyond the firmware file. Linux checks the
program and payload readback before clock release. The ACPU copies and verifies
its low DDR instructions through the MIPS uncached mapping. It stops on a failed
copy. It waits for the Linux acknowledgement before entering audio firmware.
`startup-provenance.json` records the reference sources.

The MD normal-RAM copy test checks queue completion and data. An MD read from
the low ROM window is not used to approve ACPU instructions. The driver keeps the vendor entry at `0xa0002000`. A bounded MD transfer puts
its short jump in reserved low DDR. The jump enters the checked startup program.
Linux approves audio firmware only after the MIPS verification handshake. Keep startup explicit and retain
all resources until a physical cold boot after an uncertain result.
RTD1395 startup enables the ACPU clock at CRT offset `0x10`, bit 4, after
the secure handoff. Preserve other clock bits. The RTD1395 Linux reset binding
does not define an ACPU reset control. Do not write an inferred reset field.

Driver-only Media updates use the current native development RPM. See
[external kernel modules](KERNEL-DEVEL.md). These builds do not compile Linux.
Build the driver before updating the support package dependency.

If a successful RPM build is absent from current repository metadata, request
repository regeneration and wait for publication:

```sh
copr-cli regenerate-repos vorona/bpi-m4
```

A build pass and repository publication are separate steps.
