import QtQuick
import QtQuick.Controls
Button {
    id: control
    property string symbol: ""
    property bool selected: false
    property string dot: ""
    implicitHeight: 32
    implicitWidth: Math.max(32, implicitContentWidth+leftPadding+rightPadding)
    padding: 0; leftPadding: 12; rightPadding: 12
    hoverEnabled: true
    background: Rectangle { radius: height/2; color: control.selected ? "#e9e9eb" : control.down ? "#dddddf" : control.hovered ? "#f0f0f2" : "transparent" }
    contentItem: Item {
        implicitWidth: contents.implicitWidth; implicitHeight: 20
        Row {
        id: contents; anchors.centerIn: parent; spacing: 8
        Rectangle { visible: control.dot!==""; width: visible ? 10 : 0; height: 10; radius: 5; color: control.dot || "transparent"; anchors.verticalCenter: parent.verticalCenter }
        Canvas {
            visible: control.symbol!==""; width: visible ? 18 : 0; height: 18; anchors.verticalCenter: parent.verticalCenter
            onPaint: {
                var c=getContext("2d");c.reset();c.strokeStyle="#303034";c.lineWidth=1.7;c.lineCap="round";c.lineJoin="round";c.beginPath();
                if(control.symbol==="search"){c.arc(7.5,7.5,5.5,0,Math.PI*2);c.moveTo(12,12);c.lineTo(17,17)}
                else if(control.symbol==="history"){c.arc(9,9,6.5,-2.6,2.8);c.moveTo(2,2);c.lineTo(2,6);c.lineTo(6,6);c.moveTo(9,5);c.lineTo(9,9);c.lineTo(12,11)}
                else if(control.symbol==="plus"){c.moveTo(9,2);c.lineTo(9,16);c.moveTo(2,9);c.lineTo(16,9)}
                else if(control.symbol==="pin"){c.moveTo(6,2);c.lineTo(12,2);c.lineTo(11,7);c.lineTo(14,10);c.lineTo(4,10);c.lineTo(7,7);c.closePath();c.moveTo(9,10);c.lineTo(9,17)}
                else if(control.symbol==="filter"){c.moveTo(2,4);c.lineTo(16,4);c.moveTo(4,9);c.lineTo(14,9);c.moveTo(7,14);c.lineTo(11,14)}
                c.stroke();
            }
        }
        Text { id: label; text: control.text; color: control.enabled ? "#29292c" : "#99999e"; font.pixelSize: 14; font.weight: control.selected ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
    }
    }
    ToolTip.visible: hovered && ToolTip.text!==""
}
