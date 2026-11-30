import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root
    width: 1360; height: 420; visible: false
    title: "Pasto"; color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    readonly property bool vertical: pasto.panelEdge!=="bottom"
    property bool searching: false
    property real reveal: 1
    Connections { target: pasto; function onPresented() { root.reveal=0; slide.restart(); cards.forceActiveFocus() } }
    NumberAnimation { id: slide; target: root; property: "reveal"; from: 0; to: 1; duration: 190; easing.type: Easing.OutCubic }
    property var activeContextMenu: null
    property string boardId: ""
    property string kindId: ""
    property string sourceId: ""
    property int days: 0
    function applyFilter() { pasto.filterAdvanced(search.text, boardId, kindId, sourceId, days) }
    function selectedId() { return cards.currentIndex >= 0 && cards.currentIndex < pasto.items.length ? pasto.items[cards.currentIndex].id : "" }
    Shortcut { sequence: "Escape"; enabled: (!root.activeContextMenu || !root.activeContextMenu.visible) && !filters.visible && !pinPicker.visible && !boardDialog.visible && !deletion.visible && !deleteBoardDialog.visible; onActivated: pasto.hide() }
    Shortcut { sequence: "Ctrl+P"; enabled: pasto.panelReady; onActivated: { if(root.selectedId()) pasto.pin(root.selectedId()) } }
    Shortcut { sequence: "Ctrl+F"; enabled: pasto.panelReady; onActivated: {root.searching=true;search.forceActiveFocus()} }
    Shortcut { sequence: "Ctrl+C"; enabled: pasto.panelReady; onActivated: { if(root.selectedId()) pasto.copy(root.selectedId(), false, false) } }
    Rectangle {
        enabled: pasto.panelReady
        anchors.fill: parent; radius: 24; color: "#fcfcfd";
        opacity: pasto.panelReady ? 0.3+root.reveal*0.7 : 0
        transform: Translate { x: root.vertical ? (1-root.reveal)*(pasto.panelEdge==="left" ? -55 : 55) : 0; y: root.vertical ? 0 : (1-root.reveal)*60 } border.color: "#dce1e7"; border.width: 1
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 18; spacing: 10
            Item {
                Layout.fillWidth: true; Layout.preferredHeight: root.vertical ? 80 : 42
                RowLayout {
                    anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width-46, toolbar.implicitWidth); height: 36
                    RowLayout {
                        id: toolbar; visible: !root.searching || root.vertical; spacing: 4; Layout.fillWidth: true
                        Pill { symbol: "search"; ToolTip.text: "搜索 · Ctrl+F"; onClicked: { root.searching=!root.searching; if(root.searching) search.forceActiveFocus() } }
                        Flickable {
                            Layout.preferredWidth: Math.min(tabs.width, root.vertical ? root.width-170 : root.width-220)
                            Layout.preferredHeight: 34; contentWidth: tabs.width; clip: true
                            Row { id: tabs; spacing: 5
                                Pill { text: "剪贴板"; symbol: "history"; selected: root.boardId===""; onClicked: {root.boardId="";root.kindId="";root.sourceId="";root.days=0;search.clear();root.applyFilter()} }
                                Repeater { model: pasto.boards
                                    Pill { required property var modelData; text: modelData.name; dot: modelData.color; selected: root.boardId===modelData.id
                                        onClicked: {root.boardId=modelData.id;root.kindId="";root.sourceId="";root.days=0;search.clear();root.applyFilter()}
                                        MouseArea { anchors.fill: parent; acceptedButtons: Qt.RightButton; onClicked: {boardDialog.editId=modelData.id;boardName.text=modelData.name;boardDialog.chosenColor=modelData.color;boardDialog.open()} }
                                    }
                                }
                            }
                        }
                        Pill { symbol: "plus"; ToolTip.text: "新建分组"; onClicked: {boardDialog.editId="";boardName.clear();boardDialog.chosenColor="#3576ed";boardDialog.open()} }
                    }
                }
                Pill { anchors.right: parent.right; anchors.top: parent.top; text: "•••"; ToolTip.text: "设置与归档"; onClicked: more.popup()
                    PanelMenu { id: more
                        PanelMenuItem { text: "设置…"; onTriggered: {pasto.hide();settings.open()} }
                        PanelMenuItem { text: "分类筛选…"; onTriggered: filters.open() }
                        PanelMenuItem { text: pasto.paused ? "继续采集" : "暂停采集"; onTriggered: pasto.pause() }
                        PanelMenuItem { text: pasto.direct ? "直接粘贴已授权" : "启用直接粘贴…"; enabled: !pasto.direct; onTriggered: pasto.enableDirect() }
                        PanelMenuItem { text: "登录时启动"; checkable: true; checked: pasto.autostart; onTriggered: pasto.toggleAutostart() }
                        MenuSeparator {}
                        PanelMenuItem { text: "导入 Pasto 归档…"; onTriggered: pasto.importArchive() }
                        PanelMenuItem { text: "导出历史与分组…"; onTriggered: pasto.exportArchive() }
                        MenuSeparator {}
                        PanelMenuItem { text: "退出 Pasto"; onTriggered: pasto.quit() }
                    }
                }
                TextField {
                    id: search; visible: root.searching; anchors.top: parent.top; anchors.topMargin: root.vertical ? 44 : 2
                    anchors.left: parent.left; width: root.vertical ? parent.width-42 : parent.width-90
                    height: 32; placeholderText: "搜索复制记录…"; selectByMouse: true
                    background: Rectangle { radius: 16; color: "#f1f1f3"; border.color: search.activeFocus ? "#90bfff" : "#e7e7e9" }
                    leftPadding: 14; rightPadding: 14; onTextChanged: root.applyFilter()
                    Keys.onDownPressed: { cards.forceActiveFocus(); if(cards.count) cards.currentIndex=0 }
                    Keys.onEscapePressed: { root.searching=false; search.clear();cards.forceActiveFocus() }
                }
                Pill { anchors.right: parent.right; anchors.top: parent.top; anchors.rightMargin: root.searching && root.vertical ? 0 : 40; anchors.topMargin: root.searching && root.vertical ? 44 : 0; symbol: "filter"; selected: root.kindId!=="" || root.sourceId!=="" || root.days!==0; ToolTip.text: "分类筛选"; onClicked: filters.open() }
                Label { visible: root.vertical && !root.searching; anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; text: "↑ ↓ 选择 · Enter "+(pasto.pasteOnActivate ? "粘贴" : "复制"); font.pixelSize: 11; color: "#909096" }
            }
            Flow { Layout.fillWidth: true; Layout.preferredHeight: visible ? implicitHeight : 0; spacing: 4; visible: root.kindId!=="" || root.sourceId!=="" || root.days!==0 || root.boardId==="__pinned__"
                Pill { visible: root.kindId!==""; text: "类型 · "+root.kindId.split(',').length+"  ×"; selected: true; onClicked: {root.kindId="";root.applyFilter()} }
                Pill { visible: root.sourceId!==""; text: root.sourceId+"  ×"; selected: true; onClicked: {root.sourceId="";root.applyFilter()} }
                Pill { visible: root.days!==0; text: "最近 "+root.days+" 天  ×"; selected: true; onClicked: {root.days=0;root.applyFilter()} }
                Pill { visible: root.boardId==="__pinned__"; text: "已固定  ×"; selected: true; onClicked: {root.boardId="";root.applyFilter()} }
            }
            ListView {
                id: cards; Layout.fillWidth: true; Layout.fillHeight: true
                orientation: root.vertical ? ListView.Vertical : ListView.Horizontal; spacing: 18; clip: true; model: pasto.items
                boundsBehavior: Flickable.StopAtBounds; focus: true
                ScrollBar.horizontal: ScrollBar { policy: root.vertical ? ScrollBar.AlwaysOff : ScrollBar.AsNeeded }
                ScrollBar.vertical: ScrollBar { policy: root.vertical ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
                Keys.onReturnPressed: { if(root.selectedId()) pasto.copy(root.selectedId(),pasto.pasteOnActivate,false) }
                Keys.onEnterPressed: { if(root.selectedId()) pasto.copy(root.selectedId(),pasto.pasteOnActivate,false) }
                delegate: Rectangle {
                    id: card
                    required property var modelData
                    required property int index
                    width: root.vertical ? cards.width-8 : 232; height: root.vertical ? 246 : cards.height-8; radius: 18; color: "white"
                    border.width: cards.currentIndex===index ? 3 : 1
                    border.color: cards.currentIndex===index ? "#1684f8" : "#e4e8ed"
                    Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top; margins: 3 } height: 48; radius: 15; color: card.modelData.accent
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 13; color: parent.color }
                        Column { anchors.left: parent.left; anchors.leftMargin: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            Label { text: card.modelData.label; font.pixelSize: 16; font.bold: true; color: "white" }
                            Label { text: card.modelData.age; font.pixelSize: 12; color: "#f5ffffff" }
                        }
                        Image { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: 48; height: 48; source: card.modelData.appIcon; fillMode: Image.PreserveAspectFit; visible: source.toString()!=="" }

                    }
                    Image { anchors { top: parent.top; topMargin: 58; left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 43; margins: 15 }
                        visible: card.modelData.preview !== ""; source: card.modelData.preview; fillMode: Image.PreserveAspectFit; asynchronous: true }
                    Text { anchors { top: parent.top; topMargin: 60; left: parent.left; leftMargin: 16; right: parent.right; rightMargin: 16; bottom: parent.bottom; bottomMargin: 43 }
                        visible: card.modelData.preview === "" && card.modelData.swatch === ""; text: card.modelData.text || card.modelData.title
                        textFormat: Text.PlainText; wrapMode: Text.Wrap; elide: Text.ElideRight; color: "#263039"; font.pixelSize: 15; clip: true }
                    Rectangle { anchors.centerIn: parent; width: 84; height: 84; radius: 14; color: card.modelData.swatch || "transparent"; visible: card.modelData.swatch!==""; border.color: "#22000000" }
                    ToolTip.visible: cardMouse.containsMouse
                    ToolTip.delay: 650
                    ToolTip.text: card.modelData.source
                    Label { anchors { bottom: parent.bottom; bottomMargin: 16; left: parent.left; leftMargin: 16; right: parent.right; rightMargin: 16 }
                        horizontalAlignment: Text.AlignHCenter; text: card.modelData.kind==="color" ? card.modelData.text : card.modelData.kind==="image" ? card.modelData.source : card.modelData.details; elide: Text.ElideRight; color: "#84909b"; font.pixelSize: 11 }
                    MouseArea { id: cardMouse; hoverEnabled: true; anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: function(mouse) { cards.currentIndex=index; cards.forceActiveFocus(); if(mouse.button===Qt.RightButton) actions.popup() }
                        onDoubleClicked: pasto.copy(card.modelData.id,pasto.pasteOnActivate,false)
                    }
                    Pill { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8; symbol: "pin"; selected: card.modelData.pinned; visible: cardMouse.containsMouse || hovered || card.modelData.pinned
                        ToolTip.text: "Pin · 选择固定分组"; onClicked: {cards.currentIndex=card.index;pinPicker.itemId=card.modelData.id;pinPicker.open()}
                    }
                    PanelMenu { id: actions; objectName: "cardMenu"; onAboutToShow: root.activeContextMenu=actions
                        PanelMenuItem { text: "编辑内容…"; enabled: ["text","link","richText","color"].indexOf(card.modelData.kind)>=0; onTriggered: editor.openItem(card.modelData.id) }
                        MenuSeparator {}
                        PanelMenuItem { text: "复制"; onTriggered: pasto.copy(card.modelData.id,false,false) }
                        PanelMenuItem { text: "粘贴到原应用"; enabled: pasto.direct; onTriggered: pasto.copy(card.modelData.id,true,false) }
                        PanelMenuItem { text: "仅复制纯文本"; enabled: card.modelData.text!==""; onTriggered: pasto.copy(card.modelData.id,false,true) }
                        MenuSeparator {}
                        PanelMenu { title: "Pin 到分组"
                            Repeater { model: pasto.boards
                                PanelMenuItem { required property var modelData; text: modelData.name; checkable: true; checked: card.modelData.boardIDs.indexOf(modelData.id)>=0; onTriggered: pasto.pinTo(card.modelData.id,modelData.id) }
                            }
                        }
                        PanelMenuItem { text: "仅粘贴纯文本"; enabled: pasto.direct && card.modelData.text!==""; onTriggered: pasto.copy(card.modelData.id,true,true) }
                        PanelMenuItem { text: "删除记录"; destructive: true; onTriggered: { deletion.itemId=card.modelData.id; deletion.open() } }
                    }
                }
                Column { anchors.centerIn: parent; visible: cards.count===0; spacing: 10
                    Label { anchors.horizontalCenter: parent.horizontalCenter; text: search.text ? "没有找到这条记录" : "复制过的，留在这里。"; font.pixelSize: 19; color: "#344954" }
                    Label { anchors.horizontalCenter: parent.horizontalCenter; text: search.text ? "换个关键词或筛选条件试试" : "复制后，使用 "+pasto.shortcut+" 找回来"; color: "#84909b" }
                }
            }
            RowLayout { Layout.fillWidth: true
                Rectangle { width: 7; height: 7; radius: 4; color: pasto.paused ? "#e9a437" : "#22b28b" }
                Label { text: pasto.status; color: "#6e7e89"; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true }
                Label { visible: !root.vertical; text: "← → 选择     Enter " + (pasto.pasteOnActivate ? "粘贴" : "复制") + "     Esc 收起"; color: "#8b97a1"; font.pixelSize: 11 }
            }
        }
    }
    SettingsWindow { id: settings }
    EditorWindow { id: editor }
    Popup {
        id: filters; objectName: "filters"; popupType: Popup.Window; anchors.centerIn: parent; width: Math.min(520,root.width-24); height: 420; padding: 16; modal: true; focus: true
        background: Rectangle { color: "#ffffff"; radius: 16; border.color: "#dedee4" }
        ScrollView { anchors.fill: parent; contentWidth: availableWidth; clip: true
            ColumnLayout { width: parent.width; spacing: 10
                RowLayout { Layout.fillWidth: true
                    Label { text: "分类筛选"; font.pixelSize: 17; font.bold: true; Layout.fillWidth: true }
                    Pill { text: "清除"; onClicked: {root.kindId="";root.sourceId="";root.days=0;root.boardId="";root.applyFilter()} }
                    Pill { text: "完成"; selected: true; onClicked: filters.close() }
                }
                Label { text: "类型"; color: "#85858e"; font.bold: true }
                Flow { Layout.fillWidth: true; spacing: 5
                    Repeater { model: ["文本","图片","链接","富文本","文件","颜色"]
                        Pill { required property int index; required property string modelData; property string kind: ["text","image","link","richText","files","color"][index]; text: modelData; selected: root.kindId.split(',').indexOf(kind)>=0
                            onClicked: {var kinds=root.kindId ? root.kindId.split(',') : [];var i=kinds.indexOf(kind);if(i<0)kinds.push(kind);else kinds.splice(i,1);root.kindId=kinds.join(',');root.applyFilter()}
                        }
                    }
                }
                Label { text: "应用"; color: "#85858e"; font.bold: true }
                Flow { Layout.fillWidth: true; spacing: 5
                    Pill { text: "全部应用"; selected: root.sourceId===""; onClicked: {root.sourceId="";root.applyFilter()} }
                    Repeater { model: pasto.sources; Pill { required property string modelData; text: modelData; selected: root.sourceId===modelData; onClicked: {root.sourceId=modelData;root.applyFilter()} } }
                }
                Label { text: "Pin 分组"; color: "#85858e"; font.bold: true }
                Flow { Layout.fillWidth: true; spacing: 5
                    Pill { text: "全部已固定"; selected: root.boardId==="__pinned__"; onClicked: {root.boardId="__pinned__";root.applyFilter()} }
                    Repeater { model: pasto.boards; Pill { required property var modelData; text: modelData.name; dot: modelData.color; selected: root.boardId===modelData.id; onClicked: {root.boardId=modelData.id;root.applyFilter()} } }
                }
                Label { text: "时间"; color: "#85858e"; font.bold: true }
                Flow { Layout.fillWidth: true; spacing: 5
                    Repeater { model: ["不限","24 小时内","7 天内","30 天内"]
                        Pill { required property int index; required property string modelData; text: modelData; selected: root.days===[0,1,7,30][index]; onClicked: {root.days=[0,1,7,30][index];root.applyFilter()} }
                    }
                }
            }
        }
    }
    Popup {
        id: pinPicker; objectName: "pinPicker"; property string itemId: ""; property var memberships: []; anchors.centerIn: parent; width: Math.min(300,root.width-24); height: Math.min(280,root.height-24); padding: 16; modal: true; focus: true
        background: Rectangle { color: "white"; radius: 16; border.color: "#dddde3" }
        onOpened: memberships=pasto.boardMembership(itemId)
        Connections { target: pasto; function onChanged(){ if(pinPicker.visible)pinPicker.memberships=pasto.boardMembership(pinPicker.itemId) } }
        ColumnLayout { anchors.fill: parent; spacing: 10
            RowLayout { Layout.fillWidth: true; Label { text: "Pin 到分组"; font.bold: true; font.pixelSize: 17; Layout.fillWidth: true } Pill { text: "完成"; onClicked: pinPicker.close() } }
            Label { text: "可固定到多个分组，再点一次取消。"; color: "#88888e"; font.pixelSize: 11 }
            ListView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4; model: pasto.boards
                delegate: Pill { required property var modelData; width: ListView.view.width; text: (pinPicker.memberships.indexOf(modelData.id)>=0 ? "✓  " : "")+modelData.name; dot: modelData.color; selected: pinPicker.memberships.indexOf(modelData.id)>=0; onClicked: pasto.pinTo(pinPicker.itemId,modelData.id) }
            }
        }
    }
    Dialog { id: boardDialog; property string editId: ""; property string chosenColor: "#3576ed"; anchors.centerIn: parent; title: editId ? "编辑 Pin 分组" : "新建 Pin 分组"; modal: true; standardButtons: Dialog.NoButton
        background: Rectangle { radius: 16; color: "white"; border.color: "#dedee3" }
        footer: Row { spacing: 8; padding: 12; layoutDirection: Qt.RightToLeft
            Pill { text: "确定"; selected: true; onClicked: boardDialog.accept() }
            Pill { text: "取消"; onClicked: boardDialog.reject() }
        }
        ColumnLayout {
            TextField { id: boardName; placeholderText: "分组名称"; maximumLength: 60; Layout.fillWidth: true }
            Row { spacing: 4; Repeater { model: ["#3576ed","#fa5252","#f59e0b","#22b985","#9966cc"]
                Pill { required property string modelData; dot: modelData; selected: boardDialog.chosenColor===modelData; onClicked: boardDialog.chosenColor=modelData }
            } }
            Pill { text: "删除分组…"; visible: boardDialog.editId!=="" && boardDialog.editId!=="favorites"; onClicked: {deleteBoardDialog.itemId=boardDialog.editId;boardDialog.close();deleteBoardDialog.open()} }
        }
        onAccepted: { if(editId)pasto.updateBoard(editId,boardName.text,chosenColor);else pasto.createBoard(boardName.text,chosenColor);boardName.clear() }
    }
    Dialog { id: deletion; property string itemId: ""; anchors.centerIn: parent; title: "删除这条记录？"; modal: true; standardButtons: Dialog.NoButton
        background: Rectangle { radius: 16; color: "white"; border.color: "#dedee3" }
        footer: Row { spacing: 8; padding: 12; layoutDirection: Qt.RightToLeft
            Pill { text: "确定"; selected: true; onClicked: deletion.accept() }
            Pill { text: "取消"; onClicked: deletion.reject() }
        }
        Label { text: "收藏分组中的引用也会被删除。" }
        onAccepted: pasto.delete(itemId)
    }
    Dialog { id: deleteBoardDialog; property string itemId: ""; anchors.centerIn: parent; title: "删除这个分组？"; modal: true; standardButtons: Dialog.Ok | Dialog.Cancel
        Label { text: "只移除分组，历史记录和其他分组中的 Pin 均保留。" }
        onAccepted: {pasto.deleteBoard(itemId);if(root.boardId===itemId){root.boardId="";root.applyFilter()}}
    }

}
