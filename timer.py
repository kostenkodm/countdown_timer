import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, colorchooser
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
import tkinter.font as tkfont
import time, os, sys, json, hashlib, requests, zipfile, io, subprocess, threading, shutil, tempfile
import pygame
import math
from core.engine import Countdown, Stopwatch
from core.modes import seconds_until, parse_sequence
from core import updater
from core.audio import ensure_default_alarm
from core import windows, hotkeys
from core.tray import Tray
import queue
import logging
from logging.handlers import RotatingFileHandler

# Инициализация Pygame для воспроизведения звука
try:
    pygame.mixer.init()
except pygame.error:
    pass

# === Пути для exe и настроек ===

def get_base_dir():
    """Возвращает базовую директорию приложения (для PyInstaller или локального запуска)."""
    if hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def get_config_dir():
    """Создаёт и возвращает директорию для хранения конфигураций в %APPDATA%."""
    path = os.path.join(os.getenv("APPDATA"), "TransparentTimer")
    os.makedirs(path, exist_ok=True)
    return path

BASE_DIR = get_base_dir()
VERSION_FILE = os.path.join(BASE_DIR, "version.json")
try:
    with open(VERSION_FILE, "r", encoding="utf-8") as f:
        VERSION = json.load(f).get("version", "0.0.0")
except Exception:
    VERSION = "0.0.0"

CONFIG_DIR = get_config_dir()
PRESETS_PATH = os.path.join(CONFIG_DIR, "presets.json")
logger = logging.getLogger("TransparentTimer")
logger.setLevel(logging.INFO)
try:
    handler = RotatingFileHandler(os.path.join(CONFIG_DIR, "timer.log"), maxBytes=512000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
except OSError:
    logger.addHandler(logging.NullHandler())

# === Проверка обновлений ===

def check_for_updates(parent):
    """All Tk operations run on the main thread."""
    existing = getattr(parent, "_update_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return
    win = tk.Toplevel(parent)
    parent._update_window = win
    win.title("Обновление программы")
    win.geometry("360x210")
    win.resizable(False, False)
    win.attributes("-topmost", True)
    win.grab_set()
    messages = queue.Queue()
    cancelled = threading.Event()
    status = tk.StringVar(value="Проверка версии...")
    tk.Label(win, textvariable=status, wraplength=330, justify="center").pack(pady=15)
    progress = tk.DoubleVar(value=0)
    ttk.Progressbar(win, variable=progress, maximum=100, length=300).pack(pady=5)

    def cancel():
        cancelled.set()
        win.destroy()

    def check():
        try:
            messages.put(("version", updater.remote_version()))
        except Exception as exc:
            messages.put(("error", str(exc)))

    def download():
        try:
            path, verified = updater.download_installer(lambda n, t: messages.put(("progress", (n, t))), cancelled)
            if cancelled.is_set():
                shutil.rmtree(path.parent, ignore_errors=True)
            else:
                messages.put(("ready", (path, verified)))
        except InterruptedError:
            pass
        except Exception as exc:
            messages.put(("error", str(exc)))

    def start_download():
        action.config(state="disabled")
        status.set("Загрузка установщика...")
        threading.Thread(target=download, daemon=True).start()

    action = ttk.Button(win, text="Обновить", command=start_download, state="disabled")
    action.pack(pady=8)
    ttk.Button(win, text="Отмена", command=cancel).pack()
    win.protocol("WM_DELETE_WINDOW", cancel)

    def poll():
        if not win.winfo_exists():
            return
        try:
            while True:
                event, value = messages.get_nowait()
                if event == "version":
                    status.set(f"Текущая версия: {VERSION}\\nДоступная версия: {value}")
                    action.config(text="Обновить" if updater.is_newer(value, VERSION) else "Переустановить", state="normal")
                elif event == "progress":
                    received, total = value
                    if total:
                        progress.set(received / total * 100)
                        status.set(f"Загрузка: {received / total * 100:.1f}%")
                    else:
                        status.set(f"Загружено: {received / 1048576:.1f} МБ")
                elif event == "ready":
                    path, verified = value
                    progress.set(100)
                    if not verified and not messagebox.askyesno("Контрольная сумма", "В этом релизе нет SHA-256. Продолжить установку?", parent=win):
                        shutil.rmtree(path.parent, ignore_errors=True)
                        status.set("Установка отменена.")
                        action.config(state="normal")
                        continue
                    status.set("Запуск установщика...")
                    try:
                        updater.launch_installer(path)
                    except OSError as exc:
                        logger.exception("Installer launch failed")
                        status.set(f"Ошибка запуска: {exc}")
                        action.config(state="normal")
                    else:
                        getattr(parent, "_close_application", parent.destroy)()
                        return
                elif event == "error":
                    logger.error("Update failed: %s", value)
                    status.set(f"Ошибка: {value}")
                    action.config(state="disabled")
        except queue.Empty:
            pass
        win.after(100, poll)

    threading.Thread(target=check, daemon=True).start()
    win.after(100, poll)


class InfoDialog(tk.Toplevel):
    """Окно с информацией о приложении."""
    def __init__(self, parent, current_version, latest_version):
        super().__init__(parent)
        self.title("Информация о приложении")
        self.configure(bg="#ffffff")
        self.geometry("360x250")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()

        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_reqheight()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")

        tk.Label(self, text="Прозрачный таймер", font=("Segoe UI", 13, "bold"), fg="#333333", bg="#ffffff").pack(pady=(20, 5))
        tk.Label(self, text="Разработчик: Костенко Д.М.", font=("Segoe UI", 10), fg="#555555", bg="#ffffff").pack(pady=2)
        tk.Label(self, text="Репозиторий: github.com/kostenkodm", font=("Segoe UI", 10), fg="#4da6ff", bg="#ffffff", cursor="hand2").pack(pady=2)
        tk.Label(self, text=f"Текущая версия: {current_version}", font=("Segoe UI", 10), fg="#555555", bg="#ffffff").pack(pady=5)
        tk.Label(self, text=f"Доступная версия: {latest_version or 'неизвестно'}", font=("Segoe UI", 10), fg="#555555", bg="#ffffff").pack(pady=(0, 15))

class TransparentTimer:
    """Основной класс приложения TransparentTimer."""
    def __init__(self, root):
        self.root = root
        self._save_job = None
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root._close_application = self.close
        self.root.title(f"Таймер - {VERSION}")
        self.root.attributes("-topmost", True)
        self.settings_path = os.path.join(CONFIG_DIR, "settings.json")
        self.position_path = os.path.join(CONFIG_DIR, "position.json")
        self.show_clock = True
        self.show_progress = True
        self.hide_timer = False
        self.engine = Countdown()
        self.mode = 'Обратный отсчёт'
        self.active_mode = self.mode
        self.target_time = '18:00'
        self.sequence_text = 'Доклад | 5:00; Вопросы | 2:00'
        self.stage_queue = []
        self.paused = False
        self._remaining_precise = 0.0
        self._alarm_generation = 0
        self.progress_width = 300
        self.progress_thickness = 8
        self.progress_opacity = 0.8
        self.progress_vertical = False
        self.progress_reverse = False
        self.progress_ticks = False
        self.progress_track = True
        self.progress_rounded = False
        self.progress_smooth = True
        self.warning_enabled = True
        self.warning_seconds = 60
        self.critical_seconds = 10
        self.overtime_seconds = 300
        self.fg_warning = '#FFD000'
        self.fg_critical = '#FF8C00'
        self.blink_critical = False
        self.progress_pos = None
        self.hotkey_bindings = hotkeys.DEFAULTS.copy()
        self.hotkey_events = queue.Queue()
        self.hotkey_service = None
        self.overlays_hidden = False
        self.timer_locked = False
        self.progress_locked = False

        # Инициализация переменных
        self.time_left = 0
        self.initial_time = 0
        self.running = False
        self.signal_played = False
        self.default_alarm = ensure_default_alarm(BASE_DIR, CONFIG_DIR)
        self.signal_file = self.default_alarm
        self.font_size = 33
        self.font_family = "Consolas"
        self.font_weight = "bold"
        self.bg_color = "white"
        self.opacity = 0.8
        self.fg_positive = "#00FF00"
        self.fg_negative = "#FF0000"
        self.fg_idle = "#808080"
        self.timer_pos = None
        self.num_plays = 1
        self.sound_enabled = True
        self.presets = {}
        self.theme_name = "flatly"

        # Скрываем нативный заголовок и создаём кастомный
        self.root.overrideredirect(True)
        self.create_custom_title_bar()

        # Настройка стиля
        self.style = ttk.Style()
        self.style.configure("Custom.TButton", background="#F0F0F0", foreground="#333333")
        self.style.configure("Custom.TButtonDark", background="#2F2F2F", foreground="#FFFFFF")

        # Загрузка настроек
        self.load_settings()
        self.engine.overtime = self.overtime_seconds
        if not os.path.isfile(self.signal_file):
            self.signal_file = self.default_alarm
        try:
            self.root.style.theme_use(self.theme_name)
            self.update_title_bar_color()
        except Exception:
            self.theme_name = "flatly"
            self.root.style.theme_use(self.theme_name)
            self.update_title_bar_color()
        self.load_position()
        self.load_progress_position()
        self.load_presets()
        self.create_main_window()
        self.create_timer_window()
        self.apply_settings()
        self.on_mode_change()
        self.update_clock()
        self.root.after(50, self._timer_tick)

        # Привязка перемещения только к фрейму, исключая слайдеры и поля ввода
        self.root.bind("<ButtonPress-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)
        self.root.bind("<ButtonRelease-1>", self.stop_move)
        self.root.report_callback_exception = self.report_callback_exception
        self._start_hotkeys()
        self.tray = Tray(os.path.join(BASE_DIR, 'clock.ico'), self.hotkey_events)
        self.tray.start()
        self.root.after(100, self._poll_hotkeys)
        self.root.after_idle(self.restore_overlays)

    def create_custom_title_bar(self):
        """Создаёт кастомную панель заголовка с кнопками меню."""
        self.title_bar = tk.Frame(self.root, bg="#F0F0F0", height=30)
        self.title_bar.pack(fill="x")

        # Кнопка "Кастомизация"
        self.customize_btn = ttk.Button(self.title_bar, text="Тема", style="secondary.TButton", command=self.open_theme_selection, width=5)
        self.customize_btn.pack(side="left", padx=5, pady=5)

        # Кнопка "Обновления"
        self.update_btn = ttk.Button(self.title_bar, text="Обновить", style="secondary.TButton", command=lambda: check_for_updates(self.root), width=5)
        self.update_btn.pack(side="left", padx=5, pady=5)

        # Кнопка "Справка"
        self.help_btn = ttk.Button(self.title_bar, text="?", style="secondary.TButton", command=self.show_info, width=2)
        self.help_btn.pack(side="left", padx=5, pady=5)

        # Метка с названием
        self.title_label = tk.Label(self.title_bar, text=f"Таймер - {VERSION}", bg="#F0F0F0", fg="#333333", font=("Segoe UI", 10))
        self.title_label.pack(side="left", padx=10, pady=5)

        # Кнопка закрытия
        self.close_button = tk.Button(self.title_bar, text="✕", command=self.close, bg="#F0F0F0", fg="#FF0000", font=("Segoe UI", 10), bd=0, padx=5, pady=2)
        self.close_button.pack(side="right", padx=5)
        ttk.Button(self.title_bar, text="Клавиши", command=self.open_hotkey_settings, style="secondary.TButton").pack(side="left", padx=3)
        ttk.Button(self.title_bar, text="−", command=self.hide_panel, width=2).pack(side="right", padx=2)

    def hide_panel(self):
        if not self.tray.ready.is_set():
            messagebox.showwarning("Трей", "Значок в системном трее недоступен.")
            return
        self.root.withdraw()

    def show_panel(self):
        self.root.deiconify()
        self.root.lift()

    def _start_hotkeys(self):
        if self.hotkey_service:
            self.hotkey_service.close()
        self.hotkey_service = hotkeys.Hotkeys(self.hotkey_bindings, self.hotkey_events)
        self.hotkey_service.start()

    def _poll_hotkeys(self):
        actions = {
            "toggle": self.start_timer,
            "stop": self.stop_timer,
            "add": lambda: self.adjust_time(60),
            "subtract": lambda: self.adjust_time(-60),
            "visibility": self.toggle_overlays,
            "unlock": self.unlock_overlays,
            "show_panel": self.show_panel,
            "exit": self.close,
        }
        try:
            while True:
                kind, value = self.hotkey_events.get_nowait()
                if kind == "error":
                    logger.warning("%s", value)
                elif value in actions:
                    actions[value]()
                    if value == "exit":
                        return
        except queue.Empty:
            pass
        self.root.after(100, self._poll_hotkeys)

    def adjust_time(self, seconds):
        if self.running or self.paused:
            self._consume_snapshot(self.engine.adjust(seconds))
        else:
            try:
                total = int(self.minutes_entry.get()) * 60 + int(self.seconds_entry.get())
            except ValueError:
                total = 0
            minutes, remainder = divmod(max(1, total + seconds), 60)
            for entry, value in ((self.minutes_entry, minutes), (self.seconds_entry, remainder)):
                entry.delete(0, tk.END)
                entry.insert(0, str(value))

    def toggle_overlays(self):
        self.overlays_hidden = not self.overlays_hidden
        self._refresh_timer_visibility()
        self._sync_progress_visibility()

    def unlock_overlays(self):
        self.timer_locked = self.progress_locked = False
        self._apply_locks()

    def _apply_locks(self):
        for window, locked in ((self.timer_window, self.timer_locked), (self.progress_window, self.progress_locked)):
            if window.winfo_ismapped():
                try:
                    windows.click_through(window, locked)
                except OSError:
                    logger.exception("Overlay lock failed")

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

    def start_move(self, event):
        """Начинает перемещение окна, если клик не на слайдере или поле ввода."""
        # Проверяем, не кликнули ли на слайдеры или поля ввода
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget in (self.title_bar, self.title_label):
            self._drag_x = event.x
            self._drag_y = event.y

    def do_move(self, event):
        """Перемещает окно, если перемещение начато."""
        if hasattr(self, '_drag_x'):
            x = self.root.winfo_x() + (event.x - self._drag_x)
            y = self.root.winfo_y() + (event.y - self._drag_y)
            self.root.geometry(f"+{x}+{y}")

    def stop_move(self, event):
        """Останавливает перемещение окна."""
        if hasattr(self, '_drag_x'):
            del self._drag_x
            del self._drag_y

    def update_title_bar_color(self):
        """Обновляет цвет кастомной панели заголовка в зависимости от темы."""
        if self.theme_name in ["darkly", "cyborg", "superhero", "vapor"]:
            color = "#2F2F2F"
            fg_color = "#FFFFFF"
            self.style.configure("Custom.TButton", background=color, foreground=fg_color)
            self.style.configure("Custom.TButtonDark", background=color, foreground=fg_color)
        else:
            color = "#F0F0F0"
            fg_color = "#333333"
            self.style.configure("Custom.TButton", background=color, foreground=fg_color)
            self.style.configure("Custom.TButtonDark", background=color, foreground="#FF0000")

        self.title_bar.config(bg=color)
        self.title_label.config(bg=color, fg=fg_color)
        self.close_button.config(bg=color, fg="#FF0000" if color == "#F0F0F0" else fg_color)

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
            parent.grab_set()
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

    def create_main_window(self):
        """Создаёт главное окно с современной темой и уменьшенными вертикальными отступами."""
        # Основной фрейм (сдвигаем вниз из-за кастомного заголовка)
        main_frame = ttk.Frame(self.root, padding=8)
        main_frame.pack(fill="both", expand=True, pady=(0, 0))  # Отступ сверху для заголовка

        # Блок времени
        time_frame = ttk.Labelframe(main_frame, text="Время", padding=5)
        time_frame.pack(fill="x", pady=3)
        ttk.Label(time_frame, text="Минуты:").grid(row=0, column=0, padx=10, pady=3, sticky="e")
        self.minutes_entry = ttk.Entry(time_frame, width=8)
        self.minutes_entry.insert(0, "3")
        self.minutes_entry.grid(row=0, column=1, pady=3)
        ttk.Label(time_frame, text="Секунды:").grid(row=0, column=2, padx=10, pady=3, sticky="e")
        self.seconds_entry = ttk.Entry(time_frame, width=8)
        self.seconds_entry.insert(0, "0")
        self.seconds_entry.grid(row=0, column=3, pady=3)
        self.mode_var = tk.StringVar(value=self.mode)
        self.mode_combo = ttk.Combobox(time_frame, textvariable=self.mode_var, values=("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"), state="readonly", width=23)
        self.mode_combo.grid(row=1, column=0, columnspan=3, padx=6, pady=4, sticky="ew")
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)
        ttk.Button(time_frame, text="...", width=4, command=self.configure_mode).grid(row=1, column=3)
        self.stage_label = ttk.Label(time_frame, text="")
        self.stage_label.grid(row=2, column=0, columnspan=4, sticky="w", padx=6)

        # Блок визуала
        visual_frame = ttk.Labelframe(main_frame, text="Визуал", padding=5)
        visual_frame.pack(fill="x", pady=3)
        ttk.Label(visual_frame, text="Размер шрифта:").grid(row=0, column=0, padx=10, pady=3, sticky="e")
        self.font_scale = ttk.Scale(visual_frame, from_=10, to=60, orient=tk.HORIZONTAL, command=lambda v: self.apply_settings())
        self.font_scale.set(self.font_size)
        self.font_scale.grid(row=0, column=1, sticky="we", pady=3)
        self.font_value_label = ttk.Label(visual_frame, text=str(self.font_size), width=4)
        self.font_value_label.grid(row=0, column=2, padx=5, pady=3)
        ttk.Label(visual_frame, text="Прозрачность:").grid(row=1, column=0, padx=10, pady=3, sticky="e")
        self.opacity_scale = ttk.Scale(visual_frame, from_=0.1, to=1.0, orient=tk.HORIZONTAL, command=lambda v: self.apply_settings())
        self.opacity_scale.set(self.opacity)
        self.opacity_scale.grid(row=1, column=1, sticky="we", pady=3)
        self.opacity_value_label = ttk.Label(visual_frame, text=f"{self.opacity:.2f}", width=4)
        self.opacity_value_label.grid(row=1, column=2, padx=5, pady=3)
        ttk.Label(visual_frame, text="Цвет фона:").grid(row=2, column=0, padx=10, pady=3, sticky="e")
        self.bg_var = tk.StringVar(value="Белый" if self.bg_color == "white" else "Чёрный")
        bg_combo = ttk.Combobox(visual_frame, textvariable=self.bg_var, values=["Белый", "Чёрный"], state="readonly", width=10)
        bg_combo.grid(row=2, column=1, columnspan=2, pady=3, sticky="w")
        bg_combo.bind("<<ComboboxSelected>>", lambda e: self.apply_settings())

        # Блок звука
        sound_frame = ttk.Labelframe(main_frame, text="Звук", padding=5)
        sound_frame.pack(fill="x", pady=3)
        ttk.Label(sound_frame, text="Кол-во воспр.:").grid(row=0, column=0, padx=10, pady=3, sticky="e")
        self.num_plays_entry = ttk.Entry(sound_frame, width=8)
        self.num_plays_entry.insert(0, str(self.num_plays))
        self.num_plays_entry.grid(row=0, column=1, pady=3)
        self.num_plays_entry.bind("<FocusOut>", lambda e: self.update_num_plays())
        self.sound_var = tk.BooleanVar(value=self.sound_enabled)
        ttk.Checkbutton(sound_frame, text="Воспроизводить сигнал", variable=self.sound_var, command=self.toggle_sound).grid(row=1, column=0, columnspan=3, pady=3, sticky="w")
        # Кнопки для выбора и воспроизведения сигнала справа
        ttk.Button(sound_frame, text="Выбрать", command=self.choose_signal, width=9, style="secondary.TButton").grid(row=0, column=2, padx=5, pady=3)
        ttk.Button(sound_frame, text="▶", command=self.play_sound, width=2, style="secondary.TButton").grid(row=0, column=3, padx=5, pady=3)

        # Блок пресетов
        preset_frame = ttk.Labelframe(main_frame, text="Пресеты", padding=5)
        preset_frame.pack(fill="x", pady=3)
        ttk.Label(preset_frame, text="Выбрать:").grid(row=0, column=0, padx=10, pady=3, sticky="e")
        self.preset_var = tk.StringVar()
        self.preset_combo = ttk.Combobox(preset_frame, textvariable=self.preset_var, state="readonly", width=10)
        self.update_preset_menu()
        self.preset_combo.bind("<<ComboboxSelected>>", self.apply_preset)
        self.preset_combo.grid(row=0, column=1, pady=3)
        preset_button_frame = ttk.Frame(preset_frame)
        preset_button_frame.grid(row=0, column=2, padx=10, pady=3)
        ttk.Button(preset_button_frame, text="Сохранить", command=self.save_new_preset, style="secondary.TButton").pack(side="left", padx=3)
        ttk.Button(preset_button_frame, text="Удалить", command=self.delete_preset, style="secondary.TButton").pack(side="left", padx=3)

        # Блок кнопок
        button_frame = ttk.Frame(main_frame, padding=5)
        button_frame.pack(fill="x", pady=5)
        self.start_button = ttk.Button(button_frame, text="Старт", command=self.start_timer, width=13, style="success.TButton")
        self.start_button.pack(side="left", padx=3)
        ttk.Button(button_frame, text="Стоп", command=self.stop_timer, width=13).pack(side="left", padx=3)
        ttk.Button(button_frame, text="Сброс поз.", command=self.reset_timer_position, width=12, style="danger.TButton").pack(side="left", padx=3)
        ttk.Button(button_frame, text="Экраны", command=self.open_monitor_settings).pack(side="left", padx=3)

        # Блок чекбоксов
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.pack(fill="x", pady=3)
        self.clock_var = tk.BooleanVar(value=self.show_clock)
        ttk.Checkbutton(bottom_frame, text="Часы", variable=self.clock_var, command=self.toggle_clock_mode).pack(side="left", pady=3, padx=10)
        # Чекбокс для скрытия таймера
        self.hide_timer_var = tk.BooleanVar(value=self.hide_timer)
        ttk.Checkbutton(bottom_frame, text="Скрывать в покое", variable=self.hide_timer_var, command=self.toggle_timer_visibility).pack(side="left", pady=3, padx=10)
        self.progress_var = tk.BooleanVar(value=self.show_progress)
        ttk.Checkbutton(bottom_frame, text="Полоска", variable=self.progress_var, command=self.toggle_progress_bar).pack(side="left", pady=3, padx=10)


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
        self.progress_position_path = os.path.join(CONFIG_DIR, "progress_position.json")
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

    def on_mode_change(self, event=None):
        if self.running or self.paused:
            self.mode_var.set(self.mode)
            return
        self.mode = self.mode_var.get()
        self.start_button.config(state="disabled" if self.mode == "Часы" else "normal")
        self.stage_label.config(text=self.target_time if self.mode == "До заданного времени" else "")
        self.update_clock()
        self.save_settings()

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

    def start_timer(self):
        if self.running:
            self.pause_timer()
            return
        if self.paused:
            self._consume_snapshot(self.engine.resume())
        else:
            if self.mode == "Часы":
                return
            try:
                self.active_mode = self.mode
                self.stage_queue = []
                if self.mode == "Секундомер":
                    self.engine = Stopwatch()
                    snap = self.engine.start()
                else:
                    self.engine = Countdown(overtime=self.overtime_seconds)
                    if self.mode == "До заданного времени":
                        duration = seconds_until(self.target_time)
                    elif self.mode == "Последовательность":
                        self.stage_queue = parse_sequence(self.sequence_text)
                        name, duration = self.stage_queue.pop(0)
                        self.stage_label.config(text=name)
                    else:
                        minutes = int(self.minutes_entry.get())
                        seconds = int(self.seconds_entry.get())
                        if minutes < 0 or seconds < 0:
                            raise ValueError("Отрицательная длительность")
                        duration = minutes * 60 + seconds
                    snap = self.engine.start(duration)
            except ValueError as exc:
                messagebox.showwarning("Время", str(exc) or "Укажите положительную продолжительность.")
                return
            self.update_num_plays()
            self._alarm_generation += 1
            self._consume_snapshot(snap)
        self.mode_combo.config(state="disabled")
        self.start_button.config(text="Пауза")
        self._refresh_timer_visibility()
        self._sync_progress_visibility()

    def pause_timer(self):
        if not self.running:
            return
        self._consume_snapshot(self.engine.pause())
        if self.paused:
            self.start_button.config(text="Продолжить")

    def stop_timer(self):
        self.engine.stop()
        self.running = self.paused = False
        self._alarm_generation += 1
        self._remaining_precise = 0.0
        self.time_left = self.initial_time = 0
        self.signal_played = False
        self.stage_queue = []
        self.mode_combo.config(state="readonly")
        self.start_button.config(text="Старт")
        self.on_mode_change()
        self._sync_progress_visibility()
        self.show_current_time()

    def show_current_time(self):
        self.update_clock()

    def choose_signal(self):
        """Открывает диалог для выбора аудиофайла."""
        file_path = filedialog.askopenfilename(
            title="Выберите аудиофайл", filetypes=[("Аудио файлы", "*.wav *.mp3 *.ogg")]
        )
        if file_path:
            self.signal_file = file_path
            self.save_settings()

    def play_sound(self):
        """Воспроизводит выбранный звуковой файл."""
        if os.path.exists(self.signal_file):
            try:
                pygame.mixer.Sound(self.signal_file).play()
            except Exception as e:
                messagebox.showwarning("Ошибка", f"Не удалось воспроизвести: {e}")
        else:
            messagebox.showwarning("Ошибка", "Файл не найден!")

    def _play_alarm_sequence(self, generation):
        """Звук в отдельном потоке, не задерживает обратный отсчёт."""
        if not self.sound_enabled or not pygame.mixer.get_init() or not os.path.isfile(self.signal_file):
            return
        try:
            sound = pygame.mixer.Sound(self.signal_file)
            for _ in range(self.num_plays):
                if generation != self._alarm_generation:
                    break
                channel = sound.play()
                if channel is None:
                    break
                while channel.get_busy() and generation == self._alarm_generation:
                    time.sleep(0.05)
                if generation != self._alarm_generation:
                    channel.stop()
                    break
                time.sleep(0.1)
        except (pygame.error, OSError) as exc:
            logger.warning("Audio error: %s", exc)

    def _consume_snapshot(self, snap):
        self.running = snap.state == "running"
        self.paused = snap.state == "paused"
        self._remaining_precise = snap.remaining
        self.time_left = int(snap.remaining) if self.active_mode == "Секундомер" else snap.seconds
        self.initial_time = snap.duration
        self.signal_played = self.engine.signaled
        if snap.finished:
            self.stop_timer()
            return
        if snap.expired:
            if self.active_mode == "Последовательность" and self.stage_queue:
                paused = self.paused
                name, duration = self.stage_queue.pop(0)
                self.stage_label.config(text=name)
                self._alarm_generation += 1
                next_snap = self.engine.start(duration)
                if paused:
                    next_snap = self.engine.pause()
                self._consume_snapshot(next_snap)
            threading.Thread(
                target=self._play_alarm_sequence,
                args=(self._alarm_generation,), daemon=True
            ).start()
        if self.running or self.paused:
            self._update_label_safe()

    def _timer_tick(self):
        if self.running:
            self._consume_snapshot(self.engine.tick())
        elif not self.paused:
            self.update_clock()
        self.root.after(50 if self.running else 200, self._timer_tick)

    def update_label(self):
        self._update_label_safe()

    def _update_label_safe(self):
        minutes, seconds = divmod(abs(self.time_left), 60)
        sign = "-" if self.time_left < 0 else ""
        color = self._active_color()
        if self.active_mode != "Секундомер" and self.running and self.blink_critical and 0 < self._remaining_precise <= self.critical_seconds and int(time.monotonic() * 2) % 2:
            color = self.fg_idle
        label = f"{sign}{minutes:02d}:{seconds:02d}"
        if self.timer_label.cget("text") != label or self.timer_label.cget("fg") != color:
            self.timer_label.config(text=label, fg=color)
        self._draw_progress()

    def update_num_plays(self):
        """Обновляет количество воспроизведений звука."""
        try:
            self.num_plays = int(self.num_plays_entry.get())
            if self.num_plays < 0:
                self.num_plays = 0
        except ValueError:
            self.num_plays = 1
        self.num_plays_entry.delete(0, tk.END)
        self.num_plays_entry.insert(0, str(self.num_plays))
        self.save_settings()

    def toggle_sound(self):
        """Включает/выключает воспроизведение звука."""
        self.sound_enabled = self.sound_var.get()
        self.save_settings()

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

    def report_callback_exception(self, exc_type, value, traceback):
        logger.error("Tk callback failed", exc_info=(exc_type, value, traceback))

    def close(self):
        self._alarm_generation += 1
        if self.hotkey_service:
            self.hotkey_service.close()
        if hasattr(self, "tray"):
            self.tray.close()
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._flush_settings()
        self.root.destroy()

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

    def load_position(self):
        """Загружает позицию таймера из position.json."""
        if os.path.exists(self.position_path):
            try:
                with open(self.position_path, "r", encoding="utf-8") as f:
                    self.timer_pos = json.load(f)
            except Exception:
                self.timer_pos = None

    def save_position(self):
        """Сохраняет позицию таймера в position.json."""
        try:
            x = self.timer_window.winfo_x()
            y = self.timer_window.winfo_y()
            data = {"x": x, "y": y}
            self.timer_pos = data
            with open(self.position_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception:
            pass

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
            monitor.current(0)
            anchor = ttk.Combobox(dialog, values=("Центр", "Сверху", "Снизу", "Слева", "Справа"), state="readonly")
            anchor.grid(row=row*2+1, column=1, padx=10, pady=4, sticky="w")
            anchor.current(0)
            rows.append((window, monitor, anchor))
        def apply():
            for window, monitor, anchor in rows:
                l,t,r,b,_ = areas[monitor.current()]
                if window is self.progress_window:
                    w,h = self._progress_dimensions()
                else:
                    w,h = max(300, self.timer_label.winfo_reqwidth()+16), max(80, self.timer_label.winfo_reqheight()+12)
                x,y = l+(r-l-w)//2, t+(b-t-h)//2
                edge = anchor.get()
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
            dialog.destroy()
        ttk.Button(dialog, text="Разместить", command=apply).grid(row=4, column=0, columnspan=2, pady=12)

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

    def load_presets(self):
        """Загружает пресеты из presets.json или использует дефолтные."""
        if os.path.exists(PRESETS_PATH):
            try:
                with open(PRESETS_PATH, "r", encoding="utf-8") as f:
                    self.presets = json.load(f)
            except Exception:
                self.presets = self.get_default_presets()
        else:
            self.presets = self.get_default_presets()

    def save_presets(self):
        """Сохраняет пресеты в presets.json."""
        with open(PRESETS_PATH, "w", encoding="utf-8") as f:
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

    def show_info(self):
        result = queue.Queue()
        dialog = InfoDialog(self.root, current_version=VERSION, latest_version="проверка...")
        def worker():
            try:
                result.put(updater.remote_version())
            except Exception:
                result.put("неизвестно")
        def poll():
            if not dialog.winfo_exists():
                return
            try:
                value = result.get_nowait()
            except queue.Empty:
                dialog.after(100, poll)
                return
            dialog.winfo_children()[-1].config(text=f"Доступная версия: {value}")
        threading.Thread(target=worker, daemon=True).start()
        dialog.after(100, poll)


if __name__ == "__main__":
    """Запускает приложение."""
    root = ttk.Window(themename="flatly")
    icon_path = os.path.join(BASE_DIR, "clock.ico")
    if os.path.exists(icon_path):
        root.iconbitmap(icon_path)
    app = TransparentTimer(root)
    root.mainloop()

#pyinstaller --onefile --windowed --icon=clock.ico --add-data "alarm.wav;." --add-data "version.json;." timer.py