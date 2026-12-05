# Releasing openhasp-config-manager

Tags are the bare version, e.g. `0.11.0` (no `v`), and must be the version in `pyproject.toml`.

A release is published to:

| Where                         | How                                                                                         |
|-------------------------------|---------------------------------------------------------------------------------------------|
| PyPI                          | [Upload Python Package](.github/workflows/python_publish.yaml), for the tag (trusted publishing) |
| GitHub release of the tag     | the same workflow, with the notes in `.github/release-notes/<version>.md` (or generated ones) |
| Docker image `ghcr.io/markusressel/openhasp-config-manager:<version>` | [Docker Image](.github/workflows/dockerx-latest.yml), for the tag |
| AUR: `openhasp-config-manager`, `openhasp-config-manager-gui` | by hand, with `packaging/aur/publish.sh` (below)                    |

## Cutting a release

1. **Set the version** in `pyproject.toml` (`version = "0.11.0"`) and write the release notes into
   `.github/release-notes/0.11.0.md`. Commit and push to `main`.

2. **Tag and push:**

   ```shell
   git tag 0.11.0
   git push origin 0.11.0
   ```

   The workflows publish to PyPI, create the GitHub release and build the Docker image. The
   [AUR package](.github/workflows/aur.yml) workflow builds the AUR packages from the tag in an Arch Linux container,
   installs them there and runs them; it fails if the tag isn't the version in `pyproject.toml`.

3. **Publish the AUR packages** once that workflow has passed. On an Arch Linux machine with your AUR SSH key:

   ```shell
   packaging/aur/publish.sh 0.11.0     # or: make aur-publish VERSION=0.11.0, or in ~/programming/AUR: just publish-openhasp-config-manager 0.11.0
   ```

   The script updates your AUR clone (`$AUR_DIR/openhasp-config-manager`, default `AUR_DIR=~/programming/AUR`; a
   missing clone is created), sets `pkgver` and `pkgrel` in a temporary copy of the PKGBUILD, downloads the sources
   (the files from PyPI must match the checksums of the PKGBUILD), fills in the checksum of the tag's tarball
   (`updpkgsums`), test-builds the packages (`makepkg --syncdeps --rmdeps`: pacman asks to install the missing
   dependencies and removes them afterwards), generates `.SRCINFO`, shows the diff and pushes after you confirm.
   Nothing in the clone changes before that. See `packaging/aur/publish.sh --help` for options.

   A packaging-only fix of a released version: raise `pkgrel` in the PKGBUILD in this repository, commit, and run
   `packaging/aur/publish.sh <version>`; it takes the `pkgrel` from here while the PKGBUILD has that version.

4. **Bump the PKGBUILD in this repository** to the released version (`pkgver=0.11.0`, `pkgrel=1`), regenerate its
   `.SRCINFO` (`makepkg --printsrcinfo > .SRCINFO` in `packaging/aur/openhasp-config-manager`) and commit, so it shows
   what the AUR has. The checksum of the release stays `SKIP`: `publish.sh` fills in the real one.

The first time, nothing has to be done on the AUR website: the first push of `publish.sh` creates the package base
`openhasp-config-manager` with both packages.

## AUR packages

The PKGBUILD lives in [`packaging/aur/openhasp-config-manager`](packaging/aur/openhasp-config-manager) and is the
source of truth; don't edit it on the AUR directly, the next release overwrites it. It is one package base with two
packages:

- `openhasp-config-manager`: the command line tool, and the code of the GUI.
- `openhasp-config-manager-gui`: what the GUI needs in addition (PyQt6, Qt Quick (`qt6-declarative`), `tk` for the
  splash screen, QtAwesome, ...), the entry in the application menu (`packaging/openhasp-config-manager.desktop`,
  `openhasp-config-manager gui`) and its icon (`docs/images/icon.svg`). It depends on `openhasp-config-manager` of
  its version **or a newer one**, never on exactly its version: an AUR helper may upgrade `openhasp-config-manager`
  first, and with an exact version pacman would refuse that upgrade because it breaks the installed GUI package.

A split package rather than optional dependencies: installing the GUI is then one package that brings everything it
needs, and the menu entry only exists where the GUI can start.

### Native, not a bundled `-bin` package

openhasp-config-manager is pure Python, so the package is built from the source of the tag for the system's Python
(`python-build`, `python-installer`, `python-poetry-core`), with the dependencies of Arch Linux where it has them.
Not all of them are in the Arch Linux repositories (checked for 0.10.0):

| Dependency     | Arch Linux                                                             |
|----------------|------------------------------------------------------------------------|
| temppathlib    | neither in the repositories nor in the AUR                             |
| py-range-parse | neither in the repositories nor in the AUR                             |
| qt-themes      | AUR only, 0.3.0 (0.4.0 needed), and it depends on PySide6              |
| aiomqtt        | AUR only                                                               |
| telnetlib3     | AUR only                                                               |
| segno          | AUR only                                                               |
| everything else | `extra`, in versions that meet `pyproject.toml`                       |

These six are pure Python. The PKGBUILD installs them from PyPI, in the versions and with the checksums of
`poetry.lock` (`packaging/aur/check-pins.py` checks that, in CI too), into a venv of its own,
`/usr/lib/openhasp-config-manager`, which sees the system's site-packages: no file conflicts with packages of the
same projects, and no dependency on AUR packages of other maintainers (CI installs the dependencies with pacman
alone). The command `/usr/bin/openhasp-config-manager` runs on that venv's Python. A bundled interpreter like the
`-bin` packages of xtouch-daemon isn't needed: every compiled dependency (aiohttp, orjson, Pillow, PyQt6, ...) comes
from Arch Linux.

When a dependency changes in `pyproject.toml`/`poetry.lock`: if Arch Linux has it, add it to `depends` (of the
package, or of `openhasp-config-manager-gui` and `checkdepends` for the GUI's); if not, add it to `source` like the
others. `check()` fails when a requirement of `pyproject.toml` (with the GUI's) isn't met by what is installed, e.g.
when the version in Arch Linux is too old.

The venv is made for the Python of the build (`lib/python3.14`): both packages depend on `python>=3.14` and
`python<3.15`. When Arch Linux moves to Python 3.15, pacman refuses that upgrade until the packages are rebuilt for
it; change `_python` and the bounds in the PKGBUILD then (the build fails for another Python than `_python`), raise
`pkgrel` and publish.

## Testing the packages locally

```shell
make aur-build          # packaging/aur/build-local.sh "" --syncdeps
```

builds both packages from `HEAD` (uncommitted changes are not part of it, the source tarball is made with
`git archive`) into a temporary directory, with the version of `pyproject.toml`, including `check()`. Without
installing anything on the host, in a container as CI does:

```shell
docker run --rm -v "$PWD:/src:ro" archlinux:base-devel bash -c '
  pacman -Syu --noconfirm --needed git >/dev/null && useradd -m builder &&
  echo "builder ALL=(ALL) NOPASSWD: /usr/bin/pacman" > /etc/sudoers.d/builder &&
  su builder -c "git config --global --add safe.directory \"*\" && /src/packaging/aur/build-local.sh /tmp/build --syncdeps --noconfirm" &&
  pacman -U --noconfirm /tmp/build/*.pkg.tar* && su builder -c "openhasp-config-manager --version"'
```

(in a git worktree, mount the main repository at its own path too, `git archive` needs it).

A pull request that changes `packaging/`, `pyproject.toml`, `poetry.lock` or the workflow runs the
[AUR package](.github/workflows/aur.yml) workflow, and so does a run by hand
(`gh workflow run aur.yml --ref <branch>`).
