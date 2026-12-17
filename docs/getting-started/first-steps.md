# First steps

This page creates a config directory for one plate, adds a page with a title and a button, checks it and deploys it.
You need:

- openhasp-config-manager, see [Install](install.md),
- a plate with openHASP 0.7 that is connected to your network, and its IP address,
- for the commands that talk to the plate over MQTT (`cmd`, `state`, `listen`): an MQTT broker the plate is connected to.

## 1. Create the config directory

A config directory is a folder with a `devices` folder in it, and one folder per plate in `devices`. The name of a
plate's folder is the name you use for it in commands, e.g. `-d living_room`. The commands look for
`./openhasp-configs` when you don't name a folder with `-c`, so this name saves typing:

```shell
mkdir -p openhasp-configs/devices/living_room
```

Run the commands of this page in the folder that contains `openhasp-configs`.

## 2. Add the settings of the plate

openhasp-config-manager reads the settings of a plate from its `config.json`: the size of its screen, its MQTT broker,
the user of its web page. Download the file with the file browser of the plate's web page (see
[the openHASP FAQ](https://www.openhasp.com/latest/faq/?h=web#is-there-a-file-browser-built-in)) into
`openhasp-configs/devices/living_room/config.json`.

Then add a section `openhasp_config_manager` with the IP address of the plate and the size of its screen:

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
    ...
  }
}
```

`...` stands for the rest of the file as you downloaded it: keep it. [Plate settings](../configuration/config-json.md)
explains the section and the settings a deployment changes on the plate.

## 3. Write a page

A page is a list of objects in a `.jsonl` file. openHASP knows each object by its page and its `id`, and `obj` says
what it is: a `label`, a `btn` (button), a `slider` and so on. Create
`openhasp-configs/devices/living_room/home.jsonl`:

```json5
// the first page of the living room
{"page": 1, "id": 1, "obj": "label", "x": 0, "y": 0, "w": 320, "h": 40, "text": "Living room"}
{
  "page": 1,
  "id": 2,
  "obj": "btn",
  "x": 10,
  "y": 60,
  "w": 300,
  "h": 60,
  "text": "Lights"
}
```

The comment and the line breaks of the second object are not JSONL: openhasp-config-manager removes them before it
uploads the file. [Objects and templates](../configuration/objects.md) has the details.

The plate loads a JSONL file only when a command file tells it to. `boot.cmd` runs when the plate starts. Create
`openhasp-configs/devices/living_room/boot.cmd`:

```text
run L:/home.jsonl
```

## 4. Check it

`check` reads the whole config directory and reports what a deployment would fail on, without sending anything:

```shell
openhasp-config-manager check
```

It also warns about objects outside of the screen, two objects with the same id and templates that use an unknown
variable. It exits with 1 when there are errors.

It may also print "Could not find file 'pages.jsonl' referenced by hasp.pages". openHASP loads the file that `hasp.pages`
in `config.json` names when it starts, `/pages.jsonl` by default. This config doesn't have one, so you can ignore the
message, or set `hasp.pages` to `""`.

## 5. Look at it

The GUI shows the page as the plate will draw it:

```shell
openhasp-config-manager gui
```

Without the GUI, `openhasp-config-manager preview` renders the pages into PNG files. See [The GUI](../guides/gui.md).

## 6. Deploy it

The plate takes files over HTTP, so its web server has to run. `deploy` generates the files, uploads those that
changed and makes the plate load them:

```shell
openhasp-config-manager deploy -d living_room
```

Without `-d`, it deploys all plates. [Deploying to plates](../guides/deploying.md) explains what happens on the plate
and what to do when the upload fails.

## Next

- Share a header between plates: put it in `common`, see [The config directory](../configuration/index.md).
- Compute positions and texts with templates and variables: [Objects and templates](../configuration/objects.md) and
  [Variables](../configuration/variables.md).
- Give all buttons the same look: [Theme](../configuration/theme.md).
