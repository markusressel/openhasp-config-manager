# Install

openhasp-config-manager is a Python program for Python 3.12 to 3.15. It has two parts:

- the command line tool `openhasp-config-manager`, which checks your config directory and deploys it to your plates,
- the GUI, started with `openhasp-config-manager gui` (see [The GUI](../guides/gui.md)). It needs PyQt6 and a few more
  packages, so it is optional: install `openhasp-config-manager[gui]` instead of `openhasp-config-manager` to get them.

The first three ways below are alternatives: pick one. Each one ends with a command that prints the help of the tool
(see [Commands](../reference/cli.md)), and says how to update and remove it. If you use the PyQt6 of your Linux
distribution, read [The GUI on Linux](#the-gui-on-linux) as well. [From source](#from-source) is for working on
openhasp-config-manager itself.

## With uv or pip

[uv](https://docs.astral.sh/uv/) installs the tool into an environment of its own, so its dependencies don't mix with
those of other programs:

```shell
uv tool install 'openhasp-config-manager[gui]'
openhasp-config-manager -h
```

Leave out `[gui]` if you only want the command line tool. uv brings a fitting Python if yours is older than 3.12.
`uv tool upgrade openhasp-config-manager` updates it, `uv tool uninstall openhasp-config-manager` removes it.

With pip, create a virtual environment first:

```shell
python3 -m venv ~/venvs/openhasp-config-manager
source ~/venvs/openhasp-config-manager/bin/activate
pip3 install 'openhasp-config-manager[gui]'
openhasp-config-manager -h
```

Activate the environment again in each new shell (`source ~/venvs/openhasp-config-manager/bin/activate`). To update,
run `pip3 install -U 'openhasp-config-manager[gui]'` in it. To remove it, run `deactivate` and delete the folder
`~/venvs/openhasp-config-manager`.

[venv-install](https://github.com/markusressel/venv-install), a small helper of the same author, does these steps in
one command. Its arguments are the package and the command: `venv-install openhasp-config-manager openhasp-config-manager`.

## Arch Linux (AUR)

The [AUR](https://aur.archlinux.org/pkgbase/openhasp-config-manager) has two packages:

- `openhasp-config-manager`: the command line tool,
- `openhasp-config-manager-gui`: the dependencies of the GUI, and its entry in the application menu.

With an AUR helper such as `yay`:

```shell
yay -S openhasp-config-manager openhasp-config-manager-gui
openhasp-config-manager -h
```

The packages use the Python of Arch Linux and its packages, including Qt Quick and Tk for the GUI. What Arch Linux
doesn't have comes from PyPI and goes into `/usr/lib/openhasp-config-manager`. The menu entry starts
`openhasp-config-manager gui` in your home directory, so it opens `~/openhasp-configs` if you have one (see
[Open a config directory](../guides/gui.md#open-a-config-directory)).

Your AUR helper updates them with the system (`yay -Syu`). `sudo pacman -R openhasp-config-manager-gui
openhasp-config-manager` removes them.

## Docker

The image `ghcr.io/markusressel/openhasp-config-manager` has the command line tool, without the GUI. Without a
command, the container prints the help:

```shell
docker run --rm ghcr.io/markusressel/openhasp-config-manager
```

Once you have a config directory (see [First steps](first-steps.md)), mount it to `/app/openhasp-configs`, and a
folder for the generated files (the [output directory](../configuration/index.md#the-output-directory)) to
`/app/output`. These are the folders the commands use when you don't name others. `--user` makes the generated files
yours:

```shell
docker run -it --rm \
  --user "$(id -u):$(id -g)" \
  -v "./openhasp-configs:/app/openhasp-configs" \
  -v "./output:/app/output" \
  ghcr.io/markusressel/openhasp-config-manager \
  check
```

The container needs to reach your plates and your MQTT broker over the network, like the tool does on your computer.
`docker pull ghcr.io/markusressel/openhasp-config-manager` updates the image, `docker rmi` with the same name removes it.

## The GUI on Linux

This section is not another way to install: it is for those who use the PyQt6 of their Linux distribution instead
of the one from PyPI. The GUI is made with Qt Quick. With uv, pip and the AUR packages you have it already. With the
PyQt6 of a distribution, install its Qt Quick modules too:

- Arch Linux: `qt6-declarative`,
- Debian and Ubuntu: `python3-pyqt6.qtquick` and the `qml6-module-qtquick*` packages (`QtQuick`, `.Controls`,
  `.Layouts`, `.Templates` and `.Window`).

While the GUI starts, a splash screen shows. It needs Tk for Python (`tkinter`: the package `tk` on Arch Linux,
`python3-tk` on Debian and Ubuntu). Without Tk, or without a display, the GUI starts without a splash screen, and the log
says so. The Pythons that uv installs have Tk. A Python built by pyenv has Tk only if Tk and its headers were installed
when it was built: install them, then build that Python again with `pyenv install --force <version>`.

## From source

To work on openhasp-config-manager itself, clone the repository. uv installs the Python of `.python-version` and the
project with the GUI and the development tools into `.venv`:

```shell
git clone https://github.com/markusressel/openhasp-config-manager
cd openhasp-config-manager
uv sync --extra gui
uv run openhasp-config-manager -h
```

`just test`, `just lint` and `just format` run the tests, the checks of Ruff and the formatter. See
[Development](../development/index.md) for how the code is built.

## Next

[First steps](first-steps.md) creates a config directory for your first plate and deploys it.
