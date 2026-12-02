%global debug_package %{nil}
Name: bpi-m4-build-checks
Version: 1
Source99: bpi-build-id
%global bpi_recipe %(cat %{SOURCE99})
Release: 3.%{bpi_recipe}%{?dist}
Summary: Build regression checks for the BPI-M4 RPM tools
License: GPL-2.0-or-later
BuildArch: noarch
Source0: bpi-m4-build-checks.tar.gz
BuildRequires: gcc
BuildRequires: make
BuildRequires: git-core
BuildRequires: patch
BuildRequires: python3
BuildRequires: gnupg2
BuildRequires: rpm
BuildRequires: rpm-build
BuildRequires: jq
BuildRequires: gzip
BuildRequires: util-linux-core
BuildRequires: systemd

%description
Runs the Python regression suite and compiled controller harnesses inside the COPR buildroot.
This package records successful checks and is not installed into SD images.

%prep
%setup -q -n bpi-m4-build-checks

%build

%install
install -Dpm644 licenses/GPL-2.0.txt "%{buildroot}%{_datadir}/licenses/%{name}/COPYING"
mkdir -p "%{buildroot}%{_datadir}/doc/%{name}"

%check
bash tests/check-emmc-clock.bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
printf 'Regression suite passed in the COPR buildroot.\n' > "%{buildroot}%{_datadir}/doc/%{name}/checks.txt"

%files
%license %{_datadir}/licenses/%{name}
%doc %{_datadir}/doc/%{name}

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 1-3
- Run the regression suite in the COPR buildroot.
