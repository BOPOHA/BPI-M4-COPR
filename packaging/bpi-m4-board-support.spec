Name: bpi-m4-board-support
Version: 2
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 10.%{bpi_recipe}.bpi_m4%{?dist}
Summary: Configuration and documentation for the original Banana Pi M4
License: GPL-2.0-or-later
Source0: bpi-m4-board-support.tar.gz
BuildArch: noarch
BuildRequires: systemd-rpm-macros
Requires: openssh-server
Requires: kmod

%description
Board configuration and first-boot instructions. User names, passwords, SSH
keys, host identities and root partition UUIDs are supplied by image provisioning.

%package -n bpi-m4-media-support
Summary: HDMI firmware and audio startup for BPI-M4
Requires: bpi-m4-board-support = %{version}-%{release}
Requires: bash
Requires: kmod

Requires: (bpi-m4-media-driver if bpi-m4-kernel-media)
%{?systemd_requires}

%description -n bpi-m4-media-support
HDMI and audio startup helper with a firmware service.
The service starts only when requested by the user or a desktop package.

%package -n bpi-m4-media
Summary: Minimal Media kernel bundle for BPI-M4
Requires: bpi-m4-kernel-mode(media)

%description -n bpi-m4-media
Installs the versioned Media kernel and its required boot support only.
Firmware download, HDMI diagnostics and playback packages are optional and
installed separately. Server stays selected until bpi-m4-mode media is run.
A physical power cycle is required. Both modes share the same Fedora root.

%package -n bpi-m4-meta-xfce
Summary: Xfce Wayland desktop for the BPI-M4 Media profile
Requires: bpi-m4-media-support = %{version}-%{release}
Requires: bpi-m4-media
Requires: bpi-m4-kernel
Requires: bpi-m4-media-firmware
Requires: bash
Requires: coreutils
Requires: kbd
Requires: dbus-daemon
Requires: labwc
Requires: xfce4-session
Requires: xfce4-panel
Requires: xfdesktop
Requires: xfce4-settings
Requires: xfconf
Requires: Thunar
Requires: xfce4-terminal
Requires: xfce4-appfinder
Requires: xfce4-notifyd
Requires: xfce4-power-manager
Requires: xfce-polkit
Requires: adwaita-icon-theme
Requires: default-fonts-core-sans
Requires: pipewire
Requires: pipewire-alsa
Requires: pipewire-pulseaudio
Requires: wireplumber
Requires: alsa-utils
Requires: xdg-desktop-portal-wlr
Requires: xdg-desktop-portal-gtk
Requires: falkon
%{?systemd_requires}

%description -n bpi-m4-meta-xfce
Installs Xfce, Labwc, audio support, and a browser for the Media profile.
The desktop uses Wayland and software rendering. The preset enables startup
for the existing fedora account. No account is created by this package.
Firmware download and Media selection stay manual on an installed board.
IMAGE uses the packaged setup helper when it includes this metapackage.

%prep
%setup -q -n bpi-m4-board-support

%install
cp -a payload/. "%{buildroot}/"

%post -n bpi-m4-media-support
%systemd_post bpi-m4-hdmi.service

%preun -n bpi-m4-media-support
%systemd_preun bpi-m4-hdmi.service

%postun -n bpi-m4-media-support
%systemd_postun bpi-m4-hdmi.service

%post -n bpi-m4-meta-xfce
%systemd_post bpi-m4-desktop@.service

%preun -n bpi-m4-meta-xfce
%systemd_preun bpi-m4-desktop@.service

%postun -n bpi-m4-meta-xfce
%systemd_postun bpi-m4-desktop@.service

%files
%config(noreplace) %{_sysconfdir}/ssh/sshd_config.d/10-bpi-m4.conf
%config(noreplace) %{_sysconfdir}/modprobe.d/bpi-m4-peripherals.conf
%doc %{_datadir}/doc/bpi-m4/first-boot.md
%doc %{_datadir}/doc/bpi-m4/provenance.json
%license %{_datadir}/licenses/bpi-m4-board-support/COPYING

%files -n bpi-m4-media-support
%config(noreplace) %{_sysconfdir}/modprobe.d/bpi-m4-media.conf
%{_bindir}/bpi-m4-hdmi-start
%{_unitdir}/bpi-m4-hdmi.service
%doc %{_datadir}/doc/bpi-m4/media-firmware.md

%files -n bpi-m4-media

%files -n bpi-m4-meta-xfce
%{_bindir}/bpi-m4-wayland-session
%{_libexecdir}/bpi-m4-image-setup
%{_unitdir}/bpi-m4-desktop@.service
%{_presetdir}/10-bpi-m4-xfce.preset
%{_datadir}/bpi-m4/xfce
%{_datadir}/wayland-sessions/bpi-m4-xfce.desktop
%doc %{_datadir}/doc/bpi-m4/desktop.md

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2-10
- Keep board configuration, Media support, and the optional Xfce metapackage.
