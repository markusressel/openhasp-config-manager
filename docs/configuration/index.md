# The config directory

The **config directory** is the folder that holds the files of all your plates. Every command takes it with
`-c` (`--config-dir`); without it, they use `./openhasp-configs`. A larger one looks like this:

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

- `devices` is required. It has one folder per plate, the **device folder**. The name of the folder is the name of the
  plate in commands (`-d touch_down_1`) and in the GUI. Name it after the plate on the wall.
- A device folder holds `config.json`, the settings of the plate (see [Plate settings](config-json.md)), and the files
  only this plate gets. Its subfolders are up to you.
- `common` is optional. Every plate gets its files, as if they were in its own folder.
- The `*.yaml` files are variables, see [Variables](variables.md). `theme.yaml` is a variable file too, see
  [Theme](theme.md).

## The files

| File | What it is |
|---|---|
| `*.jsonl` | Objects of pages, one object after the other. See [Objects and templates](objects.md). |
| `*.cmd` | openHASP commands, one per line, e.g. `run L:/home.jsonl`. |
| `*.yaml` | Variables for the templates. They are not uploaded. |
| `*.png`, `*.bin`, `*.ttf` | Images and fonts. See [Images and fonts](images-and-fonts.md). |
| `config.json` | The settings of the plate, in its device folder. |

## Which files a plate gets

openHASP runs a few command files by their name: `boot.cmd` when the plate starts, `online.cmd` and `offline.cmd` when
its MQTT connection comes and goes, `mqtt_on.cmd` and `mqtt_off.cmd`. openhasp-config-manager uploads:

- these files from the device folder,
- the command files and JSONL files they run, e.g. `run L:/0_home_page.cmd`, and the files those run,
- the file that `hasp.pages` in `config.json` names (`/pages.jsonl` by default), if the device folder has it. It is
  uploaded as it is, without line breaks, comments or templates: write it as plain JSONL, or run your files from
  `boot.cmd` instead,
- the images and fonts these files use (see [Images and fonts](images-and-fonts.md)).

A JSONL file that nothing runs stays on your computer. It can still be a part that other files include, see
[Parts](parts.md).

## File names on the plate

openHASP has no folders. openhasp-config-manager joins the path of a file with `_` when it uploads it:

- `devices/touch_down_1/0_home/0_header.jsonl` becomes `0_home_0_header.jsonl`: the path inside the device folder,
- `common/dialog/offline.jsonl` becomes `common_dialog_offline.jsonl`: `common_` and the path inside `common`.

This flattened name is the one you write in command files and in `src` of images: `run L:/0_home_0_header.jsonl`.

### The length of a file name

openHASP 0.7 on an ESP32 stores its files in LittleFS, which allows names of up to 255 characters. A deployment refuses
a longer flattened name with the error "Output file name length must not exceed 255 characters", and the GUI refuses to
rename or move a file to such a name.

Older firmware that stored the files in SPIFFS allowed only 30 characters, and on an ESP8266 the limit is 31. For such a
plate, set its limit with `max_file_name_length` in `config.json`, see [Plate settings](config-json.md#the-longest-file-name).

## The output directory

`generate` and `deploy` write the processed files of each plate to the **output directory**, one folder per plate, and
`upload` sends them from there. It is `./output` unless you name another one with `-o` (`--output-dir`). The GUI uses
`.openhasp-config-manager/output` inside the config directory when the config directory isn't `./openhasp-configs` or
given with `-c`.
