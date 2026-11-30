import QtQuick
import QtQuick.Controls
Menu {
    id: menu
    popupType: Popup.Window
    padding: 6
    implicitWidth: Math.max(224, contentItem.implicitWidth+12)
    background: Rectangle { radius: 12; color: "#fcfcfd"; border.color: "#d9d9df"; border.width: 1 }
    delegate: PanelMenuItem {}
}
