"""`KeyedListModel`: rows go, come or change in place by their keys, so the delegates of QML that stay are kept."""

from openhasp_config_manager.gui.quick.models import KEY, VALUES, KeyedListModel


class Recorder:
    """What a model told its views, as ("remove"|"insert"|"change", first, last)."""

    def __init__(self, model: KeyedListModel) -> None:
        self.model = model
        self.events: list[tuple[str, int, int]] = []
        model.rowsRemoved.connect(lambda _parent, first, last: self.events.append(("remove", first, last)))
        model.rowsInserted.connect(lambda _parent, first, last: self.events.append(("insert", first, last)))
        model.dataChanged.connect(lambda top, bottom, _roles: self.events.append(("change", top.row(), bottom.row())))


def rows(*keys: str, **values: int) -> list[tuple[str, dict]]:
    return [(key, {"value": values.get(key, 0)}) for key in keys]


def test_rows_that_stay_are_kept_and_only_the_changed_ones_change(qapp):
    model = KeyedListModel()
    model.show(rows("a", "b", "c"))
    recorder = Recorder(model)

    model.show(rows("a", "b", "d", "c", b=1))

    assert model.keys() == ["a", "b", "d", "c"]
    assert recorder.events == [("change", 1, 1), ("insert", 2, 2)]
    assert model.count == 4
    assert model.data(model.index(1), VALUES) == {"value": 1}
    assert model.data(model.index(2), KEY) == "d"


def test_rows_that_went_are_removed(qapp):
    model = KeyedListModel()
    model.show(rows("a", "b", "c", "d"))
    recorder = Recorder(model)

    model.show(rows("a", "d"))

    assert model.keys() == ["a", "d"]
    assert recorder.events == [("remove", 1, 2)]


def test_the_same_rows_tell_nothing(qapp):
    model = KeyedListModel()
    model.show(rows("a", "b"))
    recorder = Recorder(model)

    model.show(rows("a", "b"))

    assert recorder.events == []


def test_a_replaced_row_goes_and_the_new_one_comes(qapp):
    model = KeyedListModel()
    model.show(rows("a", "b", "c"))
    recorder = Recorder(model)

    model.show(rows("a", "x", "c"))

    assert model.keys() == ["a", "x", "c"]
    assert recorder.events == [("remove", 1, 1), ("insert", 1, 1)]


def test_qml_reads_the_key_and_the_row(qapp):
    model = KeyedListModel()
    model.show(rows("a"))

    assert {bytes(name) for name in model.roleNames().values()} == {b"key", b"row"}
    assert model.data(model.index(5), KEY) is None
