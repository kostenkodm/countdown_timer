import tkinter as tk
from ui import design as ttk
from ui.design import ToolTip
from ui.pages import PagesMixin


class ControlPanelMixin(PagesMixin):
    def create_main_window(self):
        """Создаёт главное окно с современной темой и уменьшенными вертикальными отступами."""
        self.build_navigation()
        main_frame = self.pages["timer"]
        main_frame.columnconfigure(0, weight=1)
        # Compact mode selector, followed by a unified editable timer card.
        mode_row = ttk.Frame(main_frame)
        mode_row.pack(fill="x", pady=(0, 7))
        self.mode_var = tk.StringVar(value=self.mode)
        self.mode_combo = ttk.Combobox(mode_row, textvariable=self.mode_var,
            values=("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"),
            state="readonly", width=23)
        self.mode_combo.pack(side="left", fill="x", expand=True)
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)
        mode_button = ttk.Button(mode_row,text="…",width=3,command=self.configure_mode)
        mode_button.pack(side="right",padx=(6,0))
        self.mode_tooltip = ToolTip(mode_button,"Настроить текущий режим")

        card = ttk.Frame(main_frame,style="Card.TFrame",padding=(12,7))
        card.pack(fill="x",pady=(0,8))
        face = ttk.Frame(card,style="Card.TFrame")
        face.pack(fill="x")
        face.columnconfigure(0,weight=1)
        face.rowconfigure(0,weight=1,minsize=64)
        self.time_editor = ttk.Frame(face,style="Card.TFrame")
        self.time_editor.grid(row=0,column=0)
        digits = ("Segoe UI",34,"bold")
        self.minute_text = tk.StringVar(value=f"{self.last_minutes:02d}")
        self.second_text = tk.StringVar(value=f"{self.last_seconds:02d}")
        self.minutes_entry = ttk.Entry(self.time_editor,width=2,justify="center",
            font=digits,textvariable=self.minute_text,style="Timer.TEntry")
        self.minutes_entry.pack(side="left")
        ttk.Label(self.time_editor,text=":",font=digits,style="Card.TLabel").pack(side="left")
        self.seconds_entry = ttk.Entry(self.time_editor,width=2,justify="center",
            font=digits,textvariable=self.second_text,style="Timer.TEntry")
        self.seconds_entry.pack(side="left")
        # Width follows the value so 01:00 looks like one display, while long
        # intervals remain editable rather than being clipped.
        for var,entry in ((self.minute_text,self.minutes_entry),(self.second_text,self.seconds_entry)):
            def resize_field(*_,v=var,w=entry):
                w.configure(width=max(2,min(5,len(v.get()))))
            var.trace_add("write",resize_field)
            resize_field()
            entry.bind("<KeyRelease>",lambda e:self.save_settings())
            entry.bind("<FocusOut>",self._normalize_time)
            entry.bind("<Return>",lambda e:self.start_timer())
        self.panel_time = ttk.Label(face,text="00:00",font=digits,anchor="center",style="Card.TLabel")
        self.panel_time.grid(row=0,column=0,sticky="nsew")
        self.panel_time.grid_remove()
        status_row = ttk.Frame(card,style="Card.TFrame")
        status_row.pack(fill="x",pady=(1,4))
        self.panel_status = ttk.Label(status_row,text="Готов к запуску",style="Card.Muted.TLabel")
        self.panel_status.pack(side="left")
        self.stage_label = ttk.Label(status_row,text="",anchor="e",style="Card.Muted.TLabel")
        self.stage_label.pack(side="right",fill="x",expand=True)
        self.panel_progress = ttk.Progressbar(card,maximum=100,value=100,mode="determinate")
        self.panel_progress.pack(fill="x")

        quick_time = ttk.Frame(main_frame)
        quick_time.pack(fill="x", pady=(0,6))
        self.quick_time_buttons = []
        for index, minutes in enumerate((1, 3, 5, 10)):
            quick_time.columnconfigure(index, weight=1)
            button = ttk.Button(quick_time, text=f"{minutes} мин",
                command=lambda m=minutes: self.set_quick_duration(m), style="Preset.TButton")
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 2,0 if index == 3 else 2))
            self.quick_time_buttons.append(button)

        action_row = ttk.Frame(main_frame)
        action_row.pack(fill="x", pady=(0,5))
        action_row.columnconfigure((0,1), weight=1, uniform="action")
        self.start_button = ttk.Button(action_row, text="Старт", command=self.start_timer, style="Start.TButton")
        self.start_button.grid(row=0,column=0,sticky="ew",padx=(0,3))
        ttk.Button(action_row, text="Стоп", command=self.stop_timer, bootstyle="secondary-outline").grid(row=0,column=1,sticky="ew",padx=(3,0))

        adjust_row = ttk.Frame(main_frame)
        adjust_row.pack(fill="x", pady=(0,7))
        for col, (label, delta) in enumerate((("−30 сек",-30),("+30 сек",30),("+1 мин",60))):
            adjust_row.columnconfigure(col, weight=1)
            ttk.Button(adjust_row,text=label,command=lambda d=delta:self.adjust_time(d),
                       style="Preset.TButton").grid(row=0,column=col,sticky="ew",padx=(0 if col == 0 else 2,0 if col == 2 else 2))

        ttk.Separator(main_frame).pack(fill="x", pady=(0,4))
        self.output_status = ttk.Label(main_frame,text="Таймер и полоска",bootstyle="secondary")
        self.output_status.pack(anchor="w",pady=(0,1))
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
        layout_row.pack(fill="x", pady=(4,0))
        self.edit_button = ttk.Button(layout_row,text="Размещение",command=self.toggle_edit_overlays,bootstyle="secondary-outline")
        self.edit_button.pack(side="left",fill="x",expand=True,padx=(0,3))
        hide_button = ttk.Button(layout_row,text="Скрыть окно",command=self.hide_panel,bootstyle="secondary-outline")
        hide_button.pack(side="right",fill="x",expand=True,padx=(3,0))
        self.hide_window_tooltip = ToolTip(hide_button, text="Скрыть панель управления в системный трей. Таймер и полоска останутся на своих экранах. Для возврата нажмите на значок таймера в трее.", wraplength=300)
        self.build_settings_pages()
        self.navigate("timer")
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
        status = "Пауза" if self.paused else ("Отсчёт идёт" if self.running else "Готов к запуску")
        if self.panel_status.cget("text") != status:
            self.panel_status.configure(text=status)
        fraction = min(100,max(0,100*self._remaining_precise/max(1,self.initial_time))) if active else 100
        if active and self.active_mode == "Секундомер":
            fraction = 0
        if active and self._remaining_precise < 0:
            fraction = min(100,-100*self._remaining_precise/max(1,self.overtime_seconds))
        progress_style={"normal":"Horizontal.TProgressbar","warning":"Warning.Horizontal.TProgressbar","critical":"Critical.Horizontal.TProgressbar","overtime":"Danger.Horizontal.TProgressbar"}[self._active_phase()] if active else "Horizontal.TProgressbar"
        progress_key=(round(fraction,1),progress_style)
        if getattr(self,"_panel_progress_key",None)!=progress_key:
            self.panel_progress.configure(value=fraction,style=progress_style)
            self._panel_progress_key=progress_key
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
                self.panel_time.configure(style="Card.TLabel" if style=="default" else "Card."+style.capitalize()+".TLabel")
                self._panel_time_style = style
        if getattr(self,"_panel_editable",None) != editable:
            self._panel_editable = editable
            for button in self.quick_time_buttons:
                button.configure(state="normal" if editable else "disabled")

    def show_settings(self):
        self.navigate("appearance")

