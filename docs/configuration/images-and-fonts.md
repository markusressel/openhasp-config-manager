# Images and fonts

Put `.png` and `.bin` images, and `.ttf` and `.bin` fonts, anywhere in `common` or in a device folder. Like all files,
they are uploaded with a flattened name (see [File names on the plate](index.md#file-names-on-the-plate)):

- `devices/plate1/icons/home.png` becomes `icons_home.png`,
- `common/icons/home.png` becomes `common_icons_home.png`.

That name is the one you refer to. A plate gets only the files it uses. Whether a `.bin` file is an image or a font
shows in the property that refers to it. The GUI and [`preview`](../reference/cli.md#preview) draw PNG and binary
images and TrueType fonts; they draw a binary font in their own font, at its size.

## Images

openhasp-config-manager uploads an image when a `.jsonl` or `.cmd` file refers to it as `L:/` and its name on the
plate:

```json
{"page": 1, "id": 4, "obj": "img", "x": 10, "y": 10, "src": "L:/common_icons_home.png"}
```

It searches the text after the templates are rendered, so `"src": "L:/common_icons_{{ name }}.png"` works too. A
missing image is an error of [`check`](../reference/cli.md#check) and a deployment.

The plate shows an image in the size of its file, so save the PNG at the size you show it, e.g. 64x64 pixels.

## Binary images

openHASP decodes a PNG into the RAM of the plate (its PSRAM, if it has one). A binary image (`.bin`) is read from flash
each time it is drawn, so it needs almost no RAM. On the other hand, openHASP can't use `zoom` and `angle` with it (see
the [openHASP docs on images](https://www.openhasp.com/latest/design/objects/#image)), and the file is bigger.

List the PNG images to convert when they are deployed in the variable `binary_images`: names on the plate, with `*` and
`?`, set like `include_files` (see below):

```yaml
binary_images:
  - common_icons_*.png
```

The references in the deployed files change to the `.bin` file; your files stay as they are. An image that is not fully
opaque gets an alpha byte per pixel, which makes the file a third bigger. A deployment that changes a `.bin` file
restarts the plate, because the file could be a font, which the plate loads only when it starts (see
[What a deployment does on the plate](../guides/deploying.md#what-a-deployment-does-on-the-plate)).

## Fonts

A font is referred to by its name on the plate, without `L:/` and without its extension, in `text_font`,
`value_font` and the other `*_font` properties (see the [openHASP docs on fonts](https://www.openhasp.com/latest/design/fonts/)):

- `"text_font": "common_fonts_arial_20"` is the binary font `common_fonts_arial_20.bin`,
- `"text_font": "common_fonts_arial20"` is the TrueType font `common_fonts_arial.ttf` in size 20: the name of the file
  and the size, with or without `_`. A binary font of the same name wins, like on the plate.

The extension `.ttf` has to be lowercase, because openHASP loads only those. Fonts are uploaded as they are.

The default font of the plate, `hasp.font` in `config.json`, counts as a use as well, so its file is uploaded. A
deployment doesn't send the `hasp` section, though: set the font in the web page of the plate. A font that has no file
in the config directory only produces a warning, because it might already be on the plate.

### Characters the fonts don't have

The plate shows nothing for a character its font doesn't have: `"text": "10:20–10:40"` (with an en dash) shows "10:2010:40".
The fonts of the firmware have far fewer characters than the fonts on your computer. In openHASP 0.7.0-rc13 built for
`latin1`, the built-in fonts (12, 16, 24, 32) have ASCII, most of Latin-1 (not e.g. `§ © « » ½`), `Ğ ğ İ ı Œ œ Ş ş Š š Ž ž ẞ • €`
and the icons; the TrueType font of the other sizes has a few more, and the pixel font (8) only ASCII. None of them has
`– — ‘ ’ “ ” …` or emoji.

`check` and the GUI report a text with such a character as an error, with a replacement the font can show (`-` for a dash,
straight quotes, `...`, letters without their accents). The haad integration replaces them itself in the texts it sends
(pushed pages, bound values, `set_text()`), and logs a warning once per object and characters; the font of an object from the
plate's flash is only known when haad sets it. Texts in a font file of your config (`.ttf`, `.bin`) are not checked.

The firmware is built for one character set, which decides the characters of its built-in fonts, and the plate doesn't
report which one: `device.font_charset` in [the section `openhasp_config_manager`](config-json.md#the-character-set-of-the-fonts)
of `config.json` says it (`latin1` by default, the only one whose characters are included yet; `scripts/plate_glyphs.py`
adds others).

## Files that no config file uses

Some files are used only by MQTT commands from an automation, so no config file names them. List them in the variable
`include_files` to upload them anyway. It is a list of names on the plate, with `*` and `?` as wildcards:

```yaml
include_files:
  - common_icons_weather_*.png
  - common_fonts_arial.ttf
```

Define it in a variable file in the root of the config directory to include the files on every plate, or in a device
folder for that plate (see [Where a variable applies](variables.md#where-a-variable-applies)). The list of a plate
replaces the global one. A list in a subfolder of the device folder or in `common` has no effect.
