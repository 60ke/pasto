"""Desktop integration. KWin observes/restores focus; portals authorize input."""
import asyncio
import json
import os
import tempfile
import traceback
import threading
import uuid
import xml.etree.ElementTree as ET
from dbus_next.introspection import Node
from pathlib import Path
from dbus_next import Variant, Message, MessageType
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, method
from PySide6.QtCore import QObject, Signal

BUS='io.github.sixtyke.Pasto'
PATH='/io/github/sixtyke/Pasto'
PORTAL='org.freedesktop.portal.Desktop'
PORTAL_PATH='/org/freedesktop/portal/desktop'

PASTE_SHORTCUTS={'Ctrl+V','Ctrl+Shift+V','Meta+V','Shift+Ins','Shift+Insert'}
SAFE_SHORTCUT='Ctrl+Alt+Space'

def validate_shortcut(text):
    if text in PASTE_SHORTCUTS:
        raise ValueError('此组合键用于系统粘贴（含 Mac 键位映射），请改用 Ctrl+Alt+Space 等其他组合键')

class API(ServiceInterface):
    def __init__(self, owner):super().__init__(BUS);self.owner=owner
    @method()
    def Toggle(self):self.owner.toggle.emit()
    @method()
    def Focus(self, ident:'s', app:'s'):
        self.owner.focus.emit(ident,app)
        self.owner.focused=ident
    @method()
    def Show(self):self.owner.show.emit()
    @method()
    def EnableDirect(self):self.owner.requestInput.emit()
    @method()
    def State(self) -> 's':
        return json.dumps(dict(self.owner.snapshot,focused=self.owner.focused,direct=bool(self.owner.session),geometry=getattr(self.owner,'geometry',None)))
    @method()
    def SetPanelEdge(self, edge:'s'):self.owner.edgeRequested.emit(edge)
    @method()
    def SetShortcut(self, shortcut:'s'):self.owner.shortcutRequested.emit(shortcut)
    @method()
    def ScreenError(self, message:'s'):self.owner.status.emit('屏幕定位失败：'+message)
    @method()
    def ScreenArea(self,x:'i',y:'i',w:'i',h:'i'):self.owner.areaReady.emit(x,y,w,h)
    @method()
    def Positioned(self,generation:'i',x:'i',y:'i',w:'i',h:'i'):
        self.owner.geometry=[x,y,w,h];self.owner.positioned.emit(generation,x,y,w,h)
    @method()
    def Geometry(self,x:'i',y:'i',w:'i',h:'i'):self.owner.geometry=[x,y,w,h]
    @method()
    def ActivateItem(self, ident:'s', paste:'b', plain:'b'):
        self.owner.activateItem.emit(ident,paste,plain)

class Desktop(QObject):
    toggle=Signal();show=Signal();requestInput=Signal();activateItem=Signal(str,bool,bool);focus=Signal(str,str);status=Signal(str);authorized=Signal(bool);ready=Signal();shortcutChanged=Signal(str);positioned=Signal(int,int,int,int,int);areaReady=Signal(int,int,int,int);edgeRequested=Signal(str);shortcutRequested=Signal(str)
    def __init__(self, parent=None, data=None):
        super().__init__(parent);self.loop=None;self.bus=None;self.session=None;self.remote=None;self.focused='';self.busy=False;self.kwscript=None;self.snapshot={}
        self.token_path=Path(data)/'portal-token.json' if data else None
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def run(self):
        self.loop=asyncio.new_event_loop();asyncio.set_event_loop(self.loop)
        try:self.loop.run_until_complete(self.connect())
        except Exception as e:
            traceback.print_exc();self.status.emit('桌面连接失败：'+str(e))
        self.loop.run_forever()
    def submit(self, coro):
        if self.loop:asyncio.run_coroutine_threadsafe(self.guarded(coro),self.loop)
    async def guarded(self,coro):
        try:await coro
        except Exception as e:
            traceback.print_exc();self.status.emit(str(e))
    async def interface(self,dest,path,name):
        reply=await self.bus.call(Message(destination=dest,path=path,interface='org.freedesktop.DBus.Introspectable',member='Introspect'))
        if reply.message_type==MessageType.ERROR:raise RuntimeError(reply.body[0])
        root=ET.fromstring(reply.body[0])
        # Some portal interfaces contain hyphenated property names. Parse only
        # the interface we use rather than failing on unrelated introspection.
        for child in list(root):
            if child.tag!='interface' or child.get('name')!=name:root.remove(child)
        intro=Node.parse(ET.tostring(root,encoding='unicode'))
        return self.bus.get_proxy_object(dest,path,intro).get_interface(name)
    async def connect(self):
        self.bus=await MessageBus().connect()
        await self.bus.request_name(BUS);self.bus.export(PATH,API(self))
        self.kwin=await self.interface('org.kde.KWin','/Scripting','org.kde.kwin.Scripting')
        script=f'''function report() {{
          var w=workspace.activeWindow;
          if(w) callDBus("{BUS}","{PATH}","{BUS}","Focus",String(w.internalId),String(w.resourceClass));
        }}
        workspace.windowActivated.connect(report); report();
        registerShortcut("PastoShowHistory","Pasto：剪贴板历史","Meta+Shift+V",function() {{
          callDBus("{BUS}","{PATH}","{BUS}","Toggle");
        }});'''
        await self.kwin.call_unload_script('pasto-linux')
        runtime=Path(os.environ.get('XDG_RUNTIME_DIR','/tmp'))/'pasto-linux';runtime.mkdir(mode=0o700,exist_ok=True)
        self.script_path=runtime/'focus.js';self.script_path.write_text(script)
        sid=await self.load_script(self.script_path,'pasto-linux')
        if sid<0:raise RuntimeError('KWin 脚本加载失败')
        await self.kwin.call_start()
        self.accel=await self.interface('org.kde.kglobalaccel','/kglobalaccel','org.kde.KGlobalAccel')
        from PySide6.QtGui import QKeySequence
        keys=await self.accel.call_shortcut(['kwin','PastoShowHistory','KWin','Pasto：剪贴板历史'])
        if keys:
            current=QKeySequence(keys[0]).toString(QKeySequence.PortableText)
            if any(QKeySequence(key).toString(QKeySequence.PortableText) in PASTE_SHORTCUTS for key in keys):
                await self.set_shortcut(SAFE_SHORTCUT,QKeySequence(SAFE_SHORTCUT)[0].toCombined())
            else:self.shortcutChanged.emit(current)
        self.ready.emit();self.status.emit('已就绪')
        if self.token_path and self.token_path.exists():self.loop.create_task(self.guarded(self.enable_input()))
    async def load_script(self,path,name):
        reply=await self.bus.call(Message(destination='org.kde.KWin',path='/Scripting',interface='org.kde.kwin.Scripting',member='loadScript',signature='ss',body=[str(path),name]))
        if reply.message_type==MessageType.ERROR:raise RuntimeError(reply.body[0])
        return reply.body[0]
    async def set_shortcut(self, text, key):
        validate_shortcut(text)
        action=['kwin','PastoShowHistory','KWin','Pasto：剪贴板历史']
        owner=await self.accel.call_action(key)
        if owner and owner[:2]!=action[:2]:
            raise RuntimeError('快捷键已被占用：'+(owner[-1] or owner[1]))
        await self.accel.call_set_foreign_shortcut(action,[key])
        actual=await self.accel.call_shortcut(action)
        if actual!=[key]:raise RuntimeError('系统未接受快捷键，原设置保持不变')
        self.shortcutChanged.emit(text);self.status.emit('快捷键已保存：'+text)
    async def resolve_area(self):
        # Only the compositor knows the current global pointer on Wayland.
        path=self.script_path.parent/('screen-'+uuid.uuid4().hex+'.js')
        path.write_text('try { var p=workspace.cursorPos; var output=workspace.activeScreen; '
            'for (var s of workspace.screens) { var g=s.geometry; if(p.x>=g.x && p.x<g.x+g.width && p.y>=g.y && p.y<g.y+g.height) { output=s; break; } } '
            'var r=workspace.clientArea(KWin.MaximizeArea,output,workspace.currentDesktop); '
            'callDBus("'+BUS+'","'+PATH+'","'+BUS+'","ScreenArea",Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)); } catch(e) { callDBus("'+BUS+'","'+PATH+'","'+BUS+'","ScreenError",String(e)); }')
        old_path=getattr(self,'screen_path',None)
        if old_path:old_path.unlink(missing_ok=True)
        self.screen_path=path
        previous=getattr(self,'screen_script',None)
        if previous:await self.kwin.call_unload_script(previous)
        self.screen_script='pasto-screen-'+uuid.uuid4().hex
        sid=await self.load_script(path,self.screen_script)
        if sid<0:raise RuntimeError('KWin 面板脚本加载失败')
        # Start newly loaded scripts through the manager: IDs can be reused
        # after unloading scripts, so addressing Script<id> is unreliable.
        await self.kwin.call_start()
    async def place(self, geometry, generation):
        # KWin owns Wayland window positions; Qt setPosition alone is not enough.
        x,y,w,h=geometry
        path=self.script_path.parent/'place.js'
        script='for (var w of workspace.windowList()) { if (String(w.resourceClass) === '+json.dumps(BUS)+' && String(w.caption) === "Pasto") {'
        script+='let panel=w; function reportGeometry() { var g=panel.frameGeometry; callDBus("'+BUS+'","'+PATH+'","'+BUS+'","Positioned",'+str(generation)+',Math.round(g.x),Math.round(g.y),Math.round(g.width),Math.round(g.height)); } '
        script+='panel.frameGeometryChanged.connect(reportGeometry); panel.frameGeometry='+json.dumps(dict(x=x,y=y,width=w,height=h))+'; workspace.activeWindow=panel; reportGeometry(); break; } }'
        path.write_text(script)
        await self.kwin.call_unload_script('pasto-place')
        sid=await self.load_script(path,'pasto-place')
        if sid<0:raise RuntimeError('KWin 面板脚本加载失败')
        # Start newly loaded scripts through the manager: IDs can be reused
        # after unloading scripts, so addressing Script<id> is unreliable.
        await self.kwin.call_start()
    async def request(self, interface, method_name, *args, options=None):
        token='pasto_'+uuid.uuid4().hex
        opts=dict(options or {});opts['handle_token']=Variant('s',token)
        path='/org/freedesktop/portal/desktop/request/'+self.bus.unique_name[1:].replace('.','_')+'/'+token
        result=self.loop.create_future()
        def handler(msg):
            if msg.message_type==MessageType.SIGNAL and msg.path==path and msg.member=='Response' and not result.done():result.set_result(msg.body)
        self.bus.add_message_handler(handler)
        # Explicit match before the request avoids losing fast responses.
        rule=f"type='signal',interface='org.freedesktop.portal.Request',path='{path}'"
        await self.bus.call(Message(destination='org.freedesktop.DBus',path='/org/freedesktop/DBus',interface='org.freedesktop.DBus',member='AddMatch',signature='s',body=[rule]))
        try:
            await getattr(interface,'call_'+method_name)(*args,opts)
            code,data=await asyncio.wait_for(result,180)
            if code!=0:raise RuntimeError('系统授权未完成，仍可使用“复制”')
            return data
        finally:
            self.bus.remove_message_handler(handler)
            await self.bus.call(Message(destination='org.freedesktop.DBus',path='/org/freedesktop/DBus',interface='org.freedesktop.DBus',member='RemoveMatch',signature='s',body=[rule]))
    async def enable_input(self):
        if self.busy or self.session:return
        self.busy=True
        try:
            self.remote=await self.interface(PORTAL,PORTAL_PATH,'org.freedesktop.portal.RemoteDesktop')
            data=await self.request(self.remote,'create_session',options={'session_handle_token':Variant('s','pasto_'+uuid.uuid4().hex)})
            session=data['session_handle'].value
            options={'types':Variant('u',1),'persist_mode':Variant('u',2)}
            if self.token_path and self.token_path.exists():
                token=json.loads(self.token_path.read_text()).get('token')
                if token:options['restore_token']=Variant('s',token)
            await self.request(self.remote,'select_devices',session,options=options)
            # Start signature puts parent_window before the options dictionary.
            data=await self.request(self.remote,'start',session,'')
            if not data.get('devices',Variant('u',0)).value&1:raise RuntimeError('未获得键盘权限')
            self.session=session
            if self.token_path and data.get('restore_token'):
                temp=self.token_path.with_suffix('.tmp');temp.write_text(json.dumps({'token':data['restore_token'].value}));temp.chmod(0o600);temp.replace(self.token_path)
            session_interface=await self.interface(PORTAL,session,'org.freedesktop.portal.Session')
            session_interface.on_closed(self.closed)
            self.authorized.emit(True);self.status.emit('直接粘贴已启用')
        finally:self.busy=False
    def closed(self,*args):
        self.session=None;self.authorized.emit(False);self.status.emit('键盘授权会话已关闭')
    async def restore(self,ident):
        # UUID-only identifier is embedded into a small one-shot KWin script.
        uuid.UUID(ident.strip('{}'))
        path=self.script_path.parent/'restore.js'
        path.write_text('for (var w of workspace.windowList()) { if (String(w.internalId) === '+json.dumps(ident)+') { workspace.activeWindow = w; break; } }')
        await self.kwin.call_unload_script('pasto-restore')
        sid=await self.load_script(path,'pasto-restore')
        if sid<0:raise RuntimeError('无法恢复目标窗口')
        await self.kwin.call_start()
        for _ in range(25):
            if self.focused==ident:break
            await asyncio.sleep(.04)
        if self.focused!=ident:raise RuntimeError('目标窗口未获得焦点；内容已复制，请手动粘贴')
        await asyncio.sleep(.15)
    async def paste(self,ident,terminal):
        if not self.session:raise RuntimeError('请先启用直接粘贴')
        await self.restore(ident)
        if self.focused!=ident:raise RuntimeError('焦点已改变，已取消自动粘贴')
        held=[]
        try:
            for key in ([29,42,47] if terminal else [29,47]):
                await self.remote.call_notify_keyboard_keycode(self.session,{},key,1);held.append(key)
            await asyncio.sleep(.04)
        finally:
            for key in reversed(held):await self.remote.call_notify_keyboard_keycode(self.session,{},key,0)
    async def stop(self):
        if self.session:
            api=await self.interface(PORTAL,self.session,'org.freedesktop.portal.Session');await api.call_close()
        if hasattr(self,'kwin'):
            await self.kwin.call_unload_script('pasto-linux');await self.kwin.call_unload_script('pasto-restore');await self.kwin.call_unload_script('pasto-place');await self.kwin.call_unload_script('pasto-screen')
        if getattr(self,'screen_script',None):await self.kwin.call_unload_script(self.screen_script)
        if getattr(self,'screen_path',None):self.screen_path.unlink(missing_ok=True)
        if self.bus:self.bus.disconnect()
