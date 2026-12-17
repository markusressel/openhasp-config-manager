# Parts and !include

Some objects repeat: a caption with its value, the dots of a page indicator, a row of buttons. Write them once in a
`.jsonl` file of their own, a **part**, and include them where they are needed with an **`!include`** object:

```json
{
  "!include": "common/parts/tile/tile.jsonl",
  "vars": {"page": 3, "id": 10, "x": 10, "y": 50, "caption": "Elapsed"}
}
```

`common/parts/tile/tile.jsonl` is the part, and `vars` are its values for this place: the objects of the part use
`{{ caption }}`, `{{ x }}` and so on in their templates.

## The !include object

- `!include` is the path of the part, relative to the config directory, written as it is (no templates). Like every file
  of a plate, it must be in `common/` or in the folder of the plate.
- The objects of the part replace the `!include` object, in their order.
- `vars` (optional) are variables for the part. Their values may be templates, computed from the variables of the
  including file.
- `for` (optional) includes the part once for every value of a loop variable: a list, or a single template like
  `"{{ range(1, 6) }}"`. With several loop variables, the part is included for every combination, the first one changing
  slowest.
- An object is either an openHASP object or an `!include`, never both. The plate never sees an `!include`.

A part is a normal JSONL file: its parameters are the variables its templates use, and it can include other parts. It
computes the ids of its objects from its variables (`"id": "{{ id + 1 }}"`). The included objects have their names
before the templates are rendered, so other objects can refer to them like to all others (`p3b11.y`, `b11.y`), and they
can refer to the objects of the including file and to each other.

## Example: tiles

`openhasp-configs/common/parts/tile/tile.jsonl`

```json5
// a caption with a value below it. Parameters: page, id (the value gets id + 1), x, y, caption
{"page": "{{ page }}", "id": "{{ id }}", "obj": "label", "x": "{{ x }}", "y": "{{ y }}", "w": "{{ tile.w }}", "text": "{{ caption }}"}
{"page": "{{ page }}", "id": "{{ id + 1 }}", "obj": "label", "x": "{{ x }}", "y": "{{ tile.value_y }}", "w": "{{ tile.w }}", "text": "-"}
```

`openhasp-configs/common/parts/tile/tile.yaml`

```yaml
tile:
  w: 140
  value_y: "{{ y + 22 }}"
```

`openhasp-configs/devices/my_device/printer.jsonl`

```json5
{"page": 3, "id": 1, "obj": "label", "x": 10, "y": 10, "text": "Printer"}
{
  // two tiles next to each other: ids 10 and 11, 12 and 13
  "!include": "common/parts/tile/tile.jsonl",
  "vars": {"page": 3, "id": "{{ 10 + column * 2 }}", "x": "{{ 10 + column * 150 }}", "y": 50,
           "caption": "{{ ['Elapsed', 'Remaining'][column] }}"},
  "for": {"column": [0, 1]}
}
{"page": 3, "id": 20, "obj": "bar", "x": 10, "y": "{{ b11.y + 40 }}", "w": 290, "h": 10}
```

## Example: a page indicator

Five dots at the bottom of each of the pages 1 to 5, the dot of the current page highlighted:

`openhasp-configs/common/parts/page_indicator/dot.jsonl`

```json
{
  "page": "{{ page }}",
  "id": "{{ 200 + dot }}",
  "obj": "obj",
  "x": "{{ dots.x + dot * dots.step }}",
  "y": "{{ device.screen.height - dots.size - 4 }}",
  "w": "{{ dots.size }}",
  "h": "{{ dots.size }}",
  "radius": "{{ dots.size // 2 }}",
  "bg_color": "{{ dots.active_color if dot == page - 1 else dots.color }}",
  "click": 0
}
```

`openhasp-configs/common/parts/page_indicator/dot.yaml`

```yaml
dots:
  count: 5
  size: 8
  step: 16
  color: "#555555"
  active_color: "#FFFFFF"
  x: "{{ (device.screen.width - dots.count * dots.step) // 2 }}"
```

`openhasp-configs/common/page_indicator.jsonl`

```json
{"!include": "common/parts/page_indicator/dot.jsonl", "for": {"page": "{{ range(1, 6) }}", "dot": "{{ range(5) }}"}}
```

## The variables of a part

A part sees these variables, later ones winning:

1. the variables of its own folders (`common/parts/tile/tile.yaml` above): its defaults,
2. the variables of the including file (for a part included by a part: those of that part's instance),
3. `vars`,
4. the loop variables of `for`.

A default whose value is a template is computed with all of them: `tile.value_y` uses the `y` of the instance. A plate
or a page can override a default, so give the defaults of a part names of their own (like `tile.*`) if they shouldn't
be overridden by accident. The values of `vars` can use the loop variables (`"id": "{{ 10 + column * 2 }}"`), but not
objects: pass the id of an object instead, and refer to it in the part (`"{{ b{{ anchor }}.y }}"`).

## Deploying, checking and editing parts

- A part that no `.cmd` file runs is not uploaded: the plate gets its objects in the files that include it. Its objects
  count for `pXbY` only through the files that include them.
- `check` and a deployment report the errors of an `!include` at its line: a missing file, a loop of includes, unknown
  variables, two objects with the same page and id. Errors of included objects are reported at their line in the part,
  with the `!include`s that led there.
- In the GUI, included objects show on the pages like all others, but can't be changed there: change them in the part,
  or the `vars` of the `!include`. The properties of an included object link to both. The text editor highlights
  `!include`, opens the part with Ctrl+click on its path, completes the path and explains `vars` and `for` on hover.

The design of parts, with the reasons for its rules, is in [Parts and the include directive](../development/include-directive.md).
