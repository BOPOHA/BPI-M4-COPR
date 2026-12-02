# Build and release maintenance

COPR is the release build service for this repository.
It pulls Git and creates the SRPM internally with method `make_srpm`.
Board packages use `fedora-45-aarch64` in `vorona/bpi-m4`.
`make configure` excludes `*-x86_64` for board packages.
The separate host recovery package uses both architectures.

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

SPI firmware and updater packages are built from their own repositories:

- [SPI build instructions](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/BUILD.md).
- [SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools).
- [SPI-recovery](https://github.com/BOPOHA/BPI-M4-SPI-recovery).

Build `bpi-m4-spi-devel` before `bpi-m4-spi`.
Board users install only the firmware and tools packages.
The recovery package is built for `x86_64` and `aarch64`.
It contains no vendor firmware or board backups.

## Release versions

COPR recipes use `%{bpi_recipe}`, a hash of the recipe files, and `%{?dist}`
in `Release`. Kernel packages use the numeric
`packaging/kernel-update-release` as the update revision.
SPI packages use `git` and the 12-character Git revision from
`source-revision`. Keep these schemes when you edit a SPEC.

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

Kernel revisions identify the ABI. Keep the required Fedora options in both
profiles. Keep the tracing dependencies of BPF security support.
Use a full kernel build for configuration or ABI changes.
Use [driver-only updates](KERNEL-DEVEL.md) for ACPU module changes.
See [source provenance](PROVENANCE.md) for the firmware startup references.

If a successful RPM build is absent from current repository metadata, request
repository regeneration and wait for publication:

```sh
copr-cli regenerate-repos vorona/bpi-m4
```

A build pass and repository publication are separate steps.
