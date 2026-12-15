import tkinter as tk
from tkinter import messagebox, simpledialog, colorchooser
import tkinter.font as tkfont
import ttkbootstrap as ttk
import logging
import json
from core import windows, hotkeys
from core.modes import seconds_until, parse_sequence

logger = logging.getLogger('TransparentTimer')


class DialogMixin:
    def open_hotkey_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Горячие клавиши и блокировка")
        dialog.attributes("-topmost", True)
        dialog.grab_set()
        labels = {"toggle": "Старт / Пауза", "stop": "Стоп", "add": "+1 минута", "subtract": "-1 минута", "visibility": "Показать / скрыть", "unlock": "Разблокировать"}
        entries = {}
        for row, (action, title) in enumerate(labels.items()):
            ttk.Label(dialog, text=title).grid(row=row, column=0, padx=12, pady=5, sticky="w")
            variable = tk.StringVar(value=self.hotkey_bindings.get(action, hotkeys.DEFAULTS[action]))
            entries[action] = variable
            ttk.Entry(dialog, textvariable=variable, width=25).grid(row=row, column=1, padx=12, pady=5)
        timer_lock = tk.BooleanVar(value=self.timer_locked)
        progress_lock = tk.BooleanVar(value=self.progress_locked)
        ttk.Checkbutton(dialog, text="Блокировать цифры (пропускать клики)", variable=timer_lock).grid(row=6, column=0, columnspan=2, sticky="w", padx=12)
        ttk.Checkbutton(dialog, text="Блокировать полоску (пропускать клики)", variable=progress_lock).grid(row=7, column=0, columnspan=2, sticky="w", padx=12)

        def apply():
            try:
                bindings = {key: value.get().strip() for key, value in entries.items()}
                combinations = [hotkeys.parse_hotkey(value) for value in bindings.values()]
                if len(set(combinations)) != len(combinations):
                    raise ValueError("Комбинации не должны повторяться.")
            except ValueError as exc:
                messagebox.showwarning("Горячие клавиши", str(exc), parent=dialog)
                return
            self.hotkey_bindings = bindings
            self.timer_locked = timer_lock.get()
            self.progress_locked = progress_lock.get()
            self._start_hotkeys()
            self._apply_locks()
            self.save_settings()
            dialog.destroy()

        ttk.Button(dialog, text="Применить", command=apply).grid(row=8, column=0, columnspan=2, pady=12)

    def open_theme_selection(self):
        """Открывает модальное окно для выбора темы, шрифта и цветов."""
        theme_win = tk.Toplevel(self.root)
        theme_win.title("Настройки темы и шрифта")
        theme_win.geometry("370x525")
        theme_win.resizable(False, False)
        theme_win.attributes("-topmost", True)
        theme_win.grab_set()
        theme_win.focus_set()

        # Выбор темы
        ttk.Label(theme_win, text="Выберите тему:").pack(pady=5)
        theme_var = tk.StringVar(value=self.theme_name)
        theme_combo = ttk.Combobox(theme_win, textvariable=theme_var, values=[
            "darkly", "flatly", "cyborg", "litera", "minty", "morph", "pulse", "sandstone",
            "simplex", "solar", "superhero", "united", "vapor", "yeti"
        ], state="readonly")
        theme_combo.pack(pady=5)
        theme_combo.bind("<<ComboboxSelected>>", lambda e: self.change_theme(theme_var.get()))

        # Выбор шрифта
        ttk.Label(theme_win, text="Выберите шрифт:").pack(pady=5)
        font_frame = ttk.Frame(theme_win)
        font_frame.pack(pady=5, fill="x", padx=10)
        self.font_var = tk.StringVar(value=self.font_family)
        font_combo = ttk.Combobox(font_frame, textvariable=self.font_var, values=["Consolas", "Arial", "Courier New", "Times New Roman"], state="readonly")
        font_combo.pack(side="left", fill="x", expand=True)
        font_combo.bind("<<ComboboxSelected>>", lambda e: self.change_font(self.font_var.get(), self.font_weight))
        ttk.Button(font_frame, text="...", command=self.open_font_dialog, width=3).pack(side="left", padx=5)

        # Выбор цветов
        ttk.Label(theme_win, text="Цвета текста таймера:").pack(pady=5)
        color_frame = ttk.Frame(theme_win)
        color_frame.pack(pady=5, fill="x", padx=10)
        
        # Цвет для времени > 0
        positive_frame = ttk.Frame(color_frame)
        positive_frame.pack(fill="x", pady=2)
        ttk.Button(positive_frame, text="Больше 0", command=lambda: self.choose_color("positive")).pack(side="left", fill="x", expand=True)
        ttk.Button(positive_frame, text="Сброс", command=lambda: self.reset_color("positive"), style="secondary.TButton", width=8).pack(side="right")
        
        # Цвет для времени < 0
        negative_frame = ttk.Frame(color_frame)
        negative_frame.pack(fill="x", pady=2)
        ttk.Button(negative_frame, text="Меньше 0", command=lambda: self.choose_color("negative")).pack(side="left", fill="x", expand=True)
        ttk.Button(negative_frame, text="Сброс", command=lambda: self.reset_color("negative"), style="secondary.TButton", width=8).pack(side="right")
        
        # Цвет для состояния покоя
        idle_frame = ttk.Frame(color_frame)
        idle_frame.pack(fill="x", pady=2)
        ttk.Button(idle_frame, text="Часы", command=lambda: self.choose_color("idle")).pack(side="left", fill="x", expand=True)
        ttk.Button(idle_frame, text="Сброс", command=lambda: self.reset_color("idle"), style="secondary.TButton", width=8).pack(side="right")

        progress_options = ttk.Labelframe(theme_win, text="Полоска прогресса", padding=8)
        progress_options.pack(fill="x", padx=10, pady=(12, 4))
        options = [
            ("Ширина, px", "progress_width", 120, 800),
            ("Высота, px", "progress_thickness", 4, 24),
            ("Прозрачность", "progress_opacity", 0.1, 1.0),
        ]
        for row, (label, key, minimum, maximum) in enumerate(options):
            ttk.Label(progress_options, text=label).grid(row=row, column=0, sticky="w", pady=3)
            scale = ttk.Scale(
                progress_options, from_=minimum, to=maximum,
                command=lambda v, name=key: self.set_progress_option(name, v)
            )
            scale.set(getattr(self, key))
            scale.grid(row=row, column=1, sticky="ew", padx=6, pady=3)
        progress_options.columnconfigure(1, weight=1)
        ttk.Button(theme_win, text="Расширенные параметры", command=lambda: self.open_advanced_visual(theme_win)).pack(pady=6)

    def open_advanced_visual(self, parent):
        dialog = tk.Toplevel(parent)
        dialog.title("Расширенные параметры")
        dialog.attributes("-topmost", True)
        previous_grab = parent.grab_current()
        dialog.grab_set()
        flags = {"progress_vertical": "Вертикальная полоска", "progress_reverse": "Обратное направление", "progress_ticks": "Деления 25 / 50 / 75%", "progress_track": "Показывать фон полоски", "progress_rounded": "Скруглённые концы", "progress_smooth": "Плавная анимация", "warning_enabled": "Цветовые пороги", "blink_critical": "Мигание на критическом пороге"}
        variables = {}
        for row, (key, label) in enumerate(flags.items()):
            variables[key] = tk.BooleanVar(value=getattr(self, key))
            ttk.Checkbutton(dialog, text=label, variable=variables[key]).grid(row=row, column=0, columnspan=2, sticky="w", padx=12, pady=2)
        numbers = {"warning_seconds": "Предупреждение, сек", "critical_seconds": "Критический порог, сек", "overtime_seconds": "Превышение, сек"}
        entries = {}
        for row, (key, label) in enumerate(numbers.items(), len(flags)):
            ttk.Label(dialog, text=label).grid(row=row, column=0, padx=12, pady=3, sticky="w")
            entries[key] = tk.StringVar(value=str(getattr(self, key)))
            ttk.Entry(dialog, textvariable=entries[key], width=10).grid(row=row, column=1, padx=12, pady=3)
        colors = {"fg_warning": self.fg_warning, "fg_critical": self.fg_critical}
        def select_color(key):
            color = colorchooser.askcolor(initialcolor=colors[key], parent=dialog)[1]
            if color:
                colors[key] = color
        ttk.Button(dialog, text="Цвет предупреждения", command=lambda: select_color("fg_warning")).grid(row=11, column=0, pady=6)
        ttk.Button(dialog, text="Критический цвет", command=lambda: select_color("fg_critical")).grid(row=11, column=1, pady=6)
        def apply():
            try:
                values = {key: int(var.get()) for key, var in entries.items()}
                if not (0 <= values["critical_seconds"] <= values["warning_seconds"] <= 86400 and 1 <= values["overtime_seconds"] <= 86400):
                    raise ValueError()
            except ValueError:
                messagebox.showwarning("Параметры", "Проверьте пороги и длительность превышения.", parent=dialog)
                return
            for key, var in variables.items():
                setattr(self, key, var.get())
            for key, value in {**values, **colors}.items():
                setattr(self, key, value)
            self.engine.overtime = self.overtime_seconds
            self._resize_progress()
            self._draw_progress()
            if self.running or self.paused:
                self._update_label_safe()
            self.save_settings()
            dialog.destroy()
            if previous_grab is not None and previous_grab.winfo_exists():
                previous_grab.grab_set()
        ttk.Button(dialog, text="Применить", command=apply).grid(row=12, column=0, columnspan=2, pady=12)

    def choose_color(self, color_type):
        """Открывает диалог выбора цвета для текста таймера."""
        initial_color = getattr(self, f"fg_{color_type}")
        color = colorchooser.askcolor(initialcolor=initial_color, title=f"Выберите цвет ({color_type})")
        if color[1]:
            if color_type == "positive":
                self.fg_positive = color[1]
            elif color_type == "negative":
                self.fg_negative = color[1]
            elif color_type == "idle":
                self.fg_idle = color[1]
            self.apply_settings()
            self.save_settings()

    def reset_color(self, color_type):
        """Сбрасывает цвет текста таймера к значению по умолчанию."""
        default_colors = {
            "positive": "#00FF00",
            "negative": "#FF0000",
            "idle": "#808080"
        }
        if color_type in default_colors:
            setattr(self, f"fg_{color_type}", default_colors[color_type])
            self.apply_settings()
            self.save_settings()

    def open_font_dialog(self):
        """Открывает диалог выбора шрифта."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Выбор шрифта")
        dialog.geometry("300x220")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        dialog.grab_set()

        ttk.Label(dialog, text="Семейство шрифта:").pack(pady=5)
        font_families = sorted(list(tkfont.families()))
        font_family_var = tk.StringVar(value=self.font_family)
        font_combo = ttk.Combobox(dialog, textvariable=font_family_var, values=font_families, state="readonly")
        font_combo.pack(pady=5, fill="x", padx=10)

        ttk.Label(dialog, text="Стиль шрифта:").pack(pady=5)
        font_weight_var = tk.StringVar(value=self.font_weight)
        weight_combo = ttk.Combobox(dialog, textvariable=font_weight_var, values=["normal", "bold"], state="readonly")
        weight_combo.pack(pady=5, fill="x", padx=10)

        def apply_font():
            self.change_font(font_family_var.get(), font_weight_var.get())
            dialog.destroy()

        ttk.Button(dialog, text="Применить", command=apply_font).pack(pady=10)

    def change_theme(self, new_theme):
        """Смена темы с перерисовкой независимой полоски."""
        self.theme_name = new_theme
        try:
            self.root.style.theme_use(self.theme_name)
        except Exception:
            self.theme_name = "flatly"
            self.root.style.theme_use(self.theme_name)
        self.update_title_bar_color()
        self.apply_settings()
        self._draw_progress()
        self.save_settings()

    def change_font(self, new_font, new_weight):
        """Меняет шрифт таймера на лету и сохраняет."""
        self.font_family = new_font
        self.font_weight = new_weight
        self.apply_settings()
        self.save_settings()

    def open_monitor_settings(self):
        try:
            areas = windows.monitors()
        except Exception:
            logger.exception("Monitor enumeration failed")
            areas = []
        if not areas:
            messagebox.showwarning("Экраны", "Не удалось получить список мониторов.")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Размещение индикаторов")
        dialog.attributes("-topmost", True)
        dialog.grab_set()
        labels = [f"{i+1}: {r-l}×{b-t} ({l}, {t})" + (" основной" if primary else "") for i, (l,t,r,b,primary) in enumerate(areas)]
        rows = []
        for row, (title, window) in enumerate((("Цифры", self.timer_window), ("Полоска", self.progress_window))):
            ttk.Label(dialog, text=title).grid(row=row*2, column=0, padx=10, pady=6, sticky="w")
            monitor = ttk.Combobox(dialog, values=labels, state="readonly", width=36)
            monitor.grid(row=row*2, column=1, padx=10, pady=6)
            current = windows.monitor_index(window.x, window.y, window.width, window.height, areas)
            monitor.current(current)
            anchor = ttk.Combobox(dialog, values=("Текущее положение", "Центр", "Сверху", "Снизу", "Слева", "Справа"), state="readonly")
            anchor.grid(row=row*2+1, column=1, padx=10, pady=4, sticky="w")
            anchor.current(0)
            rows.append((window, monitor, anchor, current))
        def apply():
            for window, monitor, anchor, current in rows:
                l,t,r,b,_ = areas[monitor.current()]
                if window is self.progress_window:
                    w,h = self._progress_dimensions()
                else:
                    w,h = self.timer_window.width, self.timer_window.height
                x,y = l+(r-l-w)//2, t+(b-t-h)//2
                edge = anchor.get()
                if edge == "Текущее положение":
                    if monitor.current() == current:
                        continue
                    old_l, old_t, _, _, _ = areas[current]
                    x = min(max(l, l + window.x - old_l), max(l, r-w))
                    y = min(max(t, t + window.y - old_t), max(t, b-h))
                if edge == "Сверху": y = t+4
                if edge == "Снизу": y = b-h-4
                if edge == "Слева": x = l+4
                if edge == "Справа": x = r-w-4
                windows.move(window, x, y)
                position = {"x": x, "y": y}
                if window is self.timer_window:
                    self.timer_pos = position
                    path = self.position_path
                else:
                    self.progress_pos = position
                    path = self.progress_position_path
                try:
                    with open(path, "w", encoding="utf-8") as file:
                        json.dump(position, file)
                except OSError:
                    logger.exception("Position save failed")
            self._render_text(force=True)
            self._draw_progress(force=True)
            dialog.destroy()
        ttk.Button(dialog, text="Разместить", command=apply).grid(row=4, column=0, columnspan=2, pady=12)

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
