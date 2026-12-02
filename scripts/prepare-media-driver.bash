#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Prepare a Media driver source RPM without a full Linux source archive.
set -Eeuo pipefail
[[ ${BPI_COPR_SOURCE:-0} == 1 ]] || { echo 'Run this script in the COPR source worker.' >&2; exit 1; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$repo"
work="$repo/work/rpms/media-driver"
./scripts/clean-rpm-work.bash "$work"
./scripts/prepare-kernel-devel.bash inputs.media-driver.json "$work"
release=$(cat "$work/SOURCES/kernel-release")
[[ $release == *.bpi_m4.media ]] || { echo 'A Media kernel development RPM is required.' >&2; exit 1; }
tree="$work/prepared/bpi-m4-media-driver"
mkdir -p "$tree/sound"
cp -a src/linux/peripherals/drivers/sound/realtek-rtd129x-acpu "$tree/sound/"
cp src/linux/media/acpu-start.h src/linux/media/acpu-md.h src/linux/media/acpu-bootstrap.h "$tree/sound/realtek-rtd129x-acpu/"
cp src/linux/media/firmware-display.patch src/linux/media/startup-provenance.json "$tree/"
cp licenses/GPL-2.0.txt "$tree/COPYING"
tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner \
    -C "$work/prepared" -czf "$work/SOURCES/bpi-m4-media-driver.tar.gz" bpi-m4-media-driver
id=$({ sha256sum packaging/bpi-m4-media-driver.spec scripts/prepare-media-driver.bash scripts/prepare-kernel-devel.bash "$work/SOURCES/bpi-m4-media-driver.tar.gz" "$work/SOURCES/kernel-devel-input.json"; } | sha256sum)
prepared_spec="$work/prepared/bpi-m4-media-driver.spec"
sed "s/^%global bpi_kernel_release KERNEL_ABI$/%global bpi_kernel_release $release/" packaging/bpi-m4-media-driver.spec >"$prepared_spec"
./scripts/build-srpm.bash "$repo/packaging/rpkg.conf" "$prepared_spec" "$work" "${id:0:12}" media 1
mkdir -p out/srpms
shopt -s nullglob
srpms=("$work/srpm-result/"*.src.rpm)
cp "${srpms[0]}" out/srpms/media-driver.src.rpm
