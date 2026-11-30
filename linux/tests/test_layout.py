import unittest
from pasto.layout import panel_geometry
class PanelGeometry(unittest.TestCase):
    def test_bottom_uses_monitor_offset_and_available_area(self):
        self.assertEqual(panel_geometry(-1920,24,1920,1056,'bottom'),(-1912,732,1904,340))
    def test_sides_match_edges(self):
        self.assertEqual(panel_geometry(1920,0,1920,1040,'left'),(1928,8,360,1024))
        self.assertEqual(panel_geometry(1920,0,1920,1040,'right'),(3472,8,360,1024))
    def test_small_display(self):
        self.assertEqual(panel_geometry(0,0,320,240,'bottom'),(8,8,304,224))
