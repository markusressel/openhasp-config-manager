"""
Checks that the packages the PKGBUILD installs from PyPI are those of uv.lock: the same versions and files, with
the same checksums. CI runs it; see RELEASING.md.

Usage: python3 packaging/aur/check-pins.py
"""

import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PKGBUILD = REPO / "packaging" / "aur" / "openhasp-config-manager" / "PKGBUILD"
PYPI = "https://files.pythonhosted.org/packages/"


def pkgbuild_sources() -> dict[str, str]:
    """The files of the PKGBUILD that come from PyPI, with their checksums."""
    script = 'source "$1"; for i in "${!source[@]}"; do printf "%s %s\\n" "${source[$i]}" "${sha256sums[$i]}"; done'
    output = subprocess.run(["bash", "-c", script, "bash", PKGBUILD], check=True, capture_output=True, text=True).stdout
    sources = {}
    for line in output.splitlines():
        url, checksum = line.split(" ")
        if url.startswith(PYPI):
            sources[url.rsplit("/", 1)[1]] = checksum
    return sources


def locked_files() -> dict[str, str]:
    """Every file (sdist and wheels) of uv.lock with its checksum."""
    lock = tomllib.loads((REPO / "uv.lock").read_text())
    files = {}
    for package in lock["package"]:
        for file in package.get("wheels", []) + ([package["sdist"]] if "sdist" in package else []):
            if "url" in file:
                files[file["url"].rsplit("/", 1)[1]] = file["hash"].removeprefix("sha256:")
    return files


def main() -> int:
    locked = locked_files()
    sources = pkgbuild_sources()
    problems = []
    for file, checksum in sources.items():
        if file not in locked:
            problems.append(f"{file}: not in uv.lock (another version?)")
        elif locked[file] != checksum:
            problems.append(f"{file}: checksum {checksum}, uv.lock has {locked[file]}")
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"{len(sources)} files from PyPI, all as in uv.lock")
    return 0


if __name__ == "__main__":
    sys.exit(main())
