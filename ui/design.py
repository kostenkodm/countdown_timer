"""Shared visual system. Native ttk controls retain keyboard navigation."""
import ctypes
import os
import tkinter as tk
from tkinter import ttk as native, font as tkfont
from PIL import Image, ImageDraw, ImageTk

LIGHT = dict(bg="#F6F7F9", surface="#FFFFFF", fg="#202A36", muted="#526174",
    border="#D1D8E0", hover="#EAF0F3", pressed="#DDE7E6", disabled="#E4E9EE",
    disabled_fg="#526171", accent="#176A47", accent_hover="#125C3D",
    accent_pressed="#0E4E34", accent_fg="#FFFFFF", danger="#B42332",
    warning="#815600", critical="#9C4300", focus="#2367B2", success="#176A47")
DARK = dict(bg="#19212C", surface="#222D3B", fg="#F1F5F9", muted="#B7C4D3",
    border="#526276", hover="#334355", pressed="#405268", disabled="#303B48",
    disabled_fg="#A4B0BE", accent="#176A47", accent_hover="#125C3D",
    accent_pressed="#0E4E34", accent_fg="#FFFFFF", danger="#FF9EA5",
    warning="#FFD077", critical="#FFB780", focus="#8BBFFF", success="#81D9AC")

def normalize_theme(name):
    return "dark" if name in ("dark", "darkly", "cyborg", "solar", "superhero", "vapor", "tt-dark") else "light"

def contrast(fg, bg):
    def luminance(color):
        rgb = [int(color[i:i+2],16)/255 for i in (1,3,5)]
        rgb = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        return sum(v*k for v,k in zip(rgb,(.2126,.7152,.0722)))
    a,b = sorted((luminance(fg),luminance(bg)))
    return (b+.05)/(a+.05)

def _chrome(window, dark):
    """Use the same native title bar and request rounded Windows 11 corners."""
    if os.name != "nt":
        return
    try:
        from core.windows import hwnd
        f = ctypes.WinDLL("dwmapi").DwmSetWindowAttribute
        f.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint)
        f.restype = ctypes.c_long
        for attribute, value in ((20, int(dark)), (33, 2)):
            data = ctypes.c_int(value)
            f(hwnd(window), attribute, ctypes.byref(data), ctypes.sizeof(data))
    except (OSError, tk.TclError, AttributeError):
        pass

class Style(native.Style):
    def __init__(self, root, theme):
        super().__init__(root)
        self.root = root
        self.images = []
        self.theme_use(theme)

    def theme_use(self, name=None):
        if name is None:
            return super().theme_use()
        name = normalize_theme(name)
        key = "tt-" + name
        self.palette = p = DARK if name == "dark" else LIGHT
        if key not in self.theme_names():
            self.theme_create(key, parent="clam")
            super().theme_use(key)
            self._build(p, name)
        else:
            super().theme_use(key)
        def refresh(widget):
            if isinstance(widget,(tk.Tk,tk.Toplevel)):
                widget.configure(background=p["bg"])
                if widget.winfo_ismapped():
                    _chrome(widget, name=="dark")
            for child in widget.winfo_children():
                refresh(child)
        refresh(self.root)
        return key

    def _bitmap(self, fill, border):
        scale = 3
        size = 18
        image = Image.new("RGBA", (size*scale,size*scale))
        ImageDraw.Draw(image).rounded_rectangle((1,1,size*scale-2,size*scale-2),
            radius=5*scale, fill=fill, outline=border, width=scale)
        photo = ImageTk.PhotoImage(image.resize((size,size),Image.Resampling.LANCZOS),master=self.root)
        self.images.append(photo)
        return photo

    def _rounded(self, style, name, fill, hover, pressed, border, fg, p):
        images = [self._bitmap(a,b) for a,b in (
            (fill,border),(p["disabled"],p["border"]),(pressed,border),
            (hover,border),(fill,p["focus"]))]
        element = name + "." + style + ".rounded"
        self.element_create(element,"image",images[0],("disabled",images[1]),
            ("pressed",images[2]),("focus",images[4]),("active",images[3]),
            border=(6,6,6,6),padding=0,sticky="nsew")
        self.layout(style, [(element,{"sticky":"nsew","children":[
            ("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]})])
        self.configure(style, font=("Segoe UI",10), foreground=fg, background=p["bg"],
                       padding=(9,5), anchor="center", relief="flat", borderwidth=0)
        self.map(style, foreground=[("disabled",p["disabled_fg"]),("!disabled",fg)],
                 background=[("!disabled",p["bg"])])

    def _build(self,p,name):
        self.configure(".",background=p["bg"],foreground=p["fg"],font=("Segoe UI",10),
            bordercolor=p["border"],lightcolor=p["bg"],darkcolor=p["bg"],
            troughcolor=p["disabled"],fieldbackground=p["surface"],
            selectbackground=p["accent"],selectforeground=p["accent_fg"])
        self.configure("TFrame",background=p["bg"])
        self.configure("Sidebar.TFrame",background=p["surface"])
        self.configure("Page.TLabel",font=("Segoe UI",15,"bold"),foreground=p["fg"],background=p["bg"])
        self.configure("TLabel",foreground=p["fg"],background=p["bg"])
        for role in ("muted","success","danger","warning","critical"):
            self.configure(role.capitalize()+".TLabel",foreground=p[role],background=p["bg"])
        self.configure("Header.TLabel",font=("Segoe UI",12,"bold"),foreground=p["fg"],background=p["bg"])
        self.configure("Card.TFrame",background=p["surface"])
        self.configure("Card.TLabel",background=p["surface"],foreground=p["fg"])
        for role in ("muted","success","warning","critical","danger"):
            self.configure("Card."+role.capitalize()+".TLabel",background=p["surface"],foreground=p[role])
        self._rounded("TButton",name,p["surface"],p["hover"],p["pressed"],p["border"],p["fg"],p)
        self._rounded("Secondary.TButton",name,p["surface"],p["hover"],p["pressed"],p["border"],p["fg"],p)
        self._rounded("Success.TButton",name,p["accent"],p["accent_hover"],p["accent_pressed"],p["accent"],p["accent_fg"],p)
        self._rounded("Danger.TButton",name,p["surface"],p["hover"],p["pressed"],p["border"],p["danger"],p)
        self._rounded("Nav.TButton",name,p["surface"],p["hover"],p["pressed"],p["surface"],p["fg"],p)
        self._rounded("Selected.Nav.TButton",name,p["pressed"],p["hover"],p["pressed"],p["pressed"],p["success"],p)
        self.configure("Nav.TButton",anchor="w",padding=(9,5))
        self.configure("Selected.Nav.TButton",anchor="w",padding=(9,5),font=("Segoe UI",10,"bold"))
        self._rounded("Toolbar.TButton",name,p["bg"],p["hover"],p["pressed"],p["bg"],p["fg"],p)
        self.configure("Toolbar.TButton",padding=(7,3))
        self._rounded("Preset.TButton",name,p["bg"],p["hover"],p["pressed"],p["border"],p["fg"],p)
        self.configure("Preset.TButton",padding=(6,4))
        self._rounded("Start.TButton",name,p["accent"],p["accent_hover"],p["accent_pressed"],p["accent"],p["accent_fg"],p)
        self.configure("Start.TButton",font=("Segoe UI",10,"bold"),padding=(9,7))
        for style in ("TEntry","TCombobox","TSpinbox"):
            self.configure(style,foreground=p["fg"],fieldbackground=p["surface"],background=p["surface"],
                bordercolor=p["border"],lightcolor=p["surface"],darkcolor=p["surface"],
                insertcolor=p["fg"],arrowcolor=p["fg"],padding=4)
            self.map(style, foreground=[("disabled",p["disabled_fg"]),("readonly",p["fg"])],
                fieldbackground=[("disabled",p["disabled"]),("readonly",p["surface"])],
                bordercolor=[("focus",p["focus"]),("!focus",p["border"])],
                background=[("active",p["hover"]),("readonly",p["surface"])])
        self.configure("Timer.TEntry",fieldbackground=p["surface"],foreground=p["fg"],
            bordercolor=p["surface"],lightcolor=p["surface"],darkcolor=p["surface"],
            insertcolor=p["fg"],padding=0)
        self.map("Timer.TEntry",bordercolor=[("focus",p["focus"]),("!focus",p["surface"])])
        self.configure("TCheckbutton",background=p["bg"],foreground=p["fg"],padding=(2,2),
            indicatorcolor=p["surface"],indicatormargin=(2,2,5,2))
        self.map("TCheckbutton",foreground=[("disabled",p["disabled_fg"])],
            background=[("active",p["bg"])],
            indicatorcolor=[("selected",p["accent"]),("!selected",p["surface"])])
        self.configure("TNotebook",background=p["bg"],borderwidth=0,tabmargins=(0,4,0,0))
        self.configure("TNotebook.Tab",background=p["disabled"],foreground=p["fg"],padding=(12,8))
        self.map("TNotebook.Tab",background=[("selected",p["surface"]),("active",p["hover"])],
                 foreground=[("selected",p["fg"]),("!selected",p["muted"])])
        self.configure("TLabelframe",background=p["bg"],bordercolor=p["border"])
        self.configure("TLabelframe.Label",background=p["bg"],foreground=p["fg"])
        self.configure("Horizontal.TProgressbar",background=p["accent"],troughcolor=p["disabled"],borderwidth=0,thickness=6)
        for role in ("warning","critical","danger"):
            self.configure(role.capitalize()+".Horizontal.TProgressbar",background=p[role],troughcolor=p["disabled"],borderwidth=0,thickness=6)
        self.configure("Horizontal.TScale",background=p["bg"],troughcolor=p["disabled"])
        self.configure("TSeparator",background=p["border"])
        self.root.option_add("*TCombobox*Listbox.background",p["surface"])
        self.root.option_add("*TCombobox*Listbox.foreground",p["fg"])
        self.root.option_add("*TCombobox*Listbox.selectBackground",p["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground",p["accent_fg"])

class Window(tk.Tk):
    def __init__(self,themename="light",**kw):
        super().__init__(**kw)
        for name in ("TkDefaultFont","TkTextFont","TkMenuFont","TkHeadingFont"):
            tkfont.nametofont(name,root=self).configure(family="Segoe UI",size=10)
        self.style = Style(self,themename)
        self.bind("<Map>",lambda e: _chrome(self,self.style.theme_use()=="tt-dark") if e.widget is self else None,add="+")

class Toplevel(tk.Toplevel):
    def __init__(self,parent,**kw):
        super().__init__(parent,**kw)
        self.configure(background=self._root().style.palette["bg"])
        self.bind("<Map>",lambda e: _chrome(self,self._root().style.theme_use()=="tt-dark") if e.widget is self else None,add="+")

def _button_style(bootstyle, style):
    role = str(bootstyle or style or "").lower()
    if style and not bootstyle:
        return style
    if "success" in role or "primary" in role:
        return "Success.TButton"
    if "danger" in role:
        return "Danger.TButton"
    return "Secondary.TButton" if "secondary" in role else "TButton"

class Button(native.Button):
    def __init__(self,master=None,bootstyle=None,style=None,**kw):
        super().__init__(master,style=_button_style(bootstyle,style),**kw)

class Label(native.Label):
    def __init__(self,master=None,bootstyle=None,**kw):
        if bootstyle:
            kw["style"] = self._role(bootstyle)
        super().__init__(master,**kw)
    @staticmethod
    def _role(role):
        return {"secondary":"Muted.TLabel","success":"Success.TLabel","warning":"Warning.TLabel",
                "danger":"Danger.TLabel","critical":"Critical.TLabel","default":"TLabel"}.get(role,"TLabel")
    def configure(self,cnf=None,**kw):
        if "bootstyle" in kw:
            kw["style"] = self._role(kw.pop("bootstyle"))
        return super().configure(cnf,**kw)
    config = configure

class ToolTip:
    def __init__(self,widget,text,wraplength=300):
        self.widget,self.text,self.wraplength = widget,text,wraplength
        self.job = self.window = None
        widget.bind("<Enter>",self.schedule,add="+")
        for event in ("<Leave>","<ButtonPress>","<Destroy>"):
            widget.bind(event,self.hide,add="+")
    def schedule(self,event=None):
        self.hide()
        self.job = self.widget.after(650,self.show)
    def show(self):
        self.job = None
        self.window = Toplevel(self.widget)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost",True)
        Label(self.window,text=self.text,wraplength=self.wraplength,padding=10).pack()
        self.window.geometry("+%d+%d"%(self.widget.winfo_rootx(),self.widget.winfo_rooty()+self.widget.winfo_height()+4))
    def hide(self,event=None):
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.window is not None:
            self.window.destroy()
            self.window = None

Frame, Entry, Combobox = native.Frame, native.Entry, native.Combobox
Checkbutton, Spinbox, Scale = native.Checkbutton, native.Spinbox, native.Scale
Scrollbar = native.Scrollbar
Notebook, Labelframe, Progressbar, Separator = native.Notebook, native.Labelframe, native.Progressbar, native.Separator

