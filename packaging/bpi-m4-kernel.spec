# Preserve the selected default in the SRPM; --with/--without media can override it.
Source98: bpi-build-profile
%bcond media %["%(cat %{SOURCE98})" == "media"]
%if %{with media}
%global bpi_profile media
%else
%global bpi_profile server
%endif
%bcond cross %["%{_host_cpu}" != "aarch64"]
Source95: kernel-update-release
%global bpi_update_release %(cat %{SOURCE95})
# Cross builds must not run host architecture stripping or dependency scanners.
%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
%global _buildshell /bin/bash
%if %{with media}
Name: bpi-m4-kernel-media
%else
Name: bpi-m4-kernel
%endif
Version: 7.3.5
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
%if %{with media}
%global bpi_kernel_base %{bpi_update_release}.bpi_m4.media
%else
%global bpi_kernel_base %{bpi_update_release}.bpi_m4
%endif
%global bpi_kernel_release %{version}-%{bpi_kernel_base}
Release: %{bpi_update_release}%{?dist}
%global bpi_artifact_dir %{_prefix}/lib/bpi-m4/kernels/%{bpi_kernel_release}
%global bpi_doc_dir %{_datadir}/doc/%{name}/%{bpi_kernel_release}
%global bpi_license_dir %{_datadir}/licenses/%{name}/%{bpi_kernel_release}
%global bpi_localversion LOCALVERSION=
%if %{with cross}
%global bpi_cross CROSS_COMPILE=aarch64-linux-gnu-
%else
%global bpi_cross %{nil}
%endif
%global bpi_make_args ARCH=arm64 %{bpi_cross} %{bpi_localversion}
Summary: Matched Linux kernel, DTB and modules for BPI-M4 (%{bpi_profile})
License: GPL-2.0-only
URL: https://www.kernel.org/
Source0: linux-%{version}.tar.xz
Source1: bpi-m4-kernel-inputs.tar.gz
Source2: kernel.required.config
Patch10: 10-secondary-cpus.patch
Patch20: 20-sb2-barriers.patch
Patch30: 30-watchdog-restart.patch
Patch40: 40-board-integration.patch
Patch50: 0038-usb-dwc3-rtk-apply-the-RTD1395-quirk-by-compatible.patch
Patch51: 0039-phy-realtek-usb2-fix-the-PHY-register-of-the-second-.patch
Patch60: mmc-readonly-core.patch
Patch61: gpio-shared-iso.patch
Patch70: 50-emmc-clock-handoff.patch
Patch71: 60-emmc-bounded-write.patch
Patch72: 61-emmc-write-completion.patch
Patch73: 62-emmc-metadata-writes.patch
Patch74: 63-emmc-no-erase-queues.patch
Patch80: 80-rtd1395-sfc.patch
%if %{with media}
Patch90: firmware-display.patch
%endif
%if %{with cross}
BuildRequires: gcc-aarch64-linux-gnu
BuildRequires: binutils-aarch64-linux-gnu
%else
BuildRequires: binutils
%endif
BuildRequires: gcc
BuildRequires: make
BuildRequires: bc
BuildRequires: bison
BuildRequires: flex
BuildRequires: elfutils-libelf-devel
BuildRequires: openssl-devel
BuildRequires: perl
BuildRequires: kmod
BuildRequires: patch
BuildRequires: xz
BuildRequires: jq
BuildRequires: dtc
AutoReqProv: no
Requires: kmod
Provides: bpi-m4-kernel-uname-r(%{bpi_kernel_release})
Provides: kernel-uname-r = %{bpi_kernel_release}
Provides: installonlypkg(kernel)
Provides: bpi-m4-kernel-mode(%{bpi_profile})
Requires: bpi-m4-sd-boot >= 2-6
Requires(posttrans): bpi-m4-sd-boot
Requires(preun): bpi-m4-sd-boot
Requires(post): coreutils

%description
Linux and its exact matching modules, with source-prepared RTD1395 board ports.
Boot artifacts form an immutable versioned bundle under %{_prefix}/lib/bpi-m4.
The transaction selects it through extlinux. Installation never writes SPI,
the FAT boot partition or eMMC, or reboots the device.

%if %{without cross}
%package devel
Summary: Prepared external-module build tree for %{bpi_kernel_release}
AutoReqProv: no
Requires: kernel-uname-r = %{bpi_kernel_release}
Provides: kernel-devel-uname-r = %{bpi_kernel_release}
Provides: installonlypkg(kernel)

%description devel
Matching prepared ARM64 kernel tree, configuration, symbols and native build
helpers for external modules. Install a native compiler and make separately.

%endif

%prep
%autosetup -N -n linux-%{version} -a 1 -p1
inputs=bpi-m4-kernel-inputs
port="$inputs/src/linux/peripherals"
# Authenticate the pristine imports before copying or applying media changes.
(
  cd "$port"
  jq -r 'to_entries[] | "\(.value)  \(.key)"' import-sha256.json | sha256sum --check --strict
)
for file in bpi-m4-sd-cmd18.c write-policy.h; do
  install -Dpm0644 "$inputs/src/linux/mmc/$file" "drivers/mmc/host/$file"
done
install -Dpm0644 "$inputs/src/linux/spi-nor/rtd1395-sfc.c" drivers/mtd/spi-nor/controllers/rtd1395-sfc.c
install -Dpm0644 "$inputs/src/linux/ethernet/rtd1395-ethernet.c" drivers/net/ethernet/realtek/bpi-m4-ethernet.c
cp -a "$port/drivers/." .
board=arch/arm64/boot/dts/realtek/bpi-m4-fc.dts
install -Dpm0644 "$inputs/src/linux/board.dts" "$board"
install -pm0644 "$inputs/config/kernel.config" .config
%if %{with media}
install -pm0644 "$inputs/src/linux/media/acpu-start.h" sound/realtek-rtd129x-acpu/acpu-start.h
install -pm0644 "$inputs/src/linux/media/acpu-bootstrap.h" sound/realtek-rtd129x-acpu/acpu-bootstrap.h
install -pm0644 "$inputs/src/linux/media/acpu-md.h" sound/realtek-rtd129x-acpu/acpu-md.h
%endif
# Imported audio sources must exist before the conditional media patch applies.
%autopatch -p1
printf '\n' >>"$board"
cat "$port/board-fc.dtsi" >>"$board"
bash scripts/kconfig/merge_config.sh -m .config "$port/fc.config"
%if %{with media}
printf '\n' >>"$board"
cat "$inputs/src/linux/media/board-media.dtsi" >>"$board"
%else
printf '\n' >>"$board"
cat "$inputs/src/linux/board-server.dtsi" >>"$board"
%endif

%build
unset CFLAGS CXXFLAGS CPPFLAGS LDFLAGS
test '%{_target_cpu}' = aarch64
scripts/config --set-str LOCALVERSION '-%{bpi_kernel_base}'
make %{bpi_make_args} olddefconfig
required_failed=0
while IFS= read -r option; do
  grep -Fxq -- "$option" .config || { echo "Unresolved required kernel option: $option" >&2; required_failed=1; }
done < "%{SOURCE2}"
test "$required_failed" = 0
%make_build %{bpi_make_args} Image realtek/bpi-m4-fc.dtb modules

%install
set -eo pipefail
mkdir -p "%{buildroot}%{_prefix}/lib"
ln -s usr/lib "%{buildroot}/lib"
make %{bpi_make_args} modules_install INSTALL_MOD_PATH="%{buildroot}" DEPMOD=true
modules="%{buildroot}%{_prefix}/lib/modules/%{bpi_kernel_release}"
rm -f "$modules/build" "$modules/source"
depmod -b "%{buildroot}" "%{bpi_kernel_release}"
rm "%{buildroot}/lib"
dest="%{buildroot}%{bpi_artifact_dir}"
mkdir -p "$dest"
install -pm644 arch/arm64/boot/Image "$dest/Image"
install -pm644 arch/arm64/boot/dts/realtek/bpi-m4-fc.dtb "$dest/board.dtb"
install -pm644 .config "$dest/kernel.config"
install -pm644 Module.symvers "$dest/Module.symvers"
printf '%%s\n' '%{bpi_profile}' >"$dest/boot-profile"
config_sha=$(sha256sum "$dest/kernel.config" | cut -d ' ' -f 1)
symvers_sha=$(sha256sum "$dest/Module.symvers" | cut -d ' ' -f 1)
find "$modules" -type f -name '*.ko' -exec sha256sum --zero {} + | \
  jq -Rs --arg prefix "$modules/" \
    'split("\u0000") | map(select(length > 0) | {key: (.[66:] | ltrimstr($prefix)), value: .[:64]}) | from_entries' > module-hashes.json
jq -nS --arg release "%{bpi_kernel_release}" --arg version "%{version}" \
  --arg recipe "%{bpi_recipe}" --arg config "$config_sha" --arg symvers "$symvers_sha" --slurpfile modules module-hashes.json \
  '{release:$release, source_version:$version, recipe_id:$recipe, config_sha256:$config, module_symvers_sha256:$symvers, modules_sha256:$modules[0], hardware_validated:false}' > "$dest/kernel-manifest.json"
(cd "$dest"; sha256sum Image board.dtb kernel.config Module.symvers kernel-manifest.json >SHA256SUMS)
(cd "$dest"; sha256sum boot-profile >>SHA256SUMS)
install -Dpm644 COPYING "%{buildroot}%{bpi_license_dir}/COPYING"
install -Dpm644 bpi-m4-kernel-inputs/provenance.json "%{buildroot}%{bpi_doc_dir}/provenance.json"

%if %{without cross}
devel="%{buildroot}%{_usrsrc}/kernels/%{bpi_kernel_release}"
mkdir -p "$devel"
# Preserve all Kbuild/Makefiles and headers, including internal board-driver headers.
find . -type f \( -name Makefile -o -name 'Makefile.*' -o -name Kbuild -o -name 'Kbuild.*' -o -name '*.h' -o -name '*.lds' -o -name '*.lds.S' \) -print0 | tar --null -T - -cf - | tar -C "$devel" -xf -
cp -a include scripts "$devel/"
mkdir -p "$devel/arch/arm64"
cp -a arch/arm64/include "$devel/arch/arm64/"
mkdir -p "$devel/arch/arm64/tools"
cp -a arch/arm64/tools/. "$devel/arch/arm64/tools/"
cp -a .config Module.symvers "$devel/"
ln -s "%{_usrsrc}/kernels/%{bpi_kernel_release}" "$modules/build"
%endif

%check
set -eo pipefail
%if %{with media}
test "$(fdtget -t x "%{buildroot}%{bpi_artifact_dir}/board.dtb" /reserved-memory/acpu-vectors@0 reg)" = '0 3000'
%endif
test "$(make -s %{bpi_make_args} kernelrelease)" = "%{bpi_kernel_release}"
grep -Fq rtl8169_soc_driver System.map
dest="%{buildroot}%{bpi_artifact_dir}"
modules="%{buildroot}%{_prefix}/lib/modules/%{bpi_kernel_release}"
mapfile -d '' built_modules < <(find "$modules" -type f -name '*.ko' -print0)
test "${#built_modules[@]}" -gt 0
test -s "$modules/kernel/drivers/mtd/spi-nor/controllers/rtd1395-sfc.ko"
test "$(fdtget -t x "$dest/board.dtb" /soc@0/flash-controller@9801a800 reg)" = '9801a800 2c 88100000 1000000'
test "$(fdtget -t s "$dest/board.dtb" /soc@0/flash-controller@9801a800 compatible)" = 'realtek,rtd1395-sfc'
test "$(fdtget -t x "$dest/board.dtb" /soc@0 ranges)" = '0 0 1f000 88100000 88100000 1000000 98000000 98000000 68000000'

for module in "${built_modules[@]}"; do
  vermagic=$(modinfo -F vermagic "$module")
  case "$vermagic" in
    "%{bpi_kernel_release} "*) ;;
    *) echo "Kernel module ABI mismatch: $module" >&2; exit 1;;
  esac
done
test "$(od -An -tx1 -j56 -N4 "$dest/Image" | tr -d '[:space:]')" = 41524d64
test "$(od -An -tx1 -N4 "$dest/board.dtb" | tr -d '[:space:]')" = d00dfeed
%if %{without media}
memory_status=disabled
%else
memory_status=okay
%endif
for node in audio@2600000 media@3200000 acpu@f900000; do
  test "$(fdtget -t s -d okay arch/arm64/boot/dts/realtek/bpi-m4-fc.dtb "/reserved-memory/$node" status)" = "$memory_status"
done
test "$(fdtget -t s arch/arm64/boot/dts/realtek/bpi-m4-fc.dtb /chosen bananapi,boot-profile)" = '%{bpi_profile}'

%if %{without cross}
smoke=$(mktemp -d)
printf 'obj-m := smoke.o\n' >"$smoke/Makefile"
printf '#include <linux/module.h>\nstatic int __init smoke_init(void) { return 0; }\nstatic void __exit smoke_exit(void) {}\nmodule_init(smoke_init); module_exit(smoke_exit);\nMODULE_LICENSE("GPL");\n' >"$smoke/smoke.c"
make -C "%{buildroot}%{_usrsrc}/kernels/%{bpi_kernel_release}" %{bpi_make_args} M="$smoke" modules
test "$(modinfo -F vermagic "$smoke/smoke.ko" | cut -d ' ' -f1)" = '%{bpi_kernel_release}'
test -f "%{buildroot}%{_usrsrc}/kernels/%{bpi_kernel_release}/drivers/mmc/core/card.h"
rm -rf "$smoke"
%endif

%files
%{_prefix}/lib/modules/%{bpi_kernel_release}
%if %{without cross}
%exclude %{_prefix}/lib/modules/%{bpi_kernel_release}/build
%endif
%{bpi_artifact_dir}
%doc %{bpi_doc_dir}
%license %{bpi_license_dir}

%if %{without cross}
%files devel
%{_usrsrc}/kernels/%{bpi_kernel_release}
%{_prefix}/lib/modules/%{bpi_kernel_release}/build
%endif

%post -p /bin/bash
# Keep an incoming ABI during reinstall; /run markers are transaction-local.
mkdir -p /run/bpi-m4-kernel-updates
printf '%%s\n' "$PPID" >/run/bpi-m4-kernel-updates/installing-%{bpi_kernel_release}

%posttrans -p /bin/bash
%{_sbindir}/bpi-m4-bootctl add '%{bpi_kernel_release}'
status=$?
rm -f /run/bpi-m4-kernel-updates/installing-%{bpi_kernel_release}
exit "$status"

%preun -p /bin/bash
# Other installed kernel versions also contribute to RPM's $1 count. Preserve
# this ABI only when its incoming installation belongs to this RPM process.
marker=/run/bpi-m4-kernel-updates/installing-%{bpi_kernel_release}
if [[ $1 -gt 0 && -f $marker && $(cat "$marker") == "$PPID" ]]; then
    exit 0
fi
%{_sbindir}/bpi-m4-bootctl remove '%{bpi_kernel_release}'

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 7.3.5-26
- Build the Server and Media kernel bundles from pinned Linux 7.3.5.
