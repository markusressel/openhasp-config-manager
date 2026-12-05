"""Helpers of the tests of the shared backends."""


def page_object(editor, obj_id: int, page: int = 9):
    return next(obj for obj in editor.page_objects if obj.get("page") == page and obj.get("id") == obj_id)


def component_key(editor, file_name: str) -> str:
    return next(component.key for component in editor.session.components if component.path.name == file_name)


def selected_ids(editor):
    return [obj.get("id") for obj in editor.selected]


def open_device(app, name: str):
    """Opens the tab of a device (loaded at once by `make_app`): :return: the tab"""
    app.tabs.openDevice(name)
    tab = app.tabs.active
    assert tab.name == name and tab.device is not None, tab.message
    return tab


def find_object(session, obj_id: int):
    return next(obj for objects in session.working_objects.values() for obj in objects if obj.get("id") == obj_id)
