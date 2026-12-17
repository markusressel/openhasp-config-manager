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

A nested key is written with dots: `about.page_title`. The name of the YAML file doesn't matter, only its folder does:
every file that ends in `.yaml` is read (not `.yml`). Templates work in `.jsonl` and `.cmd` files.

## Where a variable applies

The folder of a YAML file decides which files see its variables:

- A file in the root of the config directory (`openhasp-configs/global.vars.yaml`) applies to all files of all plates.
- A file in a folder applies to the files in that folder and its subfolders: in `devices/my_device/` to all files of
  that plate, in `devices/my_device/home/` only to the files of `home`.
- The files in `common` see the variables of `common` and its subfolders, and those of the plate they are deployed to:
  the root and its device folder, not the subfolders of the device folder. `common` and its subfolders win over the
  root, and the device folder wins over `common`.

When two folders define the same name, the deeper folder wins. Mappings are merged key by key, so a plate overrides
only the keys it names:

`openhasp-configs/global.vars.yaml`

```yaml
colors:
  text: "#FFFFFF"
  accent: "#FF9800"
```

`openhasp-configs/devices/kitchen/device.vars.yaml`

```yaml
colors:
  accent: "#00BCD4"
```

On `kitchen`, `colors.accent` is `#00BCD4` and `colors.text` stays `#FFFFFF`. A list or a single value is replaced as a
whole. The files of one folder are merged in the order of their names, so when `a.yaml` and `b.yaml` both define a
name, `b.yaml` wins. [`check`](../reference/cli.md#check) warns about such a name: give each name one file per folder.

The files in `common` see the variables of the plate, so a `common/about_page.jsonl` with `about.page_title` shows the
title of each plate. A part gets variables of its own as well, see [The variables of a part](parts.md#the-variables-of-a-part).

## Computed values

The value of a variable can be a template itself, computed from other variables and from `device`, the `device` part
of the [`openhasp_config_manager` section](config-json.md#the-section-openhasp_config_manager) of the plate's
`config.json` (`device.screen.width`, `device.ip`):

```yaml
layout:
  margin: 4
  card:
    x: "{{ layout.margin }}"
    w: "{{ device.screen.width - layout.margin * 2 }}"
    padding: 6
    inner_w: "{{ layout.card.w - layout.card.padding * 2 }}"
```

- A value is computed again for each folder that uses it, with the variables of that folder. A plate that overrides
  `layout.margin` therefore gets its own `layout.card.w`.
- The order of the definitions doesn't matter. Variables that depend on each other in a cycle, and names that don't
  exist, are errors that `check` and a deployment report.
- A value that is a single template is the value of the expression: `"{{ 5 * 2 }}"` is the number 10, and
  `"{{ [1, 2] }}"` a list. Text around a template makes it text (`"{{ w }} px"` is `"300 px"`), unless the whole result
  reads as a number: `"1{{ 0 }}"` is the number 10. Unlike in objects, a decimal stays a decimal.
- Objects (`p1b2`) can't be used in variables, because the variables are computed before the objects. Use them in the
  objects instead.
- To keep the braces in a value, see [Text that keeps its braces](objects.md#text-that-keeps-its-braces).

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
> openhasp-config-manager vars -p devices/touch_down_1/0_home
header.title: Home
layout.card.inner_w: 300
...
layout.margin: 4
```

For a folder outside the device folders, such as `common`, name the plate with `-d`. Without it, the variables that use
`device` are printed as they are written. See [`vars`](../reference/cli.md#vars). [`check`](../reference/cli.md#check)
lists the variables that no plate uses.
