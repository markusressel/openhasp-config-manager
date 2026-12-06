// A placeholder of the view until Phase 2 of the move to Qt Quick builds it (`docs/qt-quick-migration.md`,
// "Contracts for Phase 2"). Its backend (`app.code`) shows it with `toolWindows.provide`; its root gets the `app`.
import QtQuick
import Ohcm.Window

PartPlaceholder {
    part: "code"
    icon: "code-braces"
    text: "The code editor comes here"
}
