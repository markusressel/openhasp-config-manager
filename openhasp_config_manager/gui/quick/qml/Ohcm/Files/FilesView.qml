// A placeholder of the view until Phase 2 of the move to Qt Quick builds it (`docs/qt-quick-migration.md`,
// "Contracts for Phase 2"). Its backend (`app.files`) shows it with `toolWindows.provide`; its root gets the `app`.
import QtQuick
import Ohcm.Window

PartPlaceholder {
    part: "files"
    icon: "file-tree-outline"
    text: "The files of the config directory come here"
}
