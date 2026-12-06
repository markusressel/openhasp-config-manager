"""
The inspector of the selected objects (the Properties view, `app.properties.inspector`): the port of the widget window's
`property_editor.py`.

It shows the object selected in the active tab's editor: its name, type and file, then its properties by group, each with
the field of its kind (a text, a number, a switch, a list of the values it takes, a color), or the template it has, as written.
An invalid value is shown with its problem and not applied. An included object is read-only: why, where it is written,
and the `vars` and `for` of its `!include`, which can be changed. Several objects: how many, and Remove.

For QML it is a complete dict (`view`: the header, the notices, the buttons) and a `KeyedListModel` of rows (`rows`: group
headings, properties, the rows of the `!include`), every key in every row (see `_row`). A row keeps its key while its
object stays selected, so a field that is typed in stays the same item; the keys start with the uid of the object, so
another object gets new fields. The view is made again a turn of the event loop after a change (`_schedule`): a change
that selects nothing and then the object again (objects were added) keeps the fields.

Every edit goes through `editor.editing` (the part mode, or the draft) or the draft's `!include` methods, in one step of
the undo history; typing into a field is one step per object and property (`merge_key`) until another object is selected
(`EditorState.select` ends the merging).

A field that is typed into keeps what was typed while it means the value of the draft (`_typed`): a pixel value typed into
the text field of `15%` stays in the text field, and `[1,2]` isn't written again as `[1, 2]` under the cursor. A change of
the draft that the inspector didn't make (an undo, a move in the preview, a reload) shows the new values, and the problems
of what was typed before go.
"""

import copy
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Hashable, Iterator, List, Optional, Sequence, Tuple

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor

from openhasp_config_manager.gui.domain.colors import Argb, parse_color
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.domain.file_tree import relative_config_path
from openhasp_config_manager.gui.domain.fuzzy import filter_template_suggestions, template_variable
from openhasp_config_manager.gui.domain.inspector import (
    CHOICE,
    COLOR,
    EMPTY_TEMPLATE,
    NUMBER,
    SWITCH,
    TEMPLATE_CURSOR,
    TEXT,
    choice_texts,
    directive_name_error,
    directive_text,
    field_kind,
    is_template,
    leaf_names,
    parse_directive_value,
    parse_new_directive_value,
    short_value,
    value_at,
    with_value_at,
    without_value_at,
)
from openhasp_config_manager.gui.domain.problems import object_name
from openhasp_config_manager.gui.domain.properties import (
    DIMENSION_PROPERTIES,
    PIXEL_PROPERTIES,
    READ_ONLY_PROPERTIES,
    group_properties,
    is_color_property,
    is_dimension,
)
from openhasp_config_manager.gui.domain.source.completion import template_field_context, variable_insertion
from openhasp_config_manager.gui.domain.source.docs import property_help
from openhasp_config_manager.gui.quick.models import KeyedListModel
from openhasp_config_manager.gui.quick.shared.editor_state import EditorState
from openhasp_config_manager.gui.quick.shared.follow import ActiveEditor
from openhasp_config_manager.openhasp_client.icons import IntegratedIcon
from openhasp_config_manager.processing.jsonl.includes import FOR, INCLUDE, VARS, IncludeStep

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.app import App

LOGGER = logging.getLogger(__name__)

# marks a property that an object does not have
_MISSING = object()

TEMPLATE = "template"
"""The field of a property or a value of an `!include` in template mode."""

NOT_IN_FILE = "Not in the file: a default of the theme or computed. Changing it writes it to the file."

SPIN_LIMIT = 32767
"""The largest number a number field takes (as the widget window's spin boxes)."""


def _row(**values: Any) -> Dict[str, Any]:
    """A row of `rows`: every key QML reads, with the given values."""
    row = {
        # group | property | value (read-only) | instance | section | directive | add | nested
        "kind": "",
        "title": "",
        "text": "",
        # the field: text | number | switch | choice | color | template, "" for none
        "field": "",
        "number": 0,
        "maximum": SPIN_LIMIT,
        "checked": False,
        "choices": [],
        "choiceIndex": -1,
        "templateMode": False,
        "canTemplate": False,
        "enabled": True,
        "suffix": "",
        "insertIcon": False,
        "changed": False,
        "resetTip": "",
        "muted": False,
        "placeholder": "",
        "tip": "",
        "valueHint": "",
        "error": "",
        "section": "",
        "name": "",
        "path": "",
        "line": 0,
        "badge": "",
        "badgeTip": "",
        # the color a color field shows, "" if its text is no color
        "swatch": "",
    }
    unknown = set(values) - set(row)
    assert not unknown, unknown
    row.update(values)
    return row


def _view(**values: Any) -> Dict[str, Any]:
    """The complete dict `view`."""
    view = {
        # none: nothing selected | multi: several objects | object: one object
        "kind": "none",
        "hint": "",
        "name": "",
        "type": "",
        "location": "",
        "badge": "",
        "badgeTip": "",
        # an included object: why it can't be changed, and the buttons to its part and its !include
        "readOnly": {"shown": False, "text": ""},
        # x or y is a template or a percentage: why it can't be dragged, and "Use pixels for x/y"
        "locked": {"shown": False, "text": ""},
        "canResetAll": False,
        "canDuplicate": False,
        "canRemove": False,
        "removeText": "",
    }
    view.update(values)
    return view


def color_of(text: str) -> str:
    """:return: the color a text names (`#RRGGBB`, `#AARRGGBB`, a name), as `#AARRGGBB`; "" if it names none"""
    if not isinstance(text, str) or not QColor.isValidColorName(text):
        return ""
    return QColor(text).name(QColor.NameFormat.HexArgb)


def _parts(text: str, positions: Sequence[int]) -> List[Dict[str, Any]]:
    """The text in runs of characters that matched (in `positions`) and that didn't."""
    matched = set(positions)
    parts: List[Dict[str, Any]] = []
    for index, char in enumerate(text):
        hit = index in matched
        if parts and parts[-1]["matched"] == hit:
            parts[-1]["text"] += char
        else:
            parts.append({"text": char, "matched": hit})
    return parts


class Inspector(QObject):
    """See the module."""

    viewChanged = pyqtSignal()

    def __init__(self, app: "App", parent: Optional[QObject] = None):
        super().__init__(parent)
        self.app = app
        self._rows = KeyedListModel(self)
        self._view = _view(hint=self._hint())
        # the selected objects (draft dicts, by identity) the inspector shows
        self._objects: List[Dict] = []
        # the source of the object when it was selected: what Reset goes back to
        self._snapshot: Dict = {}
        # property -> the text typed so far, for those switched to a template that is not valid yet
        self._pending_templates: Dict[str, str] = {}
        # (vars or for, name) of the fields of an `!include` switched to a template that was not applied yet -> the text
        self._pending_directive_templates: Dict[Tuple[str, str], str] = {}
        # row key -> what is wrong with the value typed into its field (not applied); vars/for -> adding or removing a name
        self._errors: Dict[str, str] = {}
        # the field that takes the focus when its row is made (row key, cursor position), see `takeFocus`
        self._focus: Optional[Tuple[str, int]] = None
        # row key -> (the value applied, the text typed for it): the field shows the text while the draft has the value
        self._typed: Dict[str, Tuple[Any, str]] = {}
        # an edit of the inspector runs: the change of the draft is its own (see `_on_objects_changed`)
        self._applying = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.refresh)
        self._follow = ActiveEditor(
            app.tabs,
            [(signal, self._schedule) for signal in ("selectionChanged", "modeChanged", "partChanged", "dimmingChanged")]
            + [("objectsChanged", self._on_objects_changed)],
            parent=self,
        )

    # --- Python ---

    @property
    def editor(self) -> EditorState:
        return self.app.tabs.editor

    @property
    def session(self) -> PlateSession:
        return self.editor.session

    @property
    def objects(self) -> List[Dict]:
        """The objects the inspector shows."""
        return list(self._objects)

    def stop(self):
        self._timer.stop()
        self._follow.stop()

    def _schedule(self, *_):
        self._timer.start()

    def _on_objects_changed(self, *_):
        if not self._applying:
            # an undo, a move in the preview, a reload: the problems of what was typed are about values that are gone
            self._errors = {}
            self._typed = {}
        self._schedule()

    @pyqtSlot()
    def refresh(self):
        """Show the selection of the active editor as it is now (a turn of the event loop after a change, or at once)."""
        self._timer.stop()
        editor = self.editor
        selected = list(editor.selected) if editor.session is not None else []
        if len(selected) != len(self._objects) or any(a is not b for a, b in zip(selected, self._objects)):
            self._objects = selected
            # what Reset goes back to: the object as it was when it was selected
            self._snapshot = copy.deepcopy(self.session.source_of(selected[0])) if len(selected) == 1 else {}
            self._pending_templates = {}
            self._pending_directive_templates = {}
            self._errors = {}
            self._typed = {}
        self._show()

    def _show(self):
        self._set_view(self._make_view())
        self._rows.show(self._make_rows())

    def _set_view(self, view: Dict[str, Any]):
        if view != self._view:
            self._view = view
            self.viewChanged.emit()

    # --- QML ---

    @pyqtProperty("QVariantMap", notify=viewChanged)
    def view(self) -> Dict[str, Any]:
        return self._view

    @pyqtProperty(QObject, constant=True)
    def rows(self) -> KeyedListModel:
        return self._rows

    @pyqtSlot(str, result=int)
    def takeFocus(self, key: str) -> int:
        """A field was made: the cursor position to give it the focus at, -1 to leave the focus alone."""
        if self._focus is not None and self._focus[0] == key:
            cursor = self._focus[1]
            self._focus = None
            return cursor
        return -1

    # --- the view ---

    def _hint(self) -> str:
        if self.editor.edit_mode:
            return "Select an object on the plate to edit its properties."
        return "Turn on Edit (Ctrl+E) to select and change objects."

    def _make_view(self) -> Dict[str, Any]:
        objects = self._objects
        if not objects:
            return _view(hint=self._hint())
        locked = self._locked_text()
        if len(objects) > 1:
            return _view(
                kind="multi",
                hint=f"{len(objects)} objects selected. Select a single object to edit its properties.",
                locked=locked,
                canRemove=True,
                removeText="Remove Objects",
            )
        obj = objects[0]
        session = self.session
        reason = self.editor.editing.read_only_reason(obj)
        origin = session.origin_of(obj)
        if origin is not None:
            location = f"{relative_config_path(origin.file, session.device.path)}:{origin.line}"
            badge, badge_tip = "included", "The object is written in a part, which an !include puts into the page"
        else:
            component = session.component_of(obj)
            location = relative_config_path(component.path, session.device.path)
            badge, badge_tip = "", ""
            if component.is_common:
                badge = "shared"
                badge_tip = "A file of the common folder: saving it changes the pages of every device that loads it."
        editable = reason is None
        return _view(
            kind="object",
            name=object_name(obj),
            type=str(obj.get("obj", "?")),
            location=location,
            badge=badge,
            badgeTip=badge_tip,
            readOnly={"shown": not editable, "text": reason or ""},
            locked=locked if editable else {"shown": False, "text": ""},
            canResetAll=editable and session.source_of(obj) != self._snapshot,
            canDuplicate=editable,
            canRemove=editable,
            removeText="Remove Object",
        )

    def _locked_text(self) -> Dict[str, Any]:
        """Why objects can't be dragged (x or y is a template or a percentage), for "Use pixels for x/y"."""
        objects = self._objects
        locked = [obj for obj in objects if self.session.has_computed_position(obj)]
        if not locked:
            return {"shown": False, "text": ""}
        if len(objects) == 1:
            text = "x or y is a template or a percentage, so the object can't be dragged."
        else:
            text = (
                f"{len(locked)} of {len(objects)} objects have a template or a percentage in x or y, so they can't be dragged."
            )
        return {"shown": True, "text": text}

    # --- the rows ---

    def _key(self, obj: Dict, *parts: Any) -> str:
        return "/".join(str(part) for part in (self.session.object_uid(obj), *parts))

    def _make_rows(self) -> List[Tuple[str, Dict[str, Any]]]:
        if len(self._objects) != 1:
            return []
        obj = self._objects[0]
        rows: List[Tuple[str, Dict[str, Any]]] = []
        if self.editor.editing.read_only_reason(obj) is not None:
            if self.editor.part_focus is None:
                # in part mode an object of a part inside of the part: its !include is written in the part
                rows += self._instance_rows(obj)
            for title, keys in group_properties(obj):
                rows.append((self._key(obj, "group", title), _row(kind="group", title=title)))
                rows += [self._value_row(obj, key) for key in keys]
            return rows
        if self.session.is_part_alone:
            # the vars the part is shown with, which only the inspector has
            rows += self._instance_rows(obj)
        for title, keys in group_properties(obj):
            rows.append((self._key(obj, "group", title), _row(kind="group", title=title)))
            rows += [self._property_row(obj, key) for key in keys]
        return rows

    def _value_row(self, obj: Dict, key: str) -> Tuple[str, Dict[str, Any]]:
        """A property of an included object, read-only; the tip says how it is written in the part if that differs."""
        source = self.session.source_of(obj)
        tip = f"In the part: {source[key]}" if key in source and source[key] != obj[key] else ""
        return self._key(obj, "value", key), _row(kind="value", title=key, name=key, text=str(obj[key]), tip=tip)

    def _property_row(self, obj: Dict, key: str) -> Tuple[str, Dict[str, Any]]:
        session = self.session
        row_key = self._key(obj, "property", key)
        source = session.source_of(obj)
        original = self._snapshot.get(key, _MISSING)
        changed = source.get(key, _MISSING) != original
        reset_tip = ""
        if changed:
            reset_tip = f"Reset {key} to {original!r}" if original is not _MISSING else f"Reset {key} to the theme default"
        values = dict(
            kind="property",
            title=key,
            name=key,
            changed=changed,
            resetTip=reset_tip,
            muted=key not in source,
            canTemplate=key not in READ_ONLY_PROPERTIES,
            enabled=key not in READ_ONLY_PROPERTIES,
            error=self._errors.get(row_key, ""),
        )
        if key in self._pending_templates or session.is_template(obj, key):
            template = session.is_template(obj, key)
            values.update(
                field=TEMPLATE,
                templateMode=True,
                text=source.get(key) if template else self._pending_templates[key],
                valueHint=f"= {obj.get(key)!r}" if template else "",
                placeholder="{{ variable }}",
                tip="A Jinja template, rendered like a deployment does. Type to see the available variables.",
            )
            return row_key, _row(**values)
        # the value as written in the file (e.g. "15%"), a theme default as rendered
        value = source.get(key, obj[key])
        kind = field_kind(obj.get("obj"), key, value)
        typed = self._typed_text(row_key, value)
        if typed is not None and kind == NUMBER:
            # a number typed into a text field (`15%` -> `120`): the field stays, the focus in it
            kind = TEXT
        values["field"] = kind
        if kind == CHOICE:
            texts, _values, index = choice_texts(obj.get("obj"), key, value)
            values.update(choices=texts, choiceIndex=index, tip="The values this property takes")
        elif kind == SWITCH:
            values.update(checked=value)
        elif kind == NUMBER:
            maximum = int(obj["h"] / 2) if key == "radius" and isinstance(obj.get("h"), (int, float)) else SPIN_LIMIT
            values.update(number=value, text=str(value), maximum=maximum)
        elif kind == COLOR:
            values.update(
                text=str(value) if typed is None else typed, swatch=color_of(str(value)), placeholder="#RRGGBB or a color name"
            )
        else:
            values.update(text=str(value) if typed is None else typed, insertIcon=key == "text")
        if key in PIXEL_PROPERTIES and isinstance(value, int):
            values["suffix"] = "px"
        return row_key, _row(**values)

    def _instance_rows(self, obj: Dict) -> List[Tuple[str, Dict[str, Any]]]:
        """
        The `vars` and `for` of the `!include` in the file of the draft that includes the object, as fields, and the
        `!include`s inside of parts on the way to it (read-only: they are written in the parts).
        """
        session = self.session
        origin = session.origin_of(obj)
        component = session.component_of(obj)
        directive = session.directive_of(obj)
        if component.is_scratch:
            title = "The part is shown on its own, with these vars. They are not saved: only the part is."
        else:
            title = f"The {INCLUDE} at {relative_config_path(component.path, session.device.path)}:{session.line_of(obj)}"
        shared = component.is_common
        rows = [
            (
                self._key(obj, "instance"),
                _row(
                    kind="instance",
                    title="Instance",
                    text=title,
                    valueHint=(
                        f"The {INCLUDE} is in a shared file: saving a change changes the pages of every device that loads it."
                        if shared
                        else ""
                    ),
                    badge="shared" if shared else "",
                    badgeTip="A file of the common folder: changing the !include changes every device that loads it."
                    if shared
                    else "",
                ),
            )
        ]
        for key, empty in [
            (VARS, "No vars: the part has the variables of the file."),
            (FOR, "No for: the part is included once."),
        ]:
            values = directive.get(key, {})
            rows.append(
                (
                    self._key(obj, "section", key),
                    _row(
                        kind="section", title=key, section=key, text="" if values else empty, error=self._errors.get(key, "")
                    ),
                )
            )
            # a var that is a mapping (e.g. `progress_bar: {id: 30, text: ...}`) has a field for each of its values
            for name in leaf_names(values) if key == VARS else values:
                rows.append(self._directive_row(obj, key, name))
            rows.append(
                (
                    self._key(obj, "add", key),
                    _row(
                        kind="add",
                        section=key,
                        placeholder="value" if key == VARS else "[1, 2, 3]",
                        tip=(
                            "A text, a JSON value (a number, a list, ...) or a template"
                            if key == VARS
                            else "The values of the loop variable: a JSON list or a template"
                        ),
                        title="A new variable of the part"
                        if key == VARS
                        else "A new loop variable: the part is included once for each value",
                    ),
                )
            )
        for index, step in enumerate(origin.includes[1:]):
            rows.append(self._nested_row(obj, index, step))
        return rows

    def _nested_row(self, obj: Dict, index: int, step: IncludeStep) -> Tuple[str, Dict[str, Any]]:
        """An `!include` inside of a part: where it is and its values for this instance."""
        where = f"{relative_config_path(step.file, self.session.device.path)}:{step.line}"
        values = ", ".join(f"{name}={value!r}" for name, value in {**step.vars, **step.loop}.items())
        text = f"Inside of the part, the {INCLUDE} at {where}" + (f" ({values})" if values else "")
        return self._key(obj, "nested", index), _row(kind="nested", text=text, path=str(step.file), line=step.line)

    def _directive_row(self, obj: Dict, key: str, name: str) -> Tuple[str, Dict[str, Any]]:
        """
        The field of a value of `vars` or `for`: a literal value (JSON, or a text for a var that is a text) or a template.
        The values of this instance are shown below it.
        """
        session = self.session
        row_key = self._key(obj, "directive", key, name)
        value = value_at(session.directive_of(obj)[key], name)
        template = is_template(value)
        template_mode = template or (key, name) in self._pending_directive_templates
        step = session.origin_of(obj).includes[0]
        as_text = key == VARS and isinstance(value_at(step.vars, name), str)
        if template_mode:
            text = value if template else self._pending_directive_templates[(key, name)]
            tip = "A Jinja template, rendered with the variables of the file of the !include" + (
                " and the for variables" if key == VARS else ""
            )
        else:
            typed = self._typed_text(row_key, value)
            text = directive_text(value, as_text) if typed is None else typed
            tip = (
                "The values of the loop variable, a JSON list: the part is included once for each"
                if key == FOR
                else "The value of the variable: a text, or a JSON value (a number, a list, ...)"
            )
        if key == FOR:
            hint = f"This instance: {step.loop[name]!r}"
        else:
            hint = f"= {value_at(step.vars, name)!r}" if template else ""
        return row_key, _row(
            kind="directive",
            title=name,
            name=name,
            section=key,
            field=TEMPLATE if template_mode else "text",
            templateMode=template_mode,
            canTemplate=True,
            text=text,
            placeholder="{{ variable }}" if template_mode else "",
            tip=tip,
            valueHint=hint,
            error=self._errors.get(row_key, ""),
        )

    def _typed_text(self, row_key: str, value: Any) -> Optional[str]:
        """:return: the text typed into the field of a row, while the draft has the value it was applied as"""
        typed = self._typed.get(row_key)
        if typed is None or type(typed[0]) is not type(value) or typed[0] != value:
            return None
        return typed[1]

    # --- the hover help ---

    @pyqtSlot(str, result="QVariantMap")
    def help(self, key: str) -> Dict[str, Any]:
        """What the name of a property explains (the card under the mouse): its problems, then the property itself."""
        issues = []
        obj = self._objects[0] if len(self._objects) == 1 else None
        if obj is not None and self.editor.editing.read_only_reason(obj) is None and key not in self.session.source_of(obj):
            issues.append({"severity": "hint", "text": NOT_IN_FILE})
        found = property_help(key, None if obj is None else obj.get("obj"))
        return {
            "shown": bool(issues) or found is not None,
            "issues": issues,
            "name": "" if found is None else found.name,
            "kind": "" if found is None else found.kind,
            "summary": "" if found is None else found.summary,
            "details": [] if found is None else [{"label": label, "text": text} for label, text in found.details],
            "url": "" if found is None or found.url is None else found.url,
        }

    # --- edits of properties ---

    @contextmanager
    def _edit(self, description: str, merge_key: Optional[Hashable] = None) -> Iterator[None]:
        self._applying = True
        try:
            with self.session.edit(description, merge_key=merge_key):
                yield
        finally:
            self._applying = False

    def _object(self) -> Optional[Dict]:
        """The object that is edited: the only one shown (None if not exactly one)."""
        return self._objects[0] if len(self._objects) == 1 else None

    def _set_error(self, key: str, error: Optional[str]):
        if error:
            self._errors[key] = error
        else:
            self._errors.pop(key, None)

    def _validate(self, obj: Dict, key: str, value: Any) -> Optional[str]:
        if is_color_property(key) and isinstance(value, str) and not QColor.isValidColorName(value):
            return "Not a color: use #RRGGBB or a color name."
        if key in DIMENSION_PROPERTIES and isinstance(value, str) and not is_dimension(value):
            return "Use pixels (e.g. 120) or a percentage of the screen (e.g. 15%)."
        if key in ("w", "h") and isinstance(value, int) and value < 1:
            return "Must be at least 1 px."
        if isinstance(value, str) and "{{" in value:
            return "This is a template: switch to template mode with the { } button."
        if (error := self.editor.validate_property(obj, key, value)) is not None:
            return error
        return self.editor.editing.check_value(obj, key, value)

    @pyqtSlot(str, "QVariant")
    def setValue(self, key: str, value: Any):
        """A literal value typed or chosen in the field of a property: applied if it is valid, else its problem shows."""
        self._apply_value(key, value, typed=isinstance(value, str))

    def _apply_value(self, key: str, value: Any, typed: bool):
        """:param typed: the value is the text of a field, which keeps it (see `_typed`)"""
        obj = self._object()
        if obj is None:
            return
        text = value
        if key in DIMENSION_PROPERTIES and isinstance(value, str) and value.strip().isdigit():
            value = int(value)
        if isinstance(value, float) and value.is_integer():
            # a number of QML
            value = int(value)
        row_key = self._key(obj, "property", key)
        error = self._validate(obj, key, value)
        self._set_error(row_key, error)
        if error is None:
            if typed:
                self._typed[row_key] = (value, text)
            else:
                self._typed.pop(row_key, None)
            self._set_source_value(obj, key, value)
        self.refresh()

    @pyqtSlot(str, int)
    def setChoice(self, key: str, index: int):
        """A value of the list of the values a property takes."""
        obj = self._object()
        if obj is None:
            return
        source = self.session.source_of(obj)
        _texts, values, _current = choice_texts(obj.get("obj"), key, source.get(key, obj[key]))
        if 0 <= index < len(values):
            self._apply_value(key, values[index], typed=False)

    def _set_source_value(self, obj: Dict, key: str, value: Any):
        # typing into the field is one step
        typing = ("property", self.session.object_uid(obj), key)
        with self._edit(f"Change {key} of {object_name(obj)}", merge_key=typing):
            self.editor.editing.set_source_value(obj, key, value)

    @pyqtSlot(str, bool)
    def setTemplateMode(self, key: str, enabled: bool):
        """
        The { } button of a property: a template starts with its braces, the cursor between them, and the source changes once
        a valid template was typed. Off: the template is replaced with the value it has now, as a literal.
        """
        obj = self._object()
        if obj is None:
            return
        row_key = self._key(obj, "property", key)
        self._errors.pop(row_key, None)
        self._typed.pop(row_key, None)
        if enabled:
            self._pending_templates[key] = EMPTY_TEMPLATE
            self._focus = (row_key, TEMPLATE_CURSOR)
        else:
            self._pending_templates.pop(key, None)
            if self.session.is_template(obj, key):
                self._set_source_value(obj, key, obj.get(key))
        self.refresh()

    @pyqtSlot(str, str)
    def setTemplate(self, key: str, text: str):
        """The text of the field of a property in template mode: applied once it is a valid template."""
        obj = self._object()
        if obj is None:
            return
        if "{{" not in text:
            error = "Enter a template, e.g. {{ variable }}."
        else:
            error = self.session.check_template(obj, text) or self.editor.editing.check_value(obj, key, text)
        self._set_error(self._key(obj, "property", key), error)
        if error is None:
            self._pending_templates.pop(key, None)
            self._set_source_value(obj, key, text)
        else:
            # kept while the object is selected, e.g. when it is moved meanwhile
            self._pending_templates[key] = text
        self.refresh()

    @pyqtSlot(str)
    def revertField(self, key: str):
        """Esc in the field of a property: what was typed and not applied (its problem, a template not valid yet) goes."""
        obj = self._object()
        if obj is None:
            return
        self._errors.pop(self._key(obj, "property", key), None)
        self._typed.pop(self._key(obj, "property", key), None)
        self._pending_templates.pop(key, None)
        self.refresh()

    @pyqtSlot(str, str)
    def revertDirective(self, key: str, name: str):
        """Esc in the field of a value of `vars` or `for`: what was typed and not applied goes."""
        obj = self._object()
        if obj is None:
            return
        self._errors.pop(self._key(obj, "directive", key, name), None)
        self._pending_directive_templates.pop((key, name), None)
        self.refresh()

    @pyqtSlot(str)
    def reset(self, key: str):
        """Restore one property as it was when the object was selected (a theme default by removing it again)."""
        obj = self._object()
        if obj is None:
            return
        with self._edit(f"Reset {key} of {object_name(obj)}"):
            self._restore_value(obj, key)
        self._pending_templates.pop(key, None)
        self._errors.pop(self._key(obj, "property", key), None)
        self._typed.pop(self._key(obj, "property", key), None)
        self.refresh()

    @pyqtSlot()
    def resetAll(self):
        """Restore the object as it was when it was selected, in one step."""
        obj = self._object()
        if obj is None:
            return
        source = self.session.source_of(obj)
        keys = [
            key
            for key in list(source) + [key for key in self._snapshot if key not in source]
            if source.get(key, _MISSING) != self._snapshot.get(key, _MISSING)
        ]
        with self._edit(f"Reset {object_name(obj)}"):
            for key in keys:
                self._restore_value(obj, key)
        self._pending_templates.clear()
        self._errors.clear()
        self._typed.clear()
        self.refresh()

    def _restore_value(self, obj: Dict, key: str):
        if key in self._snapshot:
            self.editor.editing.set_source_value(obj, key, copy.deepcopy(self._snapshot[key]))
        else:
            self.editor.editing.remove_source_value(obj, key)

    # --- the buttons ---

    @pyqtSlot()
    def usePixels(self):
        self.editor.objects.use_pixel_positions()

    @pyqtSlot()
    def duplicate(self):
        self.editor.objects.duplicate_selected()

    @pyqtSlot()
    def remove(self):
        self.editor.objects.remove_selected()

    @pyqtSlot()
    def editPart(self):
        """ "Edit the part" of the included object, in its instance."""
        obj = self._object()
        if obj is not None:
            self.editor.edit_part_of(obj)

    @pyqtSlot()
    def openPart(self):
        """Show the included object in the part it is written in."""
        obj = self._object()
        if obj is not None:
            origin = self.session.origin_of(obj)
            self.app.shell.reveal(origin.file, origin.line)

    @pyqtSlot()
    def openInclude(self):
        """Show the `!include` that includes the object, with its vars."""
        obj = self._object()
        if obj is not None:
            self.app.shell.reveal(self.session.component_of(obj).path, self.session.line_of(obj))

    @pyqtSlot(str, int)
    def open(self, path: str, line: int):
        """Show a file at a line (an `!include` inside of a part)."""
        self.app.shell.reveal(Path(path), line)

    # --- the !include ---

    def _directive_edit(self, obj: Dict, description: str, key: str, mapping: Dict[str, Any], merge_key=None):
        with self._edit(description, merge_key=merge_key):
            self.session.set_directive_value(obj, key, mapping)

    @pyqtSlot(str, str, str, int)
    def setDirective(self, key: str, name: str, text: str, cursor: int):
        """
        The text of the field of a value of `vars` or `for`: applied if it is valid (the instances are included again),
        else its problem shows. `cursor` is where the field's cursor is: the field keeps it if the edit makes it again.
        """
        obj = self._object()
        if obj is None:
            return
        session = self.session
        row_key = self._key(obj, "directive", key, name)
        template_mode = is_template(value_at(session.directive_of(obj)[key], name)) or (
            (key, name) in self._pending_directive_templates
        )
        step = session.origin_of(obj).includes[0]
        as_text = key == VARS and isinstance(value_at(step.vars, name), str)
        new_value, error = parse_directive_value(text, key, as_text, template_mode)
        current = session.directive_of(obj)[key]
        mapping = current
        if error is None:
            mapping = with_value_at(current, name, new_value)
            if mapping != current:
                error = session.check_directive_value(obj, key, mapping)
        self._set_error(row_key, error)
        if template_mode and error is not None:
            # kept while the object is selected
            self._pending_directive_templates[(key, name)] = text
        if error is None and not template_mode:
            self._typed[row_key] = (new_value, text)
        if error is None and mapping != current:
            self._pending_directive_templates.pop((key, name), None)
            # the edit may make the field again (it adds or removes objects): it takes the focus back
            self._focus = (row_key, cursor) if cursor >= 0 else None
            # typing into the field is one step
            typing = ("directive", session.component_of(obj).key, session.source_index(obj), key, name)
            self._directive_edit(obj, f"Change {key}.{name} of the {INCLUDE}", key, mapping, merge_key=typing)
        self.refresh()

    @pyqtSlot(str, str, bool)
    def setDirectiveTemplateMode(self, key: str, name: str, enabled: bool):
        """The { } button of a value of `vars` or `for`; off keeps the values of this instance, as literals."""
        obj = self._object()
        if obj is None:
            return
        row_key = self._key(obj, "directive", key, name)
        self._errors.pop(row_key, None)
        if enabled:
            self._pending_directive_templates[(key, name)] = EMPTY_TEMPLATE
            self._focus = (row_key, TEMPLATE_CURSOR)
        else:
            self._pending_directive_templates.pop((key, name), None)
            if is_template(value_at(self.session.directive_of(obj)[key], name)):
                mapping = with_value_at(self.session.directive_of(obj)[key], name, self._instance_values(obj, key, name))
                if self.session.check_directive_value(obj, key, mapping) is None:
                    self._directive_edit(obj, f"Change {key}.{name} of the {INCLUDE}", key, mapping)
        self.refresh()

    def _instance_values(self, obj: Dict, key: str, name: str) -> Any:
        """
        :return: the value of a var of the instance of the object, or for a loop variable the values of all instances of the
            `!include` (each once, in their order)
        """
        session = self.session
        step = session.origin_of(obj).includes[0]
        if key == VARS:
            return value_at(step.vars, name)
        values = []
        for objects in session.working_objects.values():
            for other in objects:
                origin = session.origin_of(other)
                if (
                    origin is not None
                    and session.component_of(other).key == session.component_of(obj).key
                    and session.source_index(other) == session.source_index(obj)
                    and origin.includes[0].loop[name] not in values
                ):
                    values.append(origin.includes[0].loop[name])
        return values

    @pyqtSlot(str, str, str, result=bool)
    def addDirective(self, key: str, name: str, text: str) -> bool:
        """
        Add a name with a value to `vars` or `for` of the `!include`. :return: whether it was added (else its problem shows
        under the section); its field takes the focus.
        """
        obj = self._object()
        if obj is None:
            return False
        name = name.strip()
        session = self.session
        directive = session.directive_of(obj)
        error = directive_name_error(name, directive)
        value = None
        if error is None:
            value, error = parse_new_directive_value(text, key)
        mapping: Dict[str, Any] = {}
        if error is None:
            mapping = {**directive.get(key, {}), name: value}
            error = session.check_directive_value(obj, key, mapping)
        self._set_error(key, error)
        if error is None:
            self._focus = (self._key(obj, "directive", key, name), len(directive_text(value, isinstance(value, str))))
            self._directive_edit(obj, f"Add {key}.{name} to the {INCLUDE}", key, mapping)
        self.refresh()
        return error is None

    @pyqtSlot(str, str)
    def removeDirective(self, key: str, name: str):
        """Remove a name of `vars` or `for`: the last one removes the key from the `!include`."""
        obj = self._object()
        if obj is None:
            return
        mapping = without_value_at(self.session.directive_of(obj)[key], name)
        error = self.session.check_directive_value(obj, key, mapping)
        self._set_error(key, error)
        if error is None:
            for pending in [pending for pending in self._pending_directive_templates if pending[0] == key]:
                if pending[1] == name or pending[1].startswith(f"{name}."):
                    self._pending_directive_templates.pop(pending)
            self._directive_edit(obj, f"Remove {key}.{name} from the {INCLUDE}", key, mapping)
        self.refresh()

    # --- the completion of template fields ---

    def _suggestions(self, section: str) -> List[Tuple[str, Any]]:
        """The variables a template field can use: of a property, or of a value of `vars`/`for` (`section`)."""
        obj = self._object()
        if obj is None:
            return []
        suggestions = self.session.template_suggestions(obj)
        if section == VARS:
            step = self.session.origin_of(obj).includes[0]
            suggestions = [(f"{{{{ {loop} }}}}", value) for loop, value in step.loop.items()] + suggestions
        return suggestions

    @pyqtSlot(str, str, int, result="QVariantMap")
    def suggest(self, section: str, text: str, cursor: int) -> Dict[str, Any]:
        """
        The variables for a template field (best match first, the matched characters marked), for what is typed at the
        cursor: the variable inside of a template, else the word before the cursor. Outside of a template every variable
        is offered only while the field is empty, not after each space of a text.
        :param section: "" for a property, `vars` or `for` for a value of the `!include`
        :return: `rows`: for each variable its `template`, its `value` (shortened) and the `parts` of the template, each
            `{text, matched}` (the characters that matched what is typed)
        """
        context = template_field_context(text[:cursor])
        if context.kind == "template" and not context.prefix and text:
            matches = []
        else:
            matches = filter_template_suggestions(context.prefix, self._suggestions(section))
        return {
            "rows": [
                {
                    "template": match.template,
                    "value": short_value(match.value),
                    "parts": _parts(match.template, match.positions),
                }
                for match in matches
            ]
        }

    @pyqtSlot(str, int, str, result="QVariantMap")
    def complete(self, text: str, cursor: int, template: str) -> Dict[str, Any]:
        """
        A variable was chosen from the list: it is written at the cursor like the text editor does (`variable_insertion`).
        :return: the new `text` of the field and its `cursor`
        """
        context = template_field_context(text[:cursor])
        insertion = variable_insertion(text, cursor, context, template_variable(template))
        return {"text": text[: insertion.start] + insertion.text + text[insertion.end :], "cursor": insertion.cursor}

    # --- the pickers ---

    @pyqtSlot(str, result="QVariantMap")
    def parseColor(self, text: str) -> Dict[str, Any]:
        """
        The channels (0..255) of the color of a text (`#RRGGBB`, a name), white if it is none (`valid` False): what the
        color picker starts with.
        """
        valid = QColor.isValidColorName(text)
        color = QColor(text) if valid else QColor(255, 255, 255)
        return {"valid": valid, "red": color.red(), "green": color.green(), "blue": color.blue(), "alpha": color.alpha()}

    @pyqtSlot(str, int, int, int, int, result=str)
    def colorText(self, before: str, red: int, green: int, blue: int, alpha: int) -> str:
        """A color picked, written like the color before it (its case, and with an alpha if it had one): `#RRGGBB`."""
        written = parse_color(before.strip())
        upper = True if written is None else written.upper
        has_alpha = written is not None and written.has_alpha
        return Argb(red, green, blue, alpha, upper, has_alpha).hex()

    @pyqtSlot(str, result="QVariantList")
    def icons(self, query: str) -> List[Dict[str, str]]:
        """The icons built into openHASP whose name has the query: their mdi `name` and the `char` openHASP writes."""
        query = query.strip().lower()
        return [{"name": name, "char": char} for char, name in IntegratedIcon.entries() if query in name.lower()]
