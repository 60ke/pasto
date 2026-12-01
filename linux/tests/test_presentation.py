"""Window reveal waits for the compositor, including stale/cancelled replies."""
import os,tempfile,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickWindow
from pasto.app import Controller
class PresentationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.c=Controller(self.app,self.tmp.name,True);self.c.window=QQuickWindow()
  self.c._opening=True;self.c.open_in_area(1920,0,1920,1080)
 def tearDown(self):
  self.c.hide();self.app.processEvents();self.c.close();self.c.window.destroy();self.tmp.cleanup()
 def test_only_matching_geometry_reveals_content(self):
  c=self.c;generation=c._placement_id;geometry=c._expected_geometry
  self.assertFalse(c.panelReady)
  c.position_confirmed(generation,2500,200,geometry[2],geometry[3]);self.assertFalse(c.panelReady)
  c.position_confirmed(generation-1,*geometry);self.assertFalse(c.panelReady)
  c.position_confirmed(generation,*geometry);self.assertTrue(c.panelReady)
 def test_cancelled_show_stays_hidden(self):
  c=self.c;generation=c._placement_id;geometry=c._expected_geometry;c.hide()
  c.position_confirmed(generation,*geometry);self.assertFalse(c.panelReady);self.assertFalse(c.visible)
 def test_new_position_rejects_old_callback(self):
  c=self.c;generation=c._placement_id;geometry=c._expected_geometry;c.setPanelEdge('left')
  c.position_confirmed(generation,*geometry);self.assertFalse(c.panelReady)
  c.position_confirmed(c._placement_id,*c._expected_geometry);self.assertTrue(c.panelReady)

 def test_paste_shortcuts_cannot_replace_panel_shortcut(self):
  c=self.c;c.saveShortcut('Ctrl+Alt+Space')
  for key in ['Ctrl+V','Ctrl+Shift+V','Meta+V','Shift+Insert']:
   c.saveShortcut(key);self.assertEqual(c.shortcut,'Ctrl+Alt+Space')
  c.saveShortcut('Meta+Shift+V');self.assertEqual(c.shortcut,'Meta+Shift+V')
