import unittest
from core.hotkeys import parse_hotkey
from core.windows import fit_position, monitor_index
from core.updater import is_newer


class ServicesTests(unittest.TestCase):
    def test_hotkey(self):
        self.assertEqual(parse_hotkey("Ctrl+Alt+Space"), (3, 32))
        self.assertEqual(parse_hotkey("Shift+F12"), (4, 0x7B))
        with self.assertRaises(ValueError):
            parse_hotkey("A")

    def test_negative_monitor(self):
        areas = [(0, 0, 1920, 1040, True), (-1920, 0, 0, 1040, False)]
        self.assertEqual(fit_position(-1500, 100, 300, 80, areas), (-1500, 100))
        self.assertEqual(fit_position(-1500, 100, 300, 80, areas[:1]), (810, 480))

    def test_current_monitor(self):
        areas = [(0, 0, 1920, 1040, True), (-1920, 0, 0, 1040, False)]
        self.assertEqual(monitor_index(-1500, 100, 300, 80, areas), 1)
        self.assertEqual(monitor_index(100, 100, 300, 80, areas), 0)
        self.assertEqual(monitor_index(-250, 100, 300, 80, areas), 1)

    def test_numeric_versions(self):
        self.assertTrue(is_newer("1.0.10", "1.0.9"))
        self.assertFalse(is_newer("1.0", "1.0.0"))
