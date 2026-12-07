"""
What *Help > About* tells (Qt-free): the name, version, description, license and links of the installed package, from its
metadata (`pyproject.toml`), and the versions of what it runs on.
"""

import platform
from dataclasses import dataclass
from importlib import metadata

PACKAGE = "openhasp-config-manager"


@dataclass(frozen=True)
class About:
    name: str
    version: str
    description: str
    license: str
    homepage: str
    issues: str
    runtime: str
    """The versions of Python and of the libraries the GUI runs on, one line."""


def about(libraries: dict[str, str]) -> About:
    """The about of the installed package; `libraries` are the versions of what it runs on besides Python (Qt, PyQt)."""
    data = metadata.metadata(PACKAGE)
    urls = dict(_url(line) for line in data.get_all("Project-URL", []))
    homepage = urls["homepage"]
    runtime = ", ".join([f"Python {platform.python_version()}", *(f"{name} {version}" for name, version in libraries.items())])
    return About(
        name=PACKAGE,
        version=metadata.version(PACKAGE),
        description=data["Summary"],
        license=data.get("License-Expression") or data.get("License") or "",
        homepage=homepage,
        issues=f"{homepage}/issues",
        runtime=runtime,
    )


def _url(line: str) -> tuple[str, str]:
    """A `Project-URL` of the metadata (`homepage, https://...`) as (label in lower case, url)."""
    label, url = line.split(",", 1)
    return label.strip().lower(), url.strip()
