# Phase 1b of the move to Qt Quick: the window shell and the owners of shared state

The design of Phase 1b of `docs/development/qt-quick-migration.md`, made before writing it (2026-12-05, base `dev/qml` 297b6e3). It assumes
Phase 1a: `App`/`Dependencies`/`run_quick`, `Theme`, `KeyedListModel`, `errors.py`, `qtlog.py`, the style and controls modules,
`tests/gui/quick` (`Ui`, `make_ui`). Module names below (`Ohcm`, `Ohcm.Controls`, `OhcmStyle`) follow what 1a chose. Line
numbers refer to that base. Goal: afterwards five agents port the parts in parallel (preview, properties, code editor, files,
devices/live device/logs) without each growing their own copy of shared state.

## 0. Groundwork

### 0a. Qt-but-no-widgets modules leave `gui/qt`

Phase 4 deletes `gui/qt`, so these move (`git mv`) to `gui/qtcore/` (imports in `gui/qt` and `cli/gui.py` updated); each imports
only QtCore/QtGui: `async_bridge.py`, `config_watcher.py` + `watchdog_patch.py`, `connection.py` (`ConnectionController`,
`PlateConnections`; `PlateLink` only under TYPE_CHECKING), `operations.py` (`BusyState`, `OperationStatus`, `run_busy`,
`error_text`), `throttle.py`, `ui_session_store.py`, `log_stream.py`, `garbage_collection.py` (installed for the quick app too),
`window/gui_state_publisher.py` (`GuiStatePublisher`, unchanged).

### 0b. Qt-free code in widget modules goes to `gui/domain`

`DeviceRow`, `DeviceAction` (`widgets/devices_panel.py`) to `gui/domain/devices.py`; `OpenHaspDevicePagesData`
(`widgets/pagelayout/__init__.py`) to `gui/domain/draft/pages_data.py`; `DEFAULT_SIZES` (`window/tool_window_rails.py`) to
`gui/domain/tool_window_rails.py`, which also gets `ToolWindowLayout.open_view(name)` (closes `others_open`) and `has_size(slot)`.

### 0c. What depends on QtWidgets, and the cut

- `PlateLink` (`widgets/pagelayout/plate_link.py`: `QMessageBox`, a `QWidget` parent, `QAction`s from `UiComponents`, a
  `PageLayoutEditorWidget` as view): ported to `gui/quick/shared/plate_link.py`. The send logic stays verbatim (`_send_lock`,
  `LivePlate`); actions become properties (`live`, `canLive`, `canClear`, `canRestore`) and slots (`setLive`, `clearPage`,
  `restorePlate`); questions go through `Dialogs`; the view is an `EditorState`, `error_banner` becomes `EditorState.set_error`.
- `ObjectActions` (`widgets/pagelayout/object_actions.py`): ported to `gui/quick/shared/object_actions.py` on draft dicts,
  `QGuiApplication.clipboard()`, `show_message(near=item)` becomes `EditorState.messageRequested(uid, text)`. In 1b because the
  preview, the properties and the Edit menu call it.
- `DraftActions`: ported in 1b. `FileActions`: part 4. `LogColors`, `LiveScreens`, `DeviceLogs`: part 5.
- `preview_image.render_plate` stays in `gui/qt` until the switch-over; the quick window gets images through
  `app.preview.render_png(editor)`.
- `StatusBarController`, `DeviceTabs`, `ToolWindowRails`, `gui_state_collector`, `MainWindow`: rewritten as below.

## 1. Backends

`App` gets `app.config`, `app.drafts`, `app.tabs`, `app.plates`, `app.shell`, `app.dialogs`, `app.status`, `app.ui_session`, and
part stubs `app.preview`, `app.properties`, `app.code`, `app.files`, `app.devices`, `app.liveDevice`, `app.logs`.
`Dependencies` gets `config_manager`, `dialogs: Asker` (fake in tests), `settings`, `ui_session: UiSessionStore` (in memory in
tests), `watch: bool`, and `load_device`/`analyze` that tests can make synchronous.

### `ConfigDirectory` (`gui/quick/shared/config.py`, `app.config`)

Owns `cfg_root`, `config_manager`, `devices`, `own_writes: OwnWrites`, the `ConfigWatcher` (output root ignored), `load_error`,
the load generations per device, the async `analyze()` and `load_device(name, on_success, on_error)` (stale results dropped).
QML: `deviceNames`, `state` ("loading" | "ready" | "error" | "empty"), `errorText`, `reload()` (was `load_plates`). Python:
`wrote(path, text)` (own writes + `written`), `affects(device, path)`, `stop()`. Signals: `devicesChanged`, `stateChanged`,
`changedOnDisk(paths)` (after the `own_writes.foreign` filter), `written(paths)`.

### `Drafts` (`gui/quick/shared/drafts.py`, `app.drafts`, Python only)

Owns `config_draft: ConfigDraft`, `sessions: Dict[(device, cmd), PlateSession]`, `session_for(loaded)` (keeps a dirty draft),
`load_part_alone(device, part)`, `discard(key)`, `dirty_names(tabs)`, `has_unsaved_files`. Signal `changed`.

### `EditorState` (`gui/quick/shared/editor_state.py`): one per tab, the active one at `app.tabs.editor`

Replaces `PageLayoutEditorWidget` as the holder of the state and logic of a tab, without a widget; the preview, the properties
and the code part read and drive it.

- State: `session`, `part_focus`, `editing`, `pages_data`, `device`, `current_index`, `page_objects`, `pages`, `selected`
  (draft dicts, by identity), `edit_mode`, `snap`, `show_page`, `problems`, `highlighted_component`, `selected_component`,
  `jsonl_dimmed_component`, `target_component` (through `app.ui_session`), `busy: BusyState`, `plate: PlateLink`, `error`
  (text + retry).
- Methods: `set_data(session, pages_data, page=None, focus=None)`, `clear()`, `set_page`, `go_to_page` (also
  `plate.show_page`), `step_page`, `go_to_home_page`, `run_page_command` (Interact), `select(objs)` (calls
  `session.end_merging`), `set_edit_mode`, `set_snap`, `undo`, `redo` (`UndoRefusedError` to `app.status`),
  `highlight_component`, `set_target_component`, `file_state()`, `choose_instance`, `set_show_page`, `edit_part`, `part_done`,
  `resync_page`, `validate_property`, `is_movable`, `is_selectable`, `is_dimmed`, `is_shown`, `objects: ObjectActions`.
- A draft change keeps the decision of `_on_draft_changed`: `objectsChanged("reload")` when objects were added or removed or
  after undo/redo (selecting the new ones), `objectsChanged("refresh")` when only values changed.
- Signals: `pageChanged`, `dirtyChanged`, `selectionChanged`, `modeChanged`, `objectsChanged(str)`, `problemsChanged`,
  `fileStateChanged`, `partChanged`, `undoChanged`, `errorChanged`, `selectedComponentChanged(key)`, `stateChanged`,
  `messageRequested(uid, text)`, `fitRequested`, `editPartRequested`, `partDoneRequested`.
- QML properties (complete dicts): `hasSession`, `page`, `pageCount`, `pageLabel`, `pageChoices` (`[{page, label, count}]`),
  `editMode`, `snap`, `dirty`, `busy`, `selection` (uids, `session.object_uid`), `undo`/`redo` (`{enabled, text, tip}`),
  `partBar` (`{shown, path, instances, current, hint, alone, showPage}`), `error` (`{text, canRetry}`), `emptyHint`
  (`{text, addButton}`). Slots: `goToPage`, `stepPage`, `setEditMode`, `setSnap`, `selectUids`, `chooseInstance`,
  `setShowPage`, `partDone`, `retryError`, `dismissError`.
- Zoom, fit, scroll and the `RuntimeState` of Interact mode are not here: they are the preview's, kept per tab id.

### `Tabs` (`gui/quick/shared/tabs.py` + `tab_loading.py`, `app.tabs`)

Replaces `DeviceTabs` and the tab, loading, part-tab and restore code of `MainWindow`. Holds `Tab`/`PartTab` (plain Python, with
`editor: EditorState` and a stable `id`: `dev:<name>`, `part:<name>:<relpath>`), `tabs`, `active`, a spare `EditorState` (so
`editor` is never null), `page_after_reload`, `parts_to_restore`, `part_to_activate`, the restore flag, `changed_files` per tab.
QML: `model` (`KeyedListModel`, rows `{title, dirty, severity, live, tooltip, isPart}`), `activeId`, `editor`, `hasTabs`,
`message` (`{kind: ""|"loading"|"message"|"error", icon, title, text, actions: [{id, text, icon}]}`, replaces `MessagePanel`),
`diskChanges` (`shown`, `text`, `reload()`, `keep()`); slots `activate(id)`, `close(id)`, `move(from, to)`, `openDevice(name)`,
`messageAction(id)`. Python: `find`, `find_part`, `of_device`, `tab_of(editor)`, `edit_part(part, instance=None, session=None)`,
`close_tab(tab)` (asks about a dirty part alone), `close_device(name)`, `reload_draft()`, `shown_keys(session)`,
`reload_files(paths)`, `mark_changed_in_background(paths)`, `is_part_file(path)`. Owns the reload policy
(`_apply_changes_to_draft`, `_reload_changed_files`), listening to `config.changedOnDisk`. Signals: `activeChanged(tab,
previous)`, `tabOpened(id)`, `tabClosed(id)`, `tabsChanged`, `stateChanged(deviceName)`, `deviceLoaded(name, device)`.

### `Plates` (`gui/quick/shared/plates.py`, `app.plates`)

Wraps `PlateConnections` (unchanged after the move; `create_link` makes the new `PlateLink`). Owns the "no connection"
controller, the live guard (`live_preview_refusal`), `_on_connection_changed` (with `forget_sent`), `sending` per device, the
screen state per device (out of `DeviceControlsWidget.screen_state`: `screen(name)`, `set_screen(name, brightness, on)`),
`rows()` for the Devices list. QML: `setLive(name, on)`, `restore(name)`, `clear(name)`, `activeStatus`. Signals:
`connectionChanged`, `liveChanged`, `screenChanged`, `screenStateChanged`, `rowsChanged`.

### Window backends (`gui/quick/window/`)

- `Shell` (`shell.py`, `app.shell`): `menus`, `shortcuts`, `enabledMap`, `checkedMap`, `title`, `focusPart`; `trigger(id)`,
  `setFocusPart(name)`, `closeAllowed()`, `reveal(path, line)`; `quit_discarding_drafts()`, `shutdown()`; holds `toolWindows`,
  `statusBar`, `draftActions`, the state file publisher, the geometry (`window/geometry`, default 1440x900, minimum 960x600);
  sets the theme. Opens and closes `properties_dock` with the edit mode of the active editor (as the widgets do).
- `menus.py`: the menus as data (below).
- `dialogs.py`: `Dialogs` (xtouch-daemon's, plus) `ask(title, text, buttons, detail="", rich=False) -> str`,
  `ask_checked(..., check, checked) -> (str, bool)`, `ask_text(title, label, default)`, `choose(title, label, options)`,
  `tell(title, text)`; the `Asker` protocol; `FakeDialogs` in `tests/gui/quick/support/dialogs.py` (scripted answers, a record).
- `status.py`, `StatusBar`: port of `status_bar.py`; `operation {text, role}`, `progress {shown, value, total}`, `dirty`,
  `page`, `device`, `connection {shown, text, severity, details, clickable}`; `connectionClicked()` resyncs.
- `tool_windows.py`, `ToolWindows`: Spike 3's backend with the real views; `rails` and `views` as `KeyedListModel`s;
  `compact`, `showRails`; `open(name)`, `isOpen(name)`, `viewOpened(str, bool)`, `viewVisible`. Same `LAYOUT_KEY` and dock
  names as the widgets.
  *As built (step 7)*: at `app.toolWindows` for now (the `Shell` may hold it later). The rails are a `Place` per slot
  (`places.<slot>`: `buttons` a `KeyedListModel`, `shown`, `width`/`height`, `hasSize`, `compact`), the views one
  `KeyedListModel` (`title`, `icon`, `slot`, `label`, `open`, `compact`, `source`). `viewVisible(name, bool)` is a signal,
  `isVisible(name)` asks; also `close`, `toggle`, `move`, `restore_default_layout()`. A part shows its view with
  `provide(name, url)` (a QML file whose root has `required property QtObject app`), so it edits nothing of the window.
- *As built (step 6, the generic part)*: the menus as data are `menus.py` (xtouch-daemon's format: `entry`, `submenu`,
  `menu`, `SEPARATOR`, `flat`, `shortcuts`; `window_menus(views)` has only the View menu so far), and what their entries do
  is `Commands` (`commands.py`, `app.commands`: `menus`, `shortcuts`, `enabledMap`, `checkedMap`, `trigger(id)`; a backend
  registers `add(id, run, enabled=, checked=)` and calls `refresh()`/`refresh_on(signal)`). The `Shell` gives these to QML
  in place of its own `menus`/`shortcuts`/`enabledMap`/`checkedMap`/`trigger`, or holds `Commands`.
- `draft_actions.py`, `DraftActions`: Save (with its confirmation), Revert, Deploy, Deploy-purge, through `Dialogs`,
  `config.wrote`, `tabs.mark_changed_in_background`; `deployProblems` (a `KeyedListModel`) shown by part 5.
- `state_file.py`: `collect_gui_state(app, running)` (port of `gui_state_collector.py`), `GuiStatePublisher`, images through
  `app.preview.render_png`, the editor section from `app.code.state()`.

### Part stubs (made in 1b, filled in Phase 2)

`gui/quick/part.py`, `PartBackend(QObject)`: `editable` (QStringList) + `editableChanged`, `edit(action)`, `shutdown()`. Stubs:
`preview/backend.py` (`render_png(editor)`, `edit` for `zoom_in`, `zoom_out`, `zoom_fit`), `properties/backend.py`,
`code/backend.py` (`reveal(path, line)`, `open_file`, `dirty_files`, `open_files`, `external_changes(paths)`, `follow(plan)`,
`state()`, `stateChanged`), `files/backend.py`, `devices/backend.py`, `devices/live_device.py`, `devices/logs.py`. Each with a
placeholder QML view in its module (`Ohcm.Preview`, `Ohcm.Properties`, `Ohcm.Code`, `Ohcm.Files`, `Ohcm.Devices`), already in
`qmldir` and registered in `App`, so Phase 2 never edits `app.py`, the Window module or `menus.py`.

### As built in 1b-i: where the backends differ from the above, and why

The backends above are made (`gui/quick/shared/`, `gui/quick/window/dialogs.py`), wired into `App`, with their tests in
`tests/gui/quick/shared/`. Where they differ from this design:

- `App`: `config`, `tabs`, `plates`, `dialogs`, `status` are Qt properties (stored as `_config`, ... because a `pyqtProperty`
  can't share its name with an attribute); `drafts`, `ui_session` and `asker` are plain attributes. `app.asker` is what the
  backends ask through (`deps.dialogs`, a `FakeDialogs` in tests), `app.dialogs` is always a real `Dialogs`, so QML binds to
  the same type in tests. `App.start()` loads the config directory (and starts the watcher), `App.shutdown()` stops the
  watcher and closes the connections; `run_quick` and `close_window` call them. The shell and the part stubs come in 1b-ii.
- `Dependencies`: `dialogs`, `settings`, `ui_session`, `watch` and `background` (`config.in_thread` in the app,
  `config.at_once` in tests: loading runs synchronously) instead of `load_device`/`analyze`. Tests that want another loader
  monkeypatch `files.load_device`, which `ConfigDirectory` calls through its module.
- `ConfigDirectory.load_device(name, on_success, on_error, fresh=True, on_stale=None)`: `fresh=False` reloads the files of a
  draft (after a change on disk) without starting a new generation of the loads of the device, `on_stale` is told when a
  result is dropped. Also `generation(name)`, `relative(path)`, `set_load_error`/`clear_load_error` and `loadErrorChanged`.
- `EditorState`: the QML properties `undoAction`/`redoAction` (not `undo`/`redo`: those are the slots), `snapping` (the
  attribute `snap` and the slot `setSnap`), `isBusy` (`busy` is the `BusyState`), `plate` (the `PlateLink`). More signals:
  `snapChanged`, `busyChanged`, `dimmingChanged`, `plateChanged`; `pageChanged` and `dirtyChanged` carry nothing,
  `selectedComponentChanged` carries the key as `object`. `partBar.instances` are the full descriptions of the instances
  (`short_instance` is still in `gui/qt`). Messages next to an object go out as `messageRequested(uid, text)` from
  `show_message(obj, text)`.
- `ObjectActions` works on draft dicts (`move([(obj, x, y)])`, `nudge_selected`, `add`, `duplicate_selected`,
  `copy_selected`, `paste(position)`, `remove_selected`, `use_pixel_positions`); the preview turns its items into these.
- `PlateLink` (`gui/quick/shared/plate_link.py`): QML `live`, `canLive`, `canClear`, `canRestore`, `tips`, slots `setLive`,
  `clearPage`, `restorePlate`; questions through the `Asker`, a refusal through `tell`. `gui/qtcore/connection.py` knows a
  link only as a `Protocol` (`stop_live_preview`, `set_view`, `deleteLater`), so it imports nothing of `gui/qt`.
- `Plates(status, dialogs, device_names)` takes a callable for the device names (no dependency on `ConfigDirectory`), and
  has `set_active(name)` (the tabs call it) and `set_sending(name, who, busy)` (busy while any sender is).
- `Dialogs` is one complete dict property, `dialog` (`open`, `kind` question|text|choice, `title`, `text`, `detail`, `rich`,
  `buttons`, `check`, `checked`, `label`, `value`, `options`, `current`), with `answer(id)`, `reject()`, `setChecked`,
  `setValue`, `setCurrent`. A new question answers an open one with its reject button first.
- `Tabs` is `Tabs(TabLoading, QObject)`: the loading and the reload policy are the mixin in `tab_loading.py`, with
  `DiskChanges` (the banner's backend). `Tabs.save_draft` is a hook (`None` until 1b-ii sets it to `DraftActions.save`): the
  question when closing a dirty part on its own offers Save only when it is set. The editor of a closed tab is deleted
  (`deleteLater`) after `activeChanged`.
- `ActiveEditor` (`gui/quick/shared/follow.py`, planned for 1b-iii) is made now: Python that follows the signals of
  `tabs.editor` across tab switches.
- Not made in 1b-i: the shell, menus, status bar, tool windows, `DraftActions`, the state file, the part stubs,
  `errors.listen` to the status bar, the logs and screenshots of the devices (1b-ii, 1b-iii). Of §0b, `DEFAULT_SIZES`,
  `ToolWindowLayout.open_view` and `has_size` came with the tool windows (step 7, #319).
- These classes duplicate logic of the widget classes (`PageLayoutEditorWidget`, `DeviceTabs`, `MainWindow`, the widget
  `PlateLink`), accepted until Phase 4 deletes `gui/qt`.

### As built in 1b-ii/iii: the shell, the window, the start

- `Shell` (`window/shell.py`) holds no `menus`/`shortcuts`/`enabledMap`/`checkedMap`/`trigger` of its own: QML reads
  them from `app.commands`, the shell registers the commands (`menus.py` builds all six menus, `window_menus(views)`,
  with the widget window's keys: Ctrl+S, Ctrl+R, Ctrl+Z/Alt+Backspace, Ctrl+Y, Ctrl+E, Ctrl+G, Ctrl+X/C/V, Ctrl+D, Del,
  Alt+Left/Right, Ctrl++/-/0, Alt+1..7, F1). `toolWindows`,
  `statusBar`, `draftActions` and the state file are properties of `App`, not of the shell. QML calls
  `shell.attach(window, theme)` once (the size of the last run, `UndoKeys`), `closeAllowed()` on closing, and listens to
  `closeRequested` and `keysRequested`. The size is remembered under `window/quick_size` and `window/quick_maximized` (not the widget window's
  geometry, which is a `QMainWindow` state). `quit_discarding_drafts` closes through `closeRequested`. A question of the
  window that is open when the window closes is rejected first; the close happens again once its code went on.
- `Commands` got `keys=` (shortcuts of commands that are in no menu), `remove(id)` and `has(id)`. `ToolWindows` got
  `provide_actions(view, [HeaderAction])` (buttons in the header of a view, enabled and checked from `Commands`) and
  `provide_center(url)` (the preview is the center). `engine.qml_file(module, name)` gives the URL of a QML file of a
  module.
- `DraftActions` asks Save only when there is something to confirm (files the tab doesn't show, shared files), plans
  again after the answer and refuses if the draft changed meanwhile. `deploy(purge)` asks *Save and deploy* / *Deploy
  without the changes* / Cancel for a dirty draft, and checks the tab again after every question. `deployProblems` rows
  are `issue_row`s (severity, message, location, path, line, includedAt, hints), `deployProblemsDevice` names the
  device. It sets `tabs.save_draft`.
- `StatusBar` (`window/status.py`): `connection` also has `tone` (`plates.tone_of(severity)`, also in the rows of
  `Plates` and `Tabs`); `last_operation` is there for the state file.
- `Tabs.editor` is never None also while the first tab opens (the editor handed to it is returned until it is the
  active one); `Tabs.diskChanges` is a Qt property.
- `PlateLink`: a refused Live preview emits `liveChanged` with the old value, so a switch that was toggled goes back.
- `errors.unlisten(told)` (the shell stops listening when it shuts down).
- The state file: `StateFile(app)` (`window/state_file.py`) owns the `GuiStatePublisher` and requests a write on the
  signals of the tabs, the config directory, the plates, `app.status` and `app.code.stateChanged`; `App.shutdown` writes
  the last one (`running: false`). `Dependencies.state_file` (default True) turns it off; the fixtures `make_app` and
  `make_ui` turn it off, as `make_ui` uses the test config itself. Format and `SCHEMA_VERSION` unchanged.
- The start: `run_quick(qapp, deps, shown, prepared)`; `prepared(app)` gets the `App` before the window is built, and
  `cli/gui.py` installs the signal handlers there (`shell.quit_discarding_drafts`). `App.shutdown` runs once.
- The part stubs: `name` is what their `PartScope` says (`preview`, `properties`, `code`, `files`, `devices`,
  `liveDevice`, `logs`). The preview stub has `fits` (`zoom_fit` toggles it, zoom in/out turn it off) and lists copy,
  paste, duplicate, remove in Edit mode with a selection. The Live device stub registers `live_device.refresh` and the
  Logs stub `logs.clear` and `logs.follow` (checkable), each as a button in the header of its view.
- The window's QML: `DialogHost` (text field, choice list with Up/Down, check box, rich text and detail; Enter accepts,
  Esc rejects, the focus goes back; while it is open no key of the menus acts, not even a mnemonic: its field keeps
  Undo and Delete), `CenterArea` (`TabsBar`, the disk and error banners, the center from
  `toolWindows.centerSource`, `CenterMessage`), `TabsBar` (dot or live icon, title, dirty mark, close, middle click,
  drag to move, then Live preview, Clear page, Restore plate), `StatusBar`, `PartScope`, `PartPlaceholder`,
  `KeysPopover` (Help > Keyboard shortcuts, F1). No `Chrome.qml`: nothing needed it.
- Not done: the probe for the baseline numbers, an icon of the window; the toolbar actions are not hidden without a
  tab (they are disabled, as in the widget window).

## 2. Contracts between parts

- **Active tab**: QML binds to `app.tabs.editor.*` (never null). Python follows the active editor with
  `gui/quick/shared/follow.py`, `ActiveEditor(tabs, connections=[(signal_name, slot)])`, reconnecting on `activeChanged`. Live
  preview reaches every tab through `tabs.tabs[*].editor`. One preview view swaps its `EditorState`.
- **Selection**: `EditorState.selected` is the only one; QML sees uids. Writers: preview, code (cursor in an object:
  `go_to_page`, then `select`), undo/add inside `EditorState`. Readers listen to `selectionChanged`. A page switch clears it.
- **`reveal(path, line)`**: `app.shell.reveal` opens the Code view (`jsonl_dock`) and calls `app.code.reveal`.
- **Edit menu and focus**: each part's root is a `PartScope { part: "preview" }`; on `activeFocus` it calls
  `shell.setFocusPart`. An Edit action (`undo`, `redo`, `cut`, `copy`, `paste`, `duplicate`, `remove`) goes to
  `app.<focusPart>.edit(action)` if that part lists it in `editable`; undo/redo otherwise go to `tabs.editor` (an `UndoKeys`
  filter as in xtouch-daemon's `window/keys.py`). The code part lists `undo`/`redo` while focused. `edit_mode`, `snap`, `page.*`,
  `plate.*` go to the active editor, `zoom.*` to `app.preview`.
- **Status**: `app.status` (`OperationStatus`) or `run_busy(..., busy=editor.busy, status=app.status)`; `errors.py` reports to
  `app.status.failed`.
- **Dialogs**: `app.dialogs.ask(...)`, never a dialog widget. After any `ask`, check again that the tab or generation is still
  current (nested event loop).
- **Files**: after a write `app.config.wrote(path, text)`; listen to `config.changedOnDisk` and `config.written`;
  `app.tabs.reload_files(paths)` makes the pages follow.
- **Part**: `app.tabs.edit_part(path, instance=None)`. **Plate**: `editor.plate` (Live preview of the tab's device),
  `app.plates` (connections, rows, screen state).

## 3. The window (module `Ohcm.Window`)

- `Main.qml`: `ApplicationWindow` with `menuBar: AppMenuBar`, `footer: StatusBar`, an `Instantiator` of `Shortcut`s,
  `DialogHost`, `ToolWindowArea` around `CenterArea`.
- `AppMenuBar.qml`, `AppMenu.qml`: from xtouch-daemon. `DialogHost.qml`: xtouch-daemon's plus a text field, a choice list, a
  check box, detail/rich text.
- `ToolWindowArea`, `Rail`, `RailButton`, `ToolSide`, `ToolHost`, `ToolHandle`, `ToolWindowHeader`: split out of
  `spikes/qml_tool_windows/qml/Main.qml`. Views are built on their first opening (`KeptLoader`), then parked or reparented.
- `CenterArea.qml`: `TabsBar`, the disk banner and the editor's error banner (`Reveal`), `CenterMessage` while
  `tabs.message.kind`, else the preview. `TabsBar.qml`: a `ListView` on `tabs.model` (severity dot or live icon, title, dirty
  mark, close, drag to move, tooltip), with Live preview, Clear page and Restore plate at its right (replaces the toolbar).
- `StatusBar.qml`, `PartScope.qml`, `Chrome.qml`.

Default places (names = the widget dock names, kept on purpose):

| View | Title | Icon | Place | Open at first | Part |
|---|---|---|---|---|---|
| `devices_dock` | Devices | devices | LEFT_TOP | yes, compact | 5 |
| `files_dock` | Files | file-tree-outline | LEFT_BOTTOM | yes | 4 |
| `properties_dock` | Properties | tune-vertical | RIGHT_TOP | no, follows edit mode | 2 |
| `live_device_dock` | Live device | monitor-screenshot | RIGHT_BOTTOM | no | 5 |
| `jsonl_dock` | Code | code-braces | BOTTOM_LEFT | yes | 3 |
| `page_jsonl_dock` | Page JSONL | code-json | BOTTOM_LEFT | no | 2 |
| `logs_dock` | Logs | console | BOTTOM_RIGHT | no | 5 |

*As built (step 7)*: `ToolWindowArea` takes the center as its content (`Main.qml` puts a placeholder there until
`CenterArea`). A view (`ToolView`: `ToolWindowHeader` with its title, *Move to* and close, then the content in a
`KeptLoader`, which got `source` and `properties` for that) is built when it first opens; while it builds the window is
quiet (`Building`), so the first opening of a side doesn't grow, the later ones do. The sides and the rails move in whole
pixels. The window's minimum size leaves room for the rails, the center and the open sides
(`ToolWindowArea.minimumWidth`/`minimumHeight`), as the widget window's does. New tokens: `Theme.size.rail`, `toolHeader`, `toolMinimum`, `centerMinimum`.

The preview is the center and can't be closed. Logs stream only while `logs_dock` is open; screenshots only while
`live_device_dock` is visible.

Menus (port of `menus.py`, the editor's actions and `PlateLink`'s):

- File: `save`, `revert`, -, `deploy`, `deploy_purge`, -, `reload` (Ctrl+R), -, `quit`.
- Edit: `undo`, `redo`, -, `edit_mode` (Ctrl+E, checkable), `snap` (Ctrl+G, checkable), `reset_interactions`, -, `copy`,
  `paste`, `duplicate` (Ctrl+D), `remove` (Del).
- Page: `page.previous` (Alt+Left), `page.next` (Alt+Right), -, `plate.clear`.
- Plate: `plate.live` (checkable), `plate.restore`, -, `deploy`.
- View: `zoom.in`, `zoom.out`, `zoom.fit` (Ctrl+0, checkable), -, `tool.<name>` for the 7 views (Alt+1..7, in the order
  of the widget window's View menu), `rails`, -, `layout.reset`, -, Theme > `theme.dark` / `theme.light`.
- Help: `keys`.

PgUp, PgDn and the nudge arrows are the preview's `Keys`, not menu entries.

## 4. Where each responsibility of `MainWindow` goes

| `MainWindow` | New owner |
|---|---|
| config root, `ConfigManager`, devices, `load_plates` and its messages | `ConfigDirectory`, `Tabs.message` |
| `ConfigDraft`, sessions, part alone | `Drafts` |
| load generations, `_load_device`, `select_device` | `Tabs` (`tab_loading.py`) |
| `OwnWrites`, watcher, `_on_config_changed`, `reload_files`, background changes, `_affects`, reload policy | `ConfigDirectory` (watching) and `Tabs` (policy) |
| disk-change banner | `Tabs.diskChanges`, `CenterArea` |
| `load_error`, `last_operation` | `ConfigDirectory`, `Shell` |
| restore and remember tabs | `Tabs` with `app.ui_session` |
| `OperationStatus` | `app.status`, `StatusBar` |
| state file and preview.png | `window/state_file.py`, `app.preview.render_png` |
| title, sizes, geometry | `Shell`, `geometry.py` |
| docks, rails, *Restore default layout* | `ToolWindows` and its QML |
| the editor's toolbar | gone: menus as data, `TabsBar` |
| `_create_editor` wiring | `Tabs` connects each `EditorState` |
| `_create_link`, connection and live changes, `set_live_preview`, `_update_sending` | `Plates` |
| tab open/activate/show/close, ask about a part alone | `Tabs`; the parts read `tabs.active.loaded` on `activeChanged` themselves |
| device logs, live screens, device controls | part 5 (screen state through `Plates.screen`) |
| `_update_draft_actions` | `Shell.enabledMap` |
| theme switch | 1a's `Theme`; painted items listen to it |
| `closeEvent`, `quit_discarding_drafts`, signal handlers | `Shell.closeAllowed`, `shutdown`, the parts' `shutdown()`, `run_quick` |
| part tabs | `Tabs` |
| Properties dock follows edit mode | `Shell` |
| resync from the status bar | `StatusBar.connectionClicked` |
| restoring open text files, code sync | part 3 |
| exception hook | 1a's `errors.py` |

## 5. What each Phase 2 part gets

Each part owns `gui/quick/<part>/`, `gui/quick/qml/Ohcm/<Part>/` and `tests/gui/quick/<part>/`. No part edits
`gui/quick/shared/*`, `gui/quick/window/*`, `app.py`, the Window module or `menus.py`; a missing contract goes to the main
session. No part keeps its own copy of a session, the selection, a connection, a `PlateLink`, a watcher or the UI session.

1. **Preview** (`preview/`, `Ohcm.Preview`): reads `app.tabs`, `EditorState`, `app.plates.screen`, `app.status`,
   `app.dialogs`. Owns the painted items (port of `openhasp_widgets`), zoom and fit per tab, overlays (floating bars, page
   indicator, problems, part mode bar from `editor.partBar`, empty hint, messages), the widget picker, Edit and Interact modes
   (`RuntimeState`, `Indev`), its keys, `render_png`. `editable`: copy, paste, duplicate, remove; `edit(zoom_*)`.
2. **Properties and Page JSONL** (`properties/`, `Ohcm.Properties`): reads `editor.selected`, `selectionChanged`,
   `objectsChanged`, `editing`, `part_focus`, `validate_property`, `objects`, `edit_part`, `app.shell.reveal`,
   `page_objects`, `jsonl_dimmed_component`. Owns the inspector (port of `property_editor.py`, hover help, template completer,
   color and icon pickers) and the `page_jsonl_dock` view.
3. **Code editor** (`code/`, `Ohcm.Code`): reads `tabs.active.loaded`, `ActiveEditor`, `config.changedOnDisk`/`written`,
   `config.wrote`, `tabs.reload_files`, `tabs.edit_part`, `tabs.is_part_file`, `app.ui_session`, `app.dialogs`. Owns buffers,
   tabs, Source / Split / Rendered, folding (Spike 2), completion, search, markers, the code part of the state file.
4. **Files** (`files/`, `Ohcm.Files`): reads `tabs.active.loaded`, `editor.file_state`, `fileStateChanged`,
   `selectedComponentChanged`, `highlight_component`, `set_target_component`, `app.code.dirty_files`/`follow`,
   `tabs.reload_files`, `config.wrote`, `app.dialogs`, `app.shell.reveal`, `tabs.edit_part`. Owns the tree and legend,
   `FileActions`, the Save / Revert / Deploy buttons (`shell.trigger`).
5. **Devices, Live device, Logs** (`devices/`, `Ohcm.Devices`): reads `config.deviceNames`/`state`, `plates.rows`,
   `rowsChanged`, `setLive`, `screen`/`set_screen`, `screenChanged`, `connectionChanged`, `tabs.openDevice`, `close_device`,
   `activeChanged`, `tabClosed`, `deviceLoaded`, `toolWindows.viewOpened`/`viewVisible`, `draftActions.deployProblems`,
   `config.wrote`. Owns the devices list, device controls, `LiveScreens` (an image provider), `DeviceLogs`, `LogColors`, the
   deploy problems view.

## 6. Steps

Three PRs into `dev/qml`, steps 1-5 in order:

- **1b-i, backends without a window**: (1) §0; (2) `Dialogs` + `FakeDialogs`; (3) `EditorState` + `ObjectActions`, with the
  logic of `tests/gui/page_layout_editor/{editing,part_mode,files}_test.py` ported headless; (4) `PlateLink` + `Plates`, with
  `plates_test.py` and the live preview tests; (5) `ConfigDirectory`, `Drafts`, `Tabs`, with `device_tabs_test`,
  `part_tabs_test`, `disk_changes_test`.
- **1b-ii, the window**: (6) `menus.py`, `Shell`, `DraftActions` (`deploy_purge_test`, save and close of `main_window_test`);
  (7) `ToolWindows` and its QML from Spike 3 (`tool_window_rails_test`); (8) `Main`, `DialogHost`, `CenterArea`, `TabsBar`,
  banners, `CenterMessage`, `StatusBar`, `PartScope`.
- **1b-iii, the start and the stubs**: (9) `state_file.py`, `OHCM_GUI=quick` reaching `run_quick` with the async loop and
  `MainThreadGarbageCollector`, geometry; (10) part stubs, `follow.py`, docs.

About 4.9k lines of Python, 1.5k of QML, 3.3k of tests (ported).

## Risks

- Nested event loops in `Dialogs.ask`: a tab closed or a device reloaded during a question, `run_async` callbacks inside the
  loop, quitting with a dialog open. Check tabs and generations after each `ask`; count open dialogs for quit.
- `EditorState` lifetime: QML may bind to a closed tab's editor. Keep the spare editor; `deleteLater` only after
  `activeChanged`; QObject parents; garbage collected in the main thread.
- `EditorState` must not grow preview concerns (zoom, `RuntimeState`, overlays). Granular signals keep the preview from
  rebuilding on every draft change.
- Selection identity: after `session.load` the dicts are new; uids hold only within one load.
- Shortcuts against `TextField`/`TextEdit`: only undo/redo are filtered (`UndoKeys`); copy/paste only for the focused part's
  `editable`; the code editor has its own copy (Spike 2).
- Edit mode drives the Properties dock; closing the dock doesn't leave edit mode.
- `QSettings` keys for layout and geometry are shared with the widget window during the move (same model, accepted).
- Phase 2 conflicts are prevented only if 1b registers every backend, QML module, menu entry and view beforehand.
- Spike 3's to-dos (sizes read when a handle is let go, rails as `KeyedListModel`, `open_view`) belong to step 7. Floating
  windows are Phase 5. *As built* (after Phase 4a, branch `qt-quick/floating-tool-windows`): `ToolFloatingWindow`, see the
  Log of `docs/development/qt-quick-migration.md`.
