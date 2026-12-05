#!/usr/bin/env bash
#
# Builds the AUR packages from the committed state of this repository (HEAD), without a release: the source
# tarball of the PKGBUILD is made with `git archive` instead of downloaded. CI runs it; see RELEASING.md.
#
# Usage: packaging/aur/build-local.sh [<dir>] [<makepkg option>...]
#
#   <dir>               where to build (default, or "": a new temporary directory); the packages end up there
#   <makepkg option>    passed on to makepkg, e.g. --syncdeps to install missing dependencies with pacman
#
# The version is the one in pyproject.toml. Uncommitted changes are not part of the build.

set -euo pipefail

case "${1:-}" in
-h | --help)
	sed -n '/^# Usage:/,/^$/s/^# \{0,1\}//p' "$0"
	exit 0
	;;
esac

die() {
	echo "error: $*" >&2
	exit 1
}

pkg=openhasp-config-manager
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(git -C "$script_dir" rev-parse --show-toplevel)"

build_dir=""
if [ $# -gt 0 ] && [[ "$1" != -* ]]; then
	build_dir="$1"
	shift
fi
[ -n "$build_dir" ] || build_dir="$(mktemp -d)"
mkdir -p "$build_dir"
build_dir="$(cd "$build_dir" && pwd)"

version="$(sed -n 's/^version = "\(.*\)"$/\1/p' "$repo_dir/pyproject.toml")"
[ -n "$version" ] || die "no version in pyproject.toml"

if [ -n "$(git -C "$repo_dir" status --porcelain --untracked-files=no)" ]; then
	echo "warning: uncommitted changes are not part of the build (it builds HEAD)" >&2
fi

cp "$script_dir/$pkg/PKGBUILD" "$build_dir/"
sed -i "s/^pkgver=.*/pkgver=$version/; s/^pkgrel=.*/pkgrel=1/" "$build_dir/PKGBUILD"
# makepkg takes a source file it finds next to the PKGBUILD instead of downloading it; the PKGBUILD has no checksum
# for it (SKIP), publish.sh fills in the one of the release
git -C "$repo_dir" archive --format=tar.gz --prefix="$pkg-$version/" -o "$build_dir/$pkg-$version.tar.gz" HEAD

cd "$build_dir"
makepkg --force --cleanbuild "$@"
makepkg --printsrcinfo > .SRCINFO
echo "==> Built in $build_dir:"
ls -1 "$build_dir"/*.pkg.tar*
