%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
%global _buildshell /bin/bash
Name: bpi-m4-sd-boot
Version: 2
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 7.%{bpi_recipe}.bpi_m4%{?dist}
Summary: Generic SD initramfs and atomic extlinux kernel activation for BPI-M4
License: GPL-2.0-or-later
Source0: bpi-m4-sd-boot-inputs.tar.gz
BuildRequires: python3
BuildRequires: rpm
BuildRequires: cpio
%bcond cross %["%{_host_cpu}" != "aarch64"]
%if %{with cross}
BuildRequires: qemu-user-static-aarch64
BuildRequires: binutils-aarch64-linux-gnu
%else
BuildRequires: binutils
%endif
BuildRequires: coreutils
BuildRequires: bash
BuildRequires: gzip
Requires: bash
Requires: coreutils
Requires: findutils
Requires: grep
Requires: sed
Requires: gzip
Requires: util-linux-core
AutoReqProv: no

%description
A kernel-independent initramfs discovers the root by PARTUUID and verifies the
board SD driver's detected CID, capacity and root write bounds before mounting.
The kernel RPM calls bpi-m4-bootctl to verify and install immutable versioned
boot bundles, then atomically update extlinux. Older bundles remain available
for manual fallback. This package does not flash firmware or reboot the board.

%prep
%setup -q -n bpi-m4-sd-boot-inputs

%build
set -euo pipefail
runtime="$PWD/runtime"
mkdir -p "$runtime/usr/bin" "$runtime/usr/lib" "$runtime/usr/lib64" artifacts
ln -s usr/bin "$runtime/bin"
ln -s usr/sbin "$runtime/sbin"
ln -s usr/lib "$runtime/lib"
ln -s usr/lib64 "$runtime/lib64"
ln -s bin "$runtime/usr/sbin"
for package in runtime-rpms/*.rpm; do
    payload=$(mktemp)
    rpm2cpio "$package" >"$payload"
    (cd "$runtime" && cpio --quiet -idm --no-absolute-filenames \
        --no-preserve-owner <"$payload")
    rm -f "$payload"
done
python3 -m bpi_packaging.initramfs "$runtime" "$PWD/artifacts/initramfs.img"
(cd artifacts && sha256sum initramfs.img initramfs-manifest.json >SHA256SUMS)

%install
dest="%{buildroot}%{_prefix}/lib/bpi-m4/sd-boot"
mkdir -p "$dest"
install -pm0644 artifacts/{initramfs.img,initramfs-manifest.json,SHA256SUMS} "$dest/"
install -Dpm0755 scripts/bpi-m4-bootctl "%{buildroot}%{_sbindir}/bpi-m4-bootctl"
install -Dpm0755 scripts/bpi-m4-mode "%{buildroot}%{_sbindir}/bpi-m4-mode"
install -Dpm0644 licenses/GPL-2.0.txt "%{buildroot}%{_datadir}/licenses/%{name}/COPYING"
install -Dpm0644 docs/KERNEL-UPDATES.md "%{buildroot}%{_datadir}/doc/%{name}/KERNEL-UPDATES.md"
install -Dpm0644 docs/MODES.md "%{buildroot}%{_datadir}/doc/%{name}/MODES.md"

%check
bash -n scripts/bpi-m4-bootctl
bash -n scripts/bpi-m4-mode
bash -n src/initramfs/init-sd
bash -n src/initramfs/sd-root.bash
(cd artifacts; sha256sum --check --strict SHA256SUMS)
gzip -t artifacts/initramfs.img

%files
%{_prefix}/lib/bpi-m4/sd-boot
%{_sbindir}/bpi-m4-bootctl
%{_sbindir}/bpi-m4-mode
%doc %{_datadir}/doc/%{name}
%license %{_datadir}/licenses/%{name}

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2-7
- Build the generic initramfs and atomic extlinux activation.
