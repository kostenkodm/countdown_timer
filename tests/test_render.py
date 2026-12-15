import unittest
from PIL import Image
from core.layered import LayeredWindow, AVAILABLE, premultiplied_bgra
from core.render import text_image, progress_image

class RenderTests(unittest.TestCase):
    def test_transparent_text(self):
        image = text_image("02:45", "#00ff00", "Consolas", "bold", 44)
        alpha = image.getchannel("A")
        self.assertEqual(alpha.getextrema(), (0,255))
        self.assertEqual(image.getpixel((0,0))[3], 0)
        self.assertTrue(any(0 < a < 255 for a in alpha.getdata()))
    def test_bgra(self):
        image = Image.new("RGBA", (1,1), (200,100,50,128))
        self.assertEqual(premultiplied_bgra(image), bytes((25,50,100,128)))
    def test_progress(self):
        for vertical in (False, True):
            image = progress_image(300, 8, .5, "#00ff00", vertical, False, False, False, False)
            self.assertEqual(image.size, (8,300) if vertical else (300,8))
            self.assertEqual(image.getchannel("A").getextrema(), (0,255))
        empty = progress_image(300, 8, 0, "#00ff00", track=False)
        self.assertIsNone(empty.getbbox())

    @unittest.skipUnless(AVAILABLE, "Windows desktop API")
    def test_native_window(self):
        win = LayeredWindow(20,20,lambda:None)
        try:
            win.render(Image.new("RGBA",(48,24),(30,120,50,128)),.8)
            win.render(Image.new("RGBA",(48,24),(20,20,20,255)))
            win.set_locked(True)
            win.set_locked(False)
            win.move(50,60)
            self.assertEqual((win.x,win.y,win.width,win.height),(50,60,48,24))
        finally:
            win.close()
