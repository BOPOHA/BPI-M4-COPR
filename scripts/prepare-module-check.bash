#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Select and verify the current development RPM in the COPR source worker.
set -Eeuo pipefail
[[ ${BPI_COPR_SOURCE:-0} == 1 ]] || { echo 'Run this script in the COPR source worker.' >&2; exit 1; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$repo"
work="$repo/work/rpms/module-checks"
./scripts/clean-rpm-work.bash "$work"
mkdir -p "$work/SOURCES" "$work/srpm-result" "$work/keyring" "$work/repos" "$work/cache" "$work/log"
policy=inputs.module-check.json
repo_url=$(jq -er .repo_url "$policy")
package=$(jq -er .package "$policy")
arch=$(jq -er .arch "$policy")
releasever=$(jq -er .releasever "$policy")
key_url=$(jq -er .key_url "$policy")
key_sha256=$(jq -er .key_sha256 "$policy")
[[ $repo_url == https://* && $key_url == https://* && $key_sha256 =~ ^[0-9a-f]{64}$ ]]
[[ $package =~ ^[[:alnum:]-]+$ && $arch =~ ^[[:alnum:]_]+$ && $releasever =~ ^[0-9]+$ ]]
curl -fsSL --proto '=https' --proto-redir '=https' "$key_url" -o "$work/key.asc"
printf '%s  %s\n' "$key_sha256" "$work/key.asc" | sha256sum --check --status
rpm --dbpath "$work/keyring" --import "$work/key.asc"

# DNF selects the newest package version from current repository metadata.
dnf --releasever="$releasever" --forcearch="$arch" \
    --setopt=reposdir="$work/repos" --setopt=cachedir="$work/cache" \
    --setopt=logdir="$work/log" --setopt=persistdir="$work/persist" \
    --repofrompath="bpi-module-check,$repo_url" --repo=bpi-module-check \
    download --destdir="$work/SOURCES" "$package"
shopt -s nullglob
rpms=("$work/SOURCES/"*.rpm)
(( ${#rpms[@]} == 1 )) || { echo 'Exactly one development RPM is required.' >&2; exit 1; }
target="$work/SOURCES/kernel-devel.rpm"
mv -- "${rpms[0]}" "$target"
rpmkeys --dbpath "$work/keyring" --checksig "$target" | grep -F 'digests signatures OK'
[[ $(rpm -qp --qf '%{NAME}' "$target") == "$package" ]]
[[ $(rpm -qp --qf '%{ARCH}' "$target") == "$arch" ]]
release=$(rpm -qp --provides "$target" | sed -n 's/^kernel-devel-uname-r = //p')
[[ $release =~ ^[0-9][[:alnum:]_.+-]{0,127}$ ]]
printf '%s\n' "$release" >"$work/SOURCES/kernel-release"
(cd "$work/SOURCES"; sha256sum kernel-devel.rpm >kernel-devel.sha256)
digest=$(sha256sum "$target")
nevra=$(rpm -qp --qf '%{NEVRA}' "$target")
jq --arg release "$release" --arg nevra "$nevra" --arg sha256 "${digest%% *}" \
    '. + {release: $release, nevra: $nevra, rpm_sha256: $sha256}' \
    "$policy" >"$work/SOURCES/module-check-input.json"
printf 'Selected current development RPM: %s\nKernel ABI: %s\n' "$nevra" "$release"
id=$({ sha256sum packaging/bpi-m4-module-checks.spec scripts/prepare-module-check.bash "$work/SOURCES/module-check-input.json"; } | sha256sum)
./scripts/build-srpm.bash "$repo/packaging/rpkg.conf" "$repo/packaging/bpi-m4-module-checks.spec" "$work" "${id:0:12}" server 1
mkdir -p out/srpms
srpms=("$work/srpm-result/"*.src.rpm)
cp "${srpms[0]}" out/srpms/module-checks.src.rpm
