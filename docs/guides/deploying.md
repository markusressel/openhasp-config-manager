# Deploying to plates

A **deployment** turns your config directory into the files of each plate and uploads them. This page shows how to
deploy, what happens on the plate and how to send commands to a plate without a deployment.

## What a plate needs

- Its IP address in `config.json`, see [Plate settings](../configuration/config-json.md).
- Its web server must run: openhasp-config-manager uploads the files over HTTP, with the user and password of the `http`
  section of `config.json`. When the web server is off, you can start it over MQTT:

    ```shell
    openhasp-config-manager cmd -d plate35 -C service -p "start http"
    ```

- An MQTT broker that both the plate and your computer reach: for `cmd`, `state` and `listen`, and for making the plate
  load the new files after a deployment. openhasp-config-manager uses the broker and the user of the `mqtt` section of
  `config.json`, so you don't need an MQTT client of your own. Without a broker, `deploy --restart` restarts the plate
  over HTTP instead.

## Deploy

```shell
openhasp-config-manager deploy -d plate35
```

`deploy` does three things:

1. It processes the files of the plate (templates, variables, theme, parts) and writes the result to the output directory,
   `./output/plate35`. A mistake in the files of the plate stops it here, before anything is sent to it.
2. It uploads the files that changed since the last upload, and the changed settings of `config.json`.
3. It makes the plate load the new files.

Without `-d`, it deploys every plate of the config directory. Useful options:

- `-D` (`--diff`) prints a diff of each file it uploads, with `+` and `-` lines like git.
- `-P` (`--purge`) deletes the files on the plate that are not part of the deployment.
- `--restart` restarts the plate after every change.

The two steps also exist on their own: `generate` writes the files to the output directory, and `upload` sends what
`generate` wrote. See [Commands](../reference/cli.md).

## What a deployment does on the plate

openhasp-config-manager remembers what it uploaded last (in `.cache` in the output directory) and uploads only files
that changed. Then:

- If only pages, command files or PNG images changed, the plate rebuilds its pages from its files: like after a restart,
  but faster and without losing the connection. Values that an automation sent to the plate (e.g. Home Assistant) are
  lost until it sends them again.
- Changed idle timeouts, backlight and cursor settings (`idle1`, `idle2`, `bckl`, `cursor` of the `gui` section) are
  applied to the running plate.
- The plate restarts when its MQTT, HTTP or other GUI settings (such as the rotation), its fonts or its `.bin` files
  changed, because it loads those only when it starts.

With `--restart`, it restarts after every change.

## Send commands

`cmd` sends an [openHASP command](https://www.openhasp.com/latest/commands/) to a plate over MQTT. `-C` is the command,
`-p` its payload:

```shell
openhasp-config-manager cmd -d plate35 -C backlight -p '{"state":"on","brightness":128}'
```

`state` sets the properties of one object, `listen` prints the MQTT messages of a plate, and `screenshot` saves what
the plate shows. See [Commands](../reference/cli.md).
