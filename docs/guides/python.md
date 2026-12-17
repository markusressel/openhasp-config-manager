# Using it from Python

openhasp-config-manager is also a Python library. Install it with pip like the command line tool (see
[Install](../getting-started/install.md)). It has two parts for your own code:

- `OpenHaspClient` talks to a plate: commands, events and files.
- `ConfigModel` reads a config directory as one plate sees it, without deploying it.

## The API client

`OpenHaspClient` connects to a plate over MQTT and HTTP. It sends commands, sets the properties of objects, listens to
button presses and state updates, and uploads files. It takes a `Device`: the plate with the settings of its
`config.json` (address, MQTT broker, passwords). The examples read it from a config directory with `ConfigManager`.

The examples in the repository show how to use it:

- [example.py](https://github.com/markusressel/openhasp-config-manager/blob/main/example.py): connect, listen to
  events and state updates, send commands,
- [example_image.py](https://github.com/markusressel/openhasp-config-manager/blob/main/example_image.py): show an image
  from a URL on the plate,
- [example_jsonl.py](https://github.com/markusressel/openhasp-config-manager/blob/main/example_jsonl.py): render the
  pages that `boot.cmd` runs and send them to the plate as JSONL, without uploading files.

## The config model

`openhasp_config_manager.model` gives other Python code the variables and the parts of a config directory as one plate
sees them, rendered exactly like a deployment renders them. It doesn't need Qt. The code-defined pages of
[haad](https://github.com/markusressel/openhasp-config-manager/blob/main/openhasp_config_manager/haad/layout/README.md)
use it.

```python
from pathlib import Path

from openhasp_config_manager.model import ConfigModel

model = ConfigModel.load(Path("./openhasp-configs"), "plate35")

model.device.screen.width  # after rotation, like `device.screen.width` in the templates
model.variables()["layout"]["margin"]  # the variables of common/ on this device: computed, with the overrides of the device
model.variables("common/page/mk")  # the variables of another path, like `vars -p common/page/mk -d plate35`

# the objects of one instance of a part, as an `!include` of it with these vars in a file of common/ renders them on page 4
card = {"obj": "obj", "x": 4, "y": 33, "w": 312, "h": 215}
for obj in model.render_part(
    "common/parts/status/status.jsonl", page=4, vars={"status": {"id": 29, "caption": "Elapsed"}}, objects={4: card}
):
    print(obj.jsonl, model.describe(obj.origin))
```

- `render_part` renders a part with the variables of the plate, `vars`, and its page as the variable `page_index` (not
  `page`: the part above uses `{{ page_index }}` and `status.*`, unlike the tile of [Parts](../configuration/parts.md)): templates,
  percentages in pixels, `theme.obj.*`, validation. `objects` are the other objects of the page by id, as they are sent
  to the plate: `b4` in the part is one of them (or of the part itself). The objects that the files of the plate have on
  that page don't count, the page replaces them.
- `expand_part` gives the page, id and type of the objects of an instance before they are rendered: the ids of a part
  come from its variables alone.
- Errors are those of `check` and a deployment (`IncludeExpansionError`, `IncludedObjectError`, `TemplateRenderError`).
  Nothing is written, neither to the config directory nor to a plate.
- `load()` reads the files once: load the model again after the config changed.
- `model.device` has the name, folder, IP, screen and the `gui` and `hasp` settings of the plate, not its credentials.

The design of the model is in [The config model API](../development/config-model-api.md).
