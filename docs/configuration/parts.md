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
`{{ caption }}`, `{{ x }}` and so on in their templates. Each `!include`, and each loop value of its `for`, makes one
**instance** of the part: its objects with these values.

## The !include object

- `!include` is the path of the part in the config directory, not its name on the plate (see
  [File names on the plate](index.md#file-names-on-the-plate)), written as it is (no templates). Like every file of a
  plate, it must be in `common/` or in the device folder of the plate. `parts/` is only a habit.
- The objects of the part replace the `!include` object, in their order.
- `vars` (optional, not the `vars` command) are variables for the part. Their values may be templates, computed from
  the variables of the including file and the loop variables.
- `for` (optional) includes the part once for every value of a loop variable: a list, or a single template like
  `"{{ range(1, 6) }}"`. With several loop variables, the part is included for every combination, the first one changing
  slowest (page 1 with the dots 0 to 4, then page 2, ...). A name can't be in both `vars` and `for`, and one `!include`
  makes at most 1000 instances.
- An object is either an openHASP object or an `!include`, never both. The plate never sees an `!include`.

A part is a normal JSONL file: its parameters are the variables its templates use, and it can include other parts. An
included object gets nothing from the including file by itself, not even its page: pass `page` and a first `id`, and
let the part count on from there (`"id": "{{ id + 1 }}"`). The `page` and `id` of the included objects are computed
first, from the variables alone, so other objects can use them as `p3b11` or `b11`, and they can use the objects of the
including file and each other.

A part on its own defines no objects: `p3b10` exists only where the part is included. Don't run a part from a command
file: on its own, it doesn't have its `vars`. The file that includes it needs a command file that runs it, like every
page (see [Which files a plate gets](index.md#which-files-a-plate-gets)).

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

`openhasp-configs/devices/my_device/printer.jsonl`, run by `run L:/printer.jsonl` in the plate's `boot.cmd`:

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

`openhasp-configs/common/page_indicator.jsonl`, run by `run L:/common_page_indicator.jsonl` in the `boot.cmd` of
each plate:

```json
{"!include": "common/parts/page_indicator/dot.jsonl", "for": {"page": "{{ range(1, 6) }}", "dot": "{{ range(5) }}"}}
```

## The variables of a part

A part sees these variables, later ones winning:

1. its defaults: the variables of the YAML files of its folders (`common/parts/tile/tile.yaml` above),
2. the variables of the including file, with those of its plate and its page (for a part included by a part: those of
   that part's instance),
3. `vars`,
4. the loop variables of `for`.

The defaults lose to everything else, although their folder is deeper than that of the plate: here "the deeper folder
wins" (see [Where a variable applies](variables.md#where-a-variable-applies)) doesn't hold. So a plate or a page can
override a default: give the defaults of a part names of their own (like `tile.*`), not `w` or `x`. Mappings are
merged key by key, also those of `vars`: `"vars": {"tile": {"w": 100}}` keeps `tile.value_y`. A YAML file in
`common/parts/` would give its defaults to every part below it, which is why each part above has a folder of its own.

A default whose value is a template is computed with all of them: `tile.value_y` uses the `y` of the instance. The
values of `vars` can use the loop variables (`"id": "{{ 10 + column * 2 }}"`), but not objects, because they are
computed before the objects. Pass the id of an object instead, and build its name in the part. A template inside a
template is computed first, so `"{{ b{{ anchor }}.y }}"` in the part is `"{{ b4.y }}"` for `"vars": {"anchor": 4}`:

```json5
// in the part: 10 px below the object whose id is in anchor
{"page": "{{ page }}", "id": "{{ id }}", "obj": "label", "x": 10, "y": "{{ b{{ anchor }}.y + b{{ anchor }}.h + 10 }}", "text": "{{ caption }}"}
```

## Deploying, checking and editing parts

- A part that no `.cmd` file runs is not uploaded: the plate gets its objects in the files that include it.
- `check` and a deployment report the errors of an `!include` at its line: a missing file, a loop of includes, unknown
  variables, two objects with the same page and id. Errors of included objects are reported at their line in the part,
  with the `!include`s that led there.
- `vars -p` on the folder of a part prints its defaults. Those that use a parameter (`y` above) are printed as they are
  written, because the parameters only exist in an instance, and a last line names these parameters.
- In the GUI, included objects show on the pages like all others. You change them in the part or in the `vars` of the
  `!include`, both of which the GUI can edit, see [Parts in the GUI](../guides/gui.md#parts).

The design of parts, with the reasons for its rules, is in [Parts and the include directive](../development/include-directive.md).
