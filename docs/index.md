# openhasp-config-manager

<div class="hero" markdown>

![](images/icon-animated.svg)

<div markdown>

openhasp-config-manager keeps the pages of all your [openHASP](https://www.openhasp.com) touch panels in one folder
on your computer. It checks them for mistakes, shows them in a preview and uploads them to the panels. openHASP calls
such a touch panel a **plate**: an ESP32 with a touch screen that shows buttons, sliders and labels and reports
touches over MQTT.

[Get started](getting-started/install.md){ .md-button .md-button--primary }
[The GUI](guides/gui.md){ .md-button }

</div>

</div>

![The GUI: devices and files, the page preview with the properties of the selected object, and the text editor next to the rendered JSONL](screenshots/gui-light.png#only-light)
![The GUI: devices and files, the page preview with the properties of the selected object, and the text editor next to the rendered JSONL](screenshots/gui.png#only-dark)

## Why

openHASP reads the layout of its pages from `pages.jsonl`, a file with one object per line, and you upload it in the
web page of each plate. With several plates, the same header and the same navigation bar end up copied into each
file, and a typo shows up only when the plate draws the page wrong.

openhasp-config-manager lets you write a page once and use it on every plate. It adds what plain JSONL doesn't have:
comments, line breaks inside an object, variables and calculations. Before anything goes to a plate, it checks the
result, and then it uploads only the files that changed.

## An example

A **config directory** holds the files of all plates. `common` has the files every plate gets, and `devices` has a
folder for each plate:

```text
openhasp-configs
├── global.vars.yaml          # variables for all plates
├── common
│   └── header.jsonl          # the header of every page
└── devices
    └── living_room           # one plate
        ├── boot.cmd          # what the plate runs when it starts
        ├── config.json       # its settings, with its IP address
        └── home.jsonl        # its first page
```

`boot.cmd` runs the two JSONL files on the plate, so it loads the header and the page.

`header.jsonl` draws a label at the top of page 1. Its text comes from a variable, so each plate can show its own
title:

```json5
// the title bar of page 1
{
  "page": 1,
  "id": 1,
  "obj": "label",
  "x": 0,
  "y": 0,
  "w": "{{ device.screen.width }}",
  "h": 40,
  "text": "{{ header.title }}"
}
```

`{{ ... }}` is a template: openhasp-config-manager replaces it with a value before it uploads the file.
`device.screen.width` is the width of the plate's screen, `header.title` a variable of `global.vars.yaml`. One command
checks the files of all plates and uploads what changed:

```shell
openhasp-config-manager deploy -c ./openhasp-configs
```

[First steps](getting-started/first-steps.md) builds this example from scratch.

## What else it does

- **A GUI** shows the pages as the plate draws them, lets you move objects with the mouse or edit them as text, and
  deploys. It follows changes to the files on disk, so a text editor or an LLM can edit them at the same time. See
  [The GUI](guides/gui.md).
- **Commands** send a command to a plate, set the state of an object, print its log or take a screenshot. See
  [Commands](reference/cli.md).
- **A Python client** talks to plates over MQTT and HTTP, for automations in AppDaemon or Home Assistant. See
  [Home Assistant and AppDaemon](guides/home-assistant.md).

!!! note "Project status"
    The author uses openhasp-config-manager every day for his own plates. It is still in development: error messages
    are sometimes short, and your setup may hit a case his doesn't. Issues and pull requests are welcome on
    [GitHub](https://github.com/markusressel/openhasp-config-manager/issues).
