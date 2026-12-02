Name: bpi-m4-board-support
Version: 2
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 6.%{bpi_recipe}.bpi_m4.fc45
Summary: Configuration and documentation for the original Banana Pi M4
License: GPL-2.0-or-later
Source0: bpi-m4-board-support.tar.gz
BuildArch: noarch
Requires: openssh-server
Requires: kmod

%description
Board configuration and first-boot instructions. User names, passwords, SSH
keys, host identities and root partition UUIDs are supplied by image provisioning.

%package -n bpi-m4-media-support
Summary: Explicit HDMI startup and diagnostics for BPI-M4
Requires: bpi-m4-board-support = %{version}-%{release}
Requires: bash
Requires: kmod

Requires: (bpi-m4-media-driver if bpi-m4-kernel-media)

%description -n bpi-m4-media-support
HDMI startup helper and support instructions. Start firmware only on user request.

%package -n bpi-m4-media
Summary: Minimal Media kernel bundle for BPI-M4
Requires: bpi-m4-kernel-mode(media)

%description -n bpi-m4-media
Installs the versioned Media kernel and its required boot support only.
Firmware download, HDMI diagnostics and playback packages are optional and
installed separately. Server stays selected until bpi-m4-mode media is run.
A physical power cycle is required. Both modes share the same Fedora root.

%prep
%setup -q -n bpi-m4-board-support

%install
cp -a payload/. "%{buildroot}/"

%files
%config(noreplace) /etc/ssh/sshd_config.d/10-bpi-m4.conf
%config(noreplace) /etc/modprobe.d/bpi-m4-peripherals.conf
%doc /usr/share/doc/bpi-m4/first-boot.md
%doc /usr/share/doc/bpi-m4/provenance.json
%license /usr/share/licenses/bpi-m4-board-support/COPYING

%files -n bpi-m4-media-support
%config(noreplace) /etc/modprobe.d/bpi-m4-media.conf
/usr/bin/bpi-m4-hdmi-start
%doc /usr/share/doc/bpi-m4/media-firmware.md

%files -n bpi-m4-media
