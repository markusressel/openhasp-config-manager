# Theme

The **theme** gives all objects of a type the same default properties, so you write a color or a radius once instead of
in every object. It is a variable: `theme.obj.<type>`, where `<type>` is the value of `obj` of the objects
(`btn`, `label`, `slider`, ...).

Put it into `theme.yaml` in the root of the config directory, so it applies to all plates:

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

Every button now has a red background and round corners, every label white text:

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights"}
```

is deployed as

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights", "bg_color": "#FF0000", "radius": 8}
```

- A property that the object sets itself wins over the theme.
- The keys are the properties of openHASP, see [its list of objects](https://www.openhasp.com/latest/design/objects/).
- The theme is a variable like any other (see [Variables](variables.md)): a `theme.yaml` in a device folder overrides
  values for that plate, and a value can be a template, e.g. `bg_color: "{{ colors.accent }}"`.
