"""Render the actual QML settings and three panel layouts using synthetic data."""
import os,tempfile,time,shiboken6
from pathlib import Path
from PySide6.QtCore import QUrl,QObject,QMetaObject,Qt,QPoint,QPointF,Q_ARG
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from pasto.app import Controller,seed,ROOT
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
app=QApplication([])
def pump():
 for _ in range(35):app.processEvents();time.sleep(.01)
with tempfile.TemporaryDirectory() as data:
 c=Controller(app,data,True);seed(c.store);c.refresh()
 work=c.store.add_board('工作','#3576ed');ideas=c.store.add_board('灵感','#22b985')
 c.store.pin(c.items[1]['id'],work);c.store.pin(c.items[2]['id'],ideas);c.refresh()
 engine=QQmlApplicationEngine();engine.rootContext().setContextProperty('pasto',c);engine.load(QUrl.fromLocalFile(str(ROOT/'pasto/Main.qml')))
 assert engine.rootObjects();c.window=engine.rootObjects()[0]
 for edge in ['bottom','left','right']:
  c.setPanelEdge(edge);c.window.setWidth(1440 if edge=='bottom' else 360);c.window.setHeight(340 if edge=='bottom' else 900);c.window.show();pump()
  assert c.window.grabWindow().save('/tmp/pasto-'+edge+'-new.png')
 c._panel_ready=False;c.panelStateChanged.emit();pump()
 hidden=c.window.grabWindow();assert hidden.pixelColor(hidden.width()//2,hidden.height()//2).alpha()==0,'Unpositioned panel rendered visible pixels'
 c._panel_ready=True;c.panelStateChanged.emit();pump()
 shown=c.window.grabWindow();assert shown.pixelColor(shown.width()//2,shown.height()//2).alpha()>0
 c.setPanelEdge('bottom');c.window.setWidth(1440);c.window.setHeight(340);c.window.show();pump()
 QTest.mouseClick(c.window,Qt.RightButton,Qt.NoModifier,QPoint(310,150));pump()
 menu=c.window.property('activeContextMenu')
 assert menu and menu.property('visible'),'Right click did not open the card context menu'
 menuContent=menu.property('contentItem');menuWindow=menuContent.window()
 assert menuWindow.grabWindow().save('/tmp/pasto-context-menu.png')
 QMetaObject.invokeMethod(menu,'close')
 settings=c.window.findChild(QObject,'settings');assert settings
 QMetaObject.invokeMethod(settings,'open');pump()
 assert settings.grabWindow().save('/tmp/pasto-settings-new.png')
 settings.close();c.setPanelEdge('bottom');c.window.setWidth(1440);c.window.setHeight(340);pump()
 for name in ['filters','pinPicker']:
  popup=c.window.findChild(QObject,name);assert popup
  if name=='pinPicker':popup.setProperty('itemId',c.items[0]['id'])
  QMetaObject.invokeMethod(popup,'open');pump()
  content=popup.property('contentItem');popupWindow=content.window()
  assert popupWindow.grabWindow().save('/tmp/pasto-'+name+'.png')
  if name=='filters':
   point=content.mapToScene(QPointF(30,84)).toPoint();QTest.mouseClick(popupWindow,Qt.LeftButton,Qt.NoModifier,point);pump()
   assert c.items and all(item['kind']=='text' for item in c.items),'Type filter click failed'
   QTest.mouseClick(popupWindow,Qt.LeftButton,Qt.NoModifier,point);pump()
  if name=='pinPicker':
   point=content.mapToScene(QPointF(50,82)).toPoint();QTest.mouseClick(popupWindow,Qt.LeftButton,Qt.NoModifier,point);pump()
   assert c.boardMembership(popup.property('itemId'))==['favorites'],'Pin click did not update membership'
   assert popupWindow.grabWindow().save('/tmp/pasto-'+name+'.png')
  QMetaObject.invokeMethod(popup,'close')
 editor=c.window.findChild(QObject,'editor');assert editor
 ident=next(item['id'] for item in c.items if item['kind']=='text')
 QMetaObject.invokeMethod(editor,'openItem',Q_ARG('QVariant',ident));pump()
 body=editor.findChild(QObject,'editBody');name=editor.findChild(QObject,'editTitle');save=editor.findChild(QObject,'saveEdit')
 name.setProperty('text','编辑后的演示标题');body.setProperty('text','编辑后的完整正文\n保存后可继续复制与粘贴。');pump()
 assert editor.grabWindow().save('/tmp/pasto-editor.png')
 QTest.mouseClick(editor,Qt.LeftButton,Qt.NoModifier,save.mapToScene(QPointF(save.width()/2,save.height()/2)).toPoint());pump()
 assert not editor.isVisible();assert c.store.editable_item(ident)['text']=='编辑后的完整正文\n保存后可继续复制与粘贴。'
 assert c.keySequence(int(Qt.Key_K),int(Qt.ControlModifier.value|Qt.AltModifier.value))=='Ctrl+Alt+K'
 c.saveShortcut('Ctrl+Alt+K');assert c.shortcut=='Ctrl+Alt+K'
 c.saveShortcut('K');assert c.shortcut=='Ctrl+Alt+K'
 c.visible=True;c.focus('test-target','external-editor');assert c.target=='test-target'
 c.focus('own-window','io.github.sixtyke.Pasto');assert c.target=='test-target'
 shiboken6.delete(engine);c.window=None;c.close()
print('PASS: QML layouts, settings window and filter/Pin popups, editor save, rounded context menu, external focus tracking and shortcut validation')
