# Working with an LLM

The config files are plain text, so an LLM (or any other tool) can edit them while the GUI is open, and the GUI shows
the changes at once. This page shows what the GUI and the commands give an LLM to work with.

## What the GUI writes for an LLM

While it runs, the GUI keeps the folder `.openhasp-config-manager` in the config directory up to date:

- `gui-state.json` has the open tabs (plates and parts, each with its page, connection, *Live preview* and unsaved
  changes). For the active tab it also has the plate and the page, the selected objects (with file and line), the
  unsaved changes, the warnings and errors the GUI shows, the files it can't load and the connection to the plate.
- `preview.png` shows the page of the active tab as the GUI does.
- `preview/<device>/current.png` shows the page of each open plate.

The folder is ignored by git, and its `README.md` describes the format.

Tell your LLM about it, e.g. in the `AGENTS.md` or `CLAUDE.md` of your config repository:

```markdown
While the openhasp-config-manager GUI runs, `.openhasp-config-manager/gui-state.json` tells what the user has open and which
problems the GUI shows, `preview.png` next to it what the page of the active tab looks like and `preview/<device>/current.png`
that of each open device (see the README in that folder). Edit only the config files.
```

## Without the GUI

Two commands give the same information from the files on disk:

- `openhasp-config-manager preview` renders the pages of all plates into PNG files and prints their paths, so an LLM
  can look at the result of its change. See [`preview`](../reference/cli.md#preview).
- `openhasp-config-manager check --json` prints the problems the GUI shows, and what a deployment would fail on, for
  all plates. It exits with 1 on errors. See [`check`](../reference/cli.md#check).
