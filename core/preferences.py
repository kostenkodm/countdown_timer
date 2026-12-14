import os
import json
import logging
import tkinter as tk
from tkinter import simpledialog, messagebox
import tempfile

logger = logging.getLogger('TransparentTimer')


class PreferencesMixin:
    def load_settings(self):
        """Загружает настройки из settings.json."""
        if os.path.exists(self.settings_path):
            try:
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.signal_file = data.get("signal_file", self.signal_file)
                    self.font_size = data.get("font_size", self.font_size)
                    self.font_family = data.get("font_family", "Consolas")
                    self.font_weight = data.get("font_weight", "bold")
                    self.bg_color = data.get("bg_color", self.bg_color)
                    self.opacity = data.get("opacity", self.opacity)
                    self.fg_positive = data.get("fg_positive", "#00FF00")
                    self.fg_negative = data.get("fg_negative", "#FF0000")
                    self.fg_idle = data.get("fg_idle", "#808080")
                    self.show_clock = data.get("show_clock", True)
                    self.show_progress = data.get("show_progress", True)
                    self.progress_width = max(120, min(800, int(data.get("progress_width", 300))))
                    self.progress_thickness = max(4, min(24, int(data.get("progress_thickness", 8))))
                    self.progress_opacity = max(0.1, min(1.0, float(data.get("progress_opacity", 0.8))))
                    self.num_plays = data.get("num_plays", 1)
                    self.sound_enabled = data.get("sound_enabled", True)
                    self.theme_name = data.get("theme_name", "flatly")
                    self.hide_timer = data.get("hide_timer", False)
                    self.mode = data.get("mode", self.mode)
                    if self.mode not in ("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"):
                        self.mode = "Обратный отсчёт"
                    self.target_time = data.get("target_time", self.target_time)
                    self.sequence_text = data.get("sequence_text", self.sequence_text)
                    for key in ("progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical"):
                        setattr(self, key, bool(data.get(key, getattr(self, key))))
                    for key in ("warning_seconds", "critical_seconds", "overtime_seconds"):
                        setattr(self, key, max(1 if key == "overtime_seconds" else 0, min(86400, int(data.get(key, getattr(self, key))))))
                    for key in ("fg_warning", "fg_critical"):
                        value = data.get(key, getattr(self, key))
                        if isinstance(value, str) and len(value) == 7 and value.startswith("#"):
                            setattr(self, key, value)
                    if isinstance(data.get("hotkeys"), dict):
                        self.hotkey_bindings.update({k: v for k, v in data["hotkeys"].items() if k in hotkeys.DEFAULTS and isinstance(v, str)})
            except Exception:
                pass

    def save_settings(self):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(300, self._flush_settings)

    def _flush_settings(self):
        self._save_job = None
        data = {
            "signal_file": "" if self.signal_file == self.default_alarm else self.signal_file,
            "font_size": self.font_size,
            "font_family": self.font_family,
            "font_weight": self.font_weight,
            "bg_color": self.bg_color,
            "opacity": self.opacity,
            "fg_positive": self.fg_positive,
            "fg_negative": self.fg_negative,
            "fg_idle": self.fg_idle,
            "show_clock": self.show_clock,
            "show_progress": self.show_progress,
            "progress_width": self.progress_width,
            "progress_thickness": self.progress_thickness,
            "progress_opacity": self.progress_opacity,
            "num_plays": self.num_plays,
            "sound_enabled": self.sound_enabled,
            "theme_name": self.theme_name,
            "hide_timer": self.hide_timer,
            "hotkeys": self.hotkey_bindings,
            "mode": self.mode,
            "target_time": self.target_time,
            "sequence_text": self.sequence_text,
            **{key: getattr(self, key) for key in ("progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_seconds", "critical_seconds", "overtime_seconds", "fg_warning", "fg_critical")},
        }
        try:
            temporary = self.settings_path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(temporary, self.settings_path)
        except OSError as exc:
            logger.error("Settings save failed: %s", exc)

    def load_presets(self):
        """Загружает пресеты из presets.json или использует дефолтные."""
        if os.path.exists(self.presets_path):
            try:
                with open(self.presets_path, "r", encoding="utf-8") as f:
                    self.presets = json.load(f)
            except Exception:
                self.presets = self.get_default_presets()
        else:
            self.presets = self.get_default_presets()

    def save_presets(self):
        """Сохраняет пресеты в presets.json."""
        with open(self.presets_path, "w", encoding="utf-8") as f:
            json.dump(self.presets, f, indent=2, ensure_ascii=False)

    def get_default_presets(self):
        """Возвращает стандартные пресеты."""
        return {
        }

    def apply_preset(self, event=None):
        """Применяет выбранный пресet."""
        preset_name = self.preset_var.get()
        if preset_name in self.presets:
            preset = self.presets[preset_name]
            self.minutes_entry.delete(0, tk.END)
            self.minutes_entry.insert(0, str(preset.get("minutes", 1)))
            self.seconds_entry.delete(0, tk.END)
            self.seconds_entry.insert(0, str(preset.get("seconds", 0)))
            self.font_scale.set(preset.get("font_size", 33))
            self.opacity_scale.set(preset.get("opacity", 0.8))
            self.bg_var.set("Белый" if preset.get("bg_color", "white") == "white" else "Чёрный")
            self.num_plays_entry.delete(0, tk.END)
            self.num_plays_entry.insert(0, str(preset.get("num_plays", 1)))
            self.sound_var.set(preset.get("sound_enabled", True))
            for key in ("font_family", "font_weight", "fg_positive", "fg_negative", "fg_idle", "fg_warning", "fg_critical", "progress_width", "progress_thickness", "progress_opacity", "progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_seconds", "critical_seconds", "overtime_seconds", "target_time", "sequence_text"):
                if key in preset:
                    setattr(self, key, preset[key])
            if not self.running and not self.paused and preset.get("mode") in self.mode_combo["values"]:
                self.mode_var.set(preset["mode"])
                self.on_mode_change()
            self._resize_progress()
            self.update_num_plays()
            self.toggle_sound()
            self.apply_settings()

    def save_new_preset(self):
        """Сохраняет новый пресет."""
        name = simpledialog.askstring("Сохранить пресет", "Введите имя пресета:")
        if name:
            preset = {
                "minutes": int(self.minutes_entry.get() or 0),
                "seconds": int(self.seconds_entry.get() or 0),
                "font_size": self.font_size,
                "opacity": self.opacity,
                "bg_color": self.bg_color,
                "num_plays": self.num_plays,
                "sound_enabled": self.sound_enabled,
                **{key: getattr(self, key) for key in ("mode", "target_time", "sequence_text", "font_family", "font_weight", "fg_positive", "fg_negative", "fg_idle", "fg_warning", "fg_critical", "progress_width", "progress_thickness", "progress_opacity", "progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_seconds", "critical_seconds", "overtime_seconds")}
            }
            self.presets[name] = preset
            self.save_presets()
            self.update_preset_menu()

    def delete_preset(self):
        """Удаляет выбранный пресет."""
        preset_name = self.preset_var.get()
        if preset_name in self.presets:
            del self.presets[preset_name]
            self.save_presets()
            self.update_preset_menu()

    def update_preset_menu(self):
        """Обновляет выпадающее меню пресетов."""
        self.preset_combo['values'] = list(self.presets.keys())
        if self.presets:
            self.preset_var.set(list(self.presets.keys())[0])
        else:
            self.preset_var.set("")
