# openhasp-config-manager: Guide for AI Agents

openhasp-config-manager manages the configuration of [openHASP](https://www.openhasp.com) touch panels ("plates") from one config
directory: it preprocesses `*.jsonl`/`*.cmd` files (Jinja2 templates, variables), validates them and deploys them over MQTT/HTTP.
It also contains an async client for plates, a PyQt6 GUI (page layout editor), and integrations for AppDaemon and haad.

User documentation lives in the documentation site, `docs/` (see "Documentation"); `README.md` is the entry point on GitHub
and PyPI and links to it. Known issues and plans live in `TODO.md`. How a release is published (PyPI, Docker,
AUR) is in `RELEASING.md`; the release notes are made from the pull requests (see "Release notes").

The GUI is in Qt Quick. `docs/development/qt-quick-migration.md` tells how it replaced Qt Widgets and has the contracts of its parts: read it
before a change of the GUI's structure.

## Ecosystem

This repository is checked out next to the haad repositories (e.g. under `/home/markus/programming/PycharmProjects/`):

- `../haad`: the home automation framework. It uses this repository as an editable dependency, and its `AGENTS.md` is the source of
  truth for haad's rules.
- `../haad-home`: the house. Uses `openhasp_config_manager.haad` to drive the plates.

Changes to public APIs of `openhasp_config_manager.haad` or `openhasp_config_manager.openhasp_client` can break `haad-home`. Search
`../haad-home` for usages before changing or removing them.

## Setup

- Python: 3.14 for this repository (`.python-version`; uv installs it, with Tk for the splash screen), `>=3.12,<3.16` supported.
- Dependencies: uv. `just setup` (= `uv sync --extra gui`) installs the project, the `gui` extra and the `dev` group into `.venv` in
  the repository root, which the commands below use (AppDaemon and haad are not extras, see Testing). `uv.lock` is the lock file.
- Run the CLI: `.venv/bin/openhasp-config-manager --help`, e.g. `gui -c ./openhasp-configs`.

## Commands

| Task                         | Command                                                     |
|------------------------------|-------------------------------------------------------------|
| Tests                        | `just test` (= `cd tests && uv run pytest`, 90 % coverage of `processing/template_rendering.py` required) |
| Single test                  | `cd tests && ../.venv/bin/pytest manager_analyze_test.py -k <name>` |
| haad integration tests       | `just test-haad` (runs in `../haad`'s uv environment, 90 % coverage required) |
| Lint (CI runs `ruff check .`) | `just lint`                                                |
| Check a config directory     | `.venv/bin/openhasp-config-manager check -c <dir> [--json]` (`check.py`) |
| Format                       | `just format`                                               |
| Docker image                 | `just docker-latest`                                        |
| Documentation site           | `just docs` (strict build, like CI), `just docs-serve` (preview on port 8001) |

`codespell` runs in CI; add false positives to `.codespellignore`.

## Repository layout

| Path                                         | Purpose                                                                       |
|----------------------------------------------|-------------------------------------------------------------------------------|
| `openhasp_config_manager/cli/`               | Click commands (`deploy`, `upload`, `generate`, `gui`, `cmd`, `state`, ...).  |
| `openhasp_config_manager/manager.py`         | `ConfigManager`: analyzes the config directory, processes and deploys it.     |
| `openhasp_config_manager/processing/`        | Preprocessing of JSONL/CMD files (templates, variables, normalization).       |
| `openhasp_config_manager/validation/`        | Validators for the processed files.                                           |
| `openhasp_config_manager/openhasp_client/`   | `OpenHaspClient` (MQTT, HTTP, telnet) and the config/device models.           |
| `openhasp_config_manager/gui/`               | PyQt6 GUI. `gui/domain/` holds Qt-free logic, `gui/quick/` the window.        |
| `openhasp_config_manager/launcher.py`        | Entry point of the CLI: for `gui` it starts the splash screen before anything else loads. |
| `openhasp_config_manager/gui/splash/`        | Splash screen: a Tk process (`screen.py`, stdlib only) and its Qt-free control. |
| `openhasp_config_manager/gui/qtcore/`        | Qt without the window: `run_async`, the watcher, connections, `OperationStatus`, the UI session store, the state file writer. |
| `openhasp_config_manager/gui/plate/`         | The plate: an item per openHASP object (`items/`), `PlateHost`, its fonts, images for the `preview` command (`image.py`). |
| `openhasp_config_manager/gui/quick/`         | The window in Qt Quick: backends, engine, `qml/` (see Qt Quick).              |
| `openhasp_config_manager/haad/`              | haad integration: plate controllers, code-defined layouts (`layout/README.md`).|
| `openhasp_config_manager/ad/`                | AppDaemon integration.                                                        |
| `openhasp-configs/`                          | The user's own config directory (gitignored, see Agent guidelines).           |
| `tests/`                                     | pytest tests, `tests/_test_cfg_root` is the config directory used by them.    |
| `packaging/`                                 | AUR packages (`packaging/aur/`) and the menu entry of the GUI; see `RELEASING.md`. |

## Code style

- 4-space indent for Python, 2 spaces otherwise (`.editorconfig`). Ruff with line length 127 (`pyproject.toml`).
- Type hints on public functions. Use `logging` (module loggers), not `print()`, except for user-facing CLI output (`console.py`).
- Fail fast: no defensive fallbacks that hide configuration or programming errors.
- GUI: keep logic that does not need Qt in `gui/domain/` so it can be tested without a display. Long-running work (config analysis,
  device communication) runs through `run_async` (`gui/qtcore/async_bridge.py`) so the window stays responsive; never block the Qt main thread.
  The automatic garbage collection is off: `MainThreadGarbageCollector` (`gui/qtcore/garbage_collection.py`) collects in the main thread,
  because a collection in the asyncio thread would delete Qt objects in reference cycles there and crash Qt. Don't turn it back on.
- Templates: everything that renders or inspects a Jinja2 template goes through `processing/template_rendering.py` (nested templates,
  unknown variables staying as written, ...). Don't use `jinja2` directly elsewhere; test new cases there.
- Directives (`!include`, `docs/configuration/parts.md`, design in `docs/development/include-directive.md`): `processing/jsonl/includes.py` expands
  them (`expand_includes`) before the object references are resolved, so the object map of `pXbY` contains the included objects,
  each with the scope of its instance. Every expanded object has an `ObjectOrigin` (part file, line, chain of `IncludeStep`s);
  report problems of included objects at the part with that chain (`check.py`, the GUI). A part only counts through its instances:
  it is uploaded only if a `.cmd` runs it. Code that reads the objects of a file must go through
  `DeviceProcessor.expand_jsonl_objects`, not the raw sources, or it misses included objects and sees directives as objects.
- `OpenHaspClient` is async: every call must be awaited. A missing `await` fails silently (the coroutine never runs), which once broke
  deploy, upload and screenshots.

## GUI editor

- **Draft**: `PlateSession` (`gui/domain/draft/session.py`) keeps every object twice: rendered (shown in the preview) and as written in its
  file, with its templates. Change objects through the session (`set_source_value`, `add_object`, `paste_objects`, ...), never by
  mutating the rendered dicts: Save patches only the changed source properties back into the files. The session reports every
  finished edit, undo and redo to its listeners (`DraftChange`); `EditorState._on_draft_changed` (`gui/quick/shared/editor_state.py`,
  the editor of a tab) updates the page, the selection, the dirty state and the undo actions from it, and the preview, the
  properties and the Code view follow the editor; `PlateLink` listens to the session itself for Live preview. An edit operation only
  changes the session, it doesn't refresh anything itself. The sources belong to a `ConfigDraft` (`gui/domain/draft/config_draft.py`,
  `app.drafts.config_draft`), shared by the sessions of all devices: a file is loaded once, an edit of a shared file (common
  page, part) through one session is rendered again by every other session that shows it (they report it as a `DraftChange`
  too), and the files of a device (`devices/<name>/`) are only its own.
- **Tabs** (design in `docs/development/tabs-and-shared-drafts.md`): one tab per open device above the preview (`app.tabs`, `Tabs` in
  `gui/quick/shared/tabs.py`; loading a device and what a change on disk does are in `tab_loading.py`), each with its own
  `EditorState` and what was loaded of the device (`Tab`), so switching tabs loads nothing. "Edit the part" opens a part tab
  (`PartTab`, one per part and device, `Tabs.edit_part`) with its own editor and `PartFocus`; its undo scope is the part and the
  files that include the instance (`PartFocus.undo_scope`). `app.tabs.editor` is the editor of the active tab (never null: a
  spare one without a draft while no tab is open). The parts react to an editor only while its tab is active (`ActiveEditor`,
  `shared/follow.py`), except what it sends to its plate. Closing a tab keeps its drafts (`app.drafts.sessions`). Files that
  change while a tab is in the background are applied when it is shown again (`Tab.changed_files`).
- **Undo/redo**: every change through the session is a step of the undo history of its `ConfigDraft`
  (`gui/domain/draft/edit_history.py`, whole states of the sources, each file on its own (`DraftState`), so undo doesn't depend
  on how an edit was made, and restores only the files of its step). Like IntelliJ, the history belongs to the files: a session
  undoes the newest step that changed a file it shows (also one made through another device), never steps of only the own
  files of other devices. A step of several files is undone as a whole, only if it is the newest in each of them, otherwise
  it is refused (`UndoRefusedError`); redo likewise (Part 2 of `docs/development/tabs-and-shared-drafts.md`). Group the changes of one user
  action with `with session.edit("Move 3 objects"):`, and pass a `merge_key` for actions repeated in a row (typing into a property,
  nudging). An edit operation of the editor (`ObjectActions` in `gui/quick/shared/object_actions.py`, the properties, ...) needs no
  undo code of its own, only the grouping. Save writes every changed file of the `ConfigDraft` (`DraftActions.save`,
  `app.draftActions`, listing first the files the active tab doesn't show; a part on its own only by its tab) and doesn't load
  the draft again: the draft takes what it wrote as its files (`mark_saved`), so the history continues. The steps of a file are
  forgotten when it is loaded again from disk (it changed there) or reverted.
- **Plate** (`gui/plate/`): an item per openHASP object (`items/`, `QGraphicsObject`s based on `EditableWidget`, painted like the
  firmware draws them) in a `QGraphicsScene` held by `PlateHost` (`host.py`, the plate without a view, with the `PlateObjects` of
  `objects.py`). The scene is the one use of `PyQt6.QtWidgets` left (the app runs in a `QApplication`, see `gui/plate/__init__.py`);
  don't add others. The preview has a `PlateView` per tab (`gui/quick/preview/view.py`: zoom, fit, the mouse, selecting and
  dragging) and paints the active one with `PlateCanvas` (`canvas.py`).
- **Interact mode** (*Edit* off): touches go through `Indev` (`gui/domain/interaction.py`, a port of the LVGL input device: press lost,
  long press, release) to the items, which are its targets. What a touch changes is `RuntimeState` of the preview (kept per tab by
  its `PlateView`), next to the draft and never in it: items draw from `EditableWidget.data` (the draft plus these values), and
  when the draft changes a property that was touched, the draft wins. Turning on *Edit* and *Reset interactions*
  (`PlateHost.reset_interactions`) clear it, switching pages keeps it. Behavior ported from the firmware and LVGL
  (which object runs `action`, groups, slider/arc math, dropdown list layout, roller snapping, dragging and throwing, tabview swipes)
  lives in Qt-free `gui/domain/touch_*.py`, `dropdown_list.py`, `roller_scroll.py`, `drag_scroll.py`, `tab_swipe.py`, `bar_values.py` and `lvgl_colors.py`;
  pressed colors can't be measured and are computed there. Port from the sources the plates run (openHASP 0.7.0-rc13, LVGL v7.11),
  not from newer LVGL docs, and say in the docstring which function a port follows. The firmware sets the properties of an object in
  the order of the file, so key order can matter (e.g. a slider `type` after `start_value` resets it). LVGL does this per read of the
  touch (every 20 ms), in whole pixels: the items read the finger with a timer, and tests call the read themselves
  (`ScrollDriver.tick`, `HaspTabviewItem.read_swipe`) and end animations with `finish_animation()` instead of waiting.
  An `action` that sets a property of an object (`p1b2.val=50`, `touch_actions.object_command`) changes it in the preview; every
  other command is only reported (`PlateHost.commandRequested`).
- **Included objects are read-only** in the draft: `PlateSession` keeps a draft copy of the directives of a file and saves its
  plain objects around them. Edit operations check `session.read_only_reason(obj)` (or `_check_editable`, which raises
  `ReadOnlyObjectError`); `origin_of` says where an included object is written. New edit operations must respect this. Only
  the `vars` and `for` of the outermost `!include` change, through `set_directive_value`, which includes the directive again
  (objects of instances that stay keep their rendered dict). In part mode the objects of one instance of a part can be
  changed: edits go into the draft copy of the part (`PartDraft`), every instance follows (`_reinclude`), and everything
  else is read-only. Part mode belongs to a view, not to the draft: a `PartFocus` (`gui/domain/draft/part_focus.py`,
  `PartTab.focus`, `EditorState.part_focus`) has the methods that depend on it, which are those of the session with the instance
  (`part_instance`), so two views of a draft can be in different modes. Edit through `editor.editing` (the focus in part
  mode, else the session). `read_only_reason` and `is_selectable` depend on the mode: use them, not `is_included`.
  A part tab shows only the objects of the instance (the page dimmed with "Show the page"). A part that no page includes is
  shown on its own in a part tab (`Drafts.load_part_alone`, `PartTab.alone`): a draft of one `!include` that is in no file
  (`ComponentSource.is_scratch`, never saved), so `app.tabs.session` is then not the draft of the pages.
- **Templates are never replaced implicitly.** Objects whose `x`/`y` is a template or a percentage can't be dragged or nudged; the
  editor explains why (`ObjectActions.report_locked`), and "Use pixels for x/y" (`ObjectActions.use_pixel_positions`) replaces them
  only when the user asks. Keep this for new edit operations.
- **Files**: new objects go into the target file chosen in the Files view (`EditorState.set_target_component`;
  `gui/domain/file_tree.py` follows the folder structure of `docs/configuration/index.md`), by default the device's own file
  (`default_target_component`), never a shared `common/` file unless the device has none: saving a shared file changes every
  device that loads it.
- **File operations** of the Files view (new file/folder, rename, move, delete to the trash): `gui/domain/file_operations.py` makes a
  `FilePlan` (Qt-free), `FileActions` (`gui/quick/files/file_actions.py`) asks and carries it out. The plate knows a file by its flattened path
  (`common/page/md/content.jsonl` is `L:/common_page_md_content.jsonl`), so a rename or move also changes the `L:/<name>` references of
  the devices that see the file and the `!include` paths. Refused: what the config needs (`common`, `devices`, device folders, their
  `config.json` and startup scripts; `boot.cmd` can't be deleted), anything that leaves a `.cmd` running a missing file (the device
  couldn't be loaded), a name a device already has on the plate, a run file longer than the limit of the device (`max_file_name_length` in its `config.json`, 255 by default; the smallest of all devices for `common`), and files with unsaved changes.
- **Changes on disk** (an LLM or editor edits the config directory while the GUI runs): `ConfigWatcher` (`gui/qtcore/config_watcher.py`,
  watchdog, debounced) reports changed paths through `app.config` (`ConfigDirectory.changedOnDisk`) to `Tabs._on_config_changed`
  and `CodeBackend.external_changes`. A draft without changes reloads quietly (same page and zoom; a failing reload keeps what
  is shown and reports it in the status bar). A draft with changes is never replaced: a banner (`app.tabs.diskChanges`,
  `DiskChanges`) offers *Reload from disk* or *Keep my changes*. Writes of the app itself (Save) are reported with `config.wrote`
  and recognized by content (`OwnWrites`), so they don't count.
- **Text editor** (the *Code* view: `app.code`, `CodeBackend` in `gui/quick/code/backend.py`, with Source / Split / Rendered,
  `CodeViewMode`): every open file is a `SourceBuffer` (`gui/domain/source/buffers.py`, Qt-free) in a tab of the view,
  independent of the object draft. The syntax (highlighting, templates) is `gui/domain/source/syntax.py`, issues while typing
  `issues.py`, edits `edit.py`, completion `completion.py` (of .cmd files: commands, `run L:/` files, `pXbY.` properties of the
  type the device gives the object, `cmd_completion.py`), objects of a text (folding, the object at the cursor) `objects.py`, the
  same kept up to date line by line while typing (so a keystroke doesn't read the whole file) `structure.py`, `rename.py`,
  `format.py`, hover texts `docs.py`, the placeholders of openHASP (`"text": "%ip%"`) `placeholders.py`, references between files
  `links.py` (all in `gui/domain/source/`); `FileEditor` (`gui/quick/code/file_editor.py`, the editor of one file on a `TextEdit`
  of QML) only wires them to Qt. Keep that split: logic goes into the domain modules with tests, the backends stay thin. Tabs
  follow disk changes through `CodeBackend.external_changes` (clean tabs reload, tabs with changes show a banner). Saving a tab
  (`CodeBackend.save`) reports it with `config.wrote` and treats it like an external change for the draft (`Tabs.reload_files`:
  reload, or the *Reload from disk* banner if the draft has changes). `CodeSync` (`gui/quick/code/sync.py`) connects the editor
  with the draft: selecting an object shows its line, the cursor selects its object, the problems of the page are marked in
  their files, open tabs are remembered in `UiSession.open_files`. Tests of the view go into `tests/gui/quick/code/`, of the
  domain modules into `tests/gui/source_*_test.py`.
- **State file**: the GUI writes `<config dir>/.openhasp-config-manager/gui-state.json` for tools that edit the config files next to it
  (the open tabs and the active one, the text editor tabs, selection, draft, problems, load errors, connection; the keys other
  than `tabs` are about the active tab). The format is documented in `README` in `gui/domain/gui_state.py`
  (written into that folder). `collect_gui_state` (`gui/quick/window/state_file.py`) builds it, `StateFile` writes it debounced
  through `GuiStatePublisher` (`gui/qtcore/window/gui_state_publisher.py`). When you add state worth knowing for such tools, add
  it there, bump `SCHEMA_VERSION` only for breaking changes, and keep that README current. Never put credentials or plate
  configuration in it. Next to it, `GuiStatePublisher` writes `preview.png`, the plate as the active tab shows it,
  and `preview/<device>/current.png` for each open device, as the tab of the device that was active last shows it (rendered
  again only when that device's editor reported a change, `StateFile.request(device)`; removed with the last tab of the device
  and on start). Both are rendered by `PreviewBackend.render_png` (`PlateView.render`). The `preview` command renders pages of
  the files on disk with `render_pages` of `gui/plate/image.py` (`preview/<device>/page_<n>.png`: don't use those names for the GUI).
- **Plate actions** (`PlateLink` in `gui/quick/shared/plate_link.py`, one per device, shared by its tabs; it sends the
  page of the tab of the device that was active last, `set_view`; names and tooltips agreed with the user): *Live preview* sends
  the draft to the plate while editing (nothing is stored on it), *Restore plate* rebuilds the pages from the files on the plate
  like a restart, *Deploy* uploads the saved files. *Revert* discards the draft; *Undo*/*Redo* step through the edits of the draft.
- **Connections**: one per open device (`PlateConnections` in `gui/qtcore/connection.py`, held by `app.plates`, `Plates` in
  `gui/quick/shared/plates.py`), opened with its first tab and closed with its last one, with the device's `PlateLink`
  (`Plates.link`); `Plates.active_connection` is the active tab's. Live preview keeps running in a background tab and sends what
  changes for its device, also edits of a shared file in another tab; it runs on at most `MAX_LIVE_PREVIEWS` devices
  (`gui/domain/live_preview.py`, `Plates.live_preview_refusal`), more are refused, nothing is turned off by itself. The status
  shows in a dot in each tab's title, in the Devices view (`app.devices`, `gui/quick/devices/backend.py`, a row per device of the
  config directory: the open ones with their plate, the others dimmed; its context menu opens, closes, deploys, restores,
  reboots) and, for the active tab, the status bar (`app.statusBar`). The Files view (`app.files`, with Save/Revert/Deploy
  below it) is a view of its own below it, `files_dock`.
- **Remembered state**: what should survive a restart for a config directory or a device goes into `UiSession`/`DeviceSession`
  (`gui/domain/ui_session.py`) as a dataclass field with a default, then `ui_session.save()` (`gui/qtcore/ui_session_store.py`,
  `app.ui_session`). The open tabs (`UiSession.open_tabs`, `Tabs._remember_tabs`) are opened again on start
  (`Tabs._restore_tabs`; part tabs once their device is loaded, found by the description of their instance); tabs of devices or
  parts that are gone are skipped, and Live preview is never turned on again. App-wide preferences (window size in
  `gui/quick/window/geometry.py`, theme, view toggles) are plain `QSettings` keys.
- **Tool windows and their rails**: every view around the preview is a `ToolView` in `VIEWS` of `gui/quick/window/tool_windows.py`
  (`ToolWindows`, `app.toolWindows`; the model Qt-free in `gui/domain/tool_window_rails.py`), arranged around the preview (the
  center, `provide_center`) like the tool windows of IntelliJ. A rail of buttons is at the left, right and bottom edge; each rail
  has two groups, and each group is a place (`Slot`: left top/bottom, right top/bottom, bottom left/right). A place shows one view
  at a time (opening one closes the other open view of its place), the places show theirs at the same time (the two of a side
  split it). A view moves to another place by dragging its button to another group or rail (a rail without buttons stays, to take
  drops), or with *Move to* in the menu of its header. `ToolWindowLayout` is the only arrangement, and it is remembered with the
  sizes of the places in the `window/tool_windows_v<LAYOUT_VERSION>` setting (`LAYOUT_KEY` of the domain module) (*Restore
  default layout* resets it; bump `LAYOUT_VERSION` when a remembered arrangement would put new or changed views in a bad place).
  A new view gets a `ToolView` with `icon` (mdi6), `slot` (its first place), `is_open` and `compact` (as high as its content, like
  the Devices list); the View menu has an entry for each (`tool_window_entries` in `menus.py`). The rails keep no state of their
  own: what is open is in `ToolWindows.views`, so opening or closing a view any way shows on its button. *View > Tool window bars*
  hides the rails (`window/show_rails`).
- **Preview controls** float inside the preview (the bars and panels of `Ohcm.Preview`, e.g. `FloatingBar`); fitting the plate
  keeps their rows free (`topMargin`/`bottomMargin` of `PlateCanvas`, `PlateView.fit`), so the plate is never covered. Messages
  about an object go next to it (`EditorState.show_message`, shown by `PlateView.show_message`), errors also to the status bar
  (`OperationStatus.failed`).
- **Live device** view (`app.liveDevice`, `LiveDeviceBackend` in `gui/quick/devices/live_device.py`, `live_device_dock`, closed at
  first): the controls of the plate of the active tab (screen on/off, brightness, pages, reboot; brightness and on/off kept per
  device by `app.plates` (`screen`/`set_screen`), the preview of the active tab darkened like the screen) and screenshots of it
  (`OpenHaspClient.take_screenshot`). When to take one is decided by `ScreenshotScheduler`
  (`gui/domain/live_screen.py`, Qt-free, driven by the time it is given): every interval (default 30 s, app-wide QSettings key
  `live_device/interval`, 0 = only after changes), after a `ScreenChange` (deploy and *Restore plate* through
  `ConnectionController.plate_restored`, a page sent or reported by the plate, the page buttons, *Live preview* sends:
  debounced, at most `MAX_CHANGE_WAIT` late), and on *Refresh*; never two at once (requests meanwhile become one follow-up),
  backoff after failures, nothing while the view can't be seen (`toolWindows.viewVisible`) or the plate is offline.
  `LiveDeviceBackend` keeps a scheduler and the last image per open device and only wires the timer, `run_async` and the view
  (`ScreenImage`, `devices/screen_image.py`). Report new things that change the screen with `ConnectionController.screen_changed`
  (`app.plates` passes them on as `Plates.screenChanged`).
- **Splash screen** (`gui/splash/`): a process of its own in Tk, started by `launcher.main` before the command line and Qt are
  imported (on a cold start that takes seconds). It runs `python -I -m openhasp_config_manager.gui.splash.screen VERSION`;
  its standard input is the whole protocol: each line is what the start does now (shown once it lasted 1 s), EOF ends it,
  so it ends with the GUI. The first frame of the window ends it (`when_drawn` in `gui/quick/app.py`, called by `run_quick`,
  which `_run_quick` of `cli/gui.py` starts). Wrap new slow parts of the start in `with step("..."):` (`gui.splash.step`): the
  splash screen shows a slow one, and the log gets one line with the time of each part and a line for each step of 1 s or more.
  `screen.py` imports only the standard library and tkinter; without a display or Tk there is no splash and the GUI starts as
  before. Its pictures (`base.png`, `sprites.png`) are made by `scripts/splash.py` from `docs/images/icon.svg`: run it again
  after changing either.
- **Logs**: `openhasp_client/logs.py` (Qt-free) parses the telnet output into `LogEntry`s (`segments()` are the parts a CLI or GUI styles)
  and `follow_logs` reconnects with a growing delay; the `logs` command and the Logs view (`app.logs`, `LogsBackend` in
  `gui/quick/devices/logs.py`, streaming through `LogStreamController` of `gui/qtcore/log_stream.py`) both use it. Each open
  device keeps its own log (`DeviceLog`) until its last tab closes; the view shows the active tab's. The plate only allows one
  telnet connection, a second one is closed while logging in, so the logs stream only while the view is open
  (`toolWindows.viewOpened`, shown or behind another view of its place), then all of them. The level of a line is the ANSI color
  the plate sends (`debug.ansi`), otherwise it is guessed from tag and words.

## Qt Quick

The window is in Qt Quick (`gui/quick`, started by the `gui` command). These rules apply to every QML change:

- **Three layers.** `gui/domain` decides (no Qt), `gui/quick` has the backends (a `QObject` per part of the window, under the
  root `App` in `app.py`), `gui/quick/qml` only shows and moves. A decision in QML (what a row shows, whether a button is
  enabled, what a click does) belongs in a backend, where tests reach it. A backend gives complete values: every key QML
  reads is always there (no `?? ""` guards in QML). Lists that change row by row are a `KeyedListModel` (`models.py`).
- **Tokens only.** No literal colors, sizes or durations: `Theme.colors.*`, `Theme.space.*`, `Theme.radius.*`,
  `Theme.size.*`, `Theme.fontSize.*`, `Theme.controlHeight` (`import Ohcm`; the numbers are in `gui/domain/tokens.py`, a
  new text color gets its pairs in `TEXT_ON`, which a test checks for WCAG AA). Motion through `Theme.fade` (150 ms) and
  `Theme.resize` (200 ms), written as `ColorFade {}`, `NumberFade {}`, `ResizeAnimation {}`; they are 0 in tests.
  The tokens are scaled by the UI scale (*View > Zoom UI*, `Theme.scale`, 80 to 200 %) and rounded to whole pixels, so a
  size that isn't a token doesn't scale; a plain `Text` sets `font.pointSize: Theme.fontSize.*` (it doesn't inherit the window's font).
- **Our controls only.** `import QtQuick.Controls` gives our style (`qml/OhcmStyle`); a control beyond Qt's goes into
  `Ohcm.Controls` (`qml/Ohcm/Controls`), so every part uses the same one. Icons: `Icon { name: "content-save" }` or
  `image://icon/<name>` (QtAwesome mdi6).
- **`Reveal` instead of `visible`** for what comes and goes; a list changes row by row (`AnimatedList`).
- **No popup windows.** Popups, menus, the list of a combo box and tooltips are items of the window (`popupType:
  Popup.Item`, which our style sets); the fixture `no_popups` fails a test otherwise.
- **Keyboard first.** Everything clickable is reached with Tab and pressed with Space or Enter; a popover takes the focus
  and gives it back to its button. The wheel never changes a value under the mouse unless the control has the focus.
- **An `objectName`** on everything a test needs (`Ui.item(name)`, `Ui.click(name)` in `tests/gui/quick/ui.py`).
- **Build only what shows**: `Reveal`, `KeptLoader`, a `Loader` with `active` on first need; a hidden page leaves the tree
  of items; rich text only where needed. xtouch-daemon's `docs/development/qt-quick.md` has the reasons and more rules.
- **Tests fail on QML warnings**: `make_ui(**deps)` and `make_qml(source)` of `tests/gui/quick/conftest.py` fail a test on
  any warning (a binding to `undefined` is only a warning, and the item shows nothing); every test there also fails on
  a popup window and on an exception in Python that Qt called (`python_errors`). Look at a screenshot (`Ui.grab(path)`,
  `OHCM_SHOTS=<dir>` for those of the tests) after a change of the look, in both themes.
- **Whole pixels.** A box at half a pixel draws blurred edges, and so does everything after it in a row: round what
  comes from text widths or ratios (`Math.ceil(implicitWidth)`, `Math.round(x)`); the gallery test checks the controls.
- **Tool windows and menus.** The views around the center are `ToolWindows` (`gui/quick/window/tool_windows.py`,
  `app.toolWindows`, QML `ToolWindowArea` in `Ohcm.Window`): a part shows its view with `toolWindows.provide(name, url)`
  (a QML file whose root has `required property QtObject app`) and listens to `viewOpened`/`viewVisible`. A view can
  float (*Float* in its header or menu, or its title dragged out of the window): `ToolWindowLayout.floating` and
  `windows` (remembered with the arrangement), shown in `ToolFloatingWindow`, an `ApplicationWindow` of its own made on
  first need, into which the view is reparented, so it keeps its state. Its place stays open for another view, closing
  its window closes the view, *Dock*, *Move to* and *Restore default layout* dock it. A view's QML must work in that
  window too: a popup follows the window of its parent item, so its parent is an item of the view (or
  `item.Overlay.overlay` of one), never `parent: Overlay.overlay` (that keeps it in the window it was made in). The menus are
  data (`gui/quick/window/menus.py`); what an entry does is registered with `app.commands.add(id, run, enabled=, checked=)`
  (`commands.py`), and the menu bar and the shortcuts of the window are built from it.
- **The config directory** of the window is chosen by `gui/domain/config_dirs.py` (`-c`, `./openhasp-configs`, the last
  one, else the start screen; the recent list, kept by `gui/qtcore/recent_config_dirs.py`). `gui/quick/launch.py`
  (`Launcher`) shows the start screen (`Start.qml`) or the window of a directory, and replaces the window (a new `App`)
  when `app.config.switch_to` asks for another one; `Shell.open_directory` asks about unsaved changes first.
- **Shared state has one owner** (`gui/quick/shared/`, design in `docs/development/qt-quick-phase-1b.md`): `app.config` (the config
  directory, the watcher, loading), `app.drafts` (`ConfigDraft`, the sessions), `app.tabs` (tabs, their `EditorState`,
  `app.tabs.editor` is never null), `app.plates` (connections, `PlateLink`s, Live preview). Parts read and call them; they
  ask the user through `app.asker` (`Dialogs`, `FakeDialogs` in tests) and check the tab again after the answer. Python that
  follows the active editor uses `ActiveEditor` (`follow.py`). Tests of them, without a window: `tests/gui/quick/shared/`
  (`make_app`).
- **The shell and the parts** ("Contracts for Phase 2" in `docs/development/qt-quick-migration.md`): `app.shell`
  (`window/shell.py`) registers the menus' commands, sends the Edit menu to the part with the focus, closes the window;
  `app.draftActions` saves, reverts and deploys; `app.statusBar`; the state file is `window/state_file.py`. Each part is a
  `PartBackend` (`gui/quick/part.py`) in its own package (`app.preview`, `properties`, `code`, `files`, `devices`, `liveDevice`,
  `logs`) with its QML module (`Ohcm.<Part>`); its views' roots are a `PartScope`, it lists what it does of the Edit menu in
  `editable`, and it ends in `shutdown()`. A part changes nothing in `gui/quick/shared`, `gui/quick/window`, `app.py` or
  `Ohcm.Window`.

## Testing

- Test what can break in a way that matters: domain logic (`processing/`, `gui/domain/`, the draft), every bug you fix
  (a test that fails without the fix), file formats and protocols (the state file, what is sent to the plate). Don't write tests
  for thin Qt wiring, layout or wording that a screenshot or a run of the app shows as well; one window test per feature
  (it starts, the main path works) is enough. Prefer a few tests of behaviour over many of single methods.
- Coverage gates: 90 % of `processing/template_rendering.py` (`just test`, CI) and of `openhasp_config_manager/haad` (`just test-haad`).
  Nothing else has a gate.
- `pytest-asyncio` runs in auto mode (`tests/pytest.ini`).
- `tests/haad` and `tests/ad` are skipped unless haad or AppDaemon are installed (`tests/conftest.py`), `tests/gui` unless the `gui`
  extra is. CI runs the core, `gui` and `ad` tests as separate jobs (`.github/workflows/pythonpackage.yml`); AppDaemon needs Python <3.14. `tests/haad/README.md`
  explains the haad test setup (golden masters, `FakePlate`).
- The GUI can be checked headless with `QT_QPA_PLATFORM=offscreen`: `Ui.grab(path)` (`tests/gui/quick/ui.py`) saves a screenshot
  of the window; the plate alone renders with `render`/`preview` of `tests/gui/plate/helpers.py`.
- Shared setup, don't write it again in a test module: `tests/helpers.py` (Qt-free) has `copy_test_config` (a copy of
  `tests/_test_cfg_root` with extra files), `write_page` (a file of the test device that its `boot.cmd` runs),
  `create_config_manager` and `load_session` (the draft of a device, loaded like the GUI does). `TestBase.cfg_root` is the
  test config itself: read it, never write into it.
- GUI tests: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/gui`. Fixtures in `tests/gui/conftest.py`: `qapp`,
  `async_loop` (the background asyncio loop of the app), `settings`. In `tests/gui/quick/conftest.py`: `make_ui` (a window,
  `Ui`), `make_qml` (a window of a piece of QML), `make_app` (the backends without a window, `App`), `broker` and `sent` (what
  would go to a plate); the packages below it add their own (e.g. `make_window`/`ui` in `preview/` and `flows/`, `make_editor`
  in `shared/`). The plate items are tested in `tests/gui/plate/` (touches in `touch/`, helpers `preview()`, `render()`,
  `painted()` in `helpers.py`). Helpers in `tests/gui/helpers.py` (`wait_until`, `gui_state`, ...) and `tests/gui/quick/support/`
  (`FakeDialogs`, `editor_files.py`). Wait for conditions with `wait_until`, not with fixed `qwait`s.
- Never touch the user's real GUI settings: tests under `tests/gui/quick` get QSettings and `XDG_CONFIG_HOME` in a temporary
  directory (the autouse fixture `isolated`); other tests that use `QSettings` (directly or through `App`, `UiSessionStore`,
  `ToolWindows`, the Files, Code or Live device backend, ...) need the `settings` fixture, and headless runs of the app outside of
  pytest need `XDG_CONFIG_HOME` set to a temporary directory.

## Release notes

The text of a release is written once per release, from the pull requests since the release before (see `RELEASING.md`).
Without written notes, releasekit uses GitHub's generated list of the pull requests, sorted into sections by their
labels (`.github/release.yml`).

- Write the title of a pull request for users, in sentence case, saying what changes for them (e.g. "Show the version
  and the versions of Python and Qt in Help > About"): the notes are written from it, and it is the line in the list of
  all pull requests.
- Its labels (`bug`, `enhancement`, `documentation`, `breaking-change`, ...) choose its section in that list.
- A breaking change describes what users have to do in the "Breaking changes / upgrade notes" section of the pull
  request. It goes into the notes under `### Upgrade notes`.
- To write the notes, `releasekit release changes -o /tmp/changes.md` collects the pull requests with their
  descriptions, and a guide. Write `/tmp/notes.md` as it says: the headings of Keep a Changelog, one entry per change
  users notice, an image for a visible change where it helps. Check it with `releasekit release notes --notes
  /tmp/notes.md`.

## Documentation

The site https://markusressel.github.io/openhasp-config-manager/ is built with Zensical (`zensical.toml`) from `docs/` and
published by `.github/workflows/docs.yml` on every push to main.

- `just docs` builds it into `site/` like CI: `zensical build --clean --strict` (a broken link or anchor fails) and
  `scripts/check-terms.py`. `just docs-serve` previews it on http://localhost:8001 with live reload.
- Sections are folders, as in the navigation: `getting-started/` (install, first steps), `configuration/` (the config
  directory and every file and key in it), `guides/` (one goal from start to end: the GUI, deploying, Home Assistant, ...),
  `reference/` (every command and option), `development/` (the design documents: how it works inside and why). A new page
  goes into the folder of its kind and into `nav` of `zensical.toml`.
- The home page says what it is, why, and shows one example and the GUI; no defaults or edge cases. Each detail has one
  home, and other pages link to it. Write for someone who meets openHASP plates and this tool for the first time: full
  sentences, a term explained with an example the first time it appears.
- Links between pages are relative (`../configuration/parts.md#the-include-object`, anchors as the site makes them); links
  to files outside `docs/` are absolute GitHub URLs. `docs/images/` and `docs/screenshots/` are also used by the README,
  the splash screen and the app icon: keep their paths.
- Notes use the site's admonitions (`!!! note`, `!!! warning "Title"`), not GitHub's `> [!NOTE]`; the README is for
  GitHub and keeps `> [!NOTE]`.
- `docs/javascripts/terms.js` links the first mention of a term on each page to the section that explains it. A new config
  key, command or concept with a section of its own gets an entry; `just docs` checks the targets. Write the term the same
  way everywhere, so it is found.
- The colors of the site are those of the GUI (`docs/stylesheets/extra.css` names the token of each): when the tokens in
  `gui/domain/tokens.py` change, change them there too.
- Docs change with the code: a pull request that changes behaviour, a command or option, a config key or a default updates
  the matching pages in the same pull request (`reference/cli.md` for commands, `configuration/` for the config format).

## Agent guidelines

- **Git**: do not stage, commit or push unless the user asks for it. Never use `git stash`, `reset` or `checkout` to compare with HEAD, use
  `git show HEAD:<file>` instead.
- **Secrets**: never print or copy plate credentials, `secrets.yaml` or MQTT passwords from config directories.
- **Config directories**: `openhasp-configs/` is the user's real configuration. Read it only for analysis (structure, counts, without
  printing values); run anything that writes on a copy in a temporary directory.
- **Lock files**: `uv.lock` is the lock file. Change dependencies in `pyproject.toml` and run `uv lock`; commit both.
- **Real plates**: commands that deploy, clear pages or reboot affect physical devices. Do not run them against real plates unless
  the user asks for it. When the user allows measurements on a plate, never send `clearfont`, and restore the plate afterwards
  (*Restore plate* or a reboot). The `config.json` of a plate holds the WiFi and MQTT passwords: read only the keys you need
  (e.g. with `jq`), never the whole file.
- Keep `TODO.md` current: remove items when you complete them (the git history keeps them), add bugs you find but don't fix.
