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
                    app.change_theme("dark")
                    root.update()
                    self.assertEqual(root.style.theme_use(),"tt-dark")
                    self.assertEqual(root.style.lookup("Success.TButton","foreground"),"#FFFFFF")
                    app.change_theme("light")
                    root.update()
                    self.assertEqual(root.style.theme_use(),"tt-light")
                    for key in app.pages:
                        app.navigate(key)
                        root.update()
                        self.assertTrue(app.pages[key].winfo_ismapped())
                    app.navigate("timer")
                    root.update()
                    self.assertFalse(app.sidebar_open)
                    self.assertFalse(app.sidebar.winfo_ismapped())
                    self.assertLessEqual(root.winfo_width(), 470)
                    self.assertLessEqual(root.winfo_height(), 440)
                    self.assertLessEqual(app.page_host.winfo_reqheight(), app.page_canvas.winfo_height())
                    self.assertFalse(app.page_scroll.winfo_ismapped())
                    self.assertLessEqual(app.start_button.winfo_height(), 40)
                    def assert_grid():
                        root.update_idletasks()
                        quick = app.quick_time_buttons
                        adjust = app.adjust_buttons
                        self.assertEqual(len(adjust),4)
                        self.assertLessEqual(max(w.winfo_width() for w in quick)-min(w.winfo_width() for w in quick),1)
                        for upper,lower in zip(quick,adjust):
                            self.assertEqual((upper.winfo_x(),upper.winfo_width()),
                                             (lower.winfo_x(),lower.winfo_width()))
                        for upper,lower in ((app.start_button,app.edit_button),(app.stop_button,app.hide_window_button)):
                            self.assertEqual((upper.winfo_x(),upper.winfo_width()),
                                             (lower.winfo_x(),lower.winfo_width()))
                        self.assertEqual(app.start_button.winfo_height(),app.stop_button.winfo_height())
                        self.assertEqual(app.start_button.winfo_x(),quick[0].winfo_x())
                        self.assertEqual(app.stop_button.winfo_x(),quick[2].winfo_x())
                        self.assertEqual(app.stop_button.winfo_x()+app.stop_button.winfo_width(),
                                         quick[-1].winfo_x()+quick[-1].winfo_width())
                    assert_grid()
                    app.set_quick_duration(5)
                    app.adjust_buttons[0].invoke()
                    self.assertEqual(app.minutes_entry.get(),"04")
                    original_width = root.winfo_width()
                    app.menu_button.invoke()
                    root.update()
                    self.assertTrue(app.sidebar.winfo_ismapped())
                    self.assertTrue(app.sidebar_open)
                    assert_grid()
                    self.assertGreaterEqual(root.winfo_width(), 640)
                    self.assertTrue(app.nav_buttons["about"].winfo_ismapped())
                    self.assertLessEqual(app.nav_buttons["about"].winfo_y() + app.nav_buttons["about"].winfo_height(),
                                         app.sidebar.winfo_height())
                    app.nav_buttons["appearance"].invoke()
                    root.update()
                    self.assertEqual(app.title_label.cget("text"), "Внешний вид")
                    self.assertTrue(app.page_scroll.winfo_ismapped())
                    app.menu_button.invoke()
                    root.update()
                    self.assertFalse(app.sidebar.winfo_ismapped())
                    self.assertEqual(app.active_page, "appearance")
                    self.assertEqual(root.winfo_width(), original_width)
                    app.menu_button.invoke()
                    root.update()
                    app.nav_buttons["timer"].invoke()
                    root.update()
                    self.assertLessEqual(app.page_host.winfo_reqheight(), app.page_canvas.winfo_height())
                    self.assertFalse(app.page_scroll.winfo_ismapped())
                    app.menu_button.invoke()
                    root.update()
                    self.assertEqual(root.winfo_width(), original_width)
                    self.assertTrue(app.minutes_entry.winfo_ismapped())
                    app.toggle_edit_overlays()
                    self.assertTrue(app.timer_window.visible)
                    self.assertTrue(app.progress_window.visible)
                    app.toggle_edit_overlays()
                    app.set_quick_duration(5)
                    self.assertEqual(app.minutes_entry.get(), "05")
                    self.assertEqual(app.seconds_entry.get(), "00")
                    self.assertTrue(app.time_editor.winfo_ismapped())
                    app.start_timer()
                    root.update()
                    self.assertTrue(app.panel_time.winfo_ismapped())
                    self.assertFalse(app.time_editor.winfo_ismapped())
                    self.assertEqual(app.panel_time.cget("text"), "05:00")
                    self.assertLessEqual(app.page_host.winfo_reqheight(), app.page_canvas.winfo_height())
                    self.assertFalse(app.page_scroll.winfo_ismapped())
                    app.menu_button.invoke()
                    root.update()
                    self.assertTrue(app.running)
                    self.assertTrue(app.sidebar.winfo_ismapped())
                    app.menu_button.invoke()
                    root.update()
                    self.assertTrue(app.running)
                    self.assertTrue(app.progress_window.visible)
                    app.navigate("appearance")
                    root.update()
                    self.assertTrue(app.running)
                    app.navigate("timer")
                    root.update()
                    app.adjust_time(-240)
                    self.assertEqual(app._active_phase(),"warning")
                    app.adjust_time(-40)
                    self.assertEqual(app._active_phase(),"critical")
                    app.adjust_time(280)
                    self.assertEqual(app._active_phase(),"normal")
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
                    root.update()
                    self.assertTrue(app.time_editor.winfo_ismapped())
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

