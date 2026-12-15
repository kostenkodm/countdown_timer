import os
import json
import logging
import tkinter as tk
from tkinter import simpledialog, messagebox
import tempfile
import re
import math
from core import hotkeys

logger = logging.getLogger('TransparentTimer')


class PreferencesMixin:
    def load_settings(self):
        """Invalid individual settings fall back to defaults; old JSON remains compatible."""
        try:
            with open(self.settings_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            logger.exception("Settings read failed")
            return
        self._apply_values(data)

    def _apply_values(self, data):
        bounds = {
            "font_size": (10, 60), "outline_width": (0, 4), "last_minutes": (0, 1440), "last_seconds": (0, 59), "opacity": (0.1, 1.0),
            "progress_width": (120, 800), "progress_thickness": (4, 24),
            "progress_opacity": (0.1, 1.0), "num_plays": (0, 100),
            "warning_percent": (0, 100), "critical_percent": (0, 100),
            "overtime_seconds": (1, 86400),
        }
        for key, (low, high) in bounds.items():
            if key not in data:
                continue
            try:
                value = type(getattr(self, key))(data[key])
                if not math.isfinite(value):
                    raise ValueError("non-finite value")
                setattr(self, key, max(low, min(high, value)))
            except (ValueError, TypeError, OverflowError):
                logger.warning("Ignoring invalid setting: %s", key)
        for key in ("text_shadow", "text_plate", "show_clock", "show_progress", "sound_enabled", "hide_timer", "progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical"):
            if isinstance(data.get(key), bool):
                setattr(self, key, data[key])
        for key in ("signal_file", "font_family", "theme_name", "target_time", "sequence_text"):
            if isinstance(data.get(key), str):
                setattr(self, key, data[key])
        for key, choices in (
            ("font_weight", ("normal", "bold")),
            ("mode", ("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность")),
        ):
            if data.get(key) in choices:
                setattr(self, key, data[key])
        for key in ("fg_positive", "fg_negative", "fg_idle", "fg_warning", "fg_critical"):
            value = data.get(key)
            if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                setattr(self, key, value)
        self.critical_percent = min(self.critical_percent, self.warning_percent)
        if isinstance(data.get("hotkeys"), dict):
            for key, value in data["hotkeys"].items():
                if key in hotkeys.DEFAULTS and isinstance(value, str):
                    try:
                        hotkeys.parse_hotkey(value)
                        self.hotkey_bindings[key] = value
                    except ValueError:
                        logger.warning("Ignoring invalid hotkey: %s", key)

    def save_settings(self):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(300, self._flush_settings)

    def _flush_settings(self):
        self._save_job = None
        if hasattr(self, "minutes_entry"):
            try:
                total = int(self.minutes_entry.get())*60 + int(self.seconds_entry.get())
                if 0 <= total <= 86400:
                    self.last_minutes, self.last_seconds = divmod(total, 60)
            except ValueError:
                pass
        data = {
            "signal_file": "" if self.signal_file == self.default_alarm else self.signal_file,
            "font_size": self.font_size,
            "font_family": self.font_family,
            "font_weight": self.font_weight,
            "schema_version": 3,
            "outline_width": self.outline_width,
            "text_shadow": self.text_shadow,
            "text_plate": self.text_plate,
            "last_minutes": self.last_minutes,
            "last_seconds": self.last_seconds,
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
            **{key: getattr(self, key) for key in ("progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_percent", "critical_percent", "overtime_seconds", "fg_warning", "fg_critical")},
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
                    data = json.load(f)
                    self.presets = {key: value for key, value in data.items() if isinstance(key, str) and isinstance(value, dict)} if isinstance(data, dict) else {}
            except Exception:
                self.presets = self.get_default_presets()
        else:
            self.presets = self.get_default_presets()

    def save_presets(self):
        """Сохраняет пресеты в presets.json."""
        try:
            temporary = self.presets_path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as f:
                json.dump(self.presets, f, indent=2, ensure_ascii=False)
            os.replace(temporary, self.presets_path)
        except OSError:
            logger.exception("Preset save failed")

    def get_default_presets(self):
        """Возвращает стандартные пресеты."""
        return {
        }

    def apply_preset(self, event=None):
        """Применяет выбранный пресet."""
        preset_name = self.preset_var.get()
        if preset_name in self.presets:
            preset = self.presets[preset_name]
            try:
                total = int(preset.get("minutes", 1))*60 + int(preset.get("seconds", 0))
                if not 0 <= total <= 86400:
                    raise ValueError()
            except (ValueError, TypeError, OverflowError):
                total = 60
            minutes, seconds = divmod(total, 60)
            self.minutes_entry.delete(0, tk.END)
            self.minutes_entry.insert(0, str(minutes))
            self.seconds_entry.delete(0, tk.END)
            self.seconds_entry.insert(0, str(seconds))
            self._apply_values({k: preset[k] for k in ("font_size", "opacity") if k in preset})
            self.font_scale.set(self.font_size)
            self.opacity_scale.set(self.opacity)
            self.num_plays_entry.delete(0, tk.END)
            self.num_plays_entry.insert(0, str(preset.get("num_plays", 1)))
            enabled = preset.get("sound_enabled", True)
            self.sound_var.set(enabled if isinstance(enabled, bool) else True)
            allowed = ("font_family", "font_weight", "fg_positive", "fg_negative", "fg_idle", "fg_warning", "fg_critical", "outline_width", "text_shadow", "text_plate", "progress_width", "progress_thickness", "progress_opacity", "progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_percent", "critical_percent", "overtime_seconds", "target_time", "sequence_text")
            self._apply_values({k: preset[k] for k in allowed if k in preset})
            self.engine.overtime = self.overtime_seconds
            self.outline_var.set(self.outline_width)
            self.shadow_var.set(self.text_shadow)
            self.plate_var.set(self.text_plate)
            if not self.running and not self.paused and preset.get("mode") in self.mode_combo["values"]:
                self.mode_var.set(preset["mode"])
                self.on_mode_change()
            self._resize_progress()
            self.update_num_plays()
            self.toggle_sound()
            self.sync_controls()
            self.apply_settings()

    def save_new_preset(self):
        """Сохраняет новый пресет."""
        name = simpledialog.askstring("Сохранить пресет", "Введите имя пресета:")
        if name:
            try:
                minutes, seconds = int(self.minutes_entry.get() or 0), int(self.seconds_entry.get() or 0)
                if minutes < 0 or seconds < 0:
                    raise ValueError()
            except ValueError:
                messagebox.showwarning("Пресет", "Проверьте минуты и секунды.")
                return
            self.update_num_plays()
            preset = {
                "minutes": minutes,
                "seconds": seconds,
                "font_size": self.font_size,
                "opacity": self.opacity,
                "outline_width": self.outline_width,
                "text_shadow": self.text_shadow,
                "text_plate": self.text_plate,
                "num_plays": self.num_plays,
                "sound_enabled": self.sound_enabled,
                **{key: getattr(self, key) for key in ("mode", "target_time", "sequence_text", "font_family", "font_weight", "fg_positive", "fg_negative", "fg_idle", "fg_warning", "fg_critical", "progress_width", "progress_thickness", "progress_opacity", "progress_vertical", "progress_reverse", "progress_ticks", "progress_track", "progress_rounded", "progress_smooth", "warning_enabled", "blink_critical", "warning_percent", "critical_percent", "overtime_seconds")}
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
