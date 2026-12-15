import tkinter as tk
from ui import design as ttk
from ui.design import ToolTip


class ControlPanelMixin:
    def create_main_window(self):
        """Создаёт главное окно с современной темой и уменьшенными вертикальными отступами."""
        main_frame = ttk.Frame(self.root, padding=(14, 10))
        main_frame.pack(fill="both", expand=True)
        main_frame.columnconfigure(0, weight=1)
        # Mode selector above one large, editable time display.
        mode_row = ttk.Frame(main_frame)
        mode_row.pack(fill="x", pady=(0, 8))
        self.mode_var = tk.StringVar(value=self.mode)
        self.mode_combo = ttk.Combobox(mode_row, textvariable=self.mode_var,
            values=("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"),
            state="readonly", width=23)
        self.mode_combo.pack(side="left", fill="x", expand=True)
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)
        ttk.Button(mode_row, text="…", width=3, command=self.configure_mode,
                   bootstyle="secondary-outline").pack(side="right", padx=(6,0))

        face = ttk.Frame(main_frame)
        face.pack(fill="x", pady=(4,8))
        face.columnconfigure(0, weight=1)
        face.rowconfigure(0, weight=1, minsize=82)
        self.time_editor = ttk.Frame(face)
        self.time_editor.grid(row=0, column=0)
        self.minutes_entry = ttk.Entry(self.time_editor, width=4, justify="center", font=("Consolas", 34, "bold"))
        self.minutes_entry.insert(0, f"{self.last_minutes:02d}")
        self.minutes_entry.pack(side="left")
        ttk.Label(self.time_editor, text=":", font=("Consolas", 34, "bold")).pack(side="left")
        self.seconds_entry = ttk.Entry(self.time_editor, width=2, justify="center", font=("Consolas", 34, "bold"))
        self.seconds_entry.insert(0, f"{self.last_seconds:02d}")
        self.seconds_entry.pack(side="left")
        for entry in (self.minutes_entry, self.seconds_entry):
            entry.bind("<KeyRelease>", lambda e: self.save_settings())
            entry.bind("<FocusOut>", self._normalize_time)
            entry.bind("<Return>", lambda e: self.start_timer())
        self.panel_time = ttk.Label(face, text="00:00", font=("Consolas", 40, "bold"), anchor="center")
        self.panel_time.grid(row=0, column=0, sticky="nsew")
        self.panel_time.grid_remove()
        self.stage_label = ttk.Label(main_frame, text="", anchor="center", bootstyle="secondary")
        self.stage_label.pack(fill="x", pady=(0,4))

        quick_time = ttk.Frame(main_frame)
        quick_time.pack(fill="x", pady=(0,8))
        self.quick_time_buttons = []
        for index, minutes in enumerate((1, 3, 5, 10)):
            quick_time.columnconfigure(index, weight=1)
            button = ttk.Button(quick_time, text=f"{minutes} мин",
                command=lambda m=minutes: self.set_quick_duration(m), bootstyle="secondary-outline")
            button.grid(row=0, column=index, sticky="ew", padx=2)
            self.quick_time_buttons.append(button)

        action_row = ttk.Frame(main_frame)
        action_row.pack(fill="x", pady=(2,6))
        action_row.columnconfigure((0,1), weight=1, uniform="action")
        self.start_button = ttk.Button(action_row, text="Старт", command=self.start_timer, bootstyle="success")
        self.start_button.grid(row=0,column=0,sticky="ew",padx=(0,3),ipady=7)
        ttk.Button(action_row, text="Стоп", command=self.stop_timer, bootstyle="secondary-outline").grid(row=0,column=1,sticky="ew",padx=(3,0),ipady=7)

        adjust_row = ttk.Frame(main_frame)
        adjust_row.pack(fill="x", pady=(0,8))
        for col, (label, delta) in enumerate((("−30 сек",-30),("+30 сек",30),("+1 мин",60))):
            adjust_row.columnconfigure(col, weight=1)
            ttk.Button(adjust_row,text=label,command=lambda d=delta:self.adjust_time(d),
                       bootstyle="secondary-outline").grid(row=0,column=col,sticky="ew",padx=2)

        ttk.Separator(main_frame).pack(fill="x", pady=(1,8))
        # Independent output controls; hiding the panel never changes either overlay.
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.pack(fill="x")
        self.clock_var = tk.BooleanVar(value=self.show_clock)
        self.hide_timer_var = tk.BooleanVar(value=self.hide_timer)
        self.progress_var = tk.BooleanVar(value=self.show_progress)
        ttk.Checkbutton(bottom_frame, text="Часы", variable=self.clock_var,
                        command=self.toggle_clock_mode).pack(side="left",padx=(0,8))
        ttk.Checkbutton(bottom_frame, text="Полоска", variable=self.progress_var,
                        command=self.toggle_progress_bar).pack(side="left",padx=4)
        ttk.Checkbutton(bottom_frame, text="Скрывать в покое", variable=self.hide_timer_var,
                        command=self.toggle_timer_visibility).pack(side="left",padx=4)
        layout_row = ttk.Frame(main_frame)
        layout_row.pack(fill="x", pady=(8,0))
        self.edit_button = ttk.Button(layout_row,text="Размещение",command=self.toggle_edit_overlays,bootstyle="secondary-outline")
        self.edit_button.pack(side="left",fill="x",expand=True,padx=(0,3))
        hide_button = ttk.Button(layout_row,text="Скрыть окно",command=self.hide_panel,bootstyle="secondary-outline")
        hide_button.pack(side="right",fill="x",expand=True,padx=(3,0))
        self.hide_window_tooltip = ToolTip(hide_button, text="Скрыть панель управления в системный трей. Таймер и полоска останутся на своих экранах. Для возврата нажмите на значок таймера в трее.", wraplength=300)
        ttk.Label(main_frame, text=f"TransparentTimer {self.version}", anchor="center", bootstyle="secondary", font=("Segoe UI",8)).pack(fill="x",pady=(8,0))

        self.settings_window = ttk.Toplevel(self.root)
        self.settings_window.title("Настройки")
        self.settings_window.resizable(False,False)
        self.settings_window.attributes("-topmost", True)
        self.settings_window.protocol("WM_DELETE_WINDOW", self.settings_window.withdraw)
        self.settings_window.withdraw()
        tabs = ttk.Notebook(self.settings_window)
        tabs.pack(fill="both", expand=True, padx=14, pady=14)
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
        ttk.Button(sound_frame, text="Тест", command=self.play_sound, width=6, style="secondary.TButton").grid(row=0, column=3, padx=5, pady=3)

        tools_frame = ttk.Frame(tabs, padding=10)
        tabs.add(tools_frame, text="Управление")
        ttk.Button(tools_frame,text="Расширенные параметры",command=lambda:self.open_advanced_visual(self.settings_window)).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Горячие клавиши",command=self.open_hotkey_settings).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Мониторы",command=self.open_monitor_settings).pack(fill="x",pady=4)
        ttk.Button(tools_frame,text="Сброс расположения",command=self.reset_timer_position).pack(fill="x",pady=4)
        ttk.Button(self.settings_window,text="Готово",command=self.settings_window.withdraw).pack(pady=(0,8))
        general = ttk.Frame(tabs, padding=10)
        tabs.add(general,text="Общие")
        ttk.Button(general,text="Тема и оформление",command=self.open_theme_selection).pack(fill="x",pady=4)
        ttk.Button(general,text="Проверить обновления",command=self.open_updates).pack(fill="x",pady=4)
        ttk.Button(general,text="О программе",command=self.show_info).pack(fill="x",pady=4)
        preset_frame = ttk.Frame(tabs, padding=10)
        tabs.add(preset_frame,text="Пресеты")
        self.preset_var = tk.StringVar()
        self.preset_combo = ttk.Combobox(preset_frame,textvariable=self.preset_var,state="readonly",width=28)
        self.update_preset_menu()
        self.preset_combo.bind("<<ComboboxSelected>>", self.apply_preset)
        self.preset_combo.pack(fill="x",pady=5)
        preset_actions = ttk.Frame(preset_frame)
        preset_actions.pack(fill="x")
        ttk.Button(preset_actions,text="Сохранить",command=self.save_new_preset).pack(side="left",padx=3)
        ttk.Button(preset_actions,text="Удалить",command=self.delete_preset).pack(side="left",padx=3)
        self._refresh_panel_time()

    def _normalize_time(self, event=None):
        try:
            total = int(self.minutes_entry.get()) * 60 + int(self.seconds_entry.get())
        except ValueError:
            return
        if not 0 <= total <= 86400:
            return
        for field, value in zip((self.minutes_entry, self.seconds_entry), divmod(total,60)):
            field.delete(0,tk.END)
            field.insert(0,f"{value:02d}")
        self.save_settings()

    def set_quick_duration(self, minutes):
        if self.running or self.paused or self.mode != "Обратный отсчёт":
            return
        for field, value in ((self.minutes_entry,minutes),(self.seconds_entry,0)):
            field.delete(0,tk.END)
            field.insert(0,f"{value:02d}")
        self.save_settings()

    def _refresh_panel_time(self, label=None):
        if not hasattr(self,"panel_time"):
            return
        active = self.running or self.paused
        editable = not active and self.mode == "Обратный отсчёт"
        if editable:
            self.panel_time.grid_remove()
            self.time_editor.grid()
        else:
            self.time_editor.grid_remove()
            self.panel_time.grid()
            if label is None:
                if active:
                    minutes, seconds = divmod(abs(self.time_left),60)
                    label = f"{'-' if self.time_left < 0 else ''}{minutes:02d}:{seconds:02d}"
                elif self.mode == "Часы":
                    import time
                    label = time.strftime("%H:%M:%S")
                elif self.mode == "До заданного времени":
                    label = self.target_time
                else:
                    label = "00:00"
            if self.panel_time.cget("text") != label:
                self.panel_time.configure(text=label)
            style = {"normal":"success","warning":"warning","critical":"critical","overtime":"danger"}[self._active_phase()] if active else "default"
            if getattr(self, "_panel_time_style", None) != style:
                self.panel_time.configure(bootstyle=style)
                self._panel_time_style = style
        if getattr(self,"_panel_editable",None) != editable:
            self._panel_editable = editable
            for button in self.quick_time_buttons:
                button.configure(state="normal" if editable else "disabled")

    def show_settings(self):
        self.settings_window.deiconify()
        self.settings_window.lift()
