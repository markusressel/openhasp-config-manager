# Variables

A **variable** is a value with a name that templates can use, such as a color, a margin or the title of a page. You
define variables in `*.yaml` files in the config directory, and use them in the templates of your objects (see
[Templates](objects.md#templates)):

`openhasp-configs/global.vars.yaml`

```yaml
about:
  page_title: "About"
```

`openhasp-configs/common/about_page.jsonl`

```json5
{
  "page": 9,
  "id": 1,
  "obj": "label",
  "text": "{{ about.page_title }}"
}
```

A nested key is written with dots: `about.page_title`. The name of the YAML file doesn't matter, only its folder does.

## Where a variable applies

The folder of a YAML file decides which files see its variables:

- A file in the root of the config directory (`openhasp-configs/global.vars.yaml`) applies to all files of all plates.
- A file in a folder applies to the files in that folder and its subfolders: in `devices/my_device/` to all files of
  that plate, in `devices/my_device/home/` only to the files of `home`.

When two files define the same name, the one in the deeper folder wins. A plate can so override a global value:

`openhasp-configs/devices/my_device/device.vars.yaml`

```yaml
about:
  page_title: "About this plate"
```

The files in `common` see the variables of the plate they are deployed to, so the same `about_page.jsonl` shows
"About this plate" on `my_device` and "About" on all other plates.

## Computed values

The value of a variable can be a template itself, computed from other variables and from `device`, the
[`openhasp_config_manager` section](config-json.md#the-section-openhasp_config_manager) of the plate's `config.json`:

```yaml
common:
  margin: 4
  card:
    x: "{{ common.margin }}"
    w: "{{ device.screen.width - common.margin * 2 }}"
    padding: 6
    inner_w: "{{ common.card.w - common.card.padding * 2 }}"
```

- A value is computed with the variables of the path it is used in. A plate that overrides `common.margin` so gets its
  own `common.card.w`. For the files in `common`, that includes the variables of the device folder.
- The order of the definitions doesn't matter. Variables that depend on each other in a cycle, and names that don't
  exist, are errors that `check` and a deployment report.
- A value that is a single template (`"{{ ... }}"`) is the value of the expression: a number, a list and so on. Other text
  with templates stays text, unless it is a number.
- Objects (`p1b2`) can't be used in variables, because the variables are computed before the objects. Use them in the
  objects instead.
- To keep the braces in a value, write `"{% raw %}{{ text }}{% endraw %}"`.

## Variables with a meaning

A few names have a meaning for openhasp-config-manager:

| Name | What it does |
|---|---|
| `theme.obj.<type>` | Default properties of all objects of a type. See [Theme](theme.md). |
| `include_files` | Files to upload that no config file uses. See [Images and fonts](images-and-fonts.md#files-that-no-config-file-uses). |
| `binary_images` | PNG images to convert to the binary format of openHASP. See [Images and fonts](images-and-fonts.md#binary-images). |

## Printing the variables of a folder

`vars` prints all variables that the files of a folder see, with their computed values, ready to copy:

```shell
> openhasp-config-manager vars -p devices/touch_down_1/home
common.navbar.first_page: 1
common.navbar.last_page: 4
...
header.title: Home
```

For a folder outside the device folders, such as `common`, name the plate with `-d`. Without it, the variables that use
`device` are printed as they are written. See [`vars`](../reference/cli.md#vars).

`check` lists the variables that no file of any plate uses as hints. They don't fail the check.
