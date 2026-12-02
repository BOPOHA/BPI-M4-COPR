#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Select and verify the current development RPM in the COPR source worker.
set -Eeuo pipefail
[[ ${BPI_COPR_SOURCE:-0} == 1 ]] || { echo 'Run this script in the COPR source worker.' >&2; exit 1; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$repo"
work="$repo/work/rpms/module-checks"
./scripts/clean-rpm-work.bash "$work"
./scripts/prepare-kernel-devel.bash inputs.module-check.json "$work"
cp "$work/SOURCES/kernel-devel-input.json" "$work/SOURCES/module-check-input.json"
cp licenses/GPL-2.0.txt "$work/SOURCES/GPL-2.0.txt"
id=$({ sha256sum packaging/bpi-m4-module-checks.spec scripts/prepare-module-check.bash scripts/prepare-kernel-devel.bash "$work/SOURCES/module-check-input.json" "$work/SOURCES/GPL-2.0.txt"; } | sha256sum)
./scripts/build-srpm.bash "$repo/packaging/rpkg.conf" "$repo/packaging/bpi-m4-module-checks.spec" "$work" "${id:0:12}" server 1
mkdir -p out/srpms
srpms=("$work/srpm-result/"*.src.rpm)
cp "${srpms[0]}" out/srpms/module-checks.src.rpm
