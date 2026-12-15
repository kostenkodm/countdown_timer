import tkinter as tk
from tkinter import messagebox, simpledialog, colorchooser
import tkinter.font as tkfont
from ui import design as ttk
import logging
import json
from core import windows, hotkeys
from core.modes import seconds_until, parse_sequence

logger = logging.getLogger('TransparentTimer')


class DialogMixin:
    def change_theme(self,new_theme):
        self.theme_name = ttk.normalize_theme(new_theme)
        self.root.style.theme_use(self.theme_name)
        if hasattr(self,"page_canvas"):
            self.page_canvas.configure(background=self.style.palette["bg"])
            self.sync_controls()
        self.apply_settings()
        self.save_settings()

    def open_hotkey_settings(self):
        self.navigate("keys")

    def open_monitor_settings(self):
        self.navigate("screens")

    def open_theme_selection(self):
        self.navigate("appearance")

    def configure_mode(self):
        if self.running or self.paused:
            return
        mode = self.mode_var.get()
        if mode == "До заданного времени":
            value = simpledialog.askstring("Время", "ЧЧ:ММ или ЧЧ:ММ:СС", initialvalue=self.target_time, parent=self.root)
            if value is not None:
                try:
                    seconds_until(value)
                    self.target_time = value
                except ValueError:
                    messagebox.showwarning("Время", "Некорректное время.", parent=self.root)
        elif mode == "Последовательность":
            value = simpledialog.askstring("Этапы совещания", "Название | ММ:СС; Название | ММ:СС", initialvalue=self.sequence_text, parent=self.root)
            if value is not None:
                try:
                    parse_sequence(value)
                    self.sequence_text = value
                except ValueError as exc:
                    messagebox.showwarning("Этапы", str(exc), parent=self.root)
        self.on_mode_change()
