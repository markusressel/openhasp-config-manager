# Plate settings (config.json)

Each device folder has a `config.json`: the settings file of openHASP, as you download it from the plate. openHASP
keeps its Wi-Fi, MQTT, HTTP and screen settings in it. openhasp-config-manager reads it to reach the plate (its MQTT
broker, the user and password of its web page) and to know its screen, and it deploys changes to the settings.

openhasp-config-manager needs the sections `wifi`, `mqtt`, `http`, `gui`, `hasp`, `debug` and `telnet` of the file, so
start with the whole file of the plate, not an empty one.

## The section openhasp_config_manager

openHASP's own settings don't have everything openhasp-config-manager needs. Add a section of its own to the file:

```json
{
  "openhasp_config_manager": {
    "device": {
      "ip": "192.168.5.134",
      "screen": {
        "width": 320,
        "height": 480
      }
    }
  },
  "wifi": {
    ...
  }
}
```

| Key | What it is |
|---|---|
| `device.ip` | The IP address (or host name) of the plate. Uploads and screenshots go there over HTTP, logs over telnet. |
| `device.screen.width`, `device.screen.height` | The size of the screen in pixels, unrotated. When `gui.rotate` in `config.json` is 1 or 3, openhasp-config-manager swaps them. |
| `device.max_file_name_length` | Optional: the longest file name the plate accepts, 255 by default. |

The templates of your files see this section as `device`, after the rotation: `device.screen.width` is the width of the
screen as the plate shows it. See [Variables](variables.md#computed-values).

The plate never sees this section.

### The longest file name

openhasp-config-manager flattens the paths of your files into one name (see
[File names on the plate](index.md#file-names-on-the-plate)). For a plate whose firmware allows shorter names than 255
characters, set its limit:

```json
{
  "openhasp_config_manager": {
    "device": {
      "ip": "192.168.5.134",
      "screen": { "width": 320, "height": 480 },
      "max_file_name_length": 31
    }
  }
}
```

A deployment and the GUI then check that limit. The GUI uses the smallest limit of all plates for the files of `common`.

## Changing the settings of the plate

You can change the settings of a plate in its `config.json`, and a deployment sends them to the plate. openHASP has no
way to upload the whole file ([openHASP issue #363](https://github.com/HASwitchPlate/openHASP/issues/363)), so
openhasp-config-manager sends the sections `mqtt`, `http` and `gui`, as the web page of the plate would. It sends a
section only when it differs from what the plate has. The other sections, and the file itself, stay on your computer.

Some settings take effect at once, others need a restart of the plate: see
[What a deployment does on the plate](../guides/deploying.md#what-a-deployment-does-on-the-plate).
