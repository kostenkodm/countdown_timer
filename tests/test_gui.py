"""Windows GUI startup and basic overlay lifecycle."""
import os
import tempfile
import unittest
from unittest.mock import patch

@unittest.skipUnless(os.name == "nt", "Windows GUI")
class GuiTests(unittest.TestCase):
    def test_control_panel_and_overlay_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"APPDATA": folder}):
            import timer
            root = timer.ttk.Window(themename="flatly")
            app = None
            try:
                with patch.object(timer.Tray, "start"), patch.object(timer.TransparentTimer, "_start_hotkeys"):
                    app = timer.TransparentTimer(root)
                    root.update()
                    app.show_settings()
                    root.update()
                    app.settings_window.withdraw()
                    app.toggle_edit_overlays()
                    self.assertTrue(app.timer_window.visible)
                    self.assertTrue(app.progress_window.visible)
                    app.toggle_edit_overlays()
                    app.start_timer()
                    self.assertTrue(app.running)
                    self.assertTrue(app.progress_window.visible)
                    locks = (app.timer_locked, app.progress_locked)
                    positions = [(w.x, w.y) for w in (app.timer_window, app.progress_window)]
                    app.tray.ready.set()
                    try:
                        app.hide_panel()
                        root.update()
                        self.assertEqual(root.state(), "withdrawn")
                        self.assertTrue(app.timer_window.visible)
                        self.assertTrue(app.progress_window.visible)
                        self.assertTrue(app.running)
                        self.assertEqual(locks, (app.timer_locked, app.progress_locked))
                        self.assertEqual(positions, [(w.x, w.y) for w in (app.timer_window, app.progress_window)])
                        app.show_panel()
                        root.update()
                        self.assertEqual(root.state(), "normal")
                    finally:
                        app.tray.ready.clear()
                    app.pause_timer()
                    self.assertTrue(app.paused)
                    app.stop_timer()
                    self.assertFalse(app.running)
                    app.close()
                    app = None
            finally:
                if app:
                    app.close()
                else:
                    try:
                        root.destroy()
                    except timer.tk.TclError:
                        pass
            for handler in list(timer.logger.handlers):
                handler.close()
                timer.logger.removeHandler(handler)
