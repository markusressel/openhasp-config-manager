// A placeholder of the view until Phase 2 of the move to Qt Quick builds it (`docs/qt-quick-migration.md`,
// "Contracts for Phase 2"). Its backend (`app.properties`) shows it with `toolWindows.provide`; its root gets the `app`.
import QtQuick
import Ohcm.Window

PartPlaceholder {
    part: "properties"
    icon: "tune-vertical"
    text: "The properties of the selected objects come here"
}
