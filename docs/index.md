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
result, and then it uploads only the files that changed. A `pages.jsonl` you already have moves in as it is (see
[An existing pages.jsonl](configuration/index.md#an-existing-pagesjsonl)).

## An example

A **config directory** holds the files of all plates. `common` has the files that every plate can use, and `devices`
has a folder for each plate:

```text
openhasp-configs
├── global.vars.yaml          # variables for all plates
├── common
│   └── header.jsonl          # a header on every page
└── devices
    └── living_room           # one plate
        ├── boot.cmd          # what the plate runs when it starts
        ├── config.json       # its openHASP settings, plus its IP address
        └── home.jsonl        # its first page
```

`header.jsonl` draws a label at the top of the screen. openHASP shows the objects of page 0 on every page, and its
text comes from a variable:

```json5
// the title bar of every page
{
  "page": 0,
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
`device.screen.width` is the width of the plate's screen, from its `config.json`. `header.title` is a variable of
`global.vars.yaml`, and a plate can set its own title in a YAML file in its folder (see
[Variables](configuration/variables.md)).

The plate loads only the files that `boot.cmd` runs. openHASP has no folders, so `common/header.jsonl` is called
`common_header.jsonl` on the plate:

```text
run L:/common_header.jsonl
run L:/home.jsonl
```

One command checks the files of all plates and uploads what changed:

```shell
openhasp-config-manager deploy
```

[First steps](getting-started/first-steps.md) starts with one plate and one page, and
[The config directory](configuration/index.md) shows how plates share files like this header.

## What else it does

- **A GUI** shows the pages as the plate draws them, lets you move objects with the mouse or edit them as text, and
  deploys. It follows changes to the files on disk, so a text editor or an LLM (see
  [Working with an LLM](guides/llm.md)) can edit them at the same time. See [The GUI](guides/gui.md).
- **A theme and parts**: the theme gives all objects of a type the same look, and a part is a group of objects you
  write once and include with other values, e.g. a row of buttons. See [Theme](configuration/theme.md) and
  [Parts](configuration/parts.md).
- **Commands for a plate** send it an openHASP command, set the state of an object, print its log or take a screenshot.
  See [Commands](reference/cli.md).
- **A Python client** talks to plates over MQTT and HTTP, for automations in AppDaemon or any other Python program. See
  [Home Assistant and AppDaemon](guides/home-assistant.md).

!!! note "Project status"
    The author uses openhasp-config-manager every day for his own plates. It is still in development: error messages
    are sometimes short, and your setup may hit a case his doesn't. Issues and pull requests are welcome on
    [GitHub](https://github.com/markusressel/openhasp-config-manager/issues).
