import tkinter as tk
import tkinter.font as tkfont
import os
import json
import time
import logging
from core import windows

logger = logging.getLogger('TransparentTimer')


class OverlayMixin:
    def create_timer_window(self):
        """Часы и полоска в независимых окнах."""
        self.timer_window = tk.Toplevel(self.root)
        self.timer_window.overrideredirect(True)
        self.timer_window.attributes("-topmost", True)
        self.timer_window.attributes("-alpha", self.opacity)
        if self.timer_pos:
            x, y = int(self.timer_pos["x"]), int(self.timer_pos["y"])
        else:
            x = self.timer_window.winfo_screenwidth() // 2 - 150
            y = self.timer_window.winfo_screenheight() // 2 - 40
        self.timer_window.geometry(f"300x80{x:+d}{y:+d}")
        self.timer_label = tk.Label(
            self.timer_window, text="00:00",
            font=(self.font_family, self.font_size, self.font_weight),
            fg=self.fg_positive, bg=self.bg_color
        )
        self.timer_label.pack(expand=True, fill="both")
        self.timer_window.attributes("-transparentcolor", self.bg_color)
        self.timer_label.bind("<ButtonPress-1>", self.start_move_timer)
        self.timer_label.bind("<B1-Motion>", self.do_move_timer)
        self.timer_label.bind("<ButtonRelease-1>", lambda e: self.save_position())
        self.create_progress_window()
        self.toggle_timer_visibility()

    def create_progress_window(self):
        """Отдельное прозрачное окно с возможностью перетаскивания."""
        self.progress_window = tk.Toplevel(self.root)
        self.progress_window.withdraw()
        self.progress_window.overrideredirect(True)
        self.progress_window.attributes("-topmost", True)
        self.progress_window.attributes("-alpha", self.progress_opacity)
        self.progress_window.configure(bg=self.bg_color)
        if self.progress_pos:
            x, y = int(self.progress_pos["x"]), int(self.progress_pos["y"])
        else:
            x = self.timer_window.winfo_screenwidth() // 2 - self.progress_width // 2
            y = self.timer_window.winfo_screenheight() // 2 + 52
        w, h = self._progress_dimensions()
        self.progress_window.geometry(f"{w}x{h}{x:+d}{y:+d}")
        self.progress_canvas = tk.Canvas(
            self.progress_window, width=w, height=h,
            bg=self.bg_color, bd=0, highlightthickness=0
        )
        self.progress_canvas.pack(fill="both", expand=True)
        self.progress_canvas.bind("<ButtonPress-1>", self.start_move_progress)
        self.progress_canvas.bind("<B1-Motion>", self.do_move_progress)
        self.progress_canvas.bind("<ButtonRelease-1>", self.save_progress_position)
        self.progress_window.attributes("-transparentcolor", self.bg_color)
        self._draw_progress()

    def start_move_progress(self, event):
        self._progress_drag_x = event.x_root - self.progress_window.winfo_x()
        self._progress_drag_y = event.y_root - self.progress_window.winfo_y()

    def do_move_progress(self, event):
        x = event.x_root - self._progress_drag_x
        y = event.y_root - self._progress_drag_y
        if not self.progress_locked:
            windows.move(self.progress_window, x, y)

    def load_progress_position(self):
        self.progress_position_path = os.path.join(os.path.dirname(self.settings_path), "progress_position.json")
        try:
            with open(self.progress_position_path, "r", encoding="utf-8") as file:
                p = json.load(file)
            self.progress_pos = {"x": int(p["x"]), "y": int(p["y"])}
        except (OSError, TypeError, ValueError, KeyError):
            self.progress_pos = None

    def save_progress_position(self, event=None):
        self.progress_pos = {
            "x": self.progress_window.winfo_x(),
            "y": self.progress_window.winfo_y()
        }
        try:
            with open(self.progress_position_path, "w", encoding="utf-8") as file:
                json.dump(self.progress_pos, file)
        except OSError:
            pass

    def set_progress_option(self, key, value):
        if key == "progress_opacity":
            self.progress_opacity = max(0.1, min(1.0, float(value)))
            self.progress_window.attributes("-alpha", self.progress_opacity)
        else:
            minimum, maximum = (120, 800) if key == "progress_width" else (4, 24)
            setattr(self, key, max(minimum, min(maximum, int(float(value)))))
            self._resize_progress()
            self._draw_progress()
        self.save_settings()

    def _sync_progress_visibility(self):
        visible = self.show_progress and not self.overlays_hidden and self.active_mode != "Секундомер" and (self.running or self.paused)
        if visible and self.progress_window.state() == "withdrawn":
            self.progress_window.deiconify()
            self.progress_window.lift()
            if self.progress_pos:
                windows.move(self.progress_window, self.progress_pos["x"], self.progress_pos["y"])
            self._apply_locks()
        elif not visible and self.progress_window.state() != "withdrawn":
            self.progress_window.withdraw()

    def _progress_dimensions(self):
        short = max(22, self.progress_thickness + 12)
        return (short, self.progress_width) if self.progress_vertical else (self.progress_width, short)

    def _resize_progress(self):
        w, h = self._progress_dimensions()
        self.progress_window.geometry(f"{w}x{h}")
        self.progress_canvas.configure(width=w, height=h)

    def _active_color(self):
        if self.active_mode == "Секундомер":
            return self.fg_positive
        if self._remaining_precise <= 0:
            return self.fg_negative
        if self.warning_enabled:
            if self._remaining_precise <= self.critical_seconds:
                return self.fg_critical
            if self._remaining_precise <= self.warning_seconds:
                return self.fg_warning
        return self.fg_positive

    def _draw_progress(self):
        if not hasattr(self, "progress_canvas"):
            return
        canvas = self.progress_canvas
        length = self.progress_width
        width = self.progress_thickness
        short = max(22, width + 12)
        middle = short / 2
        dark = self.theme_name in ("darkly", "cyborg", "solar", "superhero", "vapor")
        track = "#414650" if dark else "#CED4DA"
        remaining = self._remaining_precise if self.progress_smooth else self.time_left
        if remaining < 0:
            value = min(1.0, -remaining / self.overtime_seconds)
            color = self.fg_negative
        else:
            value = min(1.0, max(0.0, remaining / max(1, self.initial_time)))
            color = self._active_color() if self.warning_enabled and remaining <= self.warning_seconds else self.style.colors.primary
        if not hasattr(self, "_track_item"):
            self._track_item = canvas.create_line(0, 0, 0, 0)
            self._fill_item = canvas.create_line(0, 0, 0, 0)
            self._tick_items = [canvas.create_line(0, 0, 0, 0) for _ in range(3)]
        inset = width / 2 if self.progress_rounded else 0
        start, end = inset, length - inset
        if self.progress_reverse:
            start, end = end, start
        def coords(a, b):
            return (middle, a, middle, b) if self.progress_vertical else (a, middle, b, middle)
        cap = "round" if self.progress_rounded else "butt"
        canvas.coords(self._track_item, *coords(start, end))
        canvas.itemconfigure(self._track_item, fill=track, width=width, capstyle=cap, state="normal" if self.progress_track else "hidden")
        canvas.coords(self._fill_item, *coords(start, start + (end - start) * value))
        canvas.itemconfigure(self._fill_item, fill=color, width=width, capstyle=cap, state="normal" if value > 0 else "hidden")
        for fraction, item in zip((0.25, 0.5, 0.75), self._tick_items):
            p = length * fraction
            bounds = (middle-width/2, p, middle+width/2, p) if self.progress_vertical else (p, middle-width/2, p, middle+width/2)
            canvas.coords(item, *bounds)
            canvas.itemconfigure(item, fill=self.style.colors.fg, state="normal" if self.progress_ticks else "hidden")

    def start_move_timer(self, event):
        """Начинает перемещение окна таймера."""
        self._drag_x = event.x
        self._drag_y = event.y

    def do_move_timer(self, event):
        """Перемещает окно таймера."""
        x = self.timer_window.winfo_x() + (event.x - self._drag_x)
        y = self.timer_window.winfo_y() + (event.y - self._drag_y)
        if not self.timer_locked:
            windows.move(self.timer_window, x, y)

    def toggle_clock_mode(self):
        """Включает/выключает показ текущего времени."""
        self.show_clock = self.clock_var.get()
        self.save_settings()
        self.update_clock()

    def toggle_progress_bar(self):
        self.show_progress = self.progress_var.get()
        self._sync_progress_visibility()
        self.save_settings()

    def toggle_timer_visibility(self):
        self.hide_timer = self.hide_timer_var.get()
        self._refresh_timer_visibility()
        self.save_settings()

    def _refresh_timer_visibility(self):
        idle = not self.running and not self.paused and self.time_left == 0
        hide = self.overlays_hidden or (self.hide_timer and idle and self.mode != "Часы")
        if hide and self.timer_window.state() != "withdrawn":
            self.timer_window.withdraw()
        elif not hide and self.timer_window.state() == "withdrawn":
            self.timer_window.deiconify()
            if self.timer_pos:
                windows.move(self.timer_window, self.timer_pos["x"], self.timer_pos["y"])
            self._apply_locks()

    def update_clock(self):
        """Одна отрисовка состояния покоя, без дополнительных таймеров."""
        if self.running or self.paused:
            return
        text = time.strftime("%H:%M:%S") if self.show_clock or self.mode == "Часы" else "00:00"
        if self.timer_label.cget("text") != text or self.timer_label.cget("fg") != self.fg_idle:
            self.timer_label.config(text=text, fg=self.fg_idle)
        self._refresh_timer_visibility()
        self._sync_progress_visibility()

    def apply_settings(self):
        if not hasattr(self, "timer_window"):
            return
        self.font_size = int(self.font_scale.get())
        self.opacity = float(self.opacity_scale.get())
        self.bg_color = "white" if self.bg_var.get() == "Белый" else "black"
        self.timer_window.attributes("-alpha", self.opacity)
        self.timer_window.configure(bg=self.bg_color)
        color = self._active_color() if self.running or self.paused else self.fg_idle
        self.timer_label.config(
            bg=self.bg_color, font=(self.font_family, self.font_size, self.font_weight),
            fg=color
        )
        self.timer_window.attributes("-transparentcolor", self.bg_color)
        font = tkfont.Font(font=self.timer_label.cget("font"))
        self.timer_window.geometry(f"{max(300, font.measure('00:00:00') + 16)}x{max(80, font.metrics('linespace') + 12)}")
        if hasattr(self, "progress_window"):
            self.progress_window.configure(bg=self.bg_color)
            self.progress_canvas.configure(bg=self.bg_color)
            self.progress_window.attributes("-transparentcolor", self.bg_color)
            self.progress_window.attributes("-alpha", self.progress_opacity)
            self._draw_progress()
        self.font_value_label.configure(text=str(self.font_size))
        self.opacity_value_label.configure(text=f"{self.opacity:.2f}")
        self.save_settings()

    def restore_overlays(self):
        try:
            areas = windows.monitors()
            for window, position, size in (
                (self.timer_window, self.timer_pos, (max(300, self.timer_label.winfo_reqwidth()), max(80, self.timer_label.winfo_reqheight()))),
                (self.progress_window, self.progress_pos, self._progress_dimensions()),
            ):
                if position:
                    x, y = windows.fit_position(position["x"], position["y"], *size, areas)
                    windows.move(window, x, y)
                    position.update(x=x, y=y)
        except Exception:
            logger.exception("Monitor restoration failed")

    def reset_timer_position(self):
        """Сбрасывает позицию окна таймера в центр экрана."""
        screen_w = self.timer_window.winfo_screenwidth()
        screen_h = self.timer_window.winfo_screenheight()
        x = screen_w // 2 - 150
        y = screen_h // 2 - 40
        windows.move(self.timer_window, x, y)
        self.timer_pos = {"x": x, "y": y}
        try:
            with open(self.position_path, "w", encoding="utf-8") as file:
                json.dump(self.timer_pos, file)
        except OSError:
            logger.exception("Position reset failed")
        px = screen_w // 2 - self.progress_width // 2
        py = screen_h // 2 + 52
        windows.move(self.progress_window, px, py)
        self.progress_pos = {"x": px, "y": py}
        try:
            with open(self.progress_position_path, "w", encoding="utf-8") as file:
                json.dump(self.progress_pos, file)
        except OSError:
            pass
