# Plate settings (config.json)

Each device folder has a `config.json`: the settings file of openHASP, as you download it from the plate. openHASP
keeps its Wi-Fi, MQTT, HTTP and screen settings in it. openhasp-config-manager reads it to reach the plate and to know
its screen, and it [deploys changes to the settings](#changing-the-settings-of-the-plate).

openhasp-config-manager needs the sections `wifi`, `mqtt`, `http`, `gui`, `hasp`, `debug` and `telnet` of the file, so
start with the whole file of the plate, not an empty one. Without one of them, the commands stop with an error that
names the file and the missing key with its section, e.g. `gui.bcklinv`. From these sections it uses:

- `http.user` and `http.pass`: the login of the plate's web page, for uploads and screenshots,
- the broker, user and password in `mqtt`, and `mqtt.name`, the name of the plate in its MQTT topics: for the commands
  that talk to the plate, and for making it load the files after a deployment,
- `gui.rotate`, for the size of the screen (see below),
- `hasp.pages`, see [An existing pages.jsonl](index.md#an-existing-pagesjsonl), and `hasp.font`, see
  [Fonts](images-and-fonts.md#fonts),
- the port in `telnet`, for the log of the plate (see [`logs`](../reference/cli.md#logs)).

## The section openhasp_config_manager

openHASP's own settings don't have everything openhasp-config-manager needs. Add a section of its own to the file. It
stays on your computer: the plate never sees it.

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

`...` is the rest of the downloaded file.

| Key | What it is |
|---|---|
| `device.ip` | The IP address (or host name) of the plate. Uploads and screenshots go there over HTTP, logs over telnet. |
| `device.screen.width`, `device.screen.height` | The size of the screen in pixels, as the panel is built (most are portrait), before rotation. When `gui.rotate` is odd (1 or 3, or 5 or 7 when mirrored), openhasp-config-manager swaps them. |
| `device.max_file_name_length` | Optional: the longest file name the plate accepts, 255 by default. |
| `device.font_charset` | Optional: the character set the firmware of the plate is built for, `latin1` by default. |

The templates of your files see this section as `device`, after the rotation: `device.screen.width` is the width of the
screen as the plate shows it, and `device.ip` and `device.max_file_name_length` are there too. See
[Variables](variables.md#computed-values).

### The longest file name

openhasp-config-manager flattens the paths of your files into one name (see
[File names on the plate](index.md#file-names-on-the-plate)). For a plate whose firmware allows shorter names than 255
characters, add the limit to the section:

```json
"max_file_name_length": 31
```

next to `ip` and `screen`. A deployment and the GUI then check that limit. The GUI uses the smallest limit of all plates
for the files of `common`.

### The character set of the fonts

The firmware of a plate is built for one character set, which decides the characters of its built-in fonts, and the
plate doesn't report which one. `check`, the GUI and the haad integration use it to find the characters a text can't
show (see [Characters the fonts don't have](images-and-fonts.md#characters-the-fonts-dont-have)):

```json
"font_charset": "latin1"
```

next to `ip` and `screen`. `latin1` is the default and the only character set whose characters are included yet; any
other value is an error.

## Passwords

The plate writes `********` instead of the passwords into the `config.json` you download. Replace them in the `mqtt`
and `http` sections with the real ones: openhasp-config-manager logs in with them. `check` reports a password that is
still masked as an error that names its key (`http.pass`), and a deployment stops before it logs in.

!!! warning "The passwords are in plain text"
    `config.json` holds the passwords of your Wi-Fi, your MQTT broker and the web page of the plate in plain text.
    openhasp-config-manager can't read them from anywhere else. Before you put the config directory into git, make sure
    the repository stays private, or keep the `config.json` files out of it.

## Changing the settings of the plate

You can change the settings of a plate in its `config.json`, and a deployment sends them to the plate. openHASP has no
way to upload the whole file, so openhasp-config-manager reads the sections `mqtt`, `http` and `gui` from the plate and
sends each one that differs, as the web page of the plate would. The other sections, such as `hasp`, `wifi` and
`debug`, are not sent: change them in the web page of the plate.

Some settings take effect at once, others need a restart of the plate: see
[What a deployment does on the plate](../guides/deploying.md#what-a-deployment-does-on-the-plate).
