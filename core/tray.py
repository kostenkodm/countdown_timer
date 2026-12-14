"""System tray; callbacks publish commands, never call Tk."""
import threading


class Tray:
    def __init__(self, icon_path, events):
        self.events = events
        self.ready = threading.Event()
        self.icon = None
        self.thread = None
        self.icon_path = icon_path

    def start(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            try:
                with Image.open(self.icon_path) as source:
                    image = source.convert("RGBA")
            except OSError:
                image = Image.new("RGBA", (64, 64), (28, 46, 64, 255))
                draw = ImageDraw.Draw(image)
                draw.ellipse((8, 8, 56, 56), outline="white", width=4)
                draw.line((32, 16, 32, 32, 45, 39), fill="white", width=4)
            def command(action):
                return lambda icon, item: self.events.put(("action", action))
            menu = pystray.Menu(
                pystray.MenuItem("Настройки и пресеты", command("show_panel"), default=True),
                pystray.MenuItem("Старт / Пауза / Продолжить", command("toggle")),
                pystray.MenuItem("Стоп", command("stop")),
                pystray.MenuItem("Показать / скрыть индикаторы", command("visibility")),
                pystray.MenuItem("Разблокировать индикаторы", command("unlock")),
                pystray.MenuItem("Выход", command("exit")),
            )
            self.icon = pystray.Icon("TransparentTimer", image, "TransparentTimer", menu)
            def setup(icon):
                icon.visible = True
                self.ready.set()
            self.thread = threading.Thread(target=lambda: self.icon.run(setup=setup), daemon=True)
            self.thread.start()
        except Exception as exc:
            self.events.put(("error", "Tray unavailable: " + str(exc)))

    def close(self):
        if self.icon and self.ready.is_set():
            self.icon.stop()
