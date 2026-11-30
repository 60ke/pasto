import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
Window {
    id: editor; objectName: "editor"; title: "Pasto · 编辑内容"
    width: 720; height: 540; minimumWidth: 480; minimumHeight: 360; color: "#f7f7f9"
    property string itemId: ""
    property string originalTitle: ""
    property string originalText: ""
    property bool rich: false
    readonly property bool dirty: name.text!==originalTitle || body.text!==originalText
    property string errorMessage: ""
    function openItem(id) {
        if(visible && dirty){if(itemId!==id)errorMessage="请先保存或取消当前修改。";raise();requestActivate();return}
        var record=pasto.editableItem(id);
        if(!record.id)return;
        itemId=id;originalTitle=record.title;originalText=record.text;name.text=record.title;body.text=record.text;rich=record.kind==="richText";errorMessage="";
        pasto.hide();show();raise();requestActivate();body.forceActiveFocus();
    }
    function save(copy) {
        if(!dirty){if(copy)pasto.copy(itemId,false,false);close();return}
        if(pasto.saveText(itemId,name.text,body.text)) {
            originalTitle=name.text;originalText=body.text;
            if(copy)pasto.copy(itemId,false,false);
            close();
        } else errorMessage=pasto.status;
    }
    ColumnLayout { anchors.fill: parent; anchors.margins: 24; spacing: 14
        RowLayout { Layout.fillWidth: true
            Label { text: "编辑内容"; font.pixelSize: 21; font.bold: true; color: "#292930"; Layout.fillWidth: true }
            Label { text: body.length.toLocaleString()+" 个字符"; color: "#909099"; font.pixelSize: 12 }
        }
        TextField { id: name; objectName: "editTitle"; Layout.fillWidth: true; placeholderText: "记录标题"; selectByMouse: true; font.pixelSize: 14; leftPadding: 12; rightPadding: 12; implicitHeight: 36
            background: Rectangle { color: "white"; radius: 8; border.color: name.activeFocus ? "#78b5f7" : "#dddde4" }
        }
        Label { visible: editor.rich; text: "修改正文后按纯文本保存，会移除 HTML / RTF 样式；仅改标题保留样式。"; color: "#8c6e36"; wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 12 }
        ScrollView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            TextArea { id: body; objectName: "editBody"; textFormat: TextEdit.PlainText; selectByMouse: true; wrapMode: TextEdit.Wrap; font.pixelSize: 15; padding: 14; color: "#303039"
                background: Rectangle { color: "white"; radius: 10; border.color: body.activeFocus ? "#78b5f7" : "#dddde4" }
            }
        }
        Label { visible: editor.errorMessage!==""; text: editor.errorMessage; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#c74b4b" }
        RowLayout { Layout.fillWidth: true
            Label { text: "修改后保留原记录的 Pin 分组"; color: "#909099"; font.pixelSize: 11; Layout.fillWidth: true }
            Pill { text: "取消"; onClicked: editor.close() }
            Pill { text: "保存"; objectName: "saveEdit"; selected: true; onClicked: editor.save(false) }
            Pill { text: "保存并复制"; onClicked: editor.save(true) }
        }
    }
    Shortcut { sequence: "Ctrl+S"; onActivated: editor.save(false) }
    Shortcut { sequence: "Escape"; enabled: !discard.visible; onActivated: editor.close() }
    onClosing: function(event) { if(dirty){event.accepted=false;discard.open()} }
    Dialog { id: discard; anchors.centerIn: parent; title: "放弃尚未保存的修改？"; modal: true; padding: 18
        background: Rectangle { color: "white"; radius: 14; border.color: "#dddde4" }
        Label { text: "原记录保持不变。"; color: "#777780" }
        footer: Row { spacing: 8; padding: 12
            Pill { text: "继续编辑"; selected: true; onClicked: discard.close() }
            Pill { text: "放弃修改"; onClicked: {editor.originalTitle=name.text;editor.originalText=body.text;discard.close();editor.close()} }
        }
    }
}
