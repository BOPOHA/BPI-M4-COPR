Name: bpi-m4-media-firmware
Version: 20190225
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 6.%{bpi_recipe}.bpi_m4%{?dist}
Summary: Explicit downloader for RTD1395 media firmware
License: GPL-2.0-or-later
Source0: bpi-m4-media-firmware-inputs.tar.gz
BuildRequires: bash
Requires: bash
Requires: curl
Requires: jq
Requires: coreutils
Requires: util-linux-core
BuildArch: noarch
AutoReqProv: no

%description
Installs a downloader and source metadata, not the proprietary firmware blob.
After installation, run bpi-m4-fetch-media-firmware explicitly to obtain the
pinned bluecore.audio directly from the vendor repository for local board use.
No firmware is downloaded by RPM scriptlets or started automatically.

%prep
%setup -q -n bpi-m4-media-firmware-inputs

%install
install -Dpm0755 scripts/bpi-m4-fetch-media-firmware "%{buildroot}%{_sbindir}/bpi-m4-fetch-media-firmware"
install -Dpm0644 config/media-firmware.json "%{buildroot}%{_datadir}/bpi-m4/media-firmware.json"
install -Dpm0644 docs/MEDIA-FIRMWARE.md "%{buildroot}%{_datadir}/doc/%{name}/MEDIA-FIRMWARE.md"
install -Dpm0644 licenses/GPL-2.0.txt "%{buildroot}%{_datadir}/licenses/%{name}/COPYING"

%check
bash -n scripts/bpi-m4-fetch-media-firmware

%files
%{_sbindir}/bpi-m4-fetch-media-firmware
%{_datadir}/bpi-m4/media-firmware.json
%doc %{_datadir}/doc/%{name}
%license %{_datadir}/licenses/%{name}

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 20190225-6
- Package the verified vendor firmware downloader.
