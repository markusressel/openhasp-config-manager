# The GUI

The GUI is an editor for your config directory. It shows the pages of a plate as the plate draws them, lets you change
objects with the mouse or as text, and deploys them. Start it with:

```shell
openhasp-config-manager gui
```

It needs the extra `gui` of the package, see [Install](../getting-started/install.md).

![The GUI: devices and files, the page preview with the properties of the selected object, and the text editor next to the rendered JSONL](../screenshots/gui-light.png#only-light)
![The GUI: devices and files, the page preview with the properties of the selected object, and the text editor next to the rendered JSONL](../screenshots/gui.png#only-dark)

The hints, the keyboard shortcuts and the explanations are in the GUI itself: hover over things, open the context
menus, and read the legend of the file tree.

## Open a config directory

Without `-c`, the GUI opens `./openhasp-configs` if the current folder has one, else the config directory you opened
last. When there is neither, or the folder is no config directory (it has no `devices` folder), it shows a start screen
with *Open config directory…* and the folders you opened recently.

*File > Open config directory…* (Ctrl+O) and *File > Open recent* switch to another one while the GUI runs. It asks
about unsaved changes first.

## The window

In the middle is the **preview**: the current page of the plate of the active tab. Each plate you open gets a tab
above it. Around the preview are the views:

| View | What it shows |
|---|---|
| Devices | The plates of the config directory and their connection. |
| Files | The files of the config directory, with what each one is for. |
| Properties | The properties of the selected objects, with the result of their templates. |
| Code | The files as text, next to the JSONL they render to. |
| Page JSONL | The rendered JSONL of the current page. |
| Logs | The log of the plate, colored by its level. |
| Live device | A screenshot of what the plate shows right now. |

The buttons at the edges of the window or the *View* menu open and close them (Alt+1 to Alt+7), and you can drag a button
to another place.

## Edit and interact

With *Edit* on, you select objects in the preview, move and resize them with the mouse, and change their properties.
The preview and the text editor follow each other, and both follow the files on disk: when another editor (or an LLM,
see [Working with an LLM](llm.md)) changes a file, the GUI shows the change.

With *Edit* off, the preview is in *Interact mode*: touching the objects looks and behaves like on a plate with openHASP
0.7. Buttons show their pressed look, switches toggle, sliders and arcs follow the mouse, dropdown lists open, rollers
scroll, tabs swipe and message boxes close. `action` switches pages, and commands like `p1b2.val 1` run. What you touch
is only shown and never changes the files. *Reset*, or turning *Edit* on, puts the objects back as the files say.

## Parts

The objects of a [part](../configuration/parts.md) show on the pages like all others, but you can't move or edit them
there: they belong to the part. Select one, and the *Instance* group of the Properties view shows the `vars` and `for`
of its `!include`: a change there is written into the `!include`. *Edit the part* (in the Properties view, or in the
context menu of the part in the Files view or the text editor) opens a tab with the part alone, where you change its
objects like any others. Every instance follows, also those on other pages.

## Deploy and the plate

*Deploy* uploads the saved files of the plate of the active tab, like the `deploy` command (see
[Deploying to plates](deploying.md)). *Live preview* sends the page you edit to the plate while you edit it; nothing is
stored on the plate. *Restore plate* rebuilds the pages from the files on the plate, like a restart does.

![The Logs view below the preview: the log of the plate, colored by level](../screenshots/gui-logs.png)

The **Logs** view streams the log of the plate while it is open. A plate allows only one telnet connection at a time, so
the `logs` and `shell` commands can't run while it is open. When the plate doesn't send the colors of the levels, the
view offers to turn them on.

The **Live device** view shows a screenshot of what the plate displays. A screenshot keeps the plate busy for a moment,
so the view takes one now and then: every 30 seconds by default (or only after changes), shortly after a deploy,
*Restore plate*, *Live preview* or a page change, and on *Refresh*. It takes them only while the view can be seen and
the plate is online, and after a failed one it waits longer and longer.

## Start-up

While the GUI starts, a splash screen shows. The first start after an install or an upgrade can take a few seconds.
When the window shows, the log prints how long each part of the start took. The splash screen needs Tk, see
[The GUI on Linux](../getting-started/install.md#the-gui-on-linux).
