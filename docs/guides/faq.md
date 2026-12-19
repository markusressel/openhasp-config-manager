# FAQ

## How do I see the log of a plate?

The `logs` command prints it, over the network:

```shell
openhasp-config-manager logs -d plate35
```

The GUI has a Logs view as well. See [`logs`](../reference/cli.md#logs) for its options and colors.

When the plate isn't on the network, connect it with a USB cable and read its serial console:

```shell
bash -c "screen -q -L -Logfile device.log /dev/ttyUSB0 115200 &> /dev/null; tail -F device.log; killall screen"
```

## A deployment fails with "Output file name length must not exceed 255 characters"

openhasp-config-manager joins the folders of a file into its name on the plate, and the plate limits the length of
names. Use shorter folder or file names. See [The length of a file name](../configuration/index.md#the-length-of-a-file-name).

## A character of a text is missing on the plate

The fonts of the firmware have far fewer characters than the fonts on your computer: an en dash, curly quotes, `…` or
an emoji show as nothing. `check` and the GUI report them, with a replacement the font has. See
[Characters the fonts don't have](../configuration/images-and-fonts.md#characters-the-fonts-dont-have).

## The upload fails, but `cmd` works

The upload goes over HTTP, commands go over MQTT. Check that the web server of the plate runs and that the `http`
section of its `config.json` has the right user and password. See [What a plate needs](deploying.md#what-a-plate-needs).

## A file of my config directory isn't on the plate

openhasp-config-manager uploads only the files the plate uses: those that a command file runs and the images and fonts
they refer to. See [Which files a plate gets](../configuration/index.md#which-files-a-plate-gets). For files that only
an automation uses, see [`include_files`](../configuration/images-and-fonts.md#files-that-no-config-file-uses).
