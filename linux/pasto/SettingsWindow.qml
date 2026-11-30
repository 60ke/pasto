import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
Window {
    id: settings; objectName: "settings"; title: "Pasto 设置"; width: 680; height: 570; minimumWidth: 620; minimumHeight: 500; color: "#f6f3f2"
    property int page: 0
    function open() { show();raise();requestActivate() }
    RowLayout { anchors.fill: parent; spacing: 0
        Rectangle { Layout.preferredWidth: 178; Layout.fillHeight: true; color: "#fcfbfa"
            ColumnLayout { anchors.fill: parent; anchors.margins: 12; spacing: 6
                Label { text: "Pasto"; font.pixelSize: 19; font.bold: true; color: "#33333a"; padding: 10 }
                Repeater { model: ["通用", "隐私", "键盘快捷键", "数据与关于"]
                    Button { required property int index; required property string modelData; Layout.fillWidth: true; implicitHeight: 36; text: modelData
                        background: Rectangle { radius: 8; color: settings.page===index ? "#d6eaff" : parent.hovered ? "#efeded" : "transparent" }
                        contentItem: Text { text: parent.text; color: "#303038"; font.pixelSize: 13; verticalAlignment: Text.AlignVCenter; leftPadding: 12 }
                        onClicked: settings.page=index
                    }
                }
                Item { Layout.fillHeight: true }
                Label { text: "Linux "+Qt.application.version+" · 预览版"; color: "#99999e"; font.pixelSize: 11; padding: 10 }
            }
        }
        ScrollView { Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth; clip: true
            ColumnLayout { width: parent.width; spacing: 16
                Item { Layout.preferredHeight: 8 }
                Label { text: ["通用", "隐私", "键盘快捷键", "数据与关于"][settings.page]; font.pixelSize: 20; font.bold: true; Layout.leftMargin: 24 }
                ColumnLayout { visible: settings.page===0; Layout.fillWidth: true; Layout.margins: 24; spacing: 16
                    Frame { Layout.fillWidth: true; padding: 12; background: Rectangle { radius: 10; color: "#eeeae8" }
                        ColumnLayout { anchors.fill: parent
                            SettingToggle { text: "登录时打开"; checked: pasto.autostart; onToggled: pasto.toggleAutostart() }
                            SettingToggle { text: "暂停采集"; checked: pasto.paused; onToggled: pasto.pause() }
                        }
                    }
                    Label { text: "粘贴项目"; font.bold: true; color: "#45454c" }
                    Frame { Layout.fillWidth: true; padding: 12; background: Rectangle { radius: 10; color: "#eeeae8" }
                        ColumnLayout { anchors.fill: parent
                            RowLayout { Layout.fillWidth: true
                                Label { text: "双击或 Enter"; Layout.fillWidth: true }
                                Pill { text: "到当前应用"; selected: pasto.pasteToApp; onClicked: pasto.setPreference("pasteToApp",true) }
                                Pill { text: "到剪贴板"; selected: !pasto.pasteToApp; onClicked: pasto.setPreference("pasteToApp",false) }
                            }
                            SettingToggle { text: "始终以纯文本粘贴"; checked: pasto.plainByDefault; onToggled: function(value) {pasto.setPreference("plainByDefault",value)} }
                            Pill { visible: pasto.pasteToApp && !pasto.direct; text: "允许直接粘贴…"; onClicked: pasto.enableDirect() }
                        }
                    }
                    Label { text: "面板位置"; font.bold: true; color: "#45454c" }
                    RowLayout { Repeater { model: ["底部", "左侧", "右侧"]
                        Pill { required property int index; required property string modelData; text: modelData; selected: pasto.panelEdge===["bottom","left","right"][index]; onClicked: pasto.setPanelEdge(["bottom","left","right"][index]) }
                    } }
                    Label { text: "保留历史 · 未固定条数"; font.bold: true; color: "#45454c" }
                    RowLayout { Repeater { model: [100,1000,5000]
                        Pill { required property int modelData; text: modelData.toLocaleString(); selected: pasto.historyLimit===modelData; onClicked: pasto.setHistoryLimit(modelData) }
                    } }
                    Label { text: "Pin 内容不受条数限制；新复制内容时执行清理。"; font.pixelSize: 11; color: "#88888e"; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Pill { text: "删除未固定历史…"; onClicked: clearHistory.open() }
                }
                ColumnLayout { visible: settings.page===1; Layout.fillWidth: true; Layout.margins: 24; spacing: 14
                    Label { text: "忽略以下应用"; font.bold: true }
                    Label { text: "每行填写一个应用标识，与卡片来源一致。列表保存后，对这些来源暂停记录。"; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#777780" }
                    TextArea { id: excluded; Layout.fillWidth: true; Layout.preferredHeight: 180; text: pasto.excludedApps; placeholderText: "例如：org.kde.konsole"; selectByMouse: true; wrapMode: Text.Wrap
                        background: Rectangle { color: "white"; radius: 8; border.color: "#dddde2" }
                    }
                    Pill { text: "保存忽略列表"; selected: true; onClicked: pasto.setExcludedApps(excluded.text) }
                    Label { text: "历史和授权令牌仅保存在本机。来源由活动窗口识别，并非所有应用都能提供精确来源。"; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#88888e"; font.pixelSize: 12 }
                }
                ColumnLayout { visible: settings.page===2; Layout.fillWidth: true; Layout.margins: 24; spacing: 18
                    Label { text: "显示 / 隐藏剪贴板"; font.bold: true }
                    Pill { id: recorder; objectName: "shortcutRecorder"; property bool recording: false; text: recording ? "请按组合键…" : pasto.shortcut; selected: true
                        onClicked: {recording=true;forceActiveFocus()}
                        Keys.onPressed: function(event) { if(!recording)return;event.accepted=true;if(event.key===Qt.Key_Escape){recording=false;return}var sequence=pasto.keySequence(event.key,event.modifiers);if(sequence){recording=false;pasto.saveShortcut(sequence)} }
                    }
                    Pill { text: "恢复默认快捷键"; onClicked: pasto.saveShortcut("Meta+Shift+V") }
                    Label { text: "面板内\n\nCtrl+F　搜索\nCtrl+C　复制选中项\nCtrl+P　固定到当前分组\n方向键　选择卡片\nEnter　复制或粘贴\nEsc　关闭弹层或收起面板"; color: "#64646d"; lineHeight: 1.2 }
                }
                ColumnLayout { visible: settings.page===3; Layout.fillWidth: true; Layout.margins: 24; spacing: 16
                    Label { text: "Pasto · Linux 预览版"; font.pixelSize: 17; font.bold: true }
                    Label { text: "本地剪贴板历史、分类筛选和 Pin 分组。\n支持导入 macOS Pasto 导出的 JSON 归档。"; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#666670" }
                    RowLayout { Pill { text: "导入归档…"; onClicked: pasto.importArchive() } Pill { text: "导出归档…"; onClicked: pasto.exportArchive() } }
                    Label { text: "数据目录：~/.local/share/Pasto\n\nOCR、Stack、MCP 与云同步尚未移植。"; wrapMode: Text.Wrap; Layout.fillWidth: true; color: "#88888e" }
                }
                Label { text: pasto.status; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.margins: 24; color: "#777780"; font.pixelSize: 11 }
            }
        }
    }
    Dialog { id: clearHistory; anchors.centerIn: parent; title: "删除未固定历史？"; modal: true; standardButtons: Dialog.Ok | Dialog.Cancel
        Label { text: "此操作不可撤销，所有 Pin 分组中的内容都会保留。" }
        onAccepted: pasto.clearUnpinned()
    }
    onVisibleChanged: if(!visible)recorder.recording=false
}
