# Plan: the GUI in Qt Quick

Status: **Phase 4 (switch-over) done**: the window in Qt Quick (`gui/quick`) is the only one; `gui/qt`, its tests and
`OHCM_GUI` are gone. Phase 5 (cleanup, performance, polish) is next. This page is the plan and the log of the move to Qt
Quick, written to be picked up again in a new context window: read "Where we are" first, then the phase it names.

## Where we are

| Phase | State | PR |
|---|---|---|
| 0. Decide: baseline, spikes of the risks | done: go | #316 |
| 1. Foundation | done when 1b-ii/iii merge: 1a infrastructure, 1b tool windows and menus, 1b-i backends, 1b-ii/iii the shell, the window, the state file, the start and the part stubs | 1a: phase-1-infra, 1b: #319, 1b-i: #320, 1b-ii/iii: phase-1b-shell |
| 2. Parts, in parallel | done | one PR per part, see "Log" |
| 3. Integration | done: A, flows across the parts, one owner of shared state, the state file, the probe, the icon; B, the polish list | A: phase-3-flows |
| 4. Switch-over: delete `gui/qt` | done: 4a, every widget test mapped to a Quick test (the map, deleted in 4b); 4b, the Quick window the only one, `gui/qt` and the widget tests deleted, the plate items in `gui/plate` | 4a: #330, 4b: phase-4b-switch |
| 5. Cleanup, performance, polish | not started | |

Update this table, "Decisions" and "Log" with every PR of the move.

## Why

xtouch-daemon moved its GUI from Qt Widgets to Qt Quick (its PR #34, then #38 for the panels). Its window now moves:
values animate to their new one, rows grow in while the others slide along, pages fade through. It has one design system
(tokens, our own controls only), is keyboard-first, and it is quicker where it matters (a resize went from up to 290 ms a
step to 6 ms). Both tools are by the same author, use PyQt6 and QtAwesome, and should look and work alike.

What makes it possible here is what made it possible there: the logic is Qt-free already. `gui/domain` (11k lines, 71 files)
has the draft, undo, the file plans, the ports of LVGL's touch, the source editor's logic. It stays as it is. What is ported is
`gui/qt` (18.8k lines, 103 files) and its tests (18.8k lines in `tests/gui`).

## What we take from xtouch-daemon

Read these in `~/programming/PycharmProjects/xtouch-daemon` before Phase 1: `docs/development/design/qml.md` (the design record:
layers, files, rules, the tokens of `Theme`, the parts of the migration), `docs/development/qt-quick.md` (the rules for writing
QML: build only what shows, build over several frames, Python decides), `docs/development/design/motion.md`,
`docs/development/architecture/gui.md`, and its PR #34.

### Architecture

- **Three layers.** `gui/domain` decides (no Qt) -> `gui/quick` backends (a `QObject` per *part* of the window, not per widget)
  -> `gui/quick/qml` (shows and moves only). A decision in QML (what a row shows, whether a button is enabled, what a click does)
  belongs in a backend, where tests and coverage reach it.
- **One root, `App`**, the required property `app` of `Main.qml`, with a backend per part (`app.shell`, ...). Big parts delegate
  to helpers.
- **Three ways to expose state:** `pyqtProperty` with notify for single values; `KeyedListModel` for lists that change row by
  row (`show(rows)` with a stable key per row, so a delegate stays and animates); *complete* dicts for inspectors (every key
  always there, with an empty value, so QML needs no guards).
- **Dialogs in the window:** `Dialogs.ask()` shows an in-window dialog and waits in a nested event loop like
  `QMessageBox.exec`, so a flow stays one function; tests inject `FakeDialogs`. We have 99 uses of `QDialog`, `QMessageBox`,
  `QFileDialog` and `QInputDialog` to move to it (the native file dialog may stay: xtouch-daemon keeps a `QApplication` for it).
- **Menus are data** (text, keys, description, check state): the same data builds the menus, the `Shortcut`s of the
  application and a popover of the keys. Our `menus.py` creates the actions in code; it becomes such data.
- **Drawings are `QQuickPaintedItem`s** that run the same `QPainter` code: the plate objects (`pagelayout/openhasp_widgets`)
  port like xtouch-daemon's strips. Mouse, hover, wheel and keys arrive in the item's event methods. A model of items with QML
  delegates would animate better (a guess of xtouch-daemon), but the painted item is the low-risk port.
- **Zoom needs a new application** (Qt scales an application only at its start): `run_quick` loops, a `Session` carries the state.

### Rules (from xtouch-daemon's `design/qml.md`, they apply from the first QML file)

- Our controls only: `import QtQuick.Controls` gives the controls of our style, which take colors, sizes and motion from
  `Theme`. A control we need beyond Qt's goes into our controls module, so every part has the same one.
- Tokens only: no literal colors, sizes or durations (`Theme.colors.*`, `Theme.space.*`, `Theme.radius.*`, `Theme.fontSize.*`).
- Everything moves, through two durations: `Theme.fade` (150 ms) and `Theme.resize` (200 ms, ease-out). Off in tests.
- `Reveal` instead of `visible` for what comes and goes; lists change row by row.
- No popup windows: popups, menus, the list of a combo box and tooltips are items of the window (`Popup.Item`). A popup
  window grabs the keyboard and mouse (on X11 the whole display).
- Keyboard first: everything clickable is reachable with Tab and pressed with Space or Enter; a popover takes the focus and
  gives it back to its button.
- The wheel never changes a value under the mouse unless the control has the focus.
- An `objectName` on everything a test needs.
- Build only what shows (`Reveal`, `KeptLoader`, `Loader` with `active` on first need); a hidden page leaves the tree of
  items; big pages build over several frames with a `Skeleton` that appears only after 100 ms. Rich text only where needed.
- Patterns Markus liked: a page switch drops the old page at once and fades the new one in; nothing grows while a page builds;
  list left, inspector right with a handle that remembers its share; status as pills with popovers (a second click closes);
  empty states say why. He notices half pixels, cut chips, double animations and things said twice; ask him about taste
  beyond that.

### What xtouch-daemon would do differently, and we do

- Write the QML rules (above, and `qt-quick.md`) *before* the parallel work. Every agent there built eager items, and a later
  step had to fix all of them.
- Name the owner of shared state in the foundation, so parallel agents don't each grow a copy. Here: the plate connections and
  Live preview (`PlateConnections`, `PlateLink`), the `ConfigDraft` and sessions, the config watcher, the async bridge.
- Tests fail on QML warnings from day one (a binding to `undefined` is only a warning, and the item shows nothing).
- Measure a baseline before starting (below).

## Baseline (Qt Widgets, 2026-12-05)

`tests/gui/probe_widgets.py` (deleted in 4b), offscreen, the second of two runs. Start from `openhasp-config-manager gui`, on the desktop,
process start to the first paint of the window (`gui.splash` logs it).

| Measure | Test config | Copy of a real config (5 pages) |
|---|---|---|
| Start, warm | 0.62 s | |
| Start, caches dropped (ZFS ARC probably only partly) | 0.89 s | |
| Main window built (modules loaded) | 95 ms | 136 ms |
| Device loaded | 74 ms | 2.0 s |
| Page switch, mean / max | 4.3 / 5.2 ms | 21 / 41 ms |
| Resize step, mean / max | 8.3 / 19 ms | 15 / 18 ms |
| Max RSS | 141 MB | 151 MB |

## Risks, and the spikes that decide them

The code of the spikes was deleted in Phase 4b: what they found is below, the code is in the history of git (`spikes/` at
commit `92e6296`, the last of `dev/qml` before 4b).

| Risk | Spike | Result |
|---|---|---|
| The code editor (`QPlainTextEdit`: highlighting, folding, gutter, completion, hover, search) has no counterpart in QML | 1, 2 | works, see below |
| Folding | 2 | works as a projection, see below |
| Docking: 8 views on IntelliJ-like rails (`QDockWidget`); QML has no docks | 3 | feasible, see below |
| The preview (`QGraphicsScene`, drag, resize, select, Interact mode) | | low: `QQuickPaintedItem`s with the same painting, as xtouch-daemon's strips |
| The asyncio thread bridged to Qt (`run_async`) | | low: backends are `QObject`s like the widgets |

### Spike 1: the code editor in Qt Quick (`spikes/qml_code_editor/`, deleted in 4b)

A `TextEdit` in a `Flickable`, with our `SourceHighlighter` on its `textDocument`, a file of 5,000 lines, offscreen, software
renderer (`spike.py`, `load_split.py`).

| Check | Qt Quick | Widgets today |
|---|---|---|
| `SourceHighlighter` (a `QSyntaxHighlighter`) on the document of a `TextEdit` | works, the same colors | |
| Loading 5,000 lines with highlighting | 0.21 s if the highlighter is attached *before* the text; 2.7 s after | 15 ms (lays out lazily) |
| Typing in the middle, per keystroke until drawn, mean / p95 / max | 3.5 / 3.9 / 7.2 ms | 1.0 / 1.2 / 2.8 ms |
| Gutter of line numbers from `documentLayout().blockBoundingRect` | works, 20 ms for a screen | |
| `positionToRectangle` and `positionAt` (completion popup, hover) | work, round trip exact | |
| Folding with `QTextBlock.setVisible(False)` | **fails**: the layout drops the lines, but `TextEdit` still draws them, over each other (`folded.png`, `gutter.png`) | works |

So: an editor in QML is feasible. Rules from it: attach the highlighter before setting the text, and make a full rehighlight
(a theme switch) load the text again instead of `rehighlight()`. Typing is about 3x slower than now but well within a frame.
Folding can't use hidden blocks.

### Spike 2: folding as a projection (`spikes/qml_code_editor/folding/`, deleted in 4b): works

The `TextEdit` shows a projection of the file: each folded range is replaced by a placeholder (`{ … }`, the first line kept).
`projection.py` (Qt-free, about 350 lines, 23 tests in `projection_test.py`, one randomized over 200 texts with folds, edits,
undo and redo) maps positions between the shown text and the file and turns edits of the view into edits of the file. Undo is
ours, on the file text; the document's own undo is off. `demo.py` is the editor, `measure.py` drives it offscreen.

The API: `FoldedText(text)` with `view_text()`, `to_view(file_pos, bias)` / `to_file(view_pos, bias)` and their ranges (a
selection across a placeholder covers the whole fold), `file_line` / `view_line`, `fold()`, `fold_all()`, `unfold()`,
`unfold_all()` (they return `Change`s to apply to the view), `edit_view(pos, removed, added)` (what `contentsChange`
reports; a refused edit returns a corrective `Change` and opens the fold), `edit_file(...)` (undo, outside changes), `undo()`,
`redo()`, `break_merge()` (typing in a row is one step).

Works: highlighting and the gutter (file line numbers, fold markers ▸ / ▾, a click folds); the top line and the cursor stay
where they were when folding; the cursor skips over a placeholder; a backspace after one opens the fold and leaves the file
alone; deleting a selection over one removes the folded text, and undo brings it back; undo and redo keep the folds.

| Measure (5,000 lines, 500 objects, until drawn) | Spike run (machine under some load) | Rerun (load average 4.5) |
|---|---|---|
| Load with highlighting, first frame | 350 ms | 341 ms |
| Fold / unfold one object (replace its range with a `QTextCursor`) | 12 / 12 ms | 12 / 12 ms |
| The same by setting the whole text | 240 / 240 ms | 240 / 242 ms |
| Fold all / unfold all | 80 / 265 ms | 150 / 620-940 ms |
| Keystroke next to a fold, mean / p95 / max | 6.0 / 8.8 / 16 ms | 10.2 / 14.9 / 35 ms |
| Undo / redo of a word | 8 / 8 ms | 21 / 18 ms |

Where a keystroke goes beyond Spike 1's 3.5 ms: `TextStructure.update` (about 1.3 ms per changed character: it splits the
whole text, the same as the open item in TODO.md), the projection's linear scan of its folds (0.5 ms with 500 folds; bisect
if needed), the gutter (0.6 ms). Files of the config are a few hundred lines, so this is ample there.

The rule for the editor: all logic works on the file text (`SourceBuffer`); the widget shows the view, and every hand-off
converts. Issues and links: file ranges to `to_view_range` (a jump into a fold unfolds first); hover and completion:
`positionAt`, `to_file`, the domain, `to_view` for the popup; search and rename run on the file and apply through
`edit_file` (a hit in a fold opens it); the object at the cursor: `to_file(cursor)`; the gutter: `file_line` per block, the
fold markers from `TextStructure`. Copy and cut must be ours (the view would copy the `…`).

Open:

- **A render bug of `TextEdit` (Qt 6.12)**: after a large change that also moves the viewport (fold all, far down the file),
  it draws no text until the viewport moves. Workaround: move it by 1 px and back after the first frame, one empty frame.
  Single folds don't show it. Check against a newer Qt, report it (QTBUG) if it stays.
- Folds that no longer match an object after an edit (the `{` deleted) must be dropped: compare with
  `TextStructure.foldable()`.
- A click on a placeholder should unfold it (IntelliJ). Folding is no undo step (as in IntelliJ).
- The highlighter sees the view text, so `vars` hidden in a fold can't color the first line of an `!include`.
- Not tested: input methods (preedit), dragging text, the threaded render loop on a display. A refused edit is corrected one
  turn of the event loop later (changing the document inside its own `contentsChange` is unsafe).

### Spike 3: tool windows (`spikes/qml_tool_windows/`, deleted in 4b): feasible

Three rails with two groups each, six places around the center, six panels built once (each with a counter and a text field
to prove that its state survives a move), driven offscreen by `driver.py` (all checks pass, no QML warnings), screenshots in
`shots/`. The model is `ToolWindowLayout` from `gui/domain/tool_window_rails.py`, unchanged, through a small backend.

What works: open and close by button (the button's checked state is the model's), one open view per place, the two places of a
side splitting it; dragging a button to another group or rail, with a `grabToImage` picture following the mouse, a mark for
the insertion point and the target place highlighted (the drop is the model's `drop_target`); *Move to* in a context menu
(`Popup.Item`, with a submenu); handles whose sizes go back to the model and into `QSettings`; sides that open and close in
200 ms (ease-out); Space and the Menu key / Shift+F10 on a button. A panel moved from the left to the right rail kept its state.

| Measure (offscreen, dummy panels, until drawn) | Mean | Max |
|---|---|---|
| Move a view to another side | 1.5 ms | 2.2 ms |
| Open or close a view | 0.7 ms | 1.4 ms |
| Resize step | 0.6 ms | 2.1 ms |
| A frame of the open/close animation | 1.3 ms | 2.7 ms |

From xtouch-daemon: panels built once, parked in an invisible item and reparented into hosts that stay in the splits (a
`SplitView` doesn't follow items reparented in and out); an animated `extent` that sets `SplitView.preferredWidth` in a handler
(the split overwrites a binding when its handle is dragged); the drag picture. Different: one host per place (6), not per
panel and side; the drag starts on a rail button, not a panel header.

To do in the real thing (about 500-700 lines of QML and a 150-line backend, plus fitting the real views in):

- The model: an `open_view()` that closes the other view of the place (the widgets do it through `others_open` today);
  `DEFAULT_SIZES` into the domain module; a floating state (a view in a window of its own, xtouch-daemon's `PanelWindow`);
  "compact" views; whether a place has a remembered size should be explicit.
- Sizes: a host gets its side's new size only at the next polish, so read the sizes from the side when a handle is let go.
- Lists of rails and panels as `KeyedListModel`s: a replaced model builds the panels again and loses the focus.
- Not done: a floating window, dragging onto a place in the window (as IntelliJ allows), animated drops, Tab order across the
  rails. Tests: `QTest` mouse events, not hand-made `QMouseEvent`s (those started the `DragHandler` on a plain click).

## Contracts for Phase 2

What a part of Phase 2 builds on. The design is `docs/development/qt-quick-phase-1b.md` (§2 and §5, with its "As built" notes); this
is what is there now.

- **Where a part lives.** Its backend is a `PartBackend` (`gui/quick/part.py`) in its own package, already made as a
  stub and registered in `App`: `app.preview` (`preview/backend.py`), `app.properties` (`properties/`), `app.code`
  (`code/`), `app.files` (`files/`), `app.devices`, `app.liveDevice`, `app.logs` (`devices/`). Its QML is in its own
  module, already in a `qmldir`: `Ohcm.Preview`, `Ohcm.Properties`, `Ohcm.Code`, `Ohcm.Files`, `Ohcm.Devices`. Replace the
  placeholder files (`PartPlaceholder`) and fill in the stubs; keep their names and signatures (the shell, the state
  file and the tests call them). A part edits nothing in `gui/quick/shared/`, `gui/quick/window/`, `app.py`, `menus.py`
  or `Ohcm.Window`; a contract that is missing goes to the main session.
- **Its views.** A part shows its views in its constructor: `app.toolWindows.provide(view, qml_file(module, name))`; the
  preview is the center, `app.toolWindows.provide_center(url)`. The root of a view has `required property QtObject app`
  and is a `PartScope { app: ...; part: "<name>" }` (`Ohcm.Window`), which tells the shell when it gets the focus. Buttons
  in the header of a view: `app.toolWindows.provide_actions(view, [HeaderAction(command_id, icon, tip)])`, whose commands
  the part registers with `app.commands.add(id, run, enabled=, checked=, keys=)` (`keys` for a command without a menu
  entry). `viewOpened`/`viewVisible` say when it shows (logs stream and screenshots run only then). `enabled` and
  `checked` are asked again after each `trigger` and on `app.commands.refresh()`: a part ties them to its own signals
  with `app.commands.refresh_on(signal)`.
- **The Edit menu.** A part lists in `editable` (`set_editable([...])`) the actions of `EDIT_ACTIONS` it does now and does
  them in `edit(action)`; the shell asks only the part with the focus. Undo and Redo go to `app.tabs.editor` when the part
  doesn't list them (and with `UndoKeys` also from a text field). The preview stub already routes copy, paste, duplicate,
  remove to `editor.objects` and `zoom_in`/`zoom_out`/`zoom_fit` to its `fits` (*View > Zoom*); the real preview keeps
  that.
- **Keys.** The keys of the menus and of `keys=` are application shortcuts: they act wherever the focus is, before the
  item with the focus sees the key, and not while a question of the window waits. A view that uses such a key itself
  (Ctrl+S of the code editor saves its file, Delete in a list) takes it with `Keys.onShortcutOverride: event => event.accepted = ...` (as
  `TabsBar` does for Delete); text fields take theirs already, except Undo and Redo (`UndoKeys`).
- **Parts per device** (logs, screenshots): a device is open while it has a tab. Follow `app.tabs.tabOpened`/
  `tabClosed` (tab ids) and `app.tabs.of_device(name)`, `app.tabs.deviceLoaded(name, loaded)` (its `Device`), and
  `app.plates.names`, `connectionChanged(name, status)`, `screenChanged`.
- **The active tab.** QML binds to `app.tabs.editor` (an `EditorState`, never null). Python follows it with
  `ActiveEditor(app.tabs, [(signal, slot)])` (`shared/follow.py`). The selection is `editor.selected` (the draft's dicts; QML:
  `editor.selection`, uids), changed
  through `editor.select(objects)`; edits through `editor.editing` or `editor.objects`; page through
  `editor.go_to_page`.
- **Shared state.** `app.config` (devices, `changedOnDisk`, `written`, `wrote(path, text)` after every write),
  `app.drafts`, `app.tabs` (`openDevice`, `close_device`, `edit_part`, `reload_files`, `is_part_file`), `app.plates`
  (`rows`, `screen`/`set_screen`, `setLive`, connections). Ask through `app.asker` (a `FakeDialogs` in tests) and check the
  tab again after the answer. Report through `app.status` (`OperationStatus`, the status bar shows it).
- **Save, Revert, Deploy**: `app.draftActions` (`save()`, `revert()`, `deploy(purge)`, or `app.commands.trigger("save")`
  from a button); the problems of a failed deployment are `draftActions.deployProblems` (a `KeyedListModel`) for the
  devices part to show. `app.draftActions` is made before the parts, so a part can connect to it in its constructor.
- **What the shell calls on a part.** `app.shell.reveal(path, line)` opens the Code view and calls `app.code.reveal`
  (a part that opens a file there, like the Files tree, calls it with line 1).
  Closing asks `app.code.dirty_files()`. The state file takes `app.code.state()` (the `editor` section, on
  `app.code.stateChanged`) and `app.preview.render_png(editor)` (`preview.png` and `preview/<device>/current.png`, None
  until the preview paints). Every part's `shutdown()` runs once when the window closes, before the shared backends stop.
- **Tests** of a part go into `tests/gui/quick/<part>/`: `make_app(cfg_root)` for backends without a window, `make_ui()`
  for the QML (it fails on any QML warning); `FakeDialogs` answers. `state_file=False` is the default there; a test of the
  state file passes `state_file=True` with a copy of the config.

## Phases

Each phase is one or more PRs into the branch `dev/qml`, which merges into `main` at the switch-over (Phase 4). Until Phase 4b
the widget window was the default, and `OHCM_GUI=quick` started the new one.

### Phase 1: foundation (main session, not in parallel)

Split in two: **1a, the infrastructure** (done): `gui/domain/tokens.py`, `gui/quick/` (`engine.py`, `app.py`, `theme.py`,
`icons.py`, `models.py`, `building.py`, `errors.py`, `qtlog.py`), the QML modules `Ohcm` (the singletons `Theme` and
`Building`), `OhcmStyle`, `Ohcm.Controls` and `Ohcm.Window` (`Main.qml`, a placeholder), the start with `OHCM_GUI=quick`
and the test harness of `tests/gui/quick/`. **1b, the window** (done): the shell with its rails, menus as data, the status
bar, `Dialogs`, the owners of shared state and the contracts below; its design is `docs/development/qt-quick-phase-1b.md`.

What 1a left for 1b to know:

- `App` (`gui/quick/app.py`) has `deps` (`Dependencies`), `configDir` and, since 1b-i, the owners of shared state:
  `config`, `tabs`, `plates`, `dialogs`, `status` (and `drafts`, `ui_session`, `asker` for Python), next to `commands` and
  `toolWindows`. There is no `parts`
  map anymore: the shell and the backends of the parts are properties of `App` (1b-ii/iii).
- `run_quick(qapp, deps, shown)` runs in the `QApplication` of `cli/gui.py`, which also starts the asyncio loop and
  `MainThreadGarbageCollector` for both windows. Since 1b-i both live in `gui/qtcore` (`async_bridge.py`,
  `garbage_collection.py`, only `QtCore`), with the other modules both windows share. Zoom needs `run_quick` to own the
  application (loop), as in xtouch-daemon.
- The style is chosen with `QT_QUICK_CONTROLS_STYLE` (set in `make_engine`), not `QQuickStyle`: PyQt6 6.12.0 has no
  `QtQuickControls2` (6.12.1 has).
- `errors.install()` logs an exception of a slot instead of ending the program; the shell should `errors.listen()` and
  show it in the status bar (the widget window's `install_exception_hook` does that). `qtlog.install()` sends Qt's
  messages to the logger `openhasp_config_manager.qt`.
- `Theme.setMode` keeps the theme under the same QSettings key as the widget window (`theme`). The colors of the widget
  window that only the preview and the log need are tokens too: `canvas`, `selection`, `log_verbose`, `log_debug`,
  `log_received`. Our accent for controls is blue (as xtouch-daemon); the pink of the widget window's preview is
  `selection`.
- Copied from xtouch-daemon but not in its list above: `Banner`, `BannerReveal`, `SectionHeader`, `ActionMenu`, `Swatch`,
  `Dip`, `IconButton`, `TitleDetail` (`MenuItem` and `ActionMenu` use it). Left out: `RichFadeText`, `Details*`,
  `HelpText`, `EntryButtons`, `RemoveButton`, `ActionChoice`. `Chip` takes a `hue` (no entities here); `ToolTip` shows
  `Theme.tip(text)` (escaped, `` `code` ``, line breaks).
- Not done yet: the probe for the baseline numbers (`probe_widgets.py`'s counterpart), an icon of the window.

The plan of the phase:

- `gui/quick/`: `engine.py`, `app.py` (`App`, `Dependencies`, `run_quick`), `theme.py` with the numbers in
  `gui/domain/tokens.py` (the colors of our dark and light theme, WCAG AA checked by a test), `icons.py` (QtAwesome as an
  image provider), `models.py` (`KeyedListModel`), `errors.py` (an exception in a slot is logged, not a crash), `qtlog.py`
  (Qt's messages to the log).
- QML modules, copied from xtouch-daemon and renamed (same author and license): the style (`Button`, `TextField`, `ComboBox`,
  `Menu`, `Popup`, `ScrollBar`, `SpinBox`, `Switch`, `ToolTip`, ...) and the generic controls (`Reveal`, `KeptLoader`,
  `Skeleton`, `Popover`, the motion parts, `AnimatedList`, `SmoothScroll`, `PaneSplit`, `Pill`, `Chip`, `Card`, `Segmented`,
  `Icon`, `Dot`, `Divider`, `HoverTip`, `SurfaceFill`), with `Building` (they depend on it). Not: `RichFadeText`,
  `TitleDetail`, the `Details*` and `HelpText`, which follow xtouch-daemon's backends.
- The window: tool window rails with empty places, the preview area, menus as data, the status bar, `Dialogs`.
- The owners of shared state, as backends the parts only read and call: the config directory and devices, `ConfigDraft` and
  the sessions, the tabs, the plate connections and `PlateLink`, the config watcher, the state file.
- The contracts the parts meet at: the active tab and its editor, the selection of objects, `reveal(path, line)` (show a file
  and line), the Edit menu asking the part with the focus (`editable`, `edit(action)`).
- The start: the splash screen ends on `frameSwapped` of the window (queued), and the QML cache goes to
  `$XDG_RUNTIME_DIR/openhasp-config-manager/qmlcache` unless `QML_DISK_CACHE_PATH` is set (xtouch-daemon: 12 s to 1 s on ZFS).
  Packaging: Qt Quick is in the PyQt6 wheels; a distro package needs `qt6-declarative`.
- Tests: `tests/gui/quick/` with `Ui` (find by `objectName`, `click` that lays out and scrolls into view, `key`, `type`,
  `settle`, `wait_until`, `grab`), autouse `software`, `isolated`, `no_motion`, `no_popups`, `python_errors`, and
  `make_ui(**deps)` that fails a test on any QML warning. A probe like `probe_widgets.py` for the same numbers.
- AGENTS.md gets the rules of this page that apply to every QML change.

### Phase 2: parts, in parallel (one agent per part, in a worktree, each in its own files)

1. The preview: the plate objects as `QQuickPaintedItem`s, zoom, overlays (floating bar, page indicator, part mode bar,
   messages), Edit mode (select, drag, resize, nudge, templates never replaced implicitly), Interact mode (`Indev`).
2. The properties: the inspector of the selected objects, by the object's type, with hover help.
3. The code editor: tabs, Source / Split / Rendered, highlighting, gutter, folding (Spike 2), completion, hover, search, links.
4. The files: the tree with its legend, the file operations, Save / Revert / Deploy.
5. The devices: the list with the plates, the Live device panel with screenshots, the logs.
6. Tool windows (Spike 3), if not in the foundation.

### Phase 3: integration (main session)

Join the parts at the contracts, and check that shared state has one owner (xtouch-daemon's parallel agents each grew their
own copy of the live plumbing).

### Phase 4: switch-over

The window in Qt Quick becomes the only one; `gui/qt` and its tests go in the same PR. The tests are ported part by part as the
same behavior checked through the new window, and backends are tested without a window where they can be. Don't keep both
GUIs alive. Update README, AGENTS.md, the screenshots, the state file's README.

Done in two steps: 4a mapped every widget test to a Quick test (`docs/qt-quick-test-map.md`, deleted in 4b as it said), 4b
made the switch (see "Log").

### Phase 5: cleanup, performance, polish

The probe against the baseline; `KeptLoader` and asynchronous building where a page is slow; one rule for focus, disabled
states, fields and popups in the style; Markus looks at it.

## Decisions

- 2026-12-05: move to Qt Quick (Markus: "pretty positive", after xtouch-daemon); all three spikes hold, so: go.
- 2026-12-05: folding is a projection of the file with our own undo (Spike 2), not hidden blocks.
- 2026-12-05: the tool windows keep `ToolWindowLayout` as their model (Spike 3).
- 2026-12-05: big bang on `dev/qml` with parallel parts, as xtouch-daemon did, but over several sessions; no long life of two GUIs.
- 2026-12-05: the QML modules are `Ohcm` (`Theme`, `Building`), `OhcmStyle`, `Ohcm.Controls` and `Ohcm.Window`; the
  palettes are the widget window's (One Dark, GitHub light) in xtouch-daemon's structure of tokens.

## Log

- 2026-12-05: the plan, the baseline (`tests/gui/probe_widgets.py`), Spike 1 (`spikes/qml_code_editor/`).
- 2026-12-05: Spike 3, tool windows: feasible (`spikes/qml_tool_windows/`).
- 2026-12-05: Spike 2, folding as a projection: works (`spikes/qml_code_editor/folding/`). Phase 0 done.
- 2026-12-05: Phase 1a, the infrastructure: tokens, engine, theme, icons, `KeyedListModel`, the style and the controls
  from xtouch-daemon, `OHCM_GUI=quick` with a placeholder window, `tests/gui/quick/` (branch `qt-quick/phase-1-infra`).
- 2026-12-05: review of 1a: the controls on whole pixels (copied from xtouch-daemon, they placed what followed a text at
  fractions), `no_popups` checks every window as it shows, `python_errors`, no QML cache of the tests in `~/.cache`.
- 2026-12-05: Phase 1b, step 7 (with the generic part of step 6): the tool windows and the menus as data (branch
  `qt-quick/phase-1b-tool-windows`). `ToolWindows` (`gui/quick/window/tool_windows.py`, `app.toolWindows`) with a `Place`
  per slot (its buttons a `KeyedListModel`) and the views as a `KeyedListModel`; the QML of Spike 3 split into
  `ToolWindowArea`, `Rail`, `RailButton`, `ToolSide`, `ToolHost`, `ToolHandle`, `ToolView`, `ToolWindowHeader`; a part
  shows its view with `toolWindows.provide(name, url)`. The menus are data (`window/menus.py`) and `Commands`
  (`window/commands.py`, `app.commands`) runs their entries; `AppMenuBar`/`AppMenu` and the shortcuts of `Main` are built
  from it, with the View menu's tool windows (Alt+1..7), *Tool window bars* and *Restore default layout*.
  `LAYOUT_KEY`, `SHOW_RAILS_KEY` and `DEFAULT_SIZES` moved to the domain module, which got `open_view`, `has_size`, `size`.
- 2026-12-05: Phase 1b-i, the backends without a window (branch `qt-quick/phase-1b-backends`): the modules both windows
  share to `gui/qtcore`, `DeviceRow` and the pages data to `gui/domain`, `Dialogs` (questions in a nested event loop) with
  `FakeDialogs`, `EditorState`, `ObjectActions`, `PlateLink`, `Plates`, `ConfigDirectory`, `Drafts`, `Tabs`, `ActiveEditor`,
  wired into `App`, with the tests of editing, part mode, files, Live preview, plates, tabs and disk changes ported
  headless (`tests/gui/quick/shared/`). They duplicate logic of the widget classes until Phase 4 deletes those.
- 2026-12-06: Phase 1b-ii/iii, the shell and the window (branch `qt-quick/phase-1b-shell`): `Shell` (all menus with the
  keys of the widget window, focus of the parts for the Edit menu, `UndoKeys`, closing, `reveal`, the window's size,
  errors to the status bar, a popover of the keys), `DraftActions` (Save, Revert, Deploy with their questions, the
  problems of a failed deployment), `StatusBar`, the state file (`window/state_file.py`, same format), the QML of the
  window (`DialogHost`, `CenterArea`, `TabsBar`, `CenterMessage`, `StatusBar`, `PartScope`, `KeysPopover`), buttons in the
  header of a view through data, the part stubs with their placeholder modules, and the start: `OHCM_GUI=quick` runs
  the whole window, SIGINT and SIGTERM close it discarding drafts. Phase 1 is done with it.
- 2026-12-06: Phase 2, part 5, the devices (branch `qt-quick/part-devices`): the Devices view (a row per device with
  the connection as a pill, the page, problems and a Live preview button; click opens, a context menu of the data of
  `devices.menu`), the problems of a failed deployment as a card below it (the view opens for them; a location opens
  the file through `shell.reveal`), the Live device view (the controls of the plate, the screenshots of a
  `ScreenshotScheduler` per open device as a `ScreenImage`, a `QQuickPaintedItem` registered as `OhcmDevicesNative`),
  and the Logs view (a log per open device as `LogLines`, a list model that appends and drops the oldest, plain `Text`
  per part of a line; streams only while the view is open; filter, Follow, Clear, enabling the colors). New in
  `gui/domain`: `live_screen.interval_label`, `log_history.link_label`. `app.draftActions` is made before the parts,
  so the Devices part follows `deployProblemsChanged` from the start.
- 2026-12-06: Phase 2, part 4, the Files view (branch `qt-quick/part-files`): `FilesBackend` (`gui/quick/files/backend.py`)
  with the tree as rows of a `KeyedListModel` (a row per file or folder that shows, keyed by its path; folders open and
  close row by row), what each row says decided Qt-free in `gui/domain/files_view.py` (`FileTree`, the context menu, the
  legend, `blocked_reason`), `FileActions` (`files/file_actions.py`, questions through `app.asker`, the plan made again
  after each answer), and the QML `FilesView`, `FileRow`, `FilesLegend` (`Ohcm.Files`): the legend and *Show all files*
  as buttons in the header (`files.legend`, `files.show_all`), a context menu with the reason under each entry that is
  off, keys (arrows, Enter, F2, Delete, Menu/Shift+F10, type-ahead), Save / Revert / Deploy below the tree through
  `app.commands`. A file operation refuses if it touches a file of any draft with unsaved changes (every device and
  the parts on their own, not only the active tab as in the widget window), and stops if the active tab changed while
  it asked. Not ported: drag and drop (the widget tree has none either, TODO.md).
- 2026-12-06: Phase 2, part 2, the properties inspector and the Page JSONL (branch `qt-quick/part-properties`):
  `Inspector` (`gui/quick/properties/inspector.py`, its Qt-free helpers in `gui/domain/inspector.py`) with the fields of
  every kind, validation, templates with suggestions, included objects (read-only, *Edit the part*, the `vars`/`for` of
  the `!include`), part mode, *Use pixels for x/y*, Remove/Duplicate, typing as one undo step per object, a color picker,
  an icon picker and a help card on the names (Shift+F1 in a field); `PageJsonl` with its copy action. Differences to
  the widgets: the color picker has a hue bar instead of a ring (with the channels A, R, G, B and the text, all by
  keyboard); the pickers are made when they first open. The syntax colors of the Page JSONL are copied from the widget
  highlighter until they are tokens (the code editor part needs the same: to be solved in the integration).
- 2026-12-06: Phase 2, part 1, the preview (branch `qt-quick/part-preview`): `PlateObjects` (the plate items without a
  view, shared with the widget preview), `PlateCanvas` (a `QQuickPaintedItem`) painting the scene of a `PlateHost`, a
  `PlateView` per tab (zoom, fit, touches, drag, rubber band, snapping, nudging, messages), the bars, the part bar, the
  widget picker, the problems panel and `render_png` in QML/Python; `gui/domain/preview_zoom.py`. The `preview` command
  stays on the widget renderer until Phase 4. `tests/gui/quick/preview/probe_preview.py`: page switch 4.0/5.0 ms,
  resize 4.2/10.7 ms (test config); 12.4/20.9 ms and 6.1/10.9 ms (copy of a real config, 5 pages).
- 2026-12-06: Phase 2, part 3, the code editor (branch `qt-quick/part-code`): `gui/quick/code/` (`CodeBackend`, a
  `FileEditor` per open file, `CodeSync` the port of `SourceEditorSync`, `views.py`) and `Ohcm.Code` (`CodeView` with
  Source / Split / Rendered, `SourcePane`, `FileTabs`, `FindBar`, `FileEditorView`, `RenderedPane`, `CompletionList`,
  `HoverCard`, `HelpCard`, `UsagesPopover`). Folding is Spike 2's projection; edits, search, completion, the card of the
  hover and folding are Qt-free in `gui/domain/source/` (`text_edits.py`, `search.py`, `completion_session.py`,
  `hover.py`, `folding.py`); Python works out the gutter and the marks from the layout of the document, QML draws them.
  `SourceHighlighter` moved to `gui/qtcore/highlighter.py`. Found on the way: the text must go into a `TextEdit` through
  its `text` property (after `QTextDocument.setPlainText` it makes the nodes of the whole text at every change, 30 ms a
  keystroke for 5,000 lines instead of 2), and a `TextEdit` without wrapping must not take its `implicitWidth`.
  5,000 lines (`tests/gui/quick/code/measure.py`): load 390 ms (600 ms while the check for problems ran in its thread
  during the load: the GIL slowed every call of QML into Python; it now starts after the first frame of the text), fold /
  unfold 8.5 / 8.4 ms, fold all 65-70 ms, unfold all 230-240 ms, keystroke 9.8 / 13.1 / 15.4 ms (mean / p95 / max), undo /
  redo 6-8 / 6-8 ms. In the review: the color picker moved to `Ohcm.Controls` and opens on Ctrl+click on a color in the
  text too (and from the context menu), and the Page JSONL takes its colors from `syntax_color` of the highlighter.
- 2026-12-06: Phase 3, part B, the polish list (branch `qt-quick/phase-3-polish`). Tokens: `Theme.codeFont` (Roboto Mono
  if installed, else the fixed font of the system), `borderWidth` and the sizes the style had as literals, a maximum
  width of the ToolTip. Popovers (`content: Component`), the ActionMenu, the suggestions of `TemplateField`, the context
  menu of the text, `CompletionList`, `HoverCard` and `UsagesPopover` are built when they first open, and kept
  (`tests/gui/quick/code/probe_building.py`): opening a code tab makes 180 objects in about 19 ms instead of 571 in
  26-30 ms, selecting a button (the properties) 143 in 5 ms instead of 207 in 6.3 ms; opening a device is unchanged
  (210 objects, 47 ms). One `HelpCard` in `Ohcm.Controls` (the properties show it in `HelpPopup`), and
  `SelectableText` for texts to copy (the problems of a deployment, the help cards). Keyboard: `PageSegments` and the
  Live preview button of a device row take the focus, Shift+F1 is in the Keys popover, PageUp/PageDown in the Files
  tree, and the Tab order goes left rail, left views, center, bottom views, right views, right rail, bottom rail. Number
  fields apply as they are typed (one undo step per field, Esc goes back to the number before). The preview snaps only
  with one object selected, and a floating bar counts as not over the plate. Files: the eye of *Show all files*
  switches, rename selects the stem, the chevron of a row takes the right click and toggles once on a double click.
  Banners grow without the margins jumping. The code editor: the completion follows deletions, Shift+Tab with the list
  open doesn't indent, the gutter row folds, the usages are grouped by file and in the syntax colors (the markup shared
  with the widget window in `gui/qtcore/usage_markup.py`), `CodeSync` checks the page editor shows the draft, the mouse
  buttons back/forward work over the whole view, and the selection can be dragged to move it.
- 2026-12-06: Phase 3, part A (branch `qt-quick/phase-3-flows`): flows of the whole window in `tests/gui/quick/flows/`
  (real input through `Ui` on a copy of the test config with two devices and a part: tabs, selection, edits with undo/redo
  from every part, drag, the picker into the target file, save/revert/deploy, deploy problems that open the code, changes on
  disk, parts, a rename in Files, Live preview with the fake broker, keys and focus, close and quit, restart). Fixed on the
  way: the status bar drew an error of several lines over the page, device and connection (now one line, the whole text in a
  tooltip); the watcher still ran while the last state file was written at quit (a watchdog error in 1 of 20 starts and
  quits; 20 of 20 clean now); the `devices` of the state file were in directory order (sorted now, in both windows); the
  Files tree lost the file of the tab after a tab switch; the window had no icon (`gui/icon.svg`, a copy of
  `docs/images/icon.svg`, for both windows). Shared state has one owner each (drafts, tabs with the selection, plates with
  the connections and `PlateLink`, the watcher, the ui session, the open files). `state_file_parity_test.py` runs both
  windows through the same steps: `gui-state.json` is the same apart from pid, times and the config directory,
  `preview.png` the same, `current.png` differs in 2 pixels where the selection frame crosses a text (Quick draws the frame
  over it). `tests/gui/quick/probe_quick.py` against `probe_widgets.py`, offscreen, the second run (Quick's "window built"
  compiles the QML: the tests turn its cache off):

  | Measure | Widgets, test config | Quick, test config | Widgets, real config (5 pages) | Quick, real config |
  |---|---|---|---|---|
  | Window built | 99 ms | 234 ms | 160 ms | 294 ms |
  | Device loaded | 73 ms | 74 ms | 2.0 s | 1.7 s |
  | Page switch, mean / max | 4.7 / 5.9 ms | 2.4 / 3.6 ms | 20.0 / 42.5 ms | 15.5 / 23.6 ms |
  | Resize step, mean / max | 8.9 / 19.9 ms | 3.2 / 8.0 ms | 16.1 / 29.9 ms | 7.6 / 13.1 ms |
  | Max RSS (in pytest) | 142 MB | 191 MB | 153 MB | 209 MB |
  | Start, warm (process to first frame) | 0.61 s | 0.68 s | 0.68 s | 0.78 s |

  The start of Quick is 70-100 ms later: the QML of the window takes 130-150 ms (from the disk cache) and the first frame
  110-140 ms, against 120 ms and 100 ms of the widgets; making the keys popover on first need saved a little, populating
  the menus on first open broke their bindings at teardown and was left. Outside pytest Quick has 144 MB at its first frame
  and 152 MB with the test device loaded, about what the widgets have.
- 2026-12-06: review of Phase 3 A. The menus make their entries when they first open (an entry has its own `commands`:
  made on first open it outlived its menu at the end by a moment, the warnings at teardown); the QML of the window takes
  0.13 s instead of 0.15 s (offscreen, warm), the start 0.67 s against 0.61-0.63 s of the widgets. The disk cache is used
  (`$XDG_RUNTIME_DIR/openhasp-config-manager/qmlcache`), but it saves little: 0.19 s cold, 0.14-0.15 s warm, 0.15-0.16 s
  with the cache off; what is left is making the objects that show (the controls alone 20 ms, `make_engine` 17 ms). Of
  what doesn't show, the headers of the closed tool windows (about 95 items) are the largest; made on first open they
  saved no more than the noise (under 10 ms). The Files tree marks no file in a tab that has none of its own (it kept the
  file of the tab before, e.g. `page.jsonl` in a part tab just opened); an object of an instance selected in a part tab
  marks the file that includes the part, as in the widget window.
- 2026-12-06: Phase 4a, the coverage of the widget tests (branch `qt-quick/phase-4a-coverage`): every test of the
  widget window is in `docs/qt-quick-test-map.md` with its Quick test (a: 289, already there; b: 182, written now, in
  35 new files of `tests/gui/quick/`; d: 82, tests of code that moves, `openhasp_widgets/*`, `PlateObjects`,
  `preview_image.py`, to be moved in 4b; c: 1, floating tool windows, deferred to Phase 5), including the list in TODO.md
  from the review of Phase 3 A. `touch_test.py` and the new `plate_items_test.py` subclass the widget tests of the items
  (the map says how to move them in 4b). Fixed in the Quick window on the way, each with a test that failed before: a click
  in the gap between page segments did nothing; in a narrow preview the zoom bar covered the problems panel (the panel goes
  above it now); the message next to an object could be wider than the preview; the scroll bar of the widget picker
  covered its buttons; a double click on the canvas pressed twice (Ctrl+double-click toggled the selection once too
  often); the list of a ComboBox was narrower than its widest entry; the suggestions of a template field drew a value as
  rich text; the part bar cut off Done in a narrow center (it shrinks like the widget window's now); the hover card of an
  unused variable showed a hint as a warning; the usages list couldn't fold the usages of a file; the hover card, the
  completion list and the usages list never showed again after the Code view was closed and opened or moved (they took
  the overlay before they had a window).
  The review of Phase 4a: 51 rows marked (a) audited, 8 of them were (b) (the Quick tests called only the backend, or
  missed a part of the behavior) and have their tests now; in a narrow center the actions of the plate above the preview
  and the buttons below the Files tree show only their icons (with the name in the tooltip) instead of being cut off or
  elided (`flows/narrow_window_test.py`).
- 2026-12-06: floating tool windows in the Quick window (branch `qt-quick/floating-tool-windows`), the one test of the
  widget window that had no Quick test (`c` in the test map). A view floats with *Float* in its header or its menu, or by
  dragging its title out of the window (xtouch-daemon's `PanelWindow`: a picture of the view follows the mouse, a note
  says what a drop does); its title dragged onto a rail moves it there, like its button. `ToolWindowLayout` keeps
  `floating` and `windows` (the geometry of each view's window, put back onto a screen when that one is gone,
  `place_window`); an arrangement from before reads as it did, so `LAYOUT_VERSION` stays 2 (the widget window ignores
  the new keys and docks the views). Its window, `ToolFloatingWindow` (an `ApplicationWindow` with the main window as
  `transientParent`, so the theme's colors, font and palette), is made when the view first floats and kept; the view is
  reparented into it, so what it built stays, and out again before it hides. Its place stays open for another view;
  *Dock*, *Move to* and *Restore default layout* dock it; closing its window closes the view; the main window hiding
  hides it without that, so it floats again at the next start. In the window, the focus and the Edit menu work as in
  the main window (`PartScope`, application shortcuts, `UndoKeys` on the application), and `viewVisible` follows the
  window (Live device screenshots). Popups follow the window of their parent item, so the view menu, the template
  suggestions and the tooltips needed nothing; the help card of the Properties view had `parent: Overlay.overlay`,
  which kept it in the main window: it takes the overlay of the view now. Tests: `tests/gui/quick/tool_windows_floating_test.py`
  (through `Ui`, a second `Ui` per floating window) and the Qt-free `tests/gui/tool_window_floating_layout_test.py`.
- 2026-12-06: Phase 4b, the switch-over (branch `qt-quick/phase-4b-switch`): `openhasp-config-manager gui` starts the window
  in Qt Quick, `OHCM_GUI` and the widget start are gone, and so are `gui/qt` (about 17,800 lines) and the widget tests. What
  lives on moved out of `gui/qt` into `gui/plate`: the items of the object types (`items/`, was
  `gui/qt/widgets/pagelayout/openhasp_widgets`), `PlateObjects` (`objects.py`), `PlateHost` (`host.py`, was
  `gui/quick/preview/plate.py`), the fonts of the plate, and `image.py` (`render_pages` of the `preview` command, now on a
  `PlateHost`). The items stay `QGraphicsObject`s in a plain `QGraphicsScene`: they are in `PyQt6.QtWidgets`, the one use of
  it left, which is fine because the app (and the `preview` command) runs in a `QApplication`; porting their painting to
  something else would gain nothing. What only the widget preview used went with it: `PlateScene` and its snapping (the
  Quick view snaps), the selection frame of the items (the view draws it), the movable and selectable flags, `qBridge`.
  The tests of the moved code moved to `tests/gui/plate/` on a `PlateHost` built directly (the touch suites, the items, the
  parity and device tests, the item classes, `render_pages`), replacing the Quick subclasses of them; every (d) row of
  the map is there. `qt-themes` is no longer a dependency, the spikes are deleted (results above), `probe_widgets.py` is
  gone (its numbers are the "Baseline"; `probe_quick.py` measures the start of the one window now). README (screenshots
  of the Quick window from a showcase config, Qt Quick as a requirement), AGENTS.md and the other docs name the Quick
  classes.
- 2026-12-06: scaling (branch `gui/scaling`): *View > Zoom UI in/out* (Ctrl+Shift++ / Ctrl+Shift+-, *Reset UI zoom*
  Ctrl+Shift+0) scales the whole window from 80 to 200 % in steps of 10 % (`UiScale` in `gui/domain/tokens.py`, `Theme.scale`,
  `view/ui_scale`); every size token is scaled and rounded to whole pixels, the plate keeps its own zoom. The font size of
  the code views has one owner, `app.codeFont` (`gui/quick/shared/code_font.py`, the key `editor/font_size` as before):
  Ctrl+wheel zooms it in the source editor, the rendered view and Page JSONL, and it is multiplied with the scale. Plain
  `Text` items take `Theme.fontSize.body` (they don't inherit the window's font), and the window's opening size is not scaled.
