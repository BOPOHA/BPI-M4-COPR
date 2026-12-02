%global debug_package %{nil}
%global _buildshell /bin/bash
Name: bpi-m4-media-driver
Version: 1
Release: 8%{?dist}
Summary: BPI-M4 ACPU driver for the current Media kernel
License: GPL-2.0-or-later
ExclusiveArch: aarch64
Source0: kernel-devel.rpm
Source1: kernel-devel.sha256
Source2: kernel-release
Source3: kernel-devel-input.json
Source4: bpi-m4-media-driver.tar.gz
Source99: bpi-build-id
%global bpi_kernel_release KERNEL_ABI
Requires: kernel-uname-r = %{bpi_kernel_release}
Requires(posttrans): kmod
Requires(postun): kmod
BuildRequires: gcc
BuildRequires: make
BuildRequires: binutils
BuildRequires: kmod
BuildRequires: rpm
BuildRequires: cpio
BuildRequires: patch

%description
Builds the ACPU driver against a signed Media kernel development RPM.
The package requires the exact kernel ABI and updates the module search path.
Firmware startup stays explicit. No firmware binary is included.

%prep
%setup -q -T -b 4 -n bpi-m4-media-driver
set -euo pipefail
mkdir tree
cp %{SOURCE0} %{SOURCE1} .
sha256sum --check --strict kernel-devel.sha256
rpm2cpio kernel-devel.rpm | (cd tree; cpio --quiet -idm --no-absolute-filenames)
patch --batch --fuzz=0 -p1 <firmware-display.patch
printf 'obj-m := rtd129x-acpu.o\nrtd129x-acpu-y := acpu-rpc.o\n' >sound/realtek-rtd129x-acpu/Makefile

%build
set -euo pipefail
test "$(uname -m)" = aarch64
release=$(cat %{SOURCE2})
tree="$PWD/tree/usr/src/kernels/$release"
make -C "$tree" M="$PWD/sound/realtek-rtd129x-acpu" modules

%check
set -euo pipefail
release=$(cat %{SOURCE2})
module=sound/realtek-rtd129x-acpu/rtd129x-acpu.ko
test "$(modinfo -F vermagic "$module" | cut -d ' ' -f1)" = "$release"
test "$(modinfo -F name "$module")" = rtd129x_acpu
printf 'ACPU module built for kernel ABI: %%s\n' "$release"

%install
install -Dpm0644 sound/realtek-rtd129x-acpu/rtd129x-acpu.ko %{buildroot}%{_prefix}/lib/modules/%{bpi_kernel_release}/updates/bpi-m4/rtd129x-acpu.ko
install -Dpm0644 startup-provenance.json %{buildroot}%{_datadir}/doc/%{name}/startup-provenance.json
install -Dpm0644 %{SOURCE3} %{buildroot}%{_datadir}/doc/%{name}/kernel-devel-input.json
install -Dpm0644 %{SOURCE99} %{buildroot}%{_datadir}/doc/%{name}/build-id

%posttrans
/sbin/depmod -a %{bpi_kernel_release}

%postun
if test -d %{_prefix}/lib/modules/%{bpi_kernel_release}; then
    /sbin/depmod -a %{bpi_kernel_release}
fi

%files
%license COPYING
%doc %{_datadir}/doc/%{name}
%{_prefix}/lib/modules/%{bpi_kernel_release}/updates/bpi-m4/rtd129x-acpu.ko

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 1-8
- Build the ACPU driver against the exact Media kernel ABI.
