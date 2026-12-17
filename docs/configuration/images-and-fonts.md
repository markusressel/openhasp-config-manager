# Images and fonts

Put `.png` and `.bin` images, and `.ttf` and `.bin` fonts, anywhere in `common` or in a device folder. Like all files,
they are uploaded with a flattened name: `devices/plate1/icons/home.png` becomes `icons_home.png` (see
[File names on the plate](index.md#file-names-on-the-plate)). That name is the one you refer to. A plate gets only the
files it uses.

## Images

An image is found by its `L:/` path in your `.jsonl` and `.cmd` files:

```json
{"page": 1, "id": 4, "obj": "img", "x": 10, "y": 10, "src": "L:/icons_home.png"}
```

openhasp-config-manager searches the text after the templates are rendered, so `"src": "L:/icons_{{ name }}.png"`
works too. A missing image is an error.

## Fonts

A font is referred to by its name on the plate, without `L:/` and without its extension (see the
[openHASP docs on fonts](https://www.openhasp.com/0.7.0/design/fonts/)):

- `"text_font": "fonts_arial_20"` is the binary font `fonts_arial_20.bin`,
- `"text_font": "fonts_arial20"` is the TrueType font `fonts_arial.ttf` in size 20. The extension `.ttf` has to be lowercase.

The `font` of the `hasp` section of `config.json` is searched as well. A font that has no file in the config directory
only produces a warning, because it might already be on the plate.

## Files that no config file uses

Some files are used only by MQTT commands from an automation, so no config file names them. List them in the variable
`include_files` to upload them anyway. It is a list of names on the plate, with `*` and `?` as wildcards:

```yaml
include_files:
  - icons_weather_*.png
  - fonts_arial.ttf
```

Define it in a variable file in the root of the config directory to include the files on every plate, or in a device
folder for that plate. The list of a plate replaces the global one.

## Binary images

openHASP decodes a PNG into the memory of the plate. A binary image (`.bin`) is read from flash each time, so it needs no
PSRAM and no memory. On the other hand, openHASP can't use `zoom` and `angle` with it, and the file is bigger.

List the PNG images to convert when they are deployed in the variable `binary_images`: names on the plate, with `*` and
`?`, set like `include_files`:

```yaml
binary_images:
  - icons_*.png
```

The references in the deployed files change to the `.bin` file; your files stay as they are. An image that is not fully
opaque gets an alpha byte per pixel. The size of the binary image is the size of the PNG, so scale the PNG to the size it
is shown in.
