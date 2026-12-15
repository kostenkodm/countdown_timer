import unittest
from core.indication import phase
from ui.design import LIGHT, DARK, contrast, normalize_theme

class IndicationTests(unittest.TestCase):
    def test_same_relative_thresholds(self):
        for duration in (60, 300, 1800):
            self.assertEqual(phase(duration,duration),"normal")
            self.assertEqual(phase(duration*.26,duration),"normal")
            self.assertEqual(phase(duration*.25,duration),"warning")
            self.assertEqual(phase(duration*.11,duration),"warning")
            self.assertEqual(phase(duration*.10,duration),"critical")
            self.assertEqual(phase(0,duration),"overtime")
            self.assertEqual(phase(-5,duration),"overtime")

    def test_disabled_and_custom(self):
        self.assertEqual(phase(1,60,enabled=False),"normal")
        self.assertEqual(phase(25,100,50,30),"critical")
        self.assertEqual(phase(45,100,50,30),"warning")
        self.assertEqual(phase(0,60,enabled=False),"overtime")

    def test_palette_contrast(self):
        for p in (LIGHT,DARK):
            for fg,bg in (("fg","bg"),("fg","surface"),("fg","hover"),("fg","pressed"),
                          ("muted","bg"),("muted","disabled"),("disabled_fg","disabled"),
                          ("accent_fg","accent"),("accent_fg","accent_hover"),
                          ("accent_fg","accent_pressed"),("warning","bg"),("critical","bg"),
                          ("danger","bg"),("success","bg")):
                self.assertGreaterEqual(contrast(p[fg],p[bg]),4.5,(fg,bg))
        self.assertEqual(normalize_theme("darkly"),"dark")
        self.assertEqual(normalize_theme("flatly"),"light")
