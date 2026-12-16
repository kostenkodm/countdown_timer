"""Persistent pages in one window. No settings Toplevels."""
import os
import tkinter as tk
from tkinter import colorchooser, font as tkfont, messagebox
from PIL import Image, ImageTk
from core import windows, hotkeys
from core.render import text_image, progress_image
from core.indication import phase
from ui import design as ttk

class PagesMixin:
    def build_navigation(self):
        self.root.resizable(True,True)
        self.sidebar_open = False
        self.collapsed_width = 470
        self.expanded_width = 640
        self.root.minsize(self.collapsed_width,400)
        self.root.geometry(f"{self.collapsed_width}x{min(440,max(400,self.root.winfo_screenheight()-100))}")
        shell = ttk.Frame(self.root)
        shell.pack(fill="both",expand=True,padx=12,pady=(0,10))
        shell.columnconfigure(1,weight=1)
        shell.rowconfigure(0,weight=1)
        self.sidebar = ttk.Frame(shell,style="Sidebar.TFrame",padding=4)
        self.sidebar.grid(row=0,column=0,sticky="ns",padx=(0,10))
        self.sidebar.grid_remove()
        right = ttk.Frame(shell)
        right.grid(row=0,column=1,sticky="nsew")
        right.columnconfigure(0,weight=1)
        right.rowconfigure(0,weight=1)
        self.page_canvas = tk.Canvas(right,highlightthickness=0,borderwidth=0,
                                     background=self.style.palette["bg"])
        self.page_scroll = ttk.Scrollbar(right,orient="vertical",command=self.page_canvas.yview)
        self.page_scroll.grid(row=0,column=1,sticky="ns",padx=(4,0))
        self.page_scroll.grid_remove()
        self.page_canvas.configure(yscrollcommand=self._set_page_scroll)
        self.page_canvas.grid(row=0,column=0,sticky="nsew")
        self.page_host = ttk.Frame(self.page_canvas,padding=(1,0,1,2))
        self.page_item = self.page_canvas.create_window(0,0,anchor="nw",window=self.page_host)
        self.page_canvas.bind("<Configure>",lambda e:self.page_canvas.itemconfigure(self.page_item,width=e.width))
        self.page_host.bind("<Configure>",lambda e:self.page_canvas.configure(scrollregion=self.page_canvas.bbox("all")))
        self.root.bind("<MouseWheel>",self._page_wheel,add="+")
        self.pages,self.nav_buttons,self.page_titles = {},{},{}
        self.active_page = None
        self.control_vars = {}
        self.control_labels = {}
        self.preview_images = {}
        self.preview_labels = {}
        for key,title in (("timer","Таймер"),("progress","Прогресс-бар"),
                          ("appearance","Внешний вид"),("sound","Звук"),
                          ("screens","Экраны"),("keys","Горячие клавиши"),
                          ("presets","Пресеты"),("updates","Обновления"),("about","О программе")):
            page = ttk.Frame(self.page_host,padding=(2,2))
            self.pages[key] = page
            self.page_titles[key] = title
            button = ttk.Button(self.sidebar,text=title,style="Nav.TButton",
                               command=lambda k=key:self.navigate(k),width=16)
            button.pack(fill="x",pady=1)
            self.nav_buttons[key] = button

    def _set_page_scroll(self,first,last):
        self.page_scroll.set(first,last)
        # Hide the track entirely on short pages, not just its thumb.
        if float(first)<=0.0001 and float(last)>=0.9999:
            self.page_scroll.grid_remove()
        else:
            self.page_scroll.grid()

    def toggle_sidebar(self):
        width,height = self.root.winfo_width(),self.root.winfo_height()
        self.sidebar_open = not self.sidebar_open
        if self.sidebar_open:
            self.sidebar.grid()
            self.menu_button.configure(text="‹")
            self.root.minsize(self.expanded_width,400)
            self._width_before_menu = width
            self._menu_auto_width = max(width,self.expanded_width)
            if width < self.expanded_width:
                self.root.geometry(f"{self._menu_auto_width}x{height}")
        else:
            self.sidebar.grid_remove()
            self.menu_button.configure(text="☰")
            self.root.minsize(self.collapsed_width,400)
            # Restore the compact width only if the opening enlarged the window
            # and the user has not manually resized it in the meantime.
            if width == self._menu_auto_width and self._width_before_menu < width:
                self.root.geometry(f"{self._width_before_menu}x{height}")

    def _page_wheel(self,event):
        # Comboboxes, entries and sliders retain their own scrolling behavior.
        if not isinstance(event.widget,(ttk.Combobox,ttk.Entry,ttk.Scale,ttk.Spinbox)):
            self.page_canvas.yview_scroll(-int(event.delta/120)*3,"units")

    def navigate(self,key):
        if self.active_page is not None:
            self.pages[self.active_page].pack_forget()
        self.active_page = key
        self.title_label.configure(text=self.page_titles[key])
        self.pages[key].pack(fill="both",expand=True)
        for name,button in self.nav_buttons.items():
            button.configure(style="Selected.Nav.TButton" if name==key else "Nav.TButton")
        self.page_canvas.yview_moveto(0)
        self.page_canvas.configure(background=self.style.palette["bg"])
        if key=="screens" and hasattr(self,"timer_window"):
            self.refresh_screen_controls()
        if key=="timer":
            self.refresh_output_status()
        self.refresh_preview()

    def page_heading(self,parent,title,detail):
        ttk.Label(parent,text=detail,bootstyle="secondary",wraplength=360).pack(anchor="w",pady=(0,7))

    def section(self,parent,title):
        frame = ttk.Frame(parent,padding=(4,4))
        frame.pack(fill="x",pady=(2,4))
        ttk.Label(frame,text=title,style="Header.TLabel").pack(anchor="w",pady=(0,4))
        return frame

    def row(self,parent,title):
        row = ttk.Frame(parent)
        row.pack(fill="x",pady=2)
        ttk.Label(row,text=title,wraplength=184).pack(side="left",anchor="w",padx=(0,8))
        return row

    def flag(self,parent,title,key):
        var = tk.BooleanVar(value=getattr(self,key))
        self.control_vars[key]=var
        if key=="text_shadow": self.shadow_var=var
        if key=="text_plate": self.plate_var=var
        ttk.Checkbutton(parent,text=title,variable=var,command=lambda:self.change_value(key,var.get())).pack(anchor="w",pady=3)
        return var

    def slider(self,parent,title,key,lo,hi,percent=False):
        row=self.row(parent,title)
        var=tk.DoubleVar(value=getattr(self,key))
        self.control_vars[key]=var
        fmt=lambda v: f"{round(v*100)}%" if percent else str(round(v))
        value=ttk.Label(row,text=fmt(var.get()),width=5,anchor="e")
        value.pack(side="right",padx=(8,0))
        self.control_labels[key]=(value,fmt)
        def changed(v):
            n=float(v) if percent else round(float(v))
            value.configure(text=fmt(n))
            self.change_value(key,n)
        scale=ttk.Scale(row,from_=lo,to=hi,variable=var,command=changed,length=116)
        scale.pack(side="right")
        return scale,value

    def change_value(self,key,value):
        setattr(self,key,value)
        if not hasattr(self,"timer_window"):
            return
        self.apply_settings()
        self._sync_progress_visibility()
        if self.running or self.paused:
            self._update_label_safe()
        self.refresh_preview()

    def build_settings_pages(self):
        self.build_progress()
        self.build_appearance()
        self.build_sound()
        self.build_screens()
        self.build_keys()
        self.build_presets()
        self.build_updates()
        self.build_about()

    def build_progress(self):
        page=self.pages["progress"]
        self.page_heading(page,"Прогресс-бар","Отдельный индикатор на выбранном экране")
        self.add_preview(page,"progress")
        s=self.section(page,"Размер и отображение")
        ttk.Checkbutton(s,text="Показывать прогресс-бар",variable=self.progress_var,command=self.toggle_progress_bar).pack(anchor="w",pady=4)
        self.slider(s,"Длина, px","progress_width",120,800)
        self.slider(s,"Толщина, px","progress_thickness",4,24)
        self.slider(s,"Непрозрачность","progress_opacity",.1,1,True)
        for key,label in (("progress_rounded","Скруглённые концы"),("progress_vertical","Вертикальная полоска"),("progress_reverse","Обратное направление"),("progress_track","Фоновая дорожка"),("progress_ticks","Деления 25 / 50 / 75%"),("progress_smooth","Плавная анимация")):
            self.flag(s,label,key)

    def build_appearance(self):
        page=self.pages["appearance"]
        self.page_heading(page,"Внешний вид","Цифры, тема и цветовые пороги")
        self.add_preview(page,"appearance")
        s=self.section(page,"Оформление")
        row=self.row(s,"Тема")
        self.theme_var=tk.StringVar(value="Тёмная" if self.theme_name=="dark" else "Светлая")
        combo=ttk.Combobox(row,textvariable=self.theme_var,values=("Светлая","Тёмная"),state="readonly",width=14)
        combo.pack(side="right")
        combo.bind("<<ComboboxSelected>>",lambda e:self.change_theme("dark" if self.theme_var.get()=="Тёмная" else "light"))
        row=self.row(s,"Шрифт")
        self.font_var=tk.StringVar(value=self.font_family)
        self.control_vars["font_family"]=self.font_var
        font=ttk.Combobox(row,textvariable=self.font_var,values=sorted(set(tkfont.families())),state="readonly",width=18)
        font.pack(side="right")
        font.bind("<<ComboboxSelected>>",lambda e:self.change_value("font_family",self.font_var.get()))
        row=self.row(s,"Начертание")
        weight=tk.StringVar(value=self.font_weight)
        self.control_vars["font_weight"]=weight
        combo=ttk.Combobox(row,textvariable=weight,values=("normal","bold"),state="readonly",width=14)
        combo.pack(side="right")
        combo.bind("<<ComboboxSelected>>",lambda e:self.change_value("font_weight",weight.get()))
        self.font_scale,self.font_value_label=self.slider(s,"Размер шрифта","font_size",10,60)
        self.opacity_scale,self.opacity_value_label=self.slider(s,"Непрозрачность","opacity",.1,1,True)
        _,_=self.slider(s,"Обводка, px","outline_width",0,4)
        self.outline_var=self.control_vars["outline_width"]
        self.flag(s,"Тень","text_shadow")
        self.flag(s,"Подложка","text_plate")
        s=self.section(page,"Цвета по оставшемуся времени")
        self.flag(s,"Цветовые пороги","warning_enabled")
        self.flag(s,"Мигание при критическом остатке","blink_critical")
        for key,title in (("fg_positive","Обычный отсчёт"),("fg_warning","Предупреждение"),("fg_critical","Критический остаток"),("fg_negative","Превышение"),("fg_idle","Часы в покое")):
            row=self.row(s,title)
            swatch=tk.Label(row,width=4,background=getattr(self,key),relief="solid",borderwidth=1)
            swatch.pack(side="right",padx=(6,0))
            self.control_labels[key]=(swatch,None)
            ttk.Button(row,text="Цвет",command=lambda k=key:self.pick_color(k)).pack(side="right")
        self.threshold_vars={}
        for key,title,lo,hi in (("warning_percent","Предупреждение, %",0,100),("critical_percent","Критический порог, %",0,100),("overtime_seconds","Превышение, сек",1,86400)):
            row=self.row(s,title)
            var=tk.StringVar(value=str(getattr(self,key)))
            self.threshold_vars[key]=var
            self.control_vars[key]=var
            entry=ttk.Entry(row,textvariable=var,width=9,justify="right")
            entry.pack(side="right")
            entry.bind("<Return>",lambda e:self.apply_thresholds())
        ttk.Button(s,text="Применить пороги",command=self.apply_thresholds,bootstyle="success").pack(anchor="e",pady=8)

    def apply_thresholds(self):
        try:
            values={k:int(v.get()) for k,v in self.threshold_vars.items()}
            if not 0<=values["critical_percent"]<=values["warning_percent"]<=100 or not 1<=values["overtime_seconds"]<=86400:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Пороги","Критический порог не выше предупреждения; оба от 0 до 100%. Превышение от 1 до 86400 сек.",parent=self.root)
            return
        for key,value in values.items():
            setattr(self,key,value)
        self.engine.overtime=self.overtime_seconds
        self.apply_settings()
        if self.running or self.paused:
            self._update_label_safe()
        self.refresh_preview()

    def pick_color(self,key):
        color=colorchooser.askcolor(initialcolor=getattr(self,key),parent=self.root)[1]
        if color:
            setattr(self,key,color)
            self.control_labels[key][0].configure(background=color)
            self.apply_settings()
            if self.running or self.paused:
                self._update_label_safe()
            self.refresh_preview()

    def add_preview(self,page,key):
        frame=ttk.Frame(page,padding=(0,3))
        frame.pack(fill="x")
        label=ttk.Label(frame,anchor="center")
        label.pack(fill="x")
        self.preview_labels[key]=label
        row=ttk.Frame(frame)
        row.pack(fill="x",pady=5)
        ttk.Label(row,text="Предпросмотр остатка").pack(side="left")
        if not hasattr(self,"preview_percent"):
            self.preview_percent=tk.DoubleVar(value=65)
        ttk.Scale(row,from_=0,to=100,variable=self.preview_percent,command=lambda v:self.refresh_preview(),length=90).pack(side="right")
        ttk.Button(row,text="Фон",command=self.toggle_preview_background).pack(side="right",padx=5)

    def toggle_preview_background(self):
        self.preview_light=not getattr(self,"preview_light",False)
        self.refresh_preview()

    def refresh_preview(self):
        key=getattr(self,"active_page",None)
        if key not in getattr(self,"preview_labels",{}):
            return
        percent=float(self.preview_percent.get())
        remaining=300*percent/100
        sec=round(remaining)
        color={"normal":self.fg_positive,"warning":self.fg_warning,"critical":self.fg_critical,"overtime":self.fg_negative}[phase(remaining,300,self.warning_percent,self.critical_percent,self.warning_enabled)]
        bg="#F2F4F7" if getattr(self,"preview_light",False) else "#202630"
        canvas=Image.new("RGBA",(342,116),bg)
        text=text_image(f"{sec//60:02d}:{sec%60:02d}",color,self.font_family,self.font_weight,min(80,max(10,round(self.font_size*1.3))),self.outline_width,self.text_shadow,self.text_plate)
        length=max(20,round(self.progress_width*min(1,320/max(1,self.progress_width))))
        bar=progress_image(length,max(2,self.progress_thickness),percent/100,color,self.progress_vertical,self.progress_reverse,self.progress_rounded,self.progress_track,self.progress_ticks)
        for image,opacity,maxsize,center in ((text,self.opacity,(310,76),(171,40)),(bar,self.progress_opacity,(300,32),(171,98))):
            image.thumbnail(maxsize,Image.Resampling.LANCZOS)
            image.putalpha(image.getchannel("A").point(lambda a:round(a*opacity)))
            canvas.alpha_composite(image,(center[0]-image.width//2,center[1]-image.height//2))
        photo=ImageTk.PhotoImage(canvas,master=self.root)
        self.preview_images[key]=photo
        self.preview_labels[key].configure(image=photo)

    def build_sound(self):
        page=self.pages["sound"]
        self.page_heading(page,"Звук","Сигнал об окончании регламента")
        s=self.section(page,"Сигнал")
        self.sound_var=tk.BooleanVar(value=self.sound_enabled)
        ttk.Checkbutton(s,text="Воспроизводить сигнал",variable=self.sound_var,command=self.toggle_sound).pack(anchor="w",pady=6)
        row=self.row(s,"Количество повторов")
        self.num_plays_entry=ttk.Entry(row,width=8,justify="right")
        self.num_plays_entry.insert(0,str(self.num_plays))
        self.num_plays_entry.pack(side="right")
        self.num_plays_entry.bind("<FocusOut>",lambda e:self.update_num_plays())
        self.num_plays_entry.bind("<Return>",lambda e:self.update_num_plays())
        self.signal_label=ttk.Label(s,text=os.path.basename(self.signal_file),wraplength=340)
        self.signal_label.pack(anchor="w",pady=8)
        row=ttk.Frame(s);row.pack(fill="x")
        ttk.Button(row,text="Выбрать WAV",command=self.choose_signal).pack(side="left",padx=(0,5))
        ttk.Button(row,text="Проверить",command=self.play_sound).pack(side="left")

    def build_screens(self):
        page=self.pages["screens"]
        self.page_heading(page,"Экраны","Независимое положение цифр и полоски")
        self.screen_container=self.section(page,"Мониторы")
        self.screen_rows=ttk.Frame(self.screen_container)
        self.screen_rows.pack(fill="x")
        ttk.Button(self.screen_container,text="Обновить список",command=self.refresh_screen_controls).pack(anchor="e",pady=5)
        s=self.section(page,"Видимость и размещение")
        for label,var,action in (("Часы в покое",self.clock_var,self.toggle_clock_mode),("Скрывать в покое",self.hide_timer_var,self.toggle_timer_visibility)):
            ttk.Checkbutton(s,text=label,variable=var,command=action).pack(anchor="w",pady=4)
        for title,key in (("Блокировать цифры","timer_locked"),("Блокировать полоску","progress_locked")):
            var=tk.BooleanVar(value=getattr(self,key));self.control_vars[key]=var
            ttk.Checkbutton(s,text=title,variable=var,command=lambda k=key,v=var:self.set_lock(k,v.get())).pack(anchor="w",pady=4)
        self.screen_edit_button=ttk.Button(s,text="Показать для размещения",command=self.toggle_edit_overlays)
        self.screen_edit_button.pack(fill="x",pady=4)
        ttk.Button(s,text="Сбросить расположение",command=self.reset_screen_positions).pack(fill="x",pady=4)

    def reset_screen_positions(self):
        self.reset_timer_position()
        self.refresh_screen_controls()
        self.refresh_output_status()

    def set_lock(self,key,value):
        setattr(self,key,value)
        self._apply_locks()

    def refresh_output_status(self):
        if not hasattr(self,"timer_window"):
            return
        areas=windows.monitors()
        if not areas:
            return
        n=[windows.monitor_index(w.x,w.y,w.width,w.height,areas)+1 for w in (self.timer_window,self.progress_window)]
        self.output_status.configure(text=f"Таймер: экран {n[0]}   ·   Полоска: экран {n[1]}" if self.show_progress else f"Таймер: экран {n[0]}   ·   Полоска отключена")

    def refresh_screen_controls(self):
        if not hasattr(self,"timer_window"):
            return
        for child in self.screen_rows.winfo_children():
            child.destroy()
        areas=windows.monitors()
        if not areas:
            ttk.Label(self.screen_rows,text="Мониторы не обнаружены").pack(anchor="w")
            return
        labels=[f"{i+1}: {r-l}×{b-t}"+(" (основной)" if primary else "") for i,(l,t,r,b,primary) in enumerate(areas)]
        rows=[]
        for title,win in (("Цифры",self.timer_window),("Полоска",self.progress_window)):
            current=windows.monitor_index(win.x,win.y,win.width,win.height,areas)
            row=self.row(self.screen_rows,title)
            monitor=ttk.Combobox(row,values=labels,state="readonly",width=20)
            monitor.current(current);monitor.pack(side="right")
            row=self.row(self.screen_rows,"Положение")
            anchor=ttk.Combobox(row,values=("Текущее положение","Центр","Сверху","Снизу","Слева","Справа"),state="readonly",width=20)
            anchor.current(0);anchor.pack(side="right")
            rows.append((win,monitor,anchor,current))
        def apply():
            for win,monitor,anchor,current in rows:
                i=monitor.current()
                if i<0: continue
                l,t,r,b,_=areas[i]
                w,h=win.width,win.height
                edge=anchor.get()
                if edge=="Текущее положение":
                    if i==current: continue
                    ol,ot,*_=areas[current]
                    x,y=l+win.x-ol,t+win.y-ot
                else:
                    x,y=l+(r-l-w)//2,t+(b-t-h)//2
                    if edge=="Сверху": y=t+4
                    if edge=="Снизу": y=b-h-4
                    if edge=="Слева": x=l+4
                    if edge=="Справа": x=r-w-4
                win.move(min(max(l,x),max(l,r-w)),min(max(t,y),max(t,b-h)))
                if win is self.timer_window: self.save_position()
                else: self.save_progress_position()
            self.refresh_screen_controls()
            self.refresh_output_status()
        ttk.Button(self.screen_rows,text="Разместить",command=apply,bootstyle="success").pack(anchor="e",pady=6)

    def build_keys(self):
        page=self.pages["keys"]
        self.page_heading(page,"Горячие клавиши","Управление таймером без переключения окон")
        s=self.section(page,"Комбинации")
        entries={}
        for key,title in (("toggle","Старт / пауза"),("stop","Стоп"),("add","+1 минута"),("subtract","−1 минута"),("visibility","Видимость"),("unlock","Разблокировать")):
            row=self.row(s,title)
            var=tk.StringVar(value=self.hotkey_bindings[key]);entries[key]=var
            ttk.Entry(row,textvariable=var,width=20).pack(side="right")
        def apply():
            try:
                bindings={k:v.get().strip() for k,v in entries.items()}
                parsed=[hotkeys.parse_hotkey(v) for v in bindings.values()]
                if len(set(parsed))!=len(parsed): raise ValueError("Комбинации повторяются.")
            except ValueError as exc:
                messagebox.showwarning("Горячие клавиши",str(exc),parent=self.root)
                return
            self.hotkey_bindings=bindings
            self._start_hotkeys()
            self.save_settings()
            status.configure(text="Комбинации сохранены")
        status=ttk.Label(s,text="",bootstyle="secondary");status.pack(anchor="w",pady=4)
        ttk.Button(s,text="Сохранить",command=apply,bootstyle="success").pack(anchor="e",pady=6)

    def build_presets(self):
        page=self.pages["presets"]
        self.page_heading(page,"Пресеты","Сохранённые интервалы и оформление")
        s=self.section(page,"Мои пресеты")
        self.preset_var=tk.StringVar()
        self.preset_combo=ttk.Combobox(s,textvariable=self.preset_var,state="readonly",width=28)
        self.update_preset_menu()
        self.preset_combo.pack(fill="x",pady=5)
        row=ttk.Frame(s);row.pack(fill="x")
        ttk.Button(row,text="Применить",command=self.apply_preset,bootstyle="success").pack(side="left",padx=3)
        ttk.Button(row,text="Сохранить",command=self.save_new_preset).pack(side="left",padx=3)
        ttk.Button(row,text="Удалить",command=self.delete_preset).pack(side="left",padx=3)

    def sync_controls(self):
        for key,var in self.control_vars.items():
            value=getattr(self,key)
            var.set(str(value) if isinstance(var,tk.StringVar) else value)
        for key,(label,fmt) in self.control_labels.items():
            if fmt: label.configure(text=fmt(getattr(self,key)))
            else: label.configure(background=getattr(self,key))
        self.theme_var.set("Тёмная" if self.theme_name=="dark" else "Светлая")
        self.refresh_preview()

    def build_updates(self):
        page=self.pages["updates"]
        self.page_heading(page,"Обновления","Управление версиями приложения")
        s=self.section(page,f"Установленная версия: {self.version}")
        ttk.Button(s,text="Проверить обновления",command=self.open_updates,bootstyle="success").pack(anchor="w",pady=4)
        self.update_host=ttk.Frame(s)
        self.update_host.pack(fill="x",pady=5)

    def build_about(self):
        page=self.pages["about"]
        self.page_heading(page,"О программе","Прозрачный таймер")
        s=self.section(page,"TransparentTimer")
        for text in (f"Версия {self.version}","Разработчик: Костенко Д.М.","Контроль регламента совещаний"):
            ttk.Label(s,text=text).pack(anchor="w",pady=4)
        ttk.Label(s,text=os.path.dirname(self.settings_path),wraplength=340,bootstyle="secondary").pack(anchor="w",pady=6)
        ttk.Button(s,text="Папка настроек",command=lambda:os.startfile(os.path.dirname(self.settings_path))).pack(anchor="w",pady=5)
        ttk.Button(s,text="Репозиторий GitHub",command=lambda:os.startfile("https://github.com/kostenkodm/countdown_timer")).pack(anchor="w",pady=5)

