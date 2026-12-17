<h1 align="center">
  <img src="docs/images/icon-animated.svg" width="144" height="144" alt="The icon of openhasp-config-manager: an openHASP plate with two tiles and a slider">
  <br>
  openhasp-config-manager
  <br>
</h1>

<h4 align="center">Design, check and deploy the pages of all your openHASP plates from one config directory.</h4>

<div align="center">

[![Programming Language](https://img.shields.io/badge/Python-3.12--3.15-3776AB?logo=python&logoColor=white)]()
[![GUI](https://img.shields.io/badge/PyQt6%20%C2%B7%20Qt%20Quick-41CD52?logo=qt&logoColor=white)]()
[![Python package](https://github.com/markusressel/openhasp-config-manager/actions/workflows/pythonpackage.yml/badge.svg)](https://github.com/markusressel/openhasp-config-manager/actions/workflows/pythonpackage.yml)
[![PyPI](https://img.shields.io/pypi/v/openhasp-config-manager?logo=pypi&logoColor=white&label=PyPI)](https://pypi.org/project/openhasp-config-manager/)
[![Docker](https://img.shields.io/badge/docker-ghcr.io-2496ED?logo=docker&logoColor=white)](https://github.com/markusressel/openhasp-config-manager/pkgs/container/openhasp-config-manager)
[![License](https://img.shields.io/badge/license-AGPLv3-blue.svg)](/LICENSE)
[![Documentation](https://img.shields.io/badge/docs-markusressel.github.io-3ec7e6)](https://markusressel.github.io/openhasp-config-manager/)

</div>

<p align="center">
  <a href="https://markusressel.github.io/openhasp-config-manager/"><b>Documentation</b></a> ·
  <a href="https://markusressel.github.io/openhasp-config-manager/getting-started/install/"><b>Install</b></a> ·
  <a href="https://markusressel.github.io/openhasp-config-manager/getting-started/first-steps/"><b>First steps</b></a> ·
  <a href="https://github.com/markusressel/openhasp-config-manager/releases"><b>Releases</b></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/gui-light.png">
    <img src="docs/screenshots/gui.png" width="90%" alt="The GUI: devices and files, the page preview with the properties of the selected object, and the text editor next to the rendered JSONL">
  </picture>
</p>

The missing management layer for your openHASP setup. A powerful suite of tools to simplify hardware UI design, combining
a logic-aware config engine with a robust API client and deployment automation.

## Features

🏗️ Advanced Configuration Engine

* 🏠 Centralized Management: Manage an unlimited fleet of devices from one folder structure with shared configuration support.
* 🛠️ Smart JSONL Preprocessing:
  * **Multiline Support:** Write clean, readable blocks instead of giant single-line strings.
  * **Jinja2 Templating:** Power your UI with logic, math, and cross-object variables (e.g., `{{ p1b1.y + 10 }}`).
  * **Comments:** Use `//` to document your layout logic directly inside your `.jsonl` files.
  * **YAML Variables:** Define global and local variables to reuse values across your entire setup.
  * **Parts:** Write repeating objects once and include them anywhere with `!include`, with variables and loops.
* 🎨 **Global Theme Engine:** Define styles (colors, fonts, radii) once and apply them to all objects instantly.

🚢 Smart Deployment & Validation

* 🛡️ **Early Error Detection:** Automatically catch syntax mistakes in .jsonl and .cmd files before they hit your hardware.
* 🔄 **Delta Deployments:** Save time and flash wear—only upload what changed.
* 🔍 **Visual Diffs:** Review exactly what will change with a git-style +/- line-by-line output.
* 📺 **GUI Preview:** Inspect and prototype your screens in a digital previewer before deploying. It follows changes to the config files on disk, so you can edit them with a text editor or an LLM at the same time.

🔌 API & Interaction

* 📡 **Unified API Client:** Interact with your plates via a single Python interface over Web or MQTT.
* ⚡ **Command Execution:** Send openHASP commands programmatically.
* 🔔 **Real-time Events:** Subscribe to button presses, state updates, and touch events as they happen.
* 🪄 **AppDaemon Integration Utilities:** Seamlessly integrate with AppDaemon for advanced automations and logic.

See the [documentation](https://markusressel.github.io/openhasp-config-manager/) for the rest.

## Installation

With [uv](https://docs.astral.sh/uv/) (leave out `[gui]` for only the command line tool):

```shell
uv tool install 'openhasp-config-manager[gui]'
```

On Arch Linux, from the [AUR](https://aur.archlinux.org/pkgbase/openhasp-config-manager):

```shell
yay -S openhasp-config-manager openhasp-config-manager-gui
```

With Docker:

```shell
docker run -it --rm --user 1000:1000 \
  -v "./openhasp-configs:/app/openhasp-configs" \
  -v "./output:/app/output" \
  ghcr.io/markusressel/openhasp-config-manager
```

pip, a virtual environment and an install from source: see [Install](docs/getting-started/install.md).

## Quick start

A config directory has one folder per plate in `devices/`, with the plate's `config.json`, its pages (`.jsonl`) and
the command files that load them (`boot.cmd`). Files in `common/` go to every plate.

```text
openhasp-configs
├── common
│   └── header.jsonl
└── devices
    └── living_room
        ├── config.json
        ├── boot.cmd        # run L:/home.jsonl
        └── home.jsonl
```

A page can have comments, objects over several lines and templates:

```json5
// the first page of the living room
{"page": 1, "id": 1, "obj": "label", "x": 0, "y": 0, "w": 320, "h": 40, "text": "Living room"}
{
  "page": 1, "id": 2, "obj": "btn",
  "x": 10, "y": "{{ p1b1.y + 60 }}", "w": 300, "h": 60,
  "text": "Lights"
}
```

```shell
openhasp-config-manager check                  # reports what a deployment would fail on
openhasp-config-manager gui                    # the pages as the plate draws them, and an editor
openhasp-config-manager deploy -d living_room  # uploads what changed and makes the plate load it
```

[First steps](docs/getting-started/first-steps.md) walks through it, including the `config.json` of the plate.

## Documentation

- [Getting started](docs/getting-started/install.md)
- [Configuration](docs/configuration/index.md): [plate settings](docs/configuration/config-json.md),
  [objects and templates](docs/configuration/objects.md), [variables](docs/configuration/variables.md),
  [theme](docs/configuration/theme.md), [parts and `!include`](docs/configuration/parts.md),
  [images and fonts](docs/configuration/images-and-fonts.md)
- [The GUI](docs/guides/gui.md)
- [Deploying to plates](docs/guides/deploying.md)
- [Working with an LLM](docs/guides/llm.md)
- [Home Assistant and AppDaemon](docs/guides/home-assistant.md)
- [Using it from Python](docs/guides/python.md)
- [FAQ](docs/guides/faq.md)
- [Commands](docs/reference/cli.md)
- [Development](docs/development/index.md)

## Project status

I use openhasp-config-manager **exclusively** to manage my own openHASP devices. It is my daily driver, but every
openHASP setup is different, so you might run into edge cases I haven't hit yet, and the logs can need some detective
work when something goes wrong. Issues and pull requests are welcome.

## Contributing

GitHub is for social coding: if you want to write code, I encourage contributions through pull requests from forks of
this repository. Create GitHub tickets for bugs and new features and comment on the ones that you are interested in.

## License

[AGPL-3.0-or-later](LICENSE)
