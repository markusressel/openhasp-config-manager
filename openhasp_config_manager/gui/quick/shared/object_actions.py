"""
What the user does with the objects of the page of a tab: add, move, nudge, copy, paste, duplicate, remove. A port of
`gui/qt/widgets/pagelayout/object_actions.py` (which stays for the widget window until Phase 4) that works on the draft
dicts of an `EditorState` instead of the items of the preview: the preview, the properties and the Edit menu call it.
"""

from typing import TYPE_CHECKING, Dict, List, Optional, Sequence, Tuple

from jinja2 import TemplateError
from PyQt6.QtCore import QObject
from PyQt6.QtGui import QGuiApplication

from openhasp_config_manager.gui.domain.draft.clipboard import (
    PasteCascade,
    objects_from_text,
    objects_to_text,
    with_descendants,
)
from openhasp_config_manager.gui.domain.draft.page_objects import OpenHASPWidgetType, create_object, next_free_id
from openhasp_config_manager.gui.domain.problems import geometry_value, object_name
from openhasp_config_manager.gui.domain.tabs import last_tabview_id
from openhasp_config_manager.gui.qtcore.operations import error_text
from openhasp_config_manager.gui.quick.window.dialogs import YES, YES_CANCEL

if TYPE_CHECKING:
    from openhasp_config_manager.gui.quick.shared.editor_state import EditorState

LOCKED_POSITION_HINT = "the position is a template or a percentage: use pixels for x/y in the properties to move it"
LOCKED_POSITION_FIX = "To move it, use pixels for x/y in the properties: this replaces the template or percentage."
INCLUDED_HINT = "an !include puts it into the file: change it in the part, or the vars of the !include"
PART_MODE_HINT = "in part mode only the objects of the part, in the instance that is shown, can be changed"

Move = Tuple[Dict, float, float]
"""An object and its new x and y (e.g. where it was dragged to)."""


class ObjectActions(QObject):
    """What the user does with the objects of the page of an `EditorState` (see the module)."""

    def __init__(self, editor: "EditorState"):
        super().__init__(editor)
        self._editor = editor
        self._paste_cascade = PasteCascade()

    def is_movable(self, obj: Dict) -> bool:
        """
        Objects whose position is a template or a percentage can't be dragged: it would replace them with pixels. Included
        objects can't be changed at all, except for those of the part in part mode.
        """
        editor = self._editor
        return editor.editing.read_only_reason(obj) is None and not editor.session.has_computed_position(obj)

    def report_locked(self, objects: Sequence[Dict]):
        """Explain why objects can't be moved: in the status bar, and next to the first of them."""
        objects = self._changeable(objects, "Moving")
        if not objects:
            return
        editor = self._editor
        names = ", ".join(object_name(obj) for obj in objects)
        editor.status.failed.emit(f"Moving {names}", LOCKED_POSITION_HINT)
        first = objects[0]
        reasons = "\n".join(editor.session.computed_position_reasons(first))
        editor.show_message(first, f"{object_name(first)} can't be moved:\n{reasons}\n{LOCKED_POSITION_FIX}")

    def _changeable(self, objects: Sequence[Dict], action: str) -> List[Dict]:
        """:return: the objects that can be changed; why the others can't is shown (see `report_included`)"""
        included = [obj for obj in objects if self._editor.editing.read_only_reason(obj) is not None]
        if included:
            self.report_included(included, action)
        return [obj for obj in objects if not any(obj is other for other in included)]

    def report_included(self, objects: Sequence[Dict], action: str):
        """Explain why included objects can't be changed: in the status bar, and next to the first of them."""
        editor = self._editor
        names = ", ".join(object_name(obj) for obj in objects)
        hint = INCLUDED_HINT if editor.part_mode is None else PART_MODE_HINT
        editor.status.failed.emit(f"{action} {names}", hint)
        first = objects[0]
        reason = editor.editing.read_only_reason(first)
        editor.show_message(first, f"{object_name(first)} can't be changed here:\n{reason}")

    def _selection(self) -> List[Dict]:
        """The selected objects, none outside of edit mode."""
        return list(self._editor.selected) if self._editor.edit_mode else []

    def use_pixel_positions(self):
        """Replace the templates and percentages in x and y of the selected objects with pixels, so they can be moved."""
        editor = self._editor
        objects = self._changeable(self._selection(), "Using pixels for")
        if not objects:
            return
        if editor.part_mode is not None:
            session = editor.session
            answer = editor.dialogs.ask(
                "Use pixels in the part",
                "This writes the pixels of this instance into the part: every instance of the part gets the same x and y.",
                YES_CANCEL,
            )
            # the dialog waited in an event loop: the tab may show something else now
            if answer != YES or editor.session is not session:
                return
            objects = [obj for obj in objects if any(obj is selected for selected in editor.selected)]
            if not objects:
                return
        with editor.session.edit(self._describe("Use pixels for x/y of", objects)):
            for obj in objects:
                editor.editing.use_pixel_position(obj)

    def move(self, moves: Sequence[Move]):
        """
        Objects were dragged (the preview): one step, in whole pixels (the preview's coordinates are reals). Objects that
        can't be moved (see `is_movable`) are left where they are, and why is explained: their templates are never replaced.
        """
        locked = [obj for obj, _x, _y in moves if not self.is_movable(obj)]
        if locked:
            self.report_locked(locked)
        moves = [(obj, x, y) for obj, x, y in moves if not any(obj is other for other in locked)]
        if not moves:
            return
        with self._editor.session.edit(self._describe("Move", [obj for obj, _x, _y in moves])):
            for obj, x, y in moves:
                self._move(obj, int(x), int(y))

    def nudge_selected(self, dx: int, dy: int):
        editor = self._editor
        objects = self._selection()
        if not objects:
            return
        locked = [obj for obj in objects if not self.is_movable(obj)]
        if locked:
            self.report_locked(locked)
        movable = [obj for obj in objects if not any(obj is other for other in locked)]
        # pressing the keys again and again is one step
        nudged = ("nudge", tuple(sorted(editor.session.object_uid(obj) for obj in movable)))
        with editor.session.edit(self._describe("Move", movable), merge_key=nudged):
            for obj in movable:
                self._move(obj, geometry_value(obj, "x") + dx, geometry_value(obj, "y") + dy)

    def _move(self, obj: Dict, x: int, y: int):
        self._editor.editing.set_source_value(obj, "x", x)
        self._editor.editing.set_source_value(obj, "y", y)

    @staticmethod
    def _describe(action: str, objects: Sequence[Dict]) -> str:
        """:return: e.g. "Move p1b2" or "Move 3 objects", for the undo history"""
        if len(objects) == 1:
            return f"{action} {object_name(objects[0])}"
        return f"{action} {len(objects)} objects"

    def add(self, widget_type: OpenHASPWidgetType):
        editor = self._editor
        component = editor.target_component
        if component is None:
            return
        if not editor.edit_mode:
            editor.set_edit_mode(True)

        parent_id = self._parent_for(widget_type)
        if widget_type == OpenHASPWidgetType.TAB and parent_id is None:
            editor.status.failed.emit("Adding a tab", "A tab belongs to a tabview: add a tabview to this page first")
            return
        try:
            obj_id = next_free_id(editor.working_objects, editor.current_index)
        except ValueError as ex:
            editor.status.failed.emit(f"Adding a {widget_type}", error_text(ex))
            return
        screen = editor.pages_data.device.config.openhasp_config_manager.device.screen
        obj = create_object(
            widget_type,
            page=editor.current_index,
            obj_id=obj_id,
            screen_width=screen.width,
            screen_height=screen.height,
            parent_id=parent_id,
        )
        editor.editing.add_object(component, obj)

    def _parent_for(self, widget_type: OpenHASPWidgetType) -> Optional[int]:
        """The object a new object belongs to: a tab goes into the last tabview of the page."""
        if widget_type != OpenHASPWidgetType.TAB:
            return None
        objects = [obj for objects in self._editor.working_objects.values() for obj in objects]
        return last_tabview_id(objects, self._editor.current_index)

    def duplicate_selected(self):
        editor = self._editor
        # their templates need the variables of their instance
        objects = self._changeable(self._selection(), "Duplicating")
        if not objects:
            return
        with editor.session.edit(self._describe("Duplicate", objects)):
            for obj in objects:
                try:
                    editor.editing.duplicate_object(obj)
                except ValueError as ex:
                    editor.status.failed.emit(f"Duplicating {object_name(obj)}", error_text(ex))
                    break

    def copy_selected(self):
        """
        Copy the selected objects (with the objects inside of them) to the clipboard, as JSONL with their templates. Not the
        included ones: their templates need the variables of their instance.
        """
        editor = self._editor
        objects = self._selection()
        if not objects:
            return
        if editor.part_mode is not None:
            names = ", ".join(object_name(obj) for obj in objects)
            editor.status.failed.emit(
                f"Copying {names}", "the objects of a part need the variables of their instance: duplicate them instead"
            )
            return
        objects = self._changeable(objects, "Copying")
        if not objects:
            return
        objects = with_descendants(editor.page_objects, objects)
        objects = [obj for obj in objects if not editor.session.is_included(obj)]
        QGuiApplication.clipboard().setText(objects_to_text([editor.session.source_of(obj) for obj in objects]))
        self._paste_cascade.reset()

    def paste(self, position: Optional[Tuple[int, int]] = None):
        """
        Paste the objects of the clipboard into the file for new objects: at `position` (where the mouse is over the plate),
        otherwise next to the originals. Pasting again to the same spot moves the copies a bit further each time.
        """
        editor = self._editor
        component = editor.target_component
        if component is None:
            return
        text = QGuiApplication.clipboard().text()
        sources = objects_from_text(text)
        if not sources:
            editor.status.failed.emit("Pasting", "the clipboard holds no openHASP objects (JSONL)")
            return
        if not editor.edit_mode:
            editor.set_edit_mode(True)

        screen = editor.pages_data.device.config.openhasp_config_manager.device.screen
        try:
            editor.editing.paste_objects(
                component,
                sources,
                page=editor.current_index,
                screen=(screen.width, screen.height),
                position=position,
                offset=self._paste_cascade.next_offset(text, position),
            )
        except (ValueError, TemplateError) as ex:
            editor.status.failed.emit("Pasting", error_text(ex))

    def remove_selected(self):
        editor = self._editor
        objects = self._changeable(self._selection(), "Removing")
        if not objects:
            return
        session = editor.session
        names = ", ".join(object_name(obj) for obj in objects)
        answer = editor.dialogs.ask(
            "Remove objects" if len(objects) > 1 else "Remove object", f"Remove {names} from the page?", YES_CANCEL
        )
        # the dialog waited in an event loop: the tab may show something else now
        if answer != YES or editor.session is not session:
            return
        objects = [obj for obj in objects if any(obj is selected for selected in editor.selected)]
        if not objects:
            return
        with session.edit(self._describe("Remove", objects)):
            for obj in objects:
                editor.editing.remove_object(obj)
