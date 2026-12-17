# Install

openhasp-config-manager is a Python program for Python 3.12 to 3.15. It has two parts:

- the command line tool `openhasp-config-manager`, which checks your config directory and deploys it to your plates,
- the GUI, started with `openhasp-config-manager gui`. It needs PyQt6 and a few more packages, so it is optional: the
  package extra `gui` installs them.

Pick one of the ways below. Each one ends with a command that prints the help of the tool.

## With uv or pip

[uv](https://docs.astral.sh/uv/) installs the tool into an environment of its own, so its dependencies don't mix with
those of other programs:

```shell
uv tool install 'openhasp-config-manager[gui]'
openhasp-config-manager -h
```

Leave out `[gui]` if you only want the command line tool. `uv tool upgrade openhasp-config-manager` updates it later.

With pip, create a virtual environment first:

```shell
python3 -m venv ~/venvs/openhasp-config-manager
source ~/venvs/openhasp-config-manager/bin/activate
pip3 install 'openhasp-config-manager[gui]'
openhasp-config-manager -h
```

Activate the environment again in each new shell (`source ~/venvs/openhasp-config-manager/bin/activate`). To remove it,
run `deactivate` and delete the folder `~/venvs/openhasp-config-manager`.

[venv-install](https://github.com/markusressel/venv-install), a small helper of the same author, does these steps in
one command: `venv-install openhasp-config-manager openhasp-config-manager`.

## Arch Linux (AUR)

The [AUR](https://aur.archlinux.org/pkgbase/openhasp-config-manager) has two packages:

- `openhasp-config-manager`: the command line tool,
- `openhasp-config-manager-gui`: the dependencies of the GUI, and its entry in the application menu.

With an AUR helper such as `yay`:

```shell
yay -S openhasp-config-manager openhasp-config-manager-gui
openhasp-config-manager -h
```

The packages use the Python of Arch Linux and its packages. What Arch Linux doesn't have comes from PyPI and goes into
`/usr/lib/openhasp-config-manager`. The menu entry starts `openhasp-config-manager gui` in your home directory, so it
opens `~/openhasp-configs`.

## Docker

The image `ghcr.io/markusressel/openhasp-config-manager` has the command line tool, without the GUI. Mount your config
directory to `/app/openhasp-configs` and a folder for the generated files to `/app/output`; these are the folders the
commands use when you don't name others:

```shell
docker run -it --rm \
  --user 1000:1000 \
  -v "./openhasp-configs:/app/openhasp-configs" \
  -v "./output:/app/output" \
  ghcr.io/markusressel/openhasp-config-manager \
  deploy
```

Without a command at the end (here `deploy`), the container prints the help. The container needs to reach your plates
over the network, like the tool does on your computer.

## The GUI on Linux

The GUI is made with Qt Quick. The PyQt6 wheels from PyPI contain it. With the PyQt6 of a Linux distribution, install
its Qt Quick modules too:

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
