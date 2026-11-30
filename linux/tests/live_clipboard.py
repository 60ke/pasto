"""Synthetic live Wayland roundtrip; keeps original clipboard formats in memory and restores."""
import os,sys,tempfile,time,subprocess
from pathlib import Path
from PySide6.QtCore import QMimeData,QProcess
from PySide6.QtWidgets import QApplication,QTextEdit
from PySide6.QtGui import QImage
ROOT=Path(__file__).resolve().parents[1]
app=QApplication([]);app.setDesktopFileName('pasto-clipboard-test')
window=QTextEdit();window.setWindowTitle('Pasto clipboard verification');window.resize(480,160);window.setPlainText('Pasto 测试窗口：正在验证合成数据，不读取其他窗口内容。');window.show();window.activateWindow()
proc=QProcess();proc.start(str(ROOT/'build/pasto-clipboard'));assert proc.waitForStarted(3000)
buf=bytearray();captured={};events=[];copied=0

def pump(seconds=.1):
 global buf,captured,copied
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  app.processEvents();buf.extend(bytes(proc.readAllStandardOutput()))
  while b'\n' in buf:
   line,_,rest=buf.partition(b'\n');buf=bytearray(rest)
   if line==b'BEGIN':captured={}
   elif line==b'END':events.append(captured);captured={}
   elif line==b'COPIED':copied+=1
   elif b'\t' in line:
    m,b=line.split(b'\t',1);captured[m.decode()]=bytes.fromhex(b.decode())
  time.sleep(.01)

def wait(predicate):
 deadline=time.monotonic()+6
 while time.monotonic()<deadline:
  pump()
  if predicate():return
 raise AssertionError('Wayland roundtrip timed out')

pump(1)
assert window.isActiveWindow(), 'Test editor did not obtain focus'
subprocess.run([str(Path.home()/'.config/toshy/.venv/bin/python'),'-c',"import evdev,time; u=evdev.UInput({evdev.ecodes.EV_KEY:[evdev.ecodes.KEY_LEFTSHIFT]},name='Pasto verification');time.sleep(.3);u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_LEFTSHIFT,1);u.syn();u.write(evdev.ecodes.EV_KEY,evdev.ecodes.KEY_LEFTSHIFT,0);u.syn();time.sleep(.2);u.close()"],check=True)
pump(.3)
# Save raw Qt formats while the test window owns focus. Never log clipboard data.
original=app.clipboard().mimeData();saved={m:bytes(original.data(m)) for m in original.formats()} if original else {}
try:
 events.clear();mime=QMimeData();mime.setData('text/plain;charset=utf-8','Pasto Linux 文字验证'.encode());mime.setData('text/html',b'<b>Pasto Linux test</b>');app.clipboard().setMimeData(mime)
 wait(lambda:any(e.get('text/html')==b'<b>Pasto Linux test</b>' for e in events));print('PASS background multi-format capture')
 events.clear();image=QImage(12,12,QImage.Format_RGB32);image.fill(0xff22aabb)
 mime=QMimeData();mime.setImageData(image);app.clipboard().setMimeData(mime)
 wait(lambda:any('image/png' in e for e in events));assert any(not QImage.fromData(e['image/png']).isNull() for e in events if 'image/png'in e);print('PASS image capture')
 events.clear();mime=QMimeData();mime.setText('Pasto concealed test');mime.setData('x-kde-passwordManagerHint',b'secret');app.clipboard().setMimeData(mime);pump(.8);assert not events;print('PASS concealed clipboard excluded')
 with tempfile.TemporaryDirectory(prefix='pasto-live-',dir=os.environ['XDG_RUNTIME_DIR']) as d:
  p=Path(d);(p/'0').write_bytes('Pasto 恢复格式验证'.encode());(p/'1').write_bytes(b'<i>Pasto restored</i>');(p/'manifest').write_text('text/plain;charset=utf-8\t0\ntext/html\t1\n')
  proc.write(('SET\t'+d+'\n').encode());wait(lambda:copied>0);pump(.3)
  current=app.clipboard().mimeData();assert bytes(current.data('text/html'))==b'<i>Pasto restored</i>';assert '恢复格式' in current.text();print('PASS multi-format restore to another Qt client')
 pump(.4);assert not events;print('PASS self-copy not captured')
finally:
 mime=QMimeData()
 for m,b in saved.items():mime.setData(m,b)
 app.clipboard().setMimeData(mime);pump(.3);proc.terminate();proc.waitForFinished(1000);window.close()
