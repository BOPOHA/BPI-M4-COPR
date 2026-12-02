%global debug_package %{nil}
%global __os_install_post %{nil}
%global _buildshell /bin/bash
Name: bpi-m4-module-checks
Version: 1
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 4.%{bpi_recipe}%{?dist}
Summary: Native external-module test against a published BPI-M4 development RPM
License: GPL-2.0-or-later
Source0: kernel-devel.rpm
Source1: kernel-devel.sha256
Source2: kernel-release
Source3: module-check-input.json
Source4: GPL-2.0.txt
BuildRequires: gcc
BuildRequires: make
BuildRequires: binutils
BuildRequires: kmod
BuildRequires: rpm
BuildRequires: cpio
BuildRequires: coreutils

%description
Build-only regression artifact. Tests the operator's external-module workflow
using an extracted published native development RPM, without rebuilding Linux.

%prep
mkdir -p tree module
cp %{SOURCE0} %{SOURCE1} .
sha256sum --check --strict kernel-devel.sha256
rpm2cpio kernel-devel.rpm | (cd tree; cpio --quiet -idm --no-absolute-filenames)

%build
set -euo pipefail
test "$(uname -m)" = aarch64
release=$(cat %{SOURCE2})
tree="$PWD/tree/usr/src/kernels/$release"
printf 'obj-m := smoke.o\nccflags-y += -I%s/drivers/mmc/core\n' "$tree" >module/Makefile
cat >module/smoke.c <<'C'
#include <linux/module.h>
#include <linux/mmc/card.h>
#include <linux/mmc/host.h>
#include "card.h"
static int __init smoke_init(void) { return 0; }
static void __exit smoke_exit(void) {}
module_init(smoke_init); module_exit(smoke_exit);
MODULE_LICENSE("GPL");
C
# Exact operator command: no ARCH/CROSS_COMPILE/LOCALVERSION override.
make -C "$tree" M="$PWD/module" modules
test "$(modinfo -F vermagic module/smoke.ko | cut -d ' ' -f1)" = "$release"
printf 'Published native tree built smoke.ko with matching vermagic: %%s\n' "$release" >result.txt

%install
install -Dpm0644 result.txt %{buildroot}%{_datadir}/doc/%{name}/result.txt
install -Dpm0644 %{SOURCE3} %{buildroot}%{_datadir}/doc/%{name}/module-check-input.json
install -Dpm0644 %{SOURCE4} %{buildroot}%{_datadir}/licenses/%{name}/COPYING

%files
%license %{_datadir}/licenses/%{name}
%doc %{_datadir}/doc/%{name}

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 1-4
- Check an external module against the published development RPM.
