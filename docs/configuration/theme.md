# Theme

The **theme** gives all objects of a type the same default properties, so you write a color or a radius once instead of
in every object. Put it into a YAML file in the root of the config directory, so it applies to all plates:

`openhasp-configs/theme.yaml`

```yaml
theme:
  obj:
    btn:
      bg_color: "#FF0000"
      radius: 8
    label:
      text_color: "#FFFFFF"
```

Under `theme.obj` is one key per type of object, the value of `obj` (`btn`, `label`, `slider`, ... see
[openHASP's list of objects](https://www.openhasp.com/latest/design/objects/)), with the properties every object of
that type gets. Every button now has a red background and round corners, every label white text:

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights"}
{"page": 1, "id": 3, "obj": "label", "x": 10, "y": 130, "text": "Kitchen"}
```

is deployed as

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights", "bg_color": "#FF0000", "radius": 8}
{"page": 1, "id": 3, "obj": "label", "x": 10, "y": 130, "text": "Kitchen", "text_color": "#FFFFFF"}
```

- A property that the object has itself, also one computed by a template, wins over the theme. The theme can't remove a
  property, only set it.
- The theme also applies to the objects of [parts](parts.md).
- Its values are sent like those of an object (see [Numbers and text](objects.md#numbers-and-text)): `w: "50%"` is
  half the width of the screen in pixels, and `radius: "8"` the number 8.
- It is added after the templates of the object are rendered, so other objects don't see it: `p1b2.bg_color` doesn't
  exist. A template can read the theme as a variable: `"{{ theme.obj.btn.bg_color }}"`.
- The theme doesn't change openHASP's own theme (`hasp.theme` in `config.json`): it only adds properties to objects.

## A theme for one plate or page

The theme is a variable like any other (see [Where a variable applies](variables.md#where-a-variable-applies)). The
file name `theme.yaml` is only a habit: what counts is the folder. A theme in a device folder changes the theme for
that plate, and one in a page folder (`devices/my_device/5_about/`) for the files of that folder. It changes only the
keys it names:

`openhasp-configs/devices/kitchen/theme.yaml`

```yaml
theme:
  obj:
    btn:
      bg_color: "#333333"
```

The buttons of `kitchen` get a dark background and keep `radius: 8`. A value can be a template, computed like the
other variables (see [Computed values](variables.md#computed-values)): with `bg_color: "{{ colors.accent }}"` in the
root, a plate that overrides `colors.accent` changes the color of its buttons too.
