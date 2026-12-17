# Commands

`openhasp-config-manager` has one command per task. `-h` (`--help`) prints the help of the tool or of a command, and
`--version` its version:

```text
> openhasp-config-manager -h
Usage: openhasp-config-manager [OPTIONS] COMMAND [ARGS]...

Commands:
  check       Checks the config directory for errors and warnings,...
  cmd         Sends a command request to a device.
  deploy      Combines the generation and upload of a configuration, and...
  generate    Generates the output files for all devices in the given...
  gui         Launches the GUI of openhasp-config-manager.
  help        Show this message and exit.
  listen      Prints the MQTT messages that a device sends.
  logs        Prints the logs of a device until interrupted (Ctrl+C).
  preview     Renders pages like the preview of the GUI shows them, from...
  screenshot  Requests a screenshot from the given device and stores it...
  shell       Connects to the telnet server of a device.
  state       Sends a state update request to a device.
  upload      Uploads the previously generated configuration to their...
  vars        Prints the variables accessible in a given path.
```

## Common options

Most commands take these options:

| Option | What it is | Default |
|---|---|---|
| `-c`, `--config-dir PATH` | The config directory, see [The config directory](../configuration/index.md). | `./openhasp-configs` |
| `-d`, `--device TEXT` | The name of a plate: the name of its folder in `devices`. | all plates, where a command allows it |
| `-o`, `--output-dir PATH` | The output directory, see [The output directory](../configuration/index.md#the-output-directory). | `./output` |

A command that talks to a plate reads how to reach it from the plate's `config.json`, see
[Plate settings](../configuration/config-json.md).

## Check and render

### check

Checks the config directory for errors and warnings, without writing or sending anything.

```shell
openhasp-config-manager check [-c DIR] [-d DEVICE] [--json]
```

It prints what a deployment would fail on, and the problems the GUI shows: duplicate ids, objects outside of the
screen, unknown template variables, a name that two YAML files of one folder define. When it checks all plates, it lists
the variables that no plate uses as hints.

| Option | What it does |
|---|---|
| `-d`, `--device` | Check only this plate. |
| `--json` | Print the result as JSON. |

It exits with 1 if there are errors. `generate` and a deployment stop at the first of these errors; a warning doesn't
stop them.

### preview

Renders pages as the preview of the GUI shows them, from the files on disk, without sending anything.

```shell
openhasp-config-manager preview [-c DIR] [-d DEVICE] [-p PAGE]... [-o DIR] [--scale FACTOR]
```

It writes `<output dir>/<device>/page_<n>.png` and prints the path of each image. It exits with 1 if a plate can't be
rendered.

| Option | What it does | Default |
|---|---|---|
| `-d`, `--device` | Render only this plate. | all plates |
| `-p`, `--page` | A page to render; can be given more than once. | all pages with objects |
| `-o`, `--output-dir` | Where to write the images. | `.openhasp-config-manager/preview` in the config directory |
| `--scale` | The size of the images, from 0.25 to 4. 1 is the plate's pixels. | 1 |

### vars

Prints the variables that the files of a folder see, with their computed values. A variable that uses a name that is no
variable there, like a parameter of a [part](../configuration/parts.md#the-variables-of-a-part), is printed as it is
written, and a last line names these names. See
[Variables](../configuration/variables.md#printing-the-variables-of-a-folder).

```shell
openhasp-config-manager vars [-c DIR] [-p PATH] [-d DEVICE]
```

| Option | What it does | Default |
|---|---|---|
| `-p`, `--path` | The folder inside the config directory, e.g. `devices/touch_down_1/home`. | the config directory |
| `-d`, `--device` | The plate whose `device` the variables of a folder outside the device folders (e.g. `common`) use. Without it, the variables that use `device` are printed as they are written. | |

## Deploy

See [Deploying to plates](../guides/deploying.md) for what these commands do on the plate.

### generate

Generates the output files of the plates: processes the config directory and writes the result to the output directory.

```shell
openhasp-config-manager generate [-c DIR] [-o DIR] [-d DEVICE]
```

### upload

Uploads the files that `generate` wrote to their plates.

```shell
openhasp-config-manager upload [-c DIR] [-o DIR] [-d DEVICE] [-P] [-D]
```

| Option | What it does |
|---|---|
| `-P`, `--purge` | Delete the files on the plate that are not part of the generated output. |
| `-D`, `--diff` | Show a diff of each file that is uploaded. |

### deploy

Generates and uploads the files of the plates, and makes each plate load them.

```shell
openhasp-config-manager deploy [-c DIR] [-o DIR] [-d DEVICE] [-P] [-D] [--restart]
```

| Option | What it does |
|---|---|
| `-P`, `--purge` | Delete the files on the plate that are not part of the generated output. |
| `-D`, `--diff` | Show a diff of each file that is uploaded. |
| `--restart` | Restart the plate after every change. Without it, the plate only rebuilds its pages, unless its settings or fonts changed. |

## Talk to a plate

### cmd

Sends an [openHASP command](https://www.openhasp.com/latest/commands/) to a plate over MQTT.

```shell
openhasp-config-manager cmd [-c DIR] [-d DEVICE] -C COMMAND [-p PAYLOAD]
```

| Option | What it does |
|---|---|
| `-C`, `--command` | The name of the command, e.g. `backlight`. Required. |
| `-p`, `--payload` | The payload of the command, e.g. `'{"state":"on","brightness":128}'`. |

Without `-d`, it sends the command to every plate.

### state

Sets the state of an object over MQTT.

```shell
openhasp-config-manager state [-c DIR] [-d DEVICE] -o OBJECT -s STATE
```

| Option | What it does |
|---|---|
| `-o`, `--object` | The object, e.g. `p1b15`. Required. |
| `-s`, `--state` | The state to set. A JSON object sets several properties at once. Required. |

### listen

Prints the MQTT messages that a plate sends on `hasp/<device>/<path>`, until you stop it with Ctrl+C.

```shell
openhasp-config-manager listen [-c DIR] [-d DEVICE] -p PATH
```

| Option | What it does |
|---|---|
| `-p`, `--path` | The MQTT sub-path to listen to, e.g. `state/#`. Required. |

`<device>` is the `name` in the `mqtt` section of the plate's `config.json`.

### logs

Prints the log of a plate until you stop it with Ctrl+C.

```shell
openhasp-config-manager logs [-c DIR] -d DEVICE [-o FILE] [--reconnect] [--color | --no-color]
```

| Option | What it does |
|---|---|
| `-d`, `--device` | The plate. Required. |
| `-o`, `--output` | Also append the log to this file, without colors. |
| `--reconnect` | Connect again when the connection to the plate is lost, e.g. while it restarts. |
| `--color`, `--no-color` | Highlight the log, or don't. By default only when the output is a terminal. |

It highlights the parts of a line (time, tag, message) and the errors and warnings. The status of the connection goes to
stderr, so the log itself can be piped into other tools, e.g. [lnav](https://lnav.org):

```shell
openhasp-config-manager logs -d plate35 --reconnect | lnav
```

The log comes from the telnet server of the plate, which allows only one connection at a time. A second `logs`, a
`shell` or the Logs view of the GUI waits until the first one is closed.

openHASP doesn't write the level of a message as text, only as the color of the line, and only when the plate sends
colors (`debug.ansi` in the settings of the plate: a deployment doesn't send it, but the Logs view of the GUI offers to
turn it on). Without colors, the level is guessed from the tag and from words
like "failed" or "timeout".

### shell

Connects to the telnet server of a plate, for openHASP's own console.

```shell
openhasp-config-manager shell [-c DIR] -d DEVICE
```

### screenshot

Takes a screenshot of what a plate shows and saves it in a folder.

```shell
openhasp-config-manager screenshot [-c DIR] -d DEVICE [-o DIR]
```

| Option | What it does | Default |
|---|---|---|
| `-d`, `--device` | The plate. Required. | |
| `-o`, `--output-dir` | The folder for the image. | the current folder |

## The GUI

### gui

Starts the GUI, see [The GUI](../guides/gui.md). A folder that is no config directory shows the start screen, where you
can choose another one.

```shell
openhasp-config-manager gui [-c DIR] [-o DIR]
```

| Option | What it does | Default |
|---|---|---|
| `-c`, `--config-dir` | The config directory. | `./openhasp-configs` if it exists, else the one opened last |
| `-o`, `--output-dir` | The output directory. | `./output` for the config directory of `-c` or `./openhasp-configs`, else `.openhasp-config-manager/output` in the config directory |

### help

Prints the help of the tool, like `-h`.
