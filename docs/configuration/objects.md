# Objects and templates

The pages of a plate are made of **objects**: a label, a button, a slider. openHASP reads them from JSONL files, one
JSON object per line. Each object has a `page`, an `id` that is unique on its page, and `obj`, its type:

```json
{"page": 1, "id": 2, "obj": "btn", "x": 10, "y": 60, "w": 300, "h": 60, "text": "Lights"}
```

openHASP calls this object `p1b2`: page 1, id 2. The properties of each type are in the
[openHASP docs](https://www.openhasp.com/latest/design/objects/).

openhasp-config-manager processes every JSONL file before it uploads it. That allows what openHASP's JSONL doesn't:
line breaks, comments and templates. What the plate gets is plain JSONL again.

## Line breaks

An object can span as many lines as you like:

```json
{
  "page": 0,
  "id": 31,
  "obj": "msgbox",
  "text": "%ip%",
  "auto_close": 5000
}
```

The plate gets it on one line:

```json
{"page": 0, "id": 31, "obj": "msgbox", "text": "%ip%", "auto_close": 5000}
```

## Comments

A line or the end of a line that starts with `//` is a comment:

```json5
// the message box with the IP address of the plate
{
  "page": 0,
  "id": 31,
  "obj": "msgbox",  // closes by itself
  "text": "%ip%",
  "auto_close": 5000
}
```

## Templates

A value can be a [Jinja2](https://jinja.palletsprojects.com/) **template**: an expression in `{{ }}` that
openhasp-config-manager replaces with its result. A template can use the other objects, variables (see
[Variables](variables.md)) and everything Jinja2 offers, such as math, conditions and filters:

```json5
{"page": 1, "id": 1, "obj": "label", "x": 0, "y": 0, "w": 320, "h": 40, "text": "Living room"}
{
  "page": 1,
  "id": 2,
  "obj": "btn",
  "x": "{{ p1b1.x }}",
  "y": "{{ p1b1.y + p1b1.h + 10 }}",  // 10 px below the label: 50
  "w": 300,
  "h": 60,
  "text": "Lights"
}
```

`p1b1` is the label: the object with page 1 and id 1, as openHASP names it. The template of an object can use objects
later in the same file, the object itself and the objects of the other files of the plate. A template can lead to
another template, which openhasp-config-manager resolves too; two templates that need each other are an error.

### Numbers and text

The numeric properties of other objects are numbers, so you can calculate with them: `page`, `id`, `x`, `y`, `w`, `h`,
`min`, `max`, `radius`, `border_width`, `pad_*`, `margin_*` and the others of openHASP. A percentage is already turned
into pixels. All other properties are text, as you wrote them.

A value that is a single template (`"{{ ... }}"`) becomes the number, when the result is a number: `"x": "{{ 5 * 2 }}"`
is sent as `"x": 10`.

### this and bY

Two short names help with the objects of the same page:

- `this` is the object itself: `"w": "{{ this.h }}"` makes it square, `"text": "Page {{ this.page }}"` writes its page.
- `bY` is the object with the id `Y` on the page of the object, like `pXbY` without the page: `"x": "{{ b4.x }}"`.

Like `pXbY`, they work for objects later in the file and in other files. They can't be used in `page` and `id`, because
these say which object it is. Inside a part, they hide variables with the same names (see [Parts](parts.md)).

### Text that keeps its braces

To send `{{` to the plate as it is, wrap it in Jinja2's `raw`: `"{% raw %}{{ text }}{% endraw %}"`.

## What is checked

`check`, a deployment and the GUI report mistakes in the objects before anything goes to a plate: JSON that doesn't
parse, two objects with the same page and id, templates with unknown names, objects outside of the screen. See
[`check`](../reference/cli.md#check).
