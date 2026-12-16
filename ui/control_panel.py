import tkinter as tk
from ui import design as ttk
from ui.design import ToolTip
from ui.pages import PagesMixin


class ControlPanelMixin(PagesMixin):
    def create_main_window(self):
        """Создаёт главное окно с современной темой и уменьшенными вертикальными отступами."""
        self.build_navigation()
        main_frame = self.pages["timer"]
        # One grid for every control row; each cell has the same 3 px gutters.
        for column in range(4):
            main_frame.columnconfigure(column, weight=1, uniform="timer")
        def place(widget, row, column=0, span=1, bottom=6, sticky="nsew"):
            widget.grid(row=row, column=column, columnspan=span,
                        padx=3, pady=(0,bottom), sticky=sticky)
        # Mode selection shares the same grid as the remaining controls.
        self.mode_var = tk.StringVar(value=self.mode)
        self.mode_combo = ttk.Combobox(main_frame, textvariable=self.mode_var,
            values=("Обратный отсчёт", "Секундомер", "Часы", "До заданного времени", "Последовательность"),
            state="readonly", width=23)
        place(self.mode_combo, 0, span=3, bottom=7)
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)
        mode_button = ttk.Button(main_frame,text="Режим…",command=self.configure_mode,style="Preset.TButton")
        place(mode_button, 0, 3, bottom=7)
        self.mode_tooltip = ToolTip(mode_button,"Настроить текущий режим")

        card = ttk.Frame(main_frame,style="Card.TFrame",padding=(12,7))
        place(card, 1, span=4, bottom=8)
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

        self.quick_time_buttons = []
        for column, minutes in enumerate((1, 3, 5, 10)):
            button = ttk.Button(main_frame, text=f"{minutes} мин",
                command=lambda m=minutes: self.set_quick_duration(m), style="Preset.TButton")
            place(button, 2, column)
            self.quick_time_buttons.append(button)

        self.start_button = ttk.Button(main_frame, text="Старт", command=self.start_timer, style="Start.TButton")
        self.stop_button = ttk.Button(main_frame, text="Стоп", command=self.stop_timer, bootstyle="secondary-outline")
        place(self.start_button, 3, span=2)
        place(self.stop_button, 3, 2, span=2)

        self.adjust_buttons = []
        for column, (label, delta) in enumerate((("−1 мин",-60),("−30 сек",-30),("+30 сек",30),("+1 мин",60))):
            button = ttk.Button(main_frame,text=label,command=lambda d=delta:self.adjust_time(d),style="Preset.TButton")
            place(button, 4, column)
            self.adjust_buttons.append(button)

        place(ttk.Separator(main_frame), 5, span=4, bottom=4, sticky="ew")
        self.output_status = ttk.Label(main_frame,text="Таймер и полоска",bootstyle="secondary")
        place(self.output_status, 6, span=4, bottom=2, sticky="w")
        # Independent output controls; hiding the panel never changes either overlay.
        self.clock_var = tk.BooleanVar(value=self.show_clock)
        self.hide_timer_var = tk.BooleanVar(value=self.hide_timer)
        self.progress_var = tk.BooleanVar(value=self.show_progress)
        for column, span, label, var, command in (
            (0,1,"Часы",self.clock_var,self.toggle_clock_mode),
            (1,1,"Полоска",self.progress_var,self.toggle_progress_bar),
            (2,2,"Скрывать в покое",self.hide_timer_var,self.toggle_timer_visibility),
        ):
            place(ttk.Checkbutton(main_frame,text=label,variable=var,command=command),
                  7,column,span,bottom=4,sticky="w")
        self.edit_button = ttk.Button(main_frame,text="Размещение",command=self.toggle_edit_overlays,bootstyle="secondary-outline")
        place(self.edit_button, 8, span=2,bottom=0)
        hide_button = ttk.Button(main_frame,text="Скрыть окно",command=self.hide_panel,bootstyle="secondary-outline")
        self.hide_window_button = hide_button
        place(hide_button, 8, 2, span=2,bottom=0)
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

