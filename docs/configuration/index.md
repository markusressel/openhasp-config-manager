# The config directory

The **config directory** is the folder that holds the files of all your plates. Every command takes it with
`-c` (`--config-dir`, see [Common options](../reference/cli.md#common-options)); without it, they use
`./openhasp-configs`. A larger one looks like this:

```text
openhasp-configs
├── global.vars.yaml
├── theme.yaml
├── common
│   ├── dialog
│   │   ├── connected.jsonl
│   │   └── offline.jsonl
│   ├── navigation_bar.jsonl
│   └── page_header.jsonl
└── devices
    └── touch_down_1
        ├── 0_home
        │   ├── 0_header.jsonl
        │   ├── 1_content.jsonl
        │   └── page.cmd
        ├── 5_about
        │   ├── 0_header.jsonl
        │   ├── 1_content.jsonl
        │   └── page.cmd
        ├── boot.cmd
        ├── config.json
        ├── offline.cmd
        └── online.cmd
```

`boot.cmd` runs the shared files and the command file of each page, and `0_home/page.cmd` runs the files of its page.
They use the names the files have on the plate (see [File names on the plate](#file-names-on-the-plate)):

`devices/touch_down_1/boot.cmd`

```text
run L:/common_page_header.jsonl
run L:/common_navigation_bar.jsonl
run L:/0_home_page.cmd
run L:/5_about_page.cmd
```

`devices/touch_down_1/0_home/page.cmd`

```text
run L:/0_home_0_header.jsonl
run L:/0_home_1_content.jsonl
```

- `devices` is required. It has one folder per plate, the **device folder**. The name of the folder is the name of the
  plate in commands (`-d touch_down_1`) and in the [GUI](../guides/gui.md). It doesn't have to match anything on the
  plate: name it after the plate on the wall.
- A device folder holds `config.json`, the settings of the plate (see [Plate settings](config-json.md)), and the files
  only this plate gets. Its subfolders are up to you. The numbers in `0_home` and `1_content` only sort the files in a
  file browser: they mean nothing to openhasp-config-manager or openHASP.
- `common` is optional. It holds the files that every plate can use. A plate gets a file of `common` only when one of
  its command files runs it, under the name `common_<path>`, as `boot.cmd` above does.
- The `*.yaml` files are variables, whatever their name, and their folder decides where they apply. See
  [Variables](variables.md). `theme.yaml` is a variable file too, see [Theme](theme.md).

A header that every page shows goes on page 0, see [Objects on every page](objects.md#objects-on-every-page).

## The files

| File | What it is |
|---|---|
| `*.jsonl` | Objects of pages, one object after the other. See [Objects and templates](objects.md). |
| `*.cmd` | [openHASP commands](https://www.openhasp.com/latest/commands/), one per line, e.g. `run L:/home.jsonl`. |
| `*.yaml` | Variables for the templates. They are not uploaded. |
| `*.png`, `*.bin`, `*.ttf` | Images and fonts. See [Images and fonts](images-and-fonts.md). |
| `config.json` | The settings of the plate, in its device folder. |

## File names on the plate

openHASP has no folders. openhasp-config-manager joins the path of a file with `_` when it uploads it:

- `devices/touch_down_1/0_home/0_header.jsonl` becomes `0_home_0_header.jsonl`: the path inside the device folder,
- `common/dialog/offline.jsonl` becomes `common_dialog_offline.jsonl`: `common_` and the path inside `common`.

This flattened name is the one you write in command files (`run L:/0_home_0_header.jsonl`) and in `src` of images
(see [Images](images-and-fonts.md#images)). What openhasp-config-manager reads itself takes the path in the config
directory instead: an [`!include`](parts.md#the-include-object) (`common/parts/tile/tile.jsonl`) and `vars -p`
(`devices/touch_down_1/0_home`).

Two files whose paths flatten to the same name, like `a_b/c.jsonl` and `a/b_c.jsonl`, or `common/x.jsonl` and
`common_x.jsonl` in a device folder, would overwrite each other on the plate. `check`, `generate` and a deployment
report them as an error that names both files: give them different names.

### The length of a file name

The plate limits the length of a name: 255 characters on openHASP 0.7 for the ESP32, fewer on older firmware and on the
ESP8266. A deployment refuses a longer name with the error "Output file name length must not exceed 255 characters",
and the GUI refuses to rename or move a file to one. For a plate with a lower limit, set it with
`max_file_name_length`, see [Plate settings](config-json.md#the-longest-file-name).

## Which files a plate gets

openHASP runs a few command files by their name: `boot.cmd` when the plate starts, `online.cmd` and `offline.cmd` when
its MQTT connection comes and goes, `mqtt_on.cmd` and `mqtt_off.cmd` (see the
[openHASP docs](https://www.openhasp.com/latest/commands/)). openhasp-config-manager uploads:

- these files from the top of the device folder. In a subfolder or in `common`, such a file gets a flattened name
  (`common_boot.cmd`), and the plate doesn't run it by itself,
- the command files and JSONL files they run, e.g. `run L:/0_home_page.cmd`, and the files those run,
- the file that `hasp.pages` in `config.json` names (`L:/pages.jsonl` on openHASP 0.7, `/pages.jsonl` before), if the top
  of the device folder has it,
- the images and fonts these files use (see [Images and fonts](images-and-fonts.md)).

A JSONL file that nothing runs stays on your computer. It can still be a part that other files include, see
[Parts](parts.md#the-include-object).

## An existing pages.jsonl

openHASP loads `/pages.jsonl` when the plate starts (the file that `hasp.pages` in its `config.json` names). A
deployment doesn't change that setting on the plate (see
[Changing the settings of the plate](config-json.md#changing-the-settings-of-the-plate)), so a `pages.jsonl` you made
before stays active next to your new files:

- To keep it, download it from the plate into the device folder, next to `config.json`. openhasp-config-manager then
  checks and uploads it like the other JSONL files, and you can split it into files later.
- To get rid of it, delete it in the file browser of the plate's web page. `deploy -P` deletes it too, together with all
  other files on the plate that the deployment doesn't have.

## The output directory

`generate` and `deploy` write the processed files of each plate to the **output directory**, one folder per plate, and
`upload` sends them from there. It is `./output` unless you name another one with `-o` (`--output-dir`).

The GUI writes to `.openhasp-config-manager/output` inside the config directory. Only when you start it with `-c`, or
in the folder that has `openhasp-configs`, does it use `./output` like the commands.
