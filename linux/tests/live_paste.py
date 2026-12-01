"""Exercise record activation, focus restoration and portal paste into a real Qt editor."""
import subprocess,time,json,ast,sqlite3,sys,tempfile,uuid
from pathlib import Path
from PySide6.QtCore import QMimeData, Qt
from PySide6.QtWidgets import QApplication,QTextEdit
base=['gdbus','call','--session','--dest','io.github.sixtyke.Pasto','--object-path','/io/github/sixtyke/Pasto','--method']
initial=json.loads(ast.literal_eval(subprocess.check_output(base+['io.github.sixtyke.Pasto.State'],text=True))[0])
if initial['visible']:
 subprocess.run(base+['io.github.sixtyke.Pasto.Toggle'],check=True,stdout=subprocess.DEVNULL);time.sleep(.2)
terminal='--terminal' in sys.argv
fixture_app='pasto-paste-test-terminal' if terminal else 'pasto-paste-test'
class PasteEditor(QTextEdit):
 def keyPressEvent(self,event):
  if terminal and event.key()==Qt.Key_V and event.modifiers()==(Qt.ControlModifier|Qt.ShiftModifier):
   self.paste();event.accept()
  elif terminal and event.key()==Qt.Key_V and event.modifiers()==Qt.ControlModifier:
   event.accept() # terminal targets require Ctrl+Shift+V
  else:super().keyPressEvent(event)
app=QApplication([]);app.setDesktopFileName(fixture_app)
window=PasteEditor();window.setWindowTitle('Pasto direct-paste verification');window.resize(600,220);window.show();window.activateWindow()
def pump(sec):
 end=time.monotonic()+sec
 while time.monotonic()<end:app.processEvents();time.sleep(.01)
pump(1)
original=app.clipboard().mimeData();saved={m:bytes(original.data(m)) for m in original.formats()} if original else {}
text='Pasto Linux 跨窗口直接粘贴验证 2026'
try:
 assert window.isActiveWindow(),'Test editor did not obtain focus'
 subprocess.run([str(Path.home()/'.config/toshy/.venv/bin/python'),'-c',"import evdev,time; u=evdev.UInput({evdev.ecodes.EV_KEY:[evdev.ecodes.KEY_LEFTSHIFT]},name='Pasto verification');time.sleep(.3);u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_LEFTSHIFT,1);u.syn();u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_LEFTSHIFT,0);u.syn();time.sleep(.2);u.close()"],check=True)
 pump(.3)
 mime=QMimeData();mime.setText(text);app.clipboard().setMimeData(mime);window.clear();pump(1)
 # Re-activate only our synthetic target before opening Pasto. Wayland focus
 # policies and concurrent desktop activity may have moved focus meanwhile.
 test_script='pasto-test-'+uuid.uuid4().hex
 with tempfile.NamedTemporaryFile(mode='w',suffix='.js') as script:
  script.write('for (var w of workspace.windowList()) { if(String(w.resourceClass)===' + json.dumps(fixture_app) + ') {workspace.activeWindow=w;break;} }');script.flush()
  kwin=['gdbus','call','--session','--dest','org.kde.KWin','--object-path','/Scripting','--method']
  subprocess.run(kwin+['org.kde.kwin.Scripting.loadScript',script.name,test_script],check=True,stdout=subprocess.DEVNULL)
  subprocess.run(kwin+['org.kde.kwin.Scripting.start'],check=True,stdout=subprocess.DEVNULL);pump(.2)
  subprocess.run(kwin+['org.kde.kwin.Scripting.unloadScript',test_script],check=True,stdout=subprocess.DEVNULL)
 assert window.isActiveWindow(),'Test editor did not obtain focus'
 if '--edited' in sys.argv:
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
  from pasto.store import Store
  store=Store(Path.home()/'.local/share/Pasto')
  ident=store.db.execute('SELECT id FROM items WHERE text=? ORDER BY updated DESC LIMIT 1',(text,)).fetchone()[0]
  text='Pasto 修改后的正文：编辑、保存、粘贴验证'
  store.edit_text(ident,'Pasto 编辑回归',text);store.db.close()
 subprocess.run(['gdbus','call','--session','--dest','io.github.sixtyke.Pasto','--object-path','/io/github/sixtyke/Pasto','--method','io.github.sixtyke.Pasto.Show'],check=True,stdout=subprocess.DEVNULL)
 pump(1);assert not window.isActiveWindow(),'Pasto did not activate'
 state=ast.literal_eval(subprocess.check_output(['gdbus','call','--session','--dest','io.github.sixtyke.Pasto','--object-path','/io/github/sixtyke/Pasto','--method','io.github.sixtyke.Pasto.State'],text=True))[0]
 state=json.loads(state);assert state['direct'],'Portal permission not active';assert state['targetApp']==fixture_app,repr(state)
 with sqlite3.connect('file:'+str(Path.home()/'.local/share/Pasto/history.sqlite3')+'?mode=ro',uri=True) as db:
  ident=db.execute('SELECT id FROM items WHERE text=? ORDER BY updated DESC LIMIT 1',(text,)).fetchone()[0]
 if '--keyboard' in sys.argv:
  assert state['visible'] and state['focused']!=state['target'],'Panel must have focus'
  subprocess.run([str(Path.home()/'.config/toshy/.venv/bin/python'),'-c',"import evdev,time; u=evdev.UInput({evdev.ecodes.EV_KEY:[evdev.ecodes.KEY_ENTER]},name='Pasto verification');time.sleep(.3);u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_ENTER,1);u.syn();u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_ENTER,0);u.syn();time.sleep(.2);u.close()"],check=True)
 else:
  subprocess.run(['gdbus','call','--session','--dest','io.github.sixtyke.Pasto','--object-path','/io/github/sixtyke/Pasto','--method','io.github.sixtyke.Pasto.ActivateItem',ident,'true','false'],check=True,stdout=subprocess.DEVNULL)
 pump(3)
 assert window.toPlainText()==text,'Direct paste did not reach the original editor'
 assert not json.loads(ast.literal_eval(subprocess.check_output(base+['io.github.sixtyke.Pasto.State'],text=True))[0])['visible'],'Paste reopened Pasto'
 print('PASS: Enter/activation -> focus restore -> portal '+('Ctrl+Shift+V' if terminal else 'Ctrl+V')+' -> original editor; panel stayed closed')
finally:
 mime=QMimeData()
 for m,b in saved.items():mime.setData(m,b)
 app.clipboard().setMimeData(mime);pump(.3);window.close()
