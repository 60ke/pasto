import QtQuick
import QtQuick.Controls
MenuItem {
    id: item
    property bool destructive: false
    implicitHeight: 32
    implicitWidth: Math.max(212, label.implicitWidth+52)
    leftPadding: 24; rightPadding: 20; topPadding: 0; bottomPadding: 0
    hoverEnabled: true
    background: Rectangle { radius: 7; color: item.highlighted && item.enabled ? "#1685f8" : "transparent" }
    contentItem: Text {
        id: label; text: item.text; textFormat: Text.PlainText; font.pixelSize: 13
        verticalAlignment: Text.AlignVCenter
        color: !item.enabled ? "#a3a3aa" : item.highlighted ? "white" : item.destructive ? "#d74343" : "#303037"
    }
    indicator: Text { x: 7; y: (parent.height-height)/2; text: item.checked ? "✓" : ""; font.pixelSize: 13; color: item.highlighted ? "white" : "#303037" }
    arrow: Text { x: parent.width-width-8; y: (parent.height-height)/2; visible: item.subMenu!==null; text: "›"; font.pixelSize: 20; color: item.highlighted ? "white" : "#777780" }
}
