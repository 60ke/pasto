import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
RowLayout {
    id: row
    property string text
    property bool checked: false
    signal toggled(bool value)
    Layout.fillWidth: true; spacing: 18
    Label { text: row.text; Layout.fillWidth: true; color: "#303037"; font.pixelSize: 13 }
    Switch {
        checked: row.checked; onToggled: row.toggled(checked)
        padding: 0; implicitWidth: 36; implicitHeight: 24
        indicator: Rectangle { x: 2; y: 4; width: 32; height: 18; radius: 9; color: parent.checked ? "#1685f8" : "#c8c8ce"
            Rectangle { x: parent.parent.checked ? 15 : 2; y: 2; width: 14; height: 14; radius: 7; color: "white"; Behavior on x { NumberAnimation { duration: 100 } } }
        }
    }
}
