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
  <a href="#installation"><b>Install</b></a> ·
  <a href="#gui"><b>GUI</b></a> ·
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

**The documentation is at https://markusressel.github.io/openhasp-config-manager/**: install, first steps, the config
format, the GUI, deploying, Home Assistant and every command.

# Features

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
* 📺 **GUI Preview (WIP):** Inspect and prototype your screens in a digital previewer before deploying. It follows changes to the config files on disk, so you can edit them with a text editor or an LLM at the same time.

🔌 API & Interaction

* 📡 **Unified API Client:** Interact with your plates via a single Python interface over Web or MQTT.
* ⚡ **Command Execution:** Send openHASP commands programmatically.
* 🔔 **Real-time Events:** Subscribe to button presses, state updates, and touch events as they happen.
* 🪄 **AppDaemon Integration Utilities:** Seamlessly integrate with AppDaemon for advanced automations and logic.

# GUI

A graphical editor for your config directory: preview the pages of a plate, edit objects visually or as text, and deploy.
The preview and the text editor follow each other, and both follow changes to the files on disk, so you can also edit them
with another editor or an LLM at the same time. Hints, shortcuts and explanations are in the GUI itself (hover over things,
use the context menus, and the legend of the file tree).

With *Edit* off, the preview is an *Interact mode*: touching the objects looks and behaves like on a plate with openHASP
0.7 (pressed looks, toggles, dragged sliders and arcs, dropdown lists, rollers that are dragged and thrown, tabs that are swiped, message boxes, `action` with page
navigation, groups and commands like `p1b2.val 1`). What you touch is only shown and never changes the files; *Reset* (or turning on *Edit*) puts the objects
back as the files say.

The views around the preview (Devices, Files, Properties, Code, Page JSONL, Logs, Live device) open and close with the
buttons at the edges of the window or the *View* menu (Alt+1 to Alt+7), and a button can be dragged to another place.

<p align="center"><img src="docs/screenshots/gui-logs.png" width="70%" alt="The Logs view below the preview: the log of the plate, colored by level"></p>

The *Live device* view (*View* menu) shows what the plate of the current tab displays, from a screenshot of it. A screenshot
keeps the plate busy for a moment, so it is taken now and then (every 30 s by default, or only after changes), shortly after a
deploy, *Restore plate*, *Live preview* or a page change, and on *Refresh*. Only while the view can be seen and the plate is
online; after a failed one it waits longer and longer.

The GUI has additional dependencies (PyQt6 with Qt Quick, QtAwesome, ...) and is optional:

```shell
pip3 install 'openhasp-config-manager[gui]'
openhasp-config-manager gui
```

Without `-c`, the GUI opens `./openhasp-configs` if the current directory has one, else the config directory opened last.
Without either, or when the directory is no config directory (it needs a `devices` folder), it shows a start screen with
*Open config directory…* and the directories opened recently. *File > Open config directory…* (Ctrl+O) and *File > Open
recent* switch to another one while the GUI runs (unsaved changes are asked about first). The output goes to `-o`, else
`./output` for a directory of `-c` or `./openhasp-configs`, else `.openhasp-config-manager/output` in the config directory.

The window is made with Qt Quick (QML). The PyQt6 wheels from PyPI contain it; with the PyQt6 of a Linux distribution,
install its Qt Quick modules too (on Arch Linux `qt6-declarative`; on Debian and Ubuntu `python3-pyqt6.qtquick` and the
`qml6-module-qtquick*` packages: `QtQuick`, `.Controls`, `.Layouts`, `.Templates` and `.Window`).

While the GUI starts, a splash screen shows (the first start after an install or upgrade can take a few seconds). It needs
Tk for Python (`tkinter`: on Arch Linux the package `tk`, on Debian/Ubuntu `python3-tk`); without it, or without an X
display, the GUI starts without one, and the log says so. The Pythons uv installs have Tk; a Python built by pyenv has Tk only
if Tk (and its headers) was installed when it was built: after installing it, build that Python again (`pyenv install --force <version>`). How long each part of the start took is printed when the window shows.

## Working with an LLM next to the GUI

The config files are plain text, so an LLM (or any tool) can edit them while the GUI is open. For context the files don't
have, the GUI keeps `.openhasp-config-manager/gui-state.json` in the config directory up to date: the open tabs (devices and
parts, each with its page, connection, Live preview and unsaved changes) and, for the active one, the device and page, the
selected objects (with file and line), the unsaved changes, the warnings and errors the GUI shows, files it can't load and the
connection to the plate. `preview.png` shows the page of the active tab as the GUI does, and
`preview/<device>/current.png` the page of each open device. The folder is ignored by git and has a
`README.md` that describes the format. Without the GUI, `openhasp-config-manager preview -c <config dir>` renders all pages from
the files on disk into PNG files, and `openhasp-config-manager check -c <config dir>` prints the same problems (and what a deployment would fail on) for all devices,
as text or `--json`, and exits with 1 on errors. Variables no device uses are listed as `hint`s (they don't fail the check).

Tell your LLM about it, e.g. in the `AGENTS.md` or `CLAUDE.md` of your config repository:

```markdown
While the openhasp-config-manager GUI runs, `.openhasp-config-manager/gui-state.json` tells what the user has open and which
problems the GUI shows, `preview.png` next to it what the page of the active tab looks like and `preview/<device>/current.png`
that of each open device (see the README in that folder). Edit only the config files.
```

# CLI

```shell
> openhasp-config-manager -h
Usage: openhasp-config-manager [OPTIONS] COMMAND [ARGS]...

Options:
  --version   Show the version and exit.
  -h, --help  Show this message and exit.

Commands:
  check       Checks the config directory for errors and warnings,...
  cmd         Sends a command request to a device.
  deploy      Combines the generation and upload of a configuration.
  generate    Generates the output files for all devices in the given...
  help        Show this message and exit.
  listen      Prints the MQTT messages that a device sends.
  logs        Prints the logs of a device.
  preview     Renders pages like the preview of the GUI shows them, from...
  screenshot  Requests a screenshot from the given device and stores it...
  shell       Connects to the telnet server of a device.
  state       Sends a state update request to a device.
  upload      Uploads the previously generated configuration to their...
  vars        Prints the variables accessible in a given path.
```

# 🛠️ Project Status

I use `openhasp-config-manager` **exclusively** to manage my own openHASP devices. While it is my "daily driver", please keep in mind:

* **In Development:** I’m actively adding tests and refining features to make it more robust.
* **Rough Edges:** Error logging is still a bit basic. If something goes wrong, the logs might require some "detective work" to figure out the exact cause.
* **Experimental:** It’s stable for my needs, but since every openHASP setup is unique, you might run into edge cases I haven't hit yet.

If you like the project and want to help polish those error logs or add features, I’m always happy to review an issue or a PR!

# Setup

## Docker

```
docker run -it --rm \
  --name openhasp-config-manager \
  --user 1000:1000 \
  -v "./openhasp-configs:/app/openhasp-configs" \
  -v "./output:/app/output" \
  ghcr.io/markusressel/openhasp-config-manager
```

## Installation

Since openhasp-config-manager needs some dependencies (see [here](/pyproject.toml)) it is
**recommended to install it inside a virtualenv**.

### Arch Linux (AUR)

Two packages in the [AUR](https://aur.archlinux.org/pkgbase/openhasp-config-manager): `openhasp-config-manager` (the
command line tool) and `openhasp-config-manager-gui` (the dependencies of the editor, and its entry in the application
menu). With an AUR helper:

```bash
yay -S openhasp-config-manager openhasp-config-manager-gui
openhasp-config-manager -h
```

They use the Python of Arch Linux and its packages; what Arch Linux doesn't have comes from PyPI, into
`/usr/lib/openhasp-config-manager`. The menu entry starts `openhasp-config-manager gui` in your home directory, so it
opens `~/openhasp-configs`.

### venv-install

[venv-install](https://github.com/markusressel/venv-install) is a little helper tool to ease the
installation, management and usage of python cli tools in venvs.

```bash
venv-install openhasp-config-manager openhasp-config-manager
openhasp-config-manager -h
```

### Manual
<details>
<summary><b>Manual Installation & Uninstallation</b></summary>

```bash
mkdir -p ~/venvs/openhasp-config-manager
python3 -m venv ~/venvs/openhasp-config-manager
source ~/venvs/openhasp-config-manager/bin/activate
pip3 install openhasp-config-manager
```

The graphical editor (`openhasp-config-manager gui`) has additional dependencies (PyQt6 with Qt Quick, see [GUI](#gui)) and is optional:

```bash
pip3 install 'openhasp-config-manager[gui]'
```

And to use it:

```shell
source ~/venvs/openhasp-config-manager/bin/activate
openhasp-config-manager -h
openhasp-config-manager analyze -c "./openhasp-configs"
...
```

### Uninstall

```bash
deactivate
rm -rf ~/venvs/openhasp-config-manager
```

</details>

### From source

For development: [uv](https://docs.astral.sh/uv/) installs the Python of `.python-version` (3.14, with Tk) and the project with
the GUI and the dev tools into `.venv` (`just setup`):

```bash
git clone https://github.com/markusressel/openhasp-config-manager
cd openhasp-config-manager
uv sync --extra gui
uv run openhasp-config-manager -h
```

`just test`, `just lint` and `just format` run the tests, Ruff's checks and the formatter.


## Getting Started

openhasp-config-manager is first and foremost a configuration
management system. Simply follow the basic folder structure and
config deployment will become trivial. **Please read all of this,
as it is very important to understand the basic structure on
which everything relies.**

### 📁 Folder Structure

The following folders should reside inside a single parent
folder, f.ex. named `openhasp-configs`. This folder can be
located anywhere you like, but must be accessible to
openhasp-config-manager when executing.

* `common`: The `common` subdirectory can be used for files
  that should be included on _all_ device. This folder is optional.
* `devices`: The `devices` folder is required. It must contain one
  subfolder for each openHASP device you want to configure using
  openhasp-config-manager. It is recommended to name subfolders according
  to the physical devices associated with them.
  * `touch_down_1` (example device folder)
    * A device folder contains `*.jsonl`, `*.cmd` and other files which should
      only be uploaded to that particular device.
    * You can create arbitrary nested folder structures for organizing the files.
      There is a limit to the file name length though,
      see [FAQ](#output-file-name-length-must-not-exceed-255-characters)
    * You must provide a `config.json` file, see [config.json](#config.json)
      for more info.

A more advanced configuration layout could look something like this:

```text
openhasp-configs
├── common
│   ├── content
│   │   └── card.jsonl
│   ├── dialog
│   │   ├── connected.jsonl
│   │   └── offline.jsonl
│   ├── navigation_bar.jsonl
│   └── page_header.jsonl
└── devices
    └── touch_down_1
        ├── 0_home
        │   ├── 0_header.jsonl
        │   ├── 1_content.jsonl
        │   └── page.cmd
        ├── 5_about
        │   ├── 0_header.jsonl
        │   ├── 1_content.jsonl
        │   └── page.cmd
        ├── boot.cmd
        ├── config.json
        ├── offline.cmd
        └── online.cmd
```

### ⚙️ Plate Setup (`config.json`)

openhasp-config-manager makes use of the `config.json` on your plate by extracting information
like the screen orientation. It even allows you to deploy changes within the `config.json` file.

> Note: Since [the official API does not support
uploading the full file](https://github.com/HASwitchPlate/openHASP/issues/363), only settings
which can also be set through the web ui on the plate itself are currently supported.
 
**However**, the official `config.json` file doesn't provide enough info for openhasp-config-manager
to enable all of its features. To fix that we need to add a custom section to the file.

1. Download your config.json via the openHASP web browser, see [official docs](https://www.openhasp.com/latest/faq/?h=web#is-there-a-file-browser-built-in).
2. Append the `openhasp_config_manager` block, adjusting the values as needed. Optionally, `device.max_file_name_length`
   sets the longest file name the plate accepts (255 by default, see
   [Output file name length](#output-file-name-length-must-not-exceed-255-characters)).

```json
{
  "openhasp_config_manager": {
    "device": {
      "ip": "192.168.5.134",
      "screen": {
        "width": 320,
        "height": 480
      }
    }
  },
  "wifi": {
    "ssid": "Turris IoT",
    ...
  }
  ... rest of config ...
```

### 🧠 Config File Preprocessing

openhasp-config-manager runs all files through preprocessors, which add what the file formats of openHASP don't have:
line breaks and `//` comments in JSONL, Jinja2 templates (`"y": "{{ p1b1.y + 10 }}"`), variables in YAML files with
scopes per folder, a theme with default properties per object type, and parts included with `!include`. The
documentation explains each of them:

* [Objects and templates](https://markusressel.github.io/openhasp-config-manager/configuration/objects/)
* [Variables](https://markusressel.github.io/openhasp-config-manager/configuration/variables/)
* [Theme](https://markusressel.github.io/openhasp-config-manager/configuration/theme/)
* [Parts and !include](https://markusressel.github.io/openhasp-config-manager/configuration/parts/)

## Images and fonts

Put `.png` and `.bin` images, and `.ttf` and `.bin` fonts, anywhere in the `common` folder or a device folder. Like all files they are
uploaded with a flattened name (`devices/plate1/icons/home.png` becomes `icons_home.png`, see
[the file name length](#output-file-name-length-must-not-exceed-255-characters)), and that is the name you refer to.
Only the files that are used are copied to a device:

* **Images** are found by the `L:/` path in your `.jsonl` and `.cmd` files, e.g. `"src": "L:/icons_home.png"`. The text is
  searched after the templates are rendered, so `"src": "L:/icons_{{ name }}.png"` works too. A missing image is an error.
* **Fonts** are referenced by their name on the plate, without `L:/` and without the extension, see the
  [openHASP docs](https://www.openhasp.com/0.7.0/design/fonts/): `"text_font": "fonts_arial_20"` is the binary font `fonts_arial_20.bin`,
  and `"text_font": "fonts_arial20"` is the TrueType font `fonts_arial.ttf` in size 20 (the `.ttf` extension has to be lowercase). The
  `font` of the `hasp` section of `config.json` is searched as well. A font that has no file in the config only produces a warning,
  because it might already be on the plate.
* **Files that are not found in your config files**, e.g. because they are used by MQTT commands from an automation, are copied
  when they match a pattern of the `include_files` variable. It is a list of names on the plate, with `*` and `?` as wildcards. Define it in
  a variable file of the root folder to include them for every device, or in the folder of a device for that device
  (a device's list replaces the global one):

```yaml
include_files:
  - icons_weather_*.png
  - fonts_arial.ttf
```

* **Binary images**: a PNG is decoded into the memory of the plate, while a binary image (`.bin`) is read from flash each time, so it
  needs no PSRAM and no memory. The disadvantage is that openHASP can't use `zoom` and `angle` with it, and the file is bigger. List the PNG
  images that should be converted when they are deployed in the `binary_images` variable (names on the plate, with `*` and `?`, set
  like `include_files`). The references in your files change to the `.bin` file, your sources stay as they are. An image
  that is not fully opaque gets an alpha byte per pixel. The size is the size of the PNG, so scale it as it should be shown.

```yaml
binary_images:
  - icons_*.png
```

## Deployment

To deploy your configurations to the already connected openHASP devices, simply use the
`generate`, `upload` or `deploy` commands of `openhasp-config-manager`.

`deploy` uploads what changed and makes the plate load it. If only pages, commands or PNG images changed, the plate rebuilds its pages
from the files (like after a restart, but faster and without losing the connection). Changed idle timeouts, backlight and cursor
settings are applied to the running plate, like haad does. It restarts if its MQTT, HTTP or rotation settings, fonts or `.bin` files
(could be fonts) changed, because it only loads those at startup. `--restart` restarts it after every change.

> **Note**
> openhasp-config-manager needs direct IP access as well as an enabled webservice on the plate
> to be able to deploy files to the device. To enable the webservice
> try: `openhasp-config-manager cmd -d plate35 -C service -p "start http"`

## Run commands

While openhasp-config-manager is first and foremost a config management system,
it also allows you to run commands on a device by issuing MQTT messages without the need to install a separate
MQTT client first. Note that the MQTT _server_ still needs to be running and also has to
be reachable from your local machine for this to work.

For a list of possible commands to send to a device, take a look at the official
documentation: https://openhasp.haswitchplate.com/latest/commands/

```shell
> openhasp-config-manager cmd -c ./openhasp-configs -d plate35 -C backlight -p "{\"state\":\"on\",\"brightness\":128}"
```

## Using the config from code

`openhasp_config_manager.model` gives other Python code, e.g. the code-defined pages of
[haad](openhasp_config_manager/haad/layout/README.md), the variables and the parts of a config directory as one device sees them,
rendered exactly like a deployment renders them. It doesn't need Qt.

```python
from pathlib import Path

from openhasp_config_manager.model import ConfigModel

model = ConfigModel.load(Path("./openhasp-configs"), "plate35")

model.device.screen.width  # after rotation, like `device.screen.width` in the templates
model.variables()["common"]["margin"]  # the variables of common/ on this device: computed, with the overrides of the device
model.variables("common/page/mk")  # the variables of another path, like `vars -p common/page/mk -d plate35`

# the objects of one instance of a part, as an `!include` of it with these vars in a file of common/ renders them on page 4
card = {"obj": "obj", "x": 4, "y": 33, "w": 312, "h": 215}
for obj in model.render_part(
    "common/parts/tile/tile.jsonl", page=4, vars={"tile": {"id": 29, "caption": "Elapsed"}}, objects={4: card}
):
    print(obj.jsonl, model.describe(obj.origin))
```

* `render_part` renders a part with the variables of the device, its page as `page_index` and `vars`: templates, percentages in
  pixels, `theme.obj.*`, validation. `objects` are the other objects of the page by id, as they are sent to the plate: `b4` in the
  part is one of them (or of the part itself). The objects that the files of the device have on that page don't count, the page
  replaces them.
* `expand_part` gives the page, id and type of the objects of an instance before they are rendered: the ids of a part come from
  its variables alone.
* Errors are those of `check` and a deployment (`IncludeExpansionError`, `IncludedObjectError`, `TemplateRenderError`). Nothing
  is written, neither to the config directory nor to a plate.
* `load()` reads the files once: load the model again after the config changed.
* `model.device` has the name, folder, IP, screen and the `gui` and `hasp` settings of the device, not its credentials.

## AppDaemon Integration Utilities

If you want to integrate your openHASP devices with [AppDaemon](https://github.com/AppDaemon/appdaemon), openhasp-config-manager contains
some utilities to make this process easier. They run inside AppDaemon, so AppDaemon itself is not a dependency of this package: use
the `openhasp-config-manager` package from your AppDaemon environment (AppDaemon pins older versions of some libraries).

### Plate Controller

The `OpenHaspController` class provides a high-level interface to manage the state of your plate, send commands and listen to events.
See: [openhasp_config_manager/ad/README.md](openhasp_config_manager/ad/README.md) for more details and examples.

## API Client

If you don't want to use all of the file-tree related features of openhasp-config-manager,
but still want to interact with your openHASP devices using python and the official API,
you can use the `OpenHaspClient` class to do so. It provides a simple interface
to interact with a plate, send commands, listen to events and state updates.

See

- [example.py](example.py)
- [example_image.py](example_image.py)
- [example_jsonl.py](example_jsonl.py)

to see how to use it.

# FAQ

See the [FAQ](https://markusressel.github.io/openhasp-config-manager/guides/faq/) of the documentation, e.g. for the log of
a plate.

## Output file name length must not exceed 255 characters

openHASP has no folders, so the path of a file becomes its name on the plate (`0_home/0_header.jsonl` becomes
`0_home_0_header.jsonl`), and the plate limits the length of names. See
[The length of a file name](https://markusressel.github.io/openhasp-config-manager/configuration/#the-length-of-a-file-name).

# Contributing

GitHub is for social coding: if you want to write code, I encourage contributions
through pull requests from forks of this repository. Create GitHub tickets for
bugs and new features and comment on the ones that you are interested in.

# License

```text
openhasp-config-manager is free software: you can redistribute it and/or modify
it under the terms of the GNU AFFERO GENERAL PUBLIC LICENSE as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
```
