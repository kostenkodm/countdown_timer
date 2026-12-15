"""Independent native alpha overlays; Tk owns only the control panel."""
import os
import json
import time
import logging
from core import windows
from core.indication import phase
from core.layered import LayeredWindow
from core.render import text_image, progress_image

logger = logging.getLogger("TransparentTimer")


class OverlayMixin:
    def create_timer_window(self):
        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        p = self.timer_pos or {"x": w//2-100, "y": h//2-40}
        q = self.progress_pos or {"x": w//2-self.progress_width//2, "y": h//2+52}
        self.timer_window = LayeredWindow(p["x"], p["y"], self.save_position)
        try:
            self.progress_window = LayeredWindow(q["x"], q["y"], self.save_progress_position)
        except Exception:
            self.timer_window.close()
            raise
        self._text_key = self._progress_key = None
        self._timer_text = "00:00"
        self._render_text(force=True)
        self._draw_progress(force=True)
        self.toggle_timer_visibility()

    def _pixels(self, window):
        return max(10, round(self.font_size * windows.dpi_for(window) / 72))

    def _render_text(self, text=None, color=None, force=False):
        if text is not None:
            self._timer_text = text
        color = color or (self._active_color() if self.running or self.paused else self.fg_idle)
        pixels = self._pixels(self.timer_window)
        key = (self._timer_text, color, self.font_family, self.font_weight, pixels,
               self.opacity, self.outline_width, self.text_shadow, self.text_plate)
        if (force or self.timer_window.visible) and (force or key != self._text_key):
            image = text_image(self._timer_text, color, self.font_family, self.font_weight, pixels,
                               self.outline_width, self.text_shadow, self.text_plate)
            self.timer_window.render(image, self.opacity)
            self._text_key = key

    def load_progress_position(self):
        self.progress_position_path = os.path.join(os.path.dirname(self.settings_path), "progress_position.json")
        try:
            with open(self.progress_position_path, "r", encoding="utf-8") as file:
                p = json.load(file)
            self.progress_pos = {"x": int(p["x"]), "y": int(p["y"])}
        except (OSError, TypeError, ValueError, KeyError):
            self.progress_pos = None

    def save_progress_position(self, event=None):
        self.progress_pos = {"x": self.progress_window.x, "y": self.progress_window.y}
        self._write_position(self.progress_position_path, self.progress_pos)
        self._draw_progress(force=True)

    def _write_position(self, path, pos):
        try:
            with open(path + ".tmp", "w", encoding="utf-8") as file:
                json.dump(pos, file)
            os.replace(path + ".tmp", path)
        except OSError:
            logger.exception("Position save failed")

    def set_progress_option(self, key, value):
        if key == "progress_opacity":
            self.progress_opacity = max(0.1, min(1.0, float(value)))
        else:
            minimum, maximum = (120, 800) if key == "progress_width" else (4, 24)
            setattr(self, key, max(minimum, min(maximum, int(float(value)))))
        self._draw_progress(force=True)
        self.save_settings()

    def _sync_progress_visibility(self):
        visible = not self.overlays_hidden and (self.edit_overlays or (
            self.show_progress and self.active_mode not in ("Секундомер", "Часы") and (self.running or self.paused)))
        if visible and not self.progress_window.visible:
            self._draw_progress(force=True)
            self.progress_window.show()
            self._apply_locks()
        elif not visible:
            self.progress_window.hide()

    def _progress_dimensions(self):
        scale = windows.dpi_for(self.progress_window)/96
        length = max(1, round(self.progress_width*scale))
        thick = max(1, round(self.progress_thickness*scale))
        return (thick, length) if self.progress_vertical else (length, thick)

    def _resize_progress(self):
        self._draw_progress(force=True)

    def _active_phase(self):
        if self.active_mode == "Секундомер":
            return "normal"
        return phase(self._remaining_precise, self.initial_time,
                     self.warning_percent, self.critical_percent, self.warning_enabled)

    def _active_color(self):
        return {"normal": self.fg_positive, "warning": self.fg_warning,
                "critical": self.fg_critical, "overtime": self.fg_negative}[self._active_phase()]

    def _draw_progress(self, force=False):
        if not hasattr(self, "progress_window") or (not force and not self.progress_window.visible):
            return
        w, h = self._progress_dimensions()
        length, thickness = (h,w) if self.progress_vertical else (w,h)
        remaining = self._remaining_precise if self.progress_smooth else self.time_left
        if self.edit_overlays and not (self.running or self.paused):
            value, color = 0.65, self.fg_positive
        elif remaining < 0:
            value, color = min(1.0, -remaining/max(1,self.overtime_seconds)), self.fg_negative
        else:
            value = min(1.0, max(0.0, remaining/max(1,self.initial_time)))
            color = self._active_color()
        value = round(value*length)/length
        key = (length,thickness,value,color,self.progress_vertical,self.progress_reverse,
               self.progress_rounded,self.progress_track or self.edit_overlays,self.progress_ticks,self.progress_opacity)
        if force or key != self._progress_key:
            image = progress_image(*key[:4], *key[4:9])
            self.progress_window.render(image, self.progress_opacity)
            self._progress_key = key

    def toggle_clock_mode(self):
        self.show_clock = self.clock_var.get()
        self.save_settings()
        self.update_clock()

    def toggle_progress_bar(self):
        self.show_progress = self.progress_var.get()
        self._sync_progress_visibility()
        self.refresh_output_status()
        self.save_settings()

    def toggle_timer_visibility(self):
        self.hide_timer = self.hide_timer_var.get()
        self._refresh_timer_visibility()
        self.save_settings()

    def _refresh_timer_visibility(self):
        idle = not self.running and not self.paused and self.time_left == 0
        hide = self.overlays_hidden or (not self.edit_overlays and self.hide_timer and idle and self.mode != "Часы")
        if hide:
            self.timer_window.hide()
        elif not self.timer_window.visible:
            self._render_text(force=True)
            self.timer_window.show()
            self._apply_locks()

    def update_clock(self):
        if self.running or self.paused:
            return
        text = time.strftime("%H:%M:%S") if self.show_clock or self.mode == "Часы" else "00:00"
        self._render_text(text, self.fg_idle)
        self._refresh_panel_time()
        self._refresh_timer_visibility()
        self._sync_progress_visibility()

    def apply_settings(self):
        if not hasattr(self, "timer_window"):
            return
        self.font_size = int(self.font_scale.get())
        self.opacity = float(self.opacity_scale.get())
        self._render_text(force=True)
        self._draw_progress(force=True)
        self.refresh_preview()
        self.font_value_label.configure(text=str(self.font_size))
        self.opacity_value_label.configure(text=f"{round(self.opacity*100)}%")
        self.save_settings()

    def restore_overlays(self):
        try:
            areas = windows.monitors()
            for window in (self.timer_window, self.progress_window):
                x,y = windows.fit_position(window.x, window.y, window.width, window.height, areas)
                window.move(x,y)
            self._render_text(force=True)
            self._draw_progress(force=True)
        except Exception:
            logger.exception("Monitor restoration failed")

    def reset_timer_position(self):
        w,h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.timer_window.move((w-self.timer_window.width)//2,(h-self.timer_window.height)//2)
        self.progress_window.move((w-self.progress_window.width)//2,h//2+52)
        self.save_position()
        self.save_progress_position()

    def toggle_edit_overlays(self):
        self.edit_overlays = not self.edit_overlays
        if self.edit_overlays:
            self.overlays_hidden = False
            self.unlock_overlays()
        self._refresh_timer_visibility()
        self._sync_progress_visibility()
        self._draw_progress(force=True)
        self.edit_button.configure(text="Готово" if self.edit_overlays else "Размещение")
        self.screen_edit_button.configure(text="Завершить размещение" if self.edit_overlays else "Показать для размещения")
        if hasattr(self,"control_vars"):
            for key in ("timer_locked","progress_locked"):
                self.control_vars[key].set(getattr(self,key))

