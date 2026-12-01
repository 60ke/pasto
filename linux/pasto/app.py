import argparse
import asyncio
import base64
import hashlib
import json
import os
import shutil
import signal
import sys
import tempfile
import time
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QProcess, QTimer, QUrl, Qt, QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QIcon, QImage, QImageReader, QCursor, QKeySequence, QColor
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QFileDialog
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from . import __version__
from .store import Store, MAX_PAYLOAD
from .desktop import Desktop, validate_shortcut
from .layout import panel_geometry

ROOT=Path(__file__).resolve().parents[1]
ICON=ROOT/'assets/PastoIcon.png'
LABELS={'text':'文本','link':'链接','image':'图片','files':'文件','richText':'富文本','color':'颜色','unknown':'内容'}
COLORS={'text':'#e6b932','link':'#4383ee','image':'#00acbd','files':'#9466ce','richText':'#16b977','color':'#ee8651'}

class Controller(QObject):
    changed=Signal();statusChanged=Signal();settingsChanged=Signal();copied=Signal();presented=Signal();panelStateChanged=Signal()
    def __init__(self,app,data,demo=False):
        super().__init__();self.app=app;self.store=Store(data);self.demo=demo;self.window=None
        self._panel_area=None;self._opening=False;self._panel_ready=demo;self._placement_id=0;self._expected_geometry=None
        self._edge=self.store.setting('panelEdge','bottom');self._shortcut=self.store.setting('shortcut','Meta+Shift+V')
        self.source_filter='';self.days_filter=0
        self._rows=[];self.query='';self.board='';self.kind='';self._status='正在连接剪贴板…';self._paused=self.store.setting('paused',False)
        self._direct=False;self.target='';self.target_app='';self.visible=False;self._captured={};self._buffer=bytearray();self.requests=[];self.pending_action=None
        self.cache=Path(data)/'previews';self.cache.mkdir(mode=0o700,exist_ok=True)
        self.desktop=None;self.native=None
        if not demo:
            self.desktop=Desktop(self,data);self.desktop.areaReady.connect(self.open_in_area);self.desktop.edgeRequested.connect(self.setPanelEdge);self.desktop.shortcutRequested.connect(self.saveShortcut);self.desktop.shortcutChanged.connect(self.shortcut_saved);self.desktop.positioned.connect(self.position_confirmed);self.desktop.toggle.connect(self.toggle);self.desktop.show.connect(self.show)
            self.desktop.activateItem.connect(self.copy);self.desktop.requestInput.connect(self.enableDirect);self.desktop.focus.connect(self.focus);self.desktop.status.connect(self.set_status);self.desktop.authorized.connect(self.authorized)
            self.native=QProcess(self);self.native.setProgram(str(ROOT/'build/pasto-clipboard'))
            self.native.readyReadStandardOutput.connect(self.receive)
            self.native.readyReadStandardError.connect(self.helper_error)
            self.native.errorOccurred.connect(lambda _:self.set_status('剪贴板进程启动失败，请检查安装'))
            self.native.finished.connect(lambda *_:self.set_status('剪贴板监听已停止，请重启 Pasto'))
            self.native.start()
        else:self._status='演示数据 · 不读取系统剪贴板'
        self.refresh()
    @Property(str,notify=settingsChanged)
    def panelEdge(self):return self._edge
    @Property(str,notify=settingsChanged)
    def shortcut(self):return self._shortcut
    @Slot(str)
    def setPanelEdge(self,edge):
        if edge not in ('bottom','left','right'):return
        self._edge=edge;self.store.set_setting('panelEdge',edge);self.settingsChanged.emit()
        self.update_snapshot()
        if self.visible:self.position_panel()
    @Slot(int,int,result=str)
    def keySequence(self,key,modifiers):
        if key in (int(Qt.Key_Control),int(Qt.Key_Shift),int(Qt.Key_Alt),int(Qt.Key_Meta)):return ''
        return QKeySequence(key|modifiers).toString(QKeySequence.PortableText)
    @Slot(str)
    def saveShortcut(self,text):
        seq=QKeySequence.fromString(text,QKeySequence.PortableText)
        if seq.count()!=1 or not (seq[0].keyboardModifiers() & (Qt.ControlModifier|Qt.AltModifier|Qt.MetaModifier)):
            self.set_status('请选择包含 Ctrl、Alt 或 Meta 的组合键');return
        normalized=seq.toString(QKeySequence.PortableText)
        try:validate_shortcut(normalized)
        except ValueError as error:self.set_status(str(error));return
        if self.demo:self.shortcut_saved(normalized)
        else:self.desktop.submit(self.desktop.set_shortcut(normalized,seq[0].toCombined()))
    def shortcut_saved(self,text):
        self._shortcut=text;self.store.set_setting('shortcut',text);self.settingsChanged.emit();self.update_snapshot()
    @Property(bool,notify=panelStateChanged)
    def panelReady(self):return self._panel_ready
    def position_panel(self):
        if self._panel_area is None:
            r=QGuiApplication.primaryScreen().availableGeometry()
            area=(r.x(),r.y(),r.width(),r.height())
        else:area=self._panel_area
        geometry=panel_geometry(*area,self._edge)
        self._placement_id+=1;generation=self._placement_id
        self._expected_geometry=tuple(geometry);self._panel_ready=False;self.panelStateChanged.emit()
        x,y,w,h=geometry;self.window.setWidth(w);self.window.setHeight(h);self.window.setPosition(x,y)
        if self.desktop:
            QTimer.singleShot(60,lambda:self.desktop.submit(self.desktop.place(geometry,generation)) if self.visible and generation==self._placement_id else None)
            QTimer.singleShot(2000,lambda:self.placement_timeout(generation))
        else:QTimer.singleShot(0,lambda:self.position_confirmed(generation,*geometry))
    @Slot(int,int,int,int,int)
    def position_confirmed(self,generation,x,y,w,h):
        if not self.visible or generation!=self._placement_id or (x,y,w,h)!=self._expected_geometry or self._panel_ready:return
        self._panel_ready=True;self.panelStateChanged.emit();self.presented.emit();self.update_snapshot()
    def placement_timeout(self,generation):
        if generation==self._placement_id and self.visible and not self._panel_ready:
            self.hide();self.set_status('面板定位未完成，请重新呼出')
    @Property('QVariantList',notify=changed)
    def items(self):return self._rows
    @Property('QVariantList',notify=changed)
    def boards(self):return self.store.boards()
    @Property('QStringList',notify=changed)
    def sources(self):return self.store.sources()
    @Property(bool,notify=settingsChanged)
    def pasteOnActivate(self):return self._direct and self.store.setting('pasteToApp',True)
    @Property(bool,notify=settingsChanged)
    def pasteToApp(self):return self.store.setting('pasteToApp',True)
    @Property(bool,notify=settingsChanged)
    def plainByDefault(self):return self.store.setting('plainByDefault',False)
    @Property(int,notify=settingsChanged)
    def historyLimit(self):return self.store.setting('historyLimit',1000)
    @Property(str,notify=settingsChanged)
    def excludedApps(self):return '\n'.join(self.store.setting('excludedApps',[]))
    @Slot(str,bool)
    def setPreference(self,key,value):
        if key not in ('pasteToApp','plainByDefault'):return
        self.store.set_setting(key,value);self.settingsChanged.emit()
    @Slot(int)
    def setHistoryLimit(self,value):
        if value in (100,1000,5000):self.store.set_setting('historyLimit',value);self.settingsChanged.emit()
    @Slot(str)
    def setExcludedApps(self,text):
        self.store.set_setting('excludedApps',[s.strip() for s in text.splitlines() if s.strip()]);self.settingsChanged.emit();self.set_status('忽略应用列表已保存')
    @Slot()
    def clearUnpinned(self):
        self.store.clear_unpinned();self.refresh();self.set_status('已删除未固定的历史，Pin 内容已保留')
    @Property(str,notify=statusChanged)
    def status(self):return self._status
    @Property(bool,notify=settingsChanged)
    def paused(self):return self._paused
    @Property(bool,notify=settingsChanged)
    def direct(self):return self._direct
    @Property(bool,notify=settingsChanged)
    def autostart(self):return (Path.home()/'.config/autostart/io.github.sixtyke.Pasto.desktop').exists()
    def set_status(self,text):
        self._status=text;self.statusChanged.emit();self.update_snapshot()
    def update_snapshot(self):
        if self.desktop:self.desktop.snapshot=dict(status=self._status,target=self.target,targetApp=self.target_app,visible=self.visible,edge=self._edge,shortcut=self._shortcut,opening=self._opening,area=self._panel_area,panelReady=self._panel_ready,expectedGeometry=self._expected_geometry)
    def authorized(self,value):self._direct=value;self.settingsChanged.emit()
    @Slot(str,str)
    def focus(self,ident,app):
        if app!='io.github.sixtyke.Pasto':self.target=ident;self.target_app=app
        self.update_snapshot()
    def refresh(self):
        rows=self.store.rows(self.query,self.board,self.kind,self.source_filter,self.days_filter)
        for row in rows:
            row['label']=LABELS.get(row['kind'],'内容');row['accent']=COLORS.get(row['kind'],'#657891')
            row['appIcon']=''
            app_icon=QIcon(str(ICON)) if row['source']=='Pasto' else QIcon.fromTheme(row['source'].lower())
            if not app_icon.isNull():
                icon_path=self.cache/('app-'+hashlib.sha256((row['source']+(':green-white-v1' if row['source']=='Pasto' else '')).encode()).hexdigest()[:16]+'.png')
                if not icon_path.exists():app_icon.pixmap(64,64).save(str(icon_path))
                row['appIcon']=QUrl.fromLocalFile(str(icon_path)).toString()
            row['swatch']=row['text'].strip() if row['kind']=='color' and QColor(row['text'].strip()).isValid() else ''
            row['preview']='';row['details']=str(len(row['text']))+' 个字符';row['text']=row['text'][:4000]
            seconds=max(0,time.time()-row['updated']);row['age']='刚刚' if seconds<60 else (str(int(seconds//60))+' 分钟前' if seconds<3600 else time.strftime('%m-%d %H:%M',time.localtime(row['updated'])))
            if row['kind']=='image':
                path=self.cache/(row['id']+'.png')
                if not path.exists():
                    for mime,payload in self.store.payloads(row['id']).items():
                        if mime.startswith('image/'):
                            image=QImage.fromData(payload)
                            if not image.isNull():image.scaled(600,400,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(str(path));break
                if path.exists():row['preview']=QUrl.fromLocalFile(str(path)).toString()
        self._rows=rows;self.changed.emit()
    def helper_error(self):
        error=bytes(self.native.readAllStandardError()).decode(errors='replace').strip()
        if error:self.set_status('剪贴板：'+error[:180])
    def receive(self):
        self._buffer.extend(bytes(self.native.readAllStandardOutput()))
        if len(self._buffer)>MAX_PAYLOAD*3:self._buffer.clear();self._captured={};self.set_status('跳过过大的剪贴板数据');return
        while b'\n' in self._buffer:
            line,_,rest=self._buffer.partition(b'\n');self._buffer=bytearray(rest)
            if line==b'READY':self.set_status('正在记录')
            elif line==b'BEGIN':self._captured={}
            elif line==b'END':
                if not self._paused and self._captured and self.target_app not in self.store.setting('excludedApps',[]):
                    self.store.capture(self._captured,self.target_app or '未知应用');self.refresh()
                self._captured={}
            elif line==b'COPIED':
                self.set_status('已复制');self.copied.emit()
                if self.requests:shutil.rmtree(self.requests.pop(0),ignore_errors=True)
                action=self.pending_action;self.pending_action=None
                if action:
                    ident,terminal=action
                    if self.window:self.window.hide();self.visible=False
                    self.desktop.submit(self.desktop.paste(ident,terminal))
            elif line.startswith(b'ERROR\t'):self.pending_action=None;self.set_status(line[6:].decode(errors='replace'))
            elif b'\t' in line:
                mime,encoded=line.split(b'\t',1)
                try:self._captured[mime.decode()]=bytes.fromhex(encoded.decode())
                except (UnicodeError,ValueError):self._captured={}
    @Slot(str,str,str)
    def filter(self,query,board,kind):self.query=query;self.board=board;self.kind=kind;self.refresh()
    @Slot(str,str,str,str,int)
    def filterAdvanced(self,query,board,kind,source,days):
        self.query=query;self.board=board;self.kind=kind;self.source_filter=source;self.days_filter=days;self.refresh()
    @Slot(str,result='QVariantMap')
    def editableItem(self,ident):
        try:return self.store.editable_item(ident)
        except ValueError as e:self.set_status(str(e));return {}
    @Slot(str,str,str,result=bool)
    def saveText(self,ident,title,text):
        try:
            self.store.edit_text(ident,title,text);self.refresh();self.set_status('修改已保存');return True
        except ValueError as e:self.set_status(str(e));return False
    @Slot(str,result='QStringList')
    def boardMembership(self,ident):return [r[0] for r in self.store.db.execute('SELECT board_id FROM membership WHERE item_id=?',(ident,))]
    @Slot(str,str)
    def pinTo(self,ident,board):
        self.store.pin(ident,board);self.refresh()
    @Slot(str,str,str)
    def updateBoard(self,ident,name,color):
        try:self.store.update_board(ident,name,color);self.refresh()
        except ValueError as e:self.set_status(str(e))
    @Slot(str)
    def deleteBoard(self,ident):
        try:
            self.store.delete_board(ident)
            if self.board==ident:self.board=''
            self.refresh()
        except ValueError as e:self.set_status(str(e))
    @Slot(str,str)
    def createBoard(self,name,color):self.store.add_board(name,color);self.refresh()
    @Slot(str)
    def pin(self,ident):self.store.pin(ident,self.board or 'favorites');self.refresh()
    @Slot(str)
    def delete(self,ident):
        self.store.delete(ident);(self.cache/(ident+'.png')).unlink(missing_ok=True);self.refresh()
    @Slot(str)
    def addBoard(self,name):self.store.add_board(name);self.refresh()
    @Slot()
    def pause(self):self._paused=not self._paused;self.store.set_setting('paused',self._paused);self.settingsChanged.emit();self.set_status('采集已暂停' if self._paused else '正在记录')
    @Slot()
    def enableDirect(self):
        if self.desktop:self.set_status('请在系统对话框中允许键盘控制');self.desktop.submit(self.desktop.enable_input())
    @Slot(str,bool,bool)
    def copy(self,ident,paste=False,plain=False):
        if self.requests:self.set_status('正在复制，请稍候');return
        payloads=self.store.payloads(ident)
        plain=plain or self.plainByDefault
        if plain:payloads={m:b for m,b in payloads.items() if m.startswith('text/plain') or m=='UTF8_STRING'}
        if not payloads:self.set_status('这条记录没有可用的文本或剪贴板数据');return
        if self.demo:self.set_status('演示模式不会修改剪贴板');return
        if self.native.state()!=QProcess.Running:self.set_status('剪贴板服务未运行');return
        if paste and (not self._direct or not self.target):self.set_status('请先启用直接粘贴，并从目标应用唤出 Pasto');return
        supported={'text/plain','text/plain;charset=utf-8','UTF8_STRING','text/html','text/uri-list','image/png','image/jpeg','application/rtf','text/rtf','x-special/gnome-copied-files'}
        payloads={m:b for m,b in payloads.items() if m in supported}
        if not payloads:self.set_status('这条 macOS 记录的格式尚不支持在 Linux 粘贴');return
        runtime=Path(os.environ.get('XDG_RUNTIME_DIR',tempfile.gettempdir()));directory=Path(tempfile.mkdtemp(prefix='pasto-copy-',dir=runtime))
        manifest=[]
        for i,(mime,data) in enumerate(payloads.items()):(directory/str(i)).write_bytes(data);manifest.append(mime+'\t'+str(i))
        (directory/'manifest').write_text('\n'.join(manifest)+'\n');self.requests.append(directory)
        if paste:self.pending_action=(self.target,any(s in self.target_app.lower() for s in ('konsole','ghostty','kitty','alacritty','terminal','wezterm')))
        self.native.write(('SET\t'+str(directory)+'\n').encode())
    @Slot()
    def exportArchive(self):
        path,_=QFileDialog.getSaveFileName(None,'导出 Pasto 历史',str(Path.home()/'Documents/Pasto-history.json'),'JSON (*.json)')
        if path:
            try:self.store.export_archive(path);self.set_status('归档已导出')
            except Exception as e:self.set_status('导出失败：'+str(e))
    @Slot()
    def importArchive(self):
        path,_=QFileDialog.getOpenFileName(None,'导入 Pasto JSON 归档',str(Path.home()),'JSON (*.json);;所有文件 (*)')
        if path:
            try:n=self.store.import_archive(path);self.refresh();self.set_status(f'已导入 {n} 条记录；相同 ID 不覆盖')
            except Exception as e:self.set_status('导入失败：'+str(e))
    @Slot()
    def toggleAutostart(self):
        path=Path.home()/'.config/autostart/io.github.sixtyke.Pasto.desktop'
        if path.exists():path.unlink()
        else:
            path.parent.mkdir(parents=True,exist_ok=True);source=Path.home()/'.local/share/applications/io.github.sixtyke.Pasto.desktop'
            if source.exists():shutil.copy2(source,path)
            else:self.set_status('请先运行用户安装脚本');return
        self.settingsChanged.emit()
    @Slot()
    def hide(self):
        self._placement_id+=1;self._panel_ready=False;self.panelStateChanged.emit()
        self._opening=False
        if self.window:self.window.hide();self.visible=False;self.update_snapshot()
    @Slot()
    def show(self):
        if not self.window:return
        if self.visible:return
        self._opening=True;self.update_snapshot()
        if self.desktop:self.desktop.submit(self.desktop.resolve_area())
        else:
            r=QGuiApplication.primaryScreen().availableGeometry()
            self.open_in_area(r.x(),r.y(),r.width(),r.height())
    @Slot(int,int,int,int)
    def open_in_area(self,x,y,w,h):
        if not self._opening:return
        self._opening=False;self._panel_area=(x,y,w,h)
        self.visible=True;self.refresh()
        self.position_panel();self.window.show();self.window.raise_();self.window.requestActivate();self.window.requestUpdate();self.update_snapshot()
    @Slot()
    def toggle(self):self.hide() if self.visible or self._opening else self.show()
    @Slot()
    def quit(self):self.app.quit()
    def close(self):
        if self.native:self.native.terminate();self.native.waitForFinished(1000)
        for path in self.requests:shutil.rmtree(path,ignore_errors=True)
        if self.desktop and self.desktop.loop:
            try:asyncio.run_coroutine_threadsafe(self.desktop.stop(),self.desktop.loop).result(timeout=1)
            except Exception:pass
        self.store.db.close()

def seed(store):
    for text in ['好内容，随时回来读。','git status\ngit pull --ff-only','下一个好想法\n先记下来，稍后再整理。','https://github.com/60ke/pasto','这个方案可以，明天一起过一下。']:
        store.capture({'text/plain;charset=utf-8':text.encode()},'演示应用')
    icon=ICON
    if icon.exists():store.capture({'image/png':icon.read_bytes()},'Pasto')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data-dir');parser.add_argument('--demo',action='store_true');parser.add_argument('--background',action='store_true');parser.add_argument('--screenshot');parser.add_argument('--edge',choices=['bottom','left','right']);args=parser.parse_args()
    os.umask(0o077);os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
    app=QApplication(sys.argv);app.setApplicationName('Pasto');app.setApplicationVersion(__version__);app.setDesktopFileName('io.github.sixtyke.Pasto');app.setQuitOnLastWindowClosed(False)
    QImageReader.setAllocationLimit(128)
    data=Path(args.data_dir) if args.data_dir else Path(os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local/share')))/'Pasto'
    if args.demo and not args.data_dir:data=Path(tempfile.mkdtemp(prefix='pasto-demo-'))
    name='pasto-'+hashlib.sha256(str(data).encode()).hexdigest()[:16]
    sock=QLocalSocket();sock.connectToServer(name)
    if sock.waitForConnected(300):sock.write(b'show');sock.waitForBytesWritten(300);return 0
    QLocalServer.removeServer(name);server=QLocalServer();server.listen(name)
    controller=Controller(app,data,args.demo)
    if args.demo:seed(controller.store);controller.refresh()
    if args.edge:controller.setPanelEdge(args.edge)
    def incoming():
        connection=server.nextPendingConnection();controller.show();connection.disconnectFromServer()
    server.newConnection.connect(incoming)
    engine=QQmlApplicationEngine();engine.rootContext().setContextProperty('pasto',controller)
    engine.load(QUrl.fromLocalFile(str(ROOT/'pasto/Main.qml')))
    if not engine.rootObjects():return 1
    controller.window=engine.rootObjects()[0]
    def state_changed(state):
        if state==Qt.ApplicationInactive:
            QTimer.singleShot(150,lambda:controller.hide() if app.applicationState()==Qt.ApplicationInactive else None)
    app.applicationStateChanged.connect(state_changed)
    signal.signal(signal.SIGTERM,lambda *_:app.quit())
    signal.signal(signal.SIGINT,lambda *_:app.quit())
    heartbeat=QTimer();heartbeat.timeout.connect(lambda:None);heartbeat.start(500)
    icon=QIcon(str(ICON));app.setWindowIcon(icon)
    tray=QSystemTrayIcon(icon,app);tray.setToolTip('Pasto · 剪贴板历史');menu=QMenu()
    menu.addAction('打开 Pasto',controller.show);menu.addAction('暂停 / 继续采集',controller.pause);menu.addAction('退出',controller.quit)
    tray.setContextMenu(menu);tray.activated.connect(lambda why:controller.toggle() if why==QSystemTrayIcon.Trigger else None);tray.show()
    if not args.background:QTimer.singleShot(250,controller.show)
    if args.screenshot:
        def screenshot():controller.window.grabWindow().save(args.screenshot);app.quit()
        QTimer.singleShot(2500,screenshot)
    app.aboutToQuit.connect(controller.close)
    return app.exec()
if __name__=='__main__':raise SystemExit(main())
