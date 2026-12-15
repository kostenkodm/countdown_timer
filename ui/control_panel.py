import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.tooltip import ToolTip


class ControlPanelMixin:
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
        self.minutes_entry.insert(0, str(self.last_minutes))
        self.minutes_entry.grid(row=0, column=1, pady=3)
        ttk.Label(time_frame, text="Секунды:").grid(row=0, column=2, padx=10, pady=3, sticky="e")
        self.seconds_entry = ttk.Entry(time_frame, width=8)
        self.seconds_entry.insert(0, str(self.last_seconds))
        self.seconds_entry.grid(row=0, column=3, pady=3)
        self.mode_var = tk.StringVar(value=self.mode)
        self.mode_combo = ttk.Combobox(time_frame, textvariable=self.mode_var, values=("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"), state="readonly", width=23)
        self.mode_combo.grid(row=1, column=0, columnspan=3, padx=6, pady=4, sticky="ew")
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)
        for entry in (self.minutes_entry, self.seconds_entry):
            entry.bind("<KeyRelease>", lambda e: self.save_settings())
        ttk.Button(time_frame, text="...", width=4, command=self.configure_mode).grid(row=1, column=3)
        self.stage_label = ttk.Label(time_frame, text="")
        self.stage_label.grid(row=2, column=0, columnspan=4, sticky="w", padx=6)

        self.settings_window = tk.Toplevel(self.root)
        self.settings_window.title("Настройки таймера")
        self.settings_window.attributes("-topmost", True)
        self.settings_window.protocol("WM_DELETE_WINDOW", self.settings_window.withdraw)
        self.settings_window.withdraw()
        tabs = ttk.Notebook(self.settings_window)
        tabs.pack(fill="both", expand=True, padx=8, pady=8)
        visual_frame = ttk.Frame(tabs, padding=10)
        tabs.add(visual_frame, text="Цифры")
        ttk.Label(visual_frame, text="Размер шрифта:").grid(row=0, column=0, padx=10, pady=3, sticky="e")
        self.font_scale = ttk.Scale(visual_frame, from_=10, to=60, orient=tk.HORIZONTAL, command=lambda v: self.apply_settings())
        self.font_scale.set(self.font_size)
        self.font_scale.grid(row=0, column=1, sticky="we", pady=3)
        self.font_value_label = ttk.Label(visual_frame, text=str(self.font_size), width=4)
        self.font_value_label.grid(row=0, column=2, padx=5, pady=3)
        ttk.Label(visual_frame, text="Непрозрачность:").grid(row=1, column=0, padx=10, pady=3, sticky="e")
        self.opacity_scale = ttk.Scale(visual_frame, from_=0.1, to=1.0, orient=tk.HORIZONTAL, command=lambda v: self.apply_settings())
        self.opacity_scale.set(self.opacity)
        self.opacity_scale.grid(row=1, column=1, sticky="we", pady=3)
        self.opacity_value_label = ttk.Label(visual_frame, text=f"{self.opacity:.2f}", width=4)
        self.opacity_value_label.grid(row=1, column=2, padx=5, pady=3)
        ttk.Label(visual_frame, text="Обводка, px:").grid(row=2, column=0, padx=10, pady=3, sticky="e")
        outline = self.outline_var = tk.IntVar(value=self.outline_width)
        def outline_changed(event=None):
            try:
                self.outline_width = max(0, min(4, int(outline.get())))
            except (ValueError, tk.TclError):
                return
            self.apply_settings()
        spin = ttk.Spinbox(visual_frame, from_=0, to=4, width=5, textvariable=outline, command=outline_changed)
        spin.grid(row=2, column=1, sticky="w")
        spin.bind("<FocusOut>", outline_changed)
        for col, key, label in ((0, "text_shadow", "Тень"), (1, "text_plate", "Подложка")):
            var = tk.BooleanVar(value=getattr(self,key))
            setattr(self, "shadow_var" if key == "text_shadow" else "plate_var", var)
            def changed(k=key,v=var):
                setattr(self,k,v.get())
                self.apply_settings()
            ttk.Checkbutton(visual_frame,text=label,variable=var,command=changed).grid(row=3,column=col,sticky="w",padx=8)

        ttk.Button(visual_frame, text="Шрифт", command=self.open_font_dialog).grid(row=4,column=0,padx=8,pady=6)
        for col, key, label in ((0,"positive","Цвет отсчёта"),(1,"negative","Превышение"),(2,"idle","Часы")):
            ttk.Button(visual_frame,text=label,command=lambda k=key:self.choose_color(k)).grid(row=5,column=col,padx=3,pady=3)
        sound_frame = ttk.Frame(tabs, padding=10)
        tabs.add(sound_frame, text="Звук")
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

        tools_frame = ttk.Frame(tabs, padding=10)
        tabs.add(tools_frame, text="Управление")
        ttk.Button(tools_frame,text="Расширенные параметры",command=lambda:self.open_advanced_visual(self.settings_window)).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Горячие клавиши",command=self.open_hotkey_settings).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Мониторы",command=self.open_monitor_settings).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Сброс расположения",command=self.reset_timer_position).pack(fill="x",pady=4)
        ttk.Button(self.settings_window,text="Готово",command=self.settings_window.withdraw).pack(pady=(0,8))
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
        ttk.Button(button_frame, text="Настройки", command=self.show_settings, width=12).pack(side="left", padx=3)

        quick = ttk.Frame(main_frame)
        quick.pack(fill="x", pady=3)
        for label, delta in (("-30 сек",-30),("+30 сек",30),("+1 мин",60)):
            ttk.Button(quick,text=label,command=lambda d=delta:self.adjust_time(d)).pack(side="left",padx=2)
        self.edit_button = ttk.Button(quick,text="Размещение",command=self.toggle_edit_overlays)
        self.edit_button.pack(side="left",padx=2)
        hide_button = ttk.Button(quick, text="Скрыть окно", command=self.hide_panel)
        hide_button.pack(side="left", padx=2)
        self.hide_window_tooltip = ToolTip(hide_button, text="Скрыть панель управления в системный трей. Таймер и полоска останутся на своих экранах. Для возврата нажмите на значок таймера в трее.", wraplength=300)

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


    def show_settings(self):
        self.settings_window.deiconify()
        self.settings_window.lift()
