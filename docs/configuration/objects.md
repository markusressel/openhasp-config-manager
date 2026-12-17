# Objects and templates

The pages of a plate are made of **objects**: a label, a button, a slider. openHASP reads them from JSONL files, one
JSON object per line. Each object has a `page`, an `id` that is unique on its page (0 to 254), and `obj`, its type:

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights"}
```

openHASP calls this object `p1b2`: page 1, id 2, or `pXbY` in general. The properties of each type are in the
[openHASP docs](https://www.openhasp.com/latest/design/objects/).

openhasp-config-manager processes every JSONL file before it uploads it. That allows what openHASP's JSONL doesn't:
line breaks, comments and templates. What the plate gets is plain JSONL again. The GUI shows the result next to each
file, and [`generate`](../reference/cli.md#generate) writes it to the output directory.

## Line breaks

An object can span as many lines as you like:

```json
{
  "page": 1,
  "id": 31,
  "obj": "label",
  "text": "%ip%",
  "align": "center"
}
```

The plate gets it on one line (`%ip%` is filled in by openHASP: the IP address of the plate):

```json
{"page": 1, "id": 31, "obj": "label", "text": "%ip%", "align": "center"}
```

## Comments

`//` starts a comment that runs to the end of the line, except inside a string like `"http://..."`. A comma after the
last property is allowed too:

```json5
// the IP address of the plate
{
  "page": 1,
  "id": 31,
  "obj": "label",  // a label, not a button
  "text": "%ip%",
}
```

## Objects on every page

openHASP shows the objects of page 0 on every page, above the objects of the page. A header or a navigation bar that
looks the same everywhere goes there:

```json
{"page": 0, "id": 1, "obj": "label", "x": 0, "y": 0, "w": 320, "h": 40, "text": "My home"}
```

For a header that differs from page to page, like one with the title of the page, write it once as a part and include
it on each page, see [Parts](parts.md).

## Templates

A value can be a [Jinja2](https://jinja.palletsprojects.com/) **template**: an expression in `{{ }}`, inside the quotes
of a JSON string, that openhasp-config-manager replaces with its result. A template can use the other objects,
variables (see [Variables](variables.md)), `device`, the screen of the plate (see
[Computed values](variables.md#computed-values)), and everything Jinja2 offers, such as math, conditions and filters:

```json5
{"page": 1, "id": 1, "obj": "label", "x": 0, "y": 0, "w": "{{ device.screen.width }}", "h": 40, "text": "Living room"}
{
  "page": 1,
  "id": 2,
  "obj": "btn",
  "x": "{{ p1b1.x }}",
  "y": "{{ p1b1.y + p1b1.h + 10 }}",  // 10 px below the label: 50
  "w": 300,
  "h": 60,
  "text": "{{ 'Lights' if device.screen.width > 300 else 'L' }}"
}
```

`p1b1` is the label: the object with page 1 and id 1, as openHASP names it. A template can use any object the plate
gets: earlier or later in the same file, in its other files (also those of `common`), and the object itself. When the
value it uses is a template itself, like `p1b1.w` here, that one is computed first. Two values that need each other
are an error.

A template works in the value of every property, also in `page` and `id` with variables (a part does that). It doesn't
work in the names of properties. To write a row of similar objects once, use a part with `for`, see
[Parts](parts.md).

### Numbers and text

The numeric properties are numbers: `page`, `id`, `parentid`, `x`, `y`, `w`, `h`, `min`, `max`, `prev`, `next`,
`radius`, `border_width`, `pad_*` and `margin_*` (also with the digits of a part and state, like `radius10`). After the
templates are rendered, their values are sent as whole numbers, and other objects read them as numbers:

- `"x": "{{ 5 * 2 }}"` and `"x": "1{{ 0 }}"` are both sent as `"x": 10`.
- A decimal is cut off: `"w": "{{ 320 / 3 }}"` is sent as `"w": 106`. Use `//` to divide into whole numbers.
- A percentage in `x`, `y`, `w` and `h` is a share of the screen: `"w": "50%"` is sent as `"w": 160` on a screen 320
  pixels wide.

All other properties are text, as the template renders them: `"text": "{{ 20 + 1 }}"` is sent as `"text": "21"`.

### this and bY

Two short names help with the objects of the same page:

- `this` is the object itself: `"w": "{{ this.h }}"` makes it square, `"text": "Page {{ this.page }}"` writes its page.
- `bY` is the object with the id `Y` on the page of the object, like `pXbY` without the page: `"x": "{{ b4.x }}"`.

Like `pXbY`, they work for objects later in the file and in other files. They can't be used in `page` and `id`, because
these say which object it is. A variable with the name `this` or `b4` can't be used in an object: the object wins.

### Text that keeps its braces

To send `{{` to the plate as it is, wrap it in Jinja2's `raw`: `"{% raw %}{{ text }}{% endraw %}"`.

## What is checked

`check`, a deployment and the GUI report mistakes in the objects before anything goes to a plate: JSON that doesn't
parse, two objects with the same page and id, an id outside of 0 to 254, objects outside of the screen.

A template that uses a name that doesn't exist is only a warning of `check`: a deployment uploads the template as it is
written, `{{ name }}`, so the plate shows it. In `x`, `y`, `w` and `h` it is an error: a value there that is not a number
stops `generate` and a deployment, like a property of a name that doesn't exist (`{{ nope.x }}`). See
[`check`](../reference/cli.md#check).

The theme adds its properties after the templates are rendered, see [Theme](theme.md).
