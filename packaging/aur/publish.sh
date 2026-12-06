#!/usr/bin/env bash
#
# Publishes the AUR package openhasp-config-manager (with its split package openhasp-config-manager-gui) for an
# existing release tag.
#
# Runs locally on Arch Linux with the maintainer's AUR SSH key, which deliberately never leaves the maintainer's
# machine (no CI secret). See RELEASING.md.
#
# Usage: packaging/aur/publish.sh [--yes] [--pkgrel N] [--skip-build] <version>
#
#   <version>       release to publish, e.g. 0.11.0 (its tag must be on GitHub already)
#   --pkgrel N      pkgrel of the package; by default the pkgrel in this repository if its PKGBUILD has <version>
#                   already (a packaging-only fix of the same version: raise it there), else 1
#   --skip-build    only generate .SRCINFO, don't test-build the package
#   --yes           push without asking for confirmation
#
# The test build runs makepkg with --syncdeps --rmdeps: pacman asks to install the dependencies that are missing
# (the GUI's too, and python-build etc. to build) and removes them afterwards.
#
# Environment:
#   AUR_DIR         directory containing the AUR clone openhasp-config-manager/ (default: ~/programming/AUR);
#                   a missing clone is created

set -euo pipefail

usage() {
	sed -n '/^# Usage:/,/^# Environment:/{/^# Environment:/d;s/^# \{0,1\}//p}' "$0"
	sed -n '/^# Environment:/,/^$/s/^# \{0,1\}//p' "$0"
	exit "${1:-1}"
}

die() {
	echo "error: $*" >&2
	exit 1
}

info() {
	echo "==> $*"
}

assume_yes=false
pkgrel=""
skip_build=false
version=""

while [ $# -gt 0 ]; do
	case "$1" in
	--yes) assume_yes=true ;;
	--pkgrel)
		[ $# -ge 2 ] || die "--pkgrel needs a value"
		pkgrel="$2"
		shift
		;;
	--skip-build) skip_build=true ;;
	-h | --help) usage 0 ;;
	-*) die "unknown option: $1" ;;
	*)
		[ -z "$version" ] || die "only one version allowed"
		version="$1"
		;;
	esac
	shift
done

[ -n "$version" ] || usage
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "'$version' is not a release version (expected X.Y.Z)"
[ -z "$pkgrel" ] || [[ "$pkgrel" =~ ^[1-9][0-9]*$ ]] || die "invalid pkgrel '$pkgrel'"

for tool in git makepkg updpkgsums; do
	command -v "$tool" > /dev/null || die "'$tool' not found (needs Arch Linux with base-devel and pacman-contrib)"
done

# the AUR repository of the package base, which holds both packages
pkg=openhasp-config-manager
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(git -C "$script_dir" rev-parse --show-toplevel)"
aur_dir="${AUR_DIR:-$HOME/programming/AUR}"
clone="$aur_dir/$pkg"

info "Checking that tag $version exists on GitHub"
git -C "$repo_dir" ls-remote --exit-code --tags origin "refs/tags/$version" > /dev/null ||
	die "tag $version not found on origin; push it first"

if ! git -C "$repo_dir" diff --quiet HEAD -- packaging/aur; then
	die "packaging/aur has uncommitted changes; commit them first so the published files match the repository"
fi

# makes sure $clone is an up-to-date, clean clone of the AUR repository
if [ ! -d "$clone/.git" ]; then
	info "Cloning AUR repository $pkg into $clone"
	git -c init.defaultBranch=master clone "ssh://aur@aur.archlinux.org/$pkg.git" "$clone"
fi
if [ "$(git -C "$clone" config --get remote.origin.url)" != "ssh://aur@aur.archlinux.org/$pkg.git" ]; then
	die "$clone is not a clone of the AUR package $pkg"
fi
if [ -n "$(git -C "$clone" status --porcelain)" ]; then
	die "$clone has uncommitted changes"
fi
# a freshly created AUR package has no commits yet, so there is nothing to pull
if git -C "$clone" rev-parse --verify -q HEAD > /dev/null; then
	info "Updating $clone"
	git -C "$clone" pull --ff-only --quiet
	# the push would publish them too
	[ -z "$(git -C "$clone" rev-list '@{upstream}..HEAD')" ] || die "$clone has commits that are not on the AUR"
fi

# sets the version and the checksum of the release, test-builds the package and generates .SRCINFO in a temporary
# copy (a fresh directory for every run, left in /tmp)
work_dir="$(mktemp -d)/$pkg"
if [ -z "$pkgrel" ]; then
	pkgrel=1
	if grep -qx "pkgver=$version" "$script_dir/$pkg/PKGBUILD"; then
		pkgrel="$(sed -n 's/^pkgrel=//p' "$script_dir/$pkg/PKGBUILD")"
	fi
fi
mkdir -p "$work_dir"
cp "$script_dir/$pkg/PKGBUILD" "$work_dir/"
(
	cd "$work_dir"
	sed -i "s/^pkgver=.*/pkgver=$version/; s/^pkgrel=.*/pkgrel=$pkgrel/" PKGBUILD
	info "Downloading the sources; the ones from PyPI must match the checksums of the PKGBUILD"
	makepkg --verifysource
	info "Checksum of the release tarball"
	updpkgsums
	if [ "$skip_build" != true ]; then
		info "Test build"
		makepkg --force --cleanbuild --syncdeps --rmdeps
	fi
	makepkg --printsrcinfo > .SRCINFO
)

if cmp -s "$work_dir/PKGBUILD" "$clone/PKGBUILD" && cmp -s "$work_dir/.SRCINFO" "$clone/.SRCINFO"; then
	info "No changes, nothing to publish"
	exit 0
fi

echo
info "Changes to publish"
for file in PKGBUILD .SRCINFO; do
	diff -u --label "a/$file" --label "b/$file" "$clone/$file" "$work_dir/$file" 2> /dev/null ||
		[ -e "$clone/$file" ] || cat "$work_dir/$file"
done

if [ "$assume_yes" != true ]; then
	echo
	read -r -p "Publish $pkg $version-$pkgrel to the AUR? [y/N] " answer
	case "$answer" in
	y | Y | yes) ;;
	*)
		echo "Aborted, nothing was published. The AUR clone $clone is unchanged."
		exit 1
		;;
	esac
fi

info "Publishing"
cp "$work_dir/PKGBUILD" "$work_dir/.SRCINFO" "$clone/"
git -C "$clone" add PKGBUILD .SRCINFO
git -C "$clone" commit --quiet -m "Release $version-$pkgrel"
git -C "$clone" push origin HEAD:master

info "Done"
