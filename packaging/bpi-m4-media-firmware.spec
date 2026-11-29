Name: bpi-m4-media-firmware
Version: 20190225
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 3.%{bpi_recipe}.bpi_m4.fc45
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
install -Dpm0755 scripts/bpi-m4-fetch-media-firmware "%{buildroot}/usr/sbin/bpi-m4-fetch-media-firmware"
install -Dpm0644 config/media-firmware.json "%{buildroot}/usr/share/bpi-m4/media-firmware.json"
install -Dpm0644 docs/MEDIA-FIRMWARE.md "%{buildroot}/usr/share/doc/%{name}/MEDIA-FIRMWARE.md"
install -Dpm0644 licenses/GPL-2.0.txt "%{buildroot}/usr/share/licenses/%{name}/COPYING"

%check
bash -n scripts/bpi-m4-fetch-media-firmware

%files
/usr/sbin/bpi-m4-fetch-media-firmware
/usr/share/bpi-m4/media-firmware.json
%doc /usr/share/doc/%{name}
%license /usr/share/licenses/%{name}
