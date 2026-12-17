# Releasing openhasp-config-manager

Tags are the bare version, e.g. `0.11.0` (no `v`), and must be the version in `pyproject.toml`.

A release is published to:

| Where                         | How                                                                                         |
|-------------------------------|---------------------------------------------------------------------------------------------|
| PyPI                          | [Upload Python Package](.github/workflows/python_publish.yaml), for the tag (trusted publishing) |
| GitHub release of the tag     | releasekit, with the notes written for the release; it creates the tag                       |
| Docker image `ghcr.io/markusressel/openhasp-config-manager:<version>` | [Docker Image](.github/workflows/dockerx-latest.yml), for the tag |
| AUR: `openhasp-config-manager`, `openhasp-config-manager-gui` | by hand, with releasekit (below)                                     |

## Cutting a release

Releases are cut with releasekit, the maintainer's release tool, configured in [`releasekit.toml`](releasekit.toml).
The text of a release is written once per release (see "Release notes" in [AGENTS.md](AGENTS.md)).

1. **Write the release notes.** Collect the changes since the last release:

   ```shell
   releasekit release changes -o /tmp/changes.md
   ```

   It lists the merged pull requests with their labels and descriptions (dependency updates by title only), the
   commits without a pull request, and a guide for the notes. Write `/tmp/notes.md` from it, by hand or with an AI
   assistant: a few sentences on the highlights, then `### Upgrade notes` (from the "Breaking changes / upgrade notes"
   of the pull requests labeled `breaking-change`), `### Added`, `### Fixed` and the other headings of Keep a
   Changelog that apply. `releasekit release notes --notes /tmp/notes.md` shows how the release will look. Without
   notes, the release gets GitHub's generated list of the pull requests.

2. **Prepare** on an up-to-date `main` without local changes:

   ```shell
   releasekit release prepare 0.13.0
   ```

   It sets the version in `pyproject.toml`, runs `uv lock`, shows the diff, and commits and pushes it to `main` after
   you confirm.

3. **Publish** once CI has passed for that commit:

   ```shell
   releasekit release publish 0.13.0 --notes /tmp/notes.md
   ```

   It shows the notes of step 1 (with icons, absolute links and the list of all pull requests added) and creates the
   GitHub release after you confirm, which creates the tag. The tag starts the workflows: they publish to PyPI and build the Docker image. The
   [AUR package](.github/workflows/aur.yml) workflow builds the AUR packages from the tag in an Arch Linux container,
   installs them there and runs them; it fails if the tag isn't the version in `pyproject.toml`.

   releasekit waits for the [Upload Python Package](.github/workflows/python_publish.yaml) workflow, then publishes
   the AUR packages: it updates your AUR clone (`openhasp-config-manager` in releasekit's AUR directory; a missing
   clone is created), takes the PKGBUILD from the tag, sets `pkgver` and `pkgrel`, downloads the sources (the files
   from PyPI must match the checksums of the PKGBUILD), fills in the checksum of the tag's tarball (`updpkgsums`),
   test-builds the packages in a temporary directory (`makepkg --syncdeps --rmdeps`: pacman asks to install the
   missing dependencies and removes them afterwards), generates `.SRCINFO`, shows the diff and pushes after you
   confirm. Answering "no" restores the clone; so does an error. Run `releasekit release publish 0.13.0` again to go
   on: it continues from the existing release.

   Last, it sets the PKGBUILD and `.SRCINFO` in this repository to the released version (`pkgver=0.13.0`,
   `pkgrel=1`) and pushes them after you confirm, so they show what the AUR has. The checksum of the release stays
   `SKIP`: releasekit fills in the real one.

   To publish only the AUR packages of an existing tag: `releasekit aur publish 0.13.0` (or `just aur-publish
   0.13.0`). A packaging-only fix of a released version: raise `pkgrel` in the PKGBUILD in this repository, commit
   and push, and run `releasekit aur publish <version> --ref origin/main`; it takes the `pkgrel` from there while the
   PKGBUILD has that version.

A tag pushed by hand still publishes to PyPI; the workflow then creates the GitHub release with GitHub's generated
notes.

The first time, nothing has to be done on the AUR website: the first push of `releasekit aur publish` creates the
package base `openhasp-config-manager` with both packages.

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
(`python-build`, `python-installer`, `python-hatchling`), with the dependencies of Arch Linux where it has them.
Not all of them are in the Arch Linux repositories (checked for 0.10.0):

| Dependency     | Arch Linux                                                             |
|----------------|------------------------------------------------------------------------|
| temppathlib    | neither in the repositories nor in the AUR                             |
| py-range-parse | neither in the repositories nor in the AUR                             |
| aiomqtt        | AUR only                                                               |
| telnetlib3     | AUR only                                                               |
| segno          | AUR only                                                               |
| everything else | `extra`, in versions that meet `pyproject.toml`                       |

These five are pure Python. The PKGBUILD installs them from PyPI, in the versions and with the checksums of
`uv.lock` (`packaging/aur/check-pins.py` checks that, in CI too), into a venv of its own,
`/usr/lib/openhasp-config-manager`, which sees the system's site-packages: no file conflicts with packages of the
same projects, and no dependency on AUR packages of other maintainers (CI installs the dependencies with pacman
alone). The command `/usr/bin/openhasp-config-manager` runs on that venv's Python. A bundled interpreter like the
`-bin` packages of xtouch-daemon isn't needed: every compiled dependency (aiohttp, orjson, Pillow, PyQt6, ...) comes
from Arch Linux.

When a dependency changes in `pyproject.toml`/`uv.lock`: if Arch Linux has it, add it to `depends` (of the
package, or of `openhasp-config-manager-gui` and `checkdepends` for the GUI's); if not, add it to `source` like the
others. `check()` fails when a requirement of `pyproject.toml` (with the GUI's) isn't met by what is installed, e.g.
when the version in Arch Linux is too old.

The venv is made for the Python of the build (`lib/python3.14`): both packages depend on `python>=3.14` and
`python<3.15`. When Arch Linux moves to Python 3.15, pacman refuses that upgrade until the packages are rebuilt for
it; change `_python` and the bounds in the PKGBUILD then (the build fails for another Python than `_python`), raise
`pkgrel` and publish.

## Testing the packages locally

```shell
just aur-build          # packaging/aur/build-local.sh "" --syncdeps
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

A pull request that changes `packaging/`, `pyproject.toml`, `uv.lock` or the workflow runs the
[AUR package](.github/workflows/aur.yml) workflow, and so does a run by hand
(`gh workflow run aur.yml --ref <branch>`).
