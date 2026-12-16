import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, colorchooser
from ui import design as ttk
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
from core.preferences import PreferencesMixin
from ui.control_panel import ControlPanelMixin
from ui.overlays import OverlayMixin
from ui.dialogs import DialogMixin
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

def is_preview():
    return "--preview" in sys.argv or (getattr(sys, "frozen", False) and os.path.basename(os.path.dirname(sys.executable)).lower() == "transparenttimerpreview")


def get_config_dir():
    """Создаёт и возвращает директорию для хранения конфигураций в %APPDATA%."""
    name = "TransparentTimerPreview" if is_preview() else "TransparentTimer"
    if "--portable" in sys.argv:
        path = os.path.join(os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else get_base_dir(), "data")
    else:
        path = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), name)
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

def check_for_updates(parent, host=None):
    """All Tk operations run on the main thread."""
    existing = getattr(parent, "_update_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return
    win = ttk.Frame(host) if host is not None else ttk.Toplevel(parent)
    parent._update_window = win
    if host is not None:
        win.pack(fill="x")
    else:
        win.title("Обновление программы")
        win.attributes("-topmost", True)
        win.grab_set()
    messages = queue.Queue()
    cancelled = threading.Event()
    selected_release = None
    status = tk.StringVar(value="Проверка версии...")
    ttk.Label(win, textvariable=status, wraplength=330, justify="center").pack(pady=15)
    progress = tk.DoubleVar(value=0)
    ttk.Progressbar(win, variable=progress, maximum=100, length=300).pack(pady=5)

    def cancel():
        cancelled.set()
        while True:
            try:
                event,value = messages.get_nowait()
                if event == "ready":
                    shutil.rmtree(value[0].parent,ignore_errors=True)
            except queue.Empty:
                break
        win.destroy()

    def check():
        try:
            messages.put(("version", updater.latest_release()))
        except Exception as exc:
            messages.put(("error", str(exc)))

    def download():
        try:
            path, verified = updater.download_installer(lambda n, t: messages.put(("progress", (n, t))), cancelled, selected_release)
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
    parent._cancel_update = lambda: cancel() if win.winfo_exists() else None
    if host is None:
        win.protocol("WM_DELETE_WINDOW", cancel)

    def poll():
        nonlocal selected_release
        if not win.winfo_exists():
            return
        try:
            while True:
                event, value = messages.get_nowait()
                if event == "version":
                    selected_release = value
                    status.set(f"Текущая версия: {VERSION}\nДоступная версия: {value.version}")
                    if updater.is_newer(value.version, VERSION):
                        if is_preview() or "--portable" in sys.argv or (getattr(sys, "frozen", False) and os.path.basename(sys.executable).lower() == "transparenttimer.exe"):
                            action.config(text="Открыть релизы", state="normal", command=lambda: os.startfile(updater.REPO + "/releases"))
                        else:
                            action.config(text="Обновить", state="normal")
                    else:
                        action.config(text="Обновлений нет", state="disabled")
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


class InfoDialog(ttk.Toplevel):
    def __init__(self, parent, current_version, latest_version):
        super().__init__(parent)
        self.title("О программе")
        self.resizable(False,False)
        self.attributes("-topmost",True)
        self.transient(parent)
        self.grab_set()
        content = ttk.Frame(self,padding=18)
        content.pack(fill="both",expand=True)
        ttk.Label(content,text="Прозрачный таймер",style="Header.TLabel").pack(anchor="w",pady=(0,10))
        ttk.Label(content,text="Разработчик: Костенко Д.М.").pack(anchor="w",pady=3)
        ttk.Label(content,text="github.com/kostenkodm/countdown_timer",bootstyle="secondary").pack(anchor="w",pady=3)
        ttk.Label(content,text=f"Установленная версия: {current_version}").pack(anchor="w",pady=3)
        self.latest_label = ttk.Label(content,text=f"Доступная версия: {latest_version or 'неизвестно'}")
        self.latest_label.pack(anchor="w",pady=3)
        ttk.Button(content,text="Закрыть",command=self.destroy,bootstyle="success").pack(fill="x",pady=(14,0))

class TransparentTimer(ControlPanelMixin, OverlayMixin, DialogMixin, PreferencesMixin):
    """Основной класс приложения TransparentTimer."""
    def __init__(self, root):
        self.root = root
        self._save_job = None
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root._close_application = self.close
        self.version = VERSION
        self.root.title(f"Таймер - {VERSION}")
        self.root.attributes("-topmost", True)
        self.settings_path = os.path.join(CONFIG_DIR, "settings.json")
        self.position_path = os.path.join(CONFIG_DIR, "position.json")
        self.presets_path = PRESETS_PATH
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
        self._audio_lock = threading.Lock()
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
        self.warning_percent = 25
        self.critical_percent = 10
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
        self.outline_width = 0
        self.text_shadow = False
        self.text_plate = False
        self.edit_overlays = False
        self.last_minutes = 1
        self.last_seconds = 0
        self.opacity = 0.8
        self.fg_positive = "#00FF00"
        self.fg_negative = "#FF0000"
        self.fg_idle = "#808080"
        self.timer_pos = None
        self.num_plays = 1
        self.sound_enabled = True
        self.presets = {}
        self.theme_name = "light"

        self.style = self.root.style
        self.load_settings()
        self.engine.overtime = self.overtime_seconds
        if not os.path.isfile(self.signal_file):
            self.signal_file = self.default_alarm
        self.theme_name = ttk.normalize_theme(self.theme_name)
        self.root.style.theme_use(self.theme_name)
        self.root.resizable(True, True)
        self.create_custom_title_bar()
        self.load_position()
        self.load_progress_position()
        self.load_presets()
        self.create_main_window()
        self.create_timer_window()
        self.apply_settings()
        self.on_mode_change()
        self.update_clock()
        self.root.after(50, self._timer_tick)

        self.root.report_callback_exception = self.report_callback_exception
        self._start_hotkeys()
        self.tray = Tray(os.path.join(BASE_DIR, 'clock.ico'), self.hotkey_events)
        self.tray.start()
        self.root.after(100, self._poll_hotkeys)
        self.root.after_idle(self.restore_overlays)

    def create_custom_title_bar(self):
        self.title_bar = ttk.Frame(self.root,padding=(12,6,12,5))
        self.title_bar.pack(fill="x")
        self.menu_button = ttk.Button(self.title_bar,text="☰",width=3,
            style="Toolbar.TButton",command=self.toggle_sidebar)
        self.menu_button.pack(side="left",padx=(0,8))
        self.menu_tooltip = ttk.ToolTip(self.menu_button,"Показать или скрыть меню разделов")
        self.title_label = ttk.Label(self.title_bar,text="Таймер",style="Header.TLabel")
        self.title_label.pack(side="left")
        ttk.Button(self.title_bar,text="Тема",style="Toolbar.TButton",
            command=lambda:self.change_theme("dark" if self.theme_name=="light" else "light")).pack(side="right")

    def open_updates(self):
        self.navigate("updates")
        check_for_updates(self.root,self.update_host)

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
            previous = self._remaining_precise
            snap = self.engine.adjust(seconds)
            if previous <= 0 < snap.remaining:
                self._alarm_generation += 1
            self._consume_snapshot(snap)
        else:
            try:
                total = int(self.minutes_entry.get()) * 60 + int(self.seconds_entry.get())
            except ValueError:
                total = 0
            minutes, remainder = divmod(max(1, total + seconds), 60)
            for entry, value in ((self.minutes_entry, minutes), (self.seconds_entry, remainder)):
                entry.delete(0, tk.END)
                entry.insert(0, f"{value:02d}")
            self.save_settings()

    def toggle_overlays(self):
        self.overlays_hidden = not self.overlays_hidden
        self._refresh_timer_visibility()
        self._sync_progress_visibility()

    def unlock_overlays(self):
        self.timer_locked = self.progress_locked = False
        self._apply_locks()

    def _apply_locks(self):
        for window, locked in ((self.timer_window, self.timer_locked), (self.progress_window, self.progress_locked)):
            try:
                windows.click_through(window, locked)
            except OSError:
                logger.exception("Overlay lock failed")

    def on_mode_change(self, event=None):
        if self.running or self.paused:
            self.mode_var.set(self.mode)
            return
        self.mode = self.mode_var.get()
        self.start_button.config(state="disabled" if self.mode == "Часы" else "normal")
        self.stage_label.config(text=self.target_time if self.mode == "До заданного времени" else "")
        self.update_clock()
        self.save_settings()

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
            if hasattr(self,"signal_label"):
                self.signal_label.configure(text=os.path.basename(self.signal_file))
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
            with self._audio_lock:
                self._play_alarm_locked(sound, generation)
        except (pygame.error, OSError) as exc:
            logger.warning("Audio error: %s", exc)

    def _play_alarm_locked(self, sound, generation):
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

    def _consume_snapshot(self, snap):
        self.running = snap.state == "running"
        self.paused = snap.state == "paused"
        self._remaining_precise = snap.remaining
        self.time_left = int(snap.remaining) if self.active_mode == "Секундомер" else snap.seconds
        self.initial_time = snap.duration
        self.signal_played = self.engine.signaled
        if snap.finished:
            self.stop_timer()
            if snap.expired:
                threading.Thread(target=self._play_alarm_sequence, args=(self._alarm_generation,), daemon=True).start()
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
        try:
            if self.running:
                self._consume_snapshot(self.engine.tick())
            elif not self.paused:
                self.update_clock()
        except Exception:
            logger.exception("Timer tick failed")
        finally:
            if self.root.winfo_exists():
                self.root.after(50 if self.running and self.progress_window.visible and self.progress_smooth else 200, self._timer_tick)

    def update_label(self):
        self._update_label_safe()

    def _update_label_safe(self):
        minutes, seconds = divmod(abs(self.time_left), 60)
        sign = "-" if self.time_left < 0 else ""
        color = self._active_color()
        if self.running and self.blink_critical and self._active_phase() == "critical" and int(time.monotonic() * 2) % 2:
            color = self.fg_idle
        label = f"{sign}{minutes:02d}:{seconds:02d}"
        self._render_text(label, color)
        self._refresh_panel_time(label)
        self._draw_progress()

    def update_num_plays(self):
        """Обновляет количество воспроизведений звука."""
        try:
            self.num_plays = max(0, min(100, int(self.num_plays_entry.get())))
        except ValueError:
            self.num_plays = 1
        self.num_plays_entry.delete(0, tk.END)
        self.num_plays_entry.insert(0, str(self.num_plays))
        self.save_settings()

    def toggle_sound(self):
        """Включает/выключает воспроизведение звука."""
        self.sound_enabled = self.sound_var.get()
        self.save_settings()

    def report_callback_exception(self, exc_type, value, traceback):
        logger.error("Tk callback failed", exc_info=(exc_type, value, traceback))

    def close(self):
        if hasattr(self.root,"_cancel_update"):
            self.root._cancel_update()
        self._alarm_generation += 1
        if self.hotkey_service:
            self.hotkey_service.close()
        if hasattr(self, "tray"):
            self.tray.close()
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        try:
            self._flush_settings()
        finally:
            for window in (self.timer_window, self.progress_window):
                window.close()
            self.root.destroy()

    def load_position(self):
        """Загружает позицию таймера из position.json."""
        if os.path.exists(self.position_path):
            try:
                with open(self.position_path, "r", encoding="utf-8") as f:
                    p = json.load(f)
                self.timer_pos = {"x": int(p["x"]), "y": int(p["y"])}
            except Exception:
                self.timer_pos = None

    def save_position(self):
        """Сохраняет позицию таймера в position.json."""
        try:
            x = self.timer_window.winfo_x()
            y = self.timer_window.winfo_y()
            data = {"x": x, "y": y}
            self.timer_pos = data
            self._write_position(self.position_path, data)
            self._render_text(force=True)
        except Exception:
            logger.exception("Timer position save failed")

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
            dialog.latest_label.config(text=f"Доступная версия: {value}")
        threading.Thread(target=worker, daemon=True).start()
        dialog.after(100, poll)

if __name__ == "__main__":
    windows.enable_dpi_awareness()
    """Запускает приложение."""
    root = ttk.Window(themename="light")
    icon_path = os.path.join(BASE_DIR, "clock.ico")
    if os.path.exists(icon_path):
        root.iconbitmap(icon_path)
    app = TransparentTimer(root)
    root.mainloop()

#pyinstaller --onefile --windowed --icon=clock.ico --add-data "alarm.wav;." --add-data "version.json;." timer.py
