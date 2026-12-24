"""
Journal Line Profiler
=====================
Draw a line on an image, read its intensity profile, and export it as a
publication-style plot (four-sided frame, inward ticks, bold labels) or CSV.

Usage:
    python journal_line_profiler.py [image]

Dependencies:
    pip install -r requirements.txt
"""

import csv
import os
import sys
import tkinter as tk
import traceback
from tkinter import colorchooser, filedialog, messagebox

if getattr(sys, "frozen", False):
    # The packed program would get a new Matplotlib folder, and a slow font search, on every start.
    os.environ["MPLCONFIGDIR"] = os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.cache"), "JournalLineProfiler")

import customtkinter as ctk
import matplotlib
import numpy as np
from customtkinter.windows.widgets.scaling import ScalingTracker
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import AutoMinorLocator, MultipleLocator
from PIL import Image, ImageDraw, ImageTk
from scipy.ndimage import map_coordinates
from scipy.signal import savgol_filter


# ──────────────────────────────────────────────────────────────
#  Core extraction (no GUI needed)
# ──────────────────────────────────────────────────────────────

def select_channel(image_array, channel="luminance"):
    """Return one 2-D float plane of an image: luminance or a colour channel."""
    img = np.asarray(image_array, dtype=np.float64)
    if img.ndim == 3:
        ch = {"red": 0, "green": 1, "blue": 2, "alpha": 3}
        if channel in ch and ch[channel] < img.shape[2]:
            img = img[:, :, ch[channel]]
        elif img.shape[2] >= 3:
            img = 0.2989*img[:, :, 0] + 0.5870*img[:, :, 1] + 0.1140*img[:, :, 2]
        else:
            img = img[:, :, 0]
    return img


def extract_line_profile(image_array, x0, y0, x1, y1,
                         num_points=None, line_width=1, channel="luminance"):
    """Sample an image along a line and return (distance in px, intensity).

    With line_width > 1 the profile is averaged over that many parallel lines.
    """
    img = select_channel(image_array, channel)

    length = np.hypot(x1 - x0, y1 - y0)
    if length == 0:
        raise ValueError("The line needs two different points.")
    if num_points is None:
        num_points = max(int(np.ceil(length)), 2)

    dx = (x1 - x0) / length
    dy = (y1 - y0) / length
    px, py = -dy, dx

    t = np.linspace(0, 1, num_points)
    distances = t * length

    line_width = max(1, int(line_width))
    if line_width % 2 == 0:
        line_width += 1
    offsets = np.arange(line_width) - line_width // 2

    values = np.zeros(num_points)
    for off in offsets:
        rc = y0 + t*(y1-y0) + off*py
        cc = x0 + t*(x1-x0) + off*px
        values += map_coordinates(img, np.vstack([rc, cc]), order=1, mode='nearest')
    values /= len(offsets)
    return distances, values


def sample_image(width=900, height=640):
    """Rings spreading from a point source, like a spin-wave snapshot."""
    y, x = np.mgrid[0:height, 0:width]
    r = np.hypot(x - 0.30*width, y - 0.47*height)
    wave = np.cos(2*np.pi*r/74) * np.exp(-r/420)
    noise = np.random.default_rng(0).normal(0, 0.035, wave.shape)
    level = np.clip(0.5 + 0.5*wave + noise, 0, 1)
    return (matplotlib.colormaps["viridis"](level)[..., :3] * 255).astype(np.uint8)


def to_display(array):
    """Make an 8-bit picture of any image array, stretching 16-bit and float data."""
    a = np.asarray(array)
    if a.dtype != np.uint8:
        a = np.nan_to_num(a.astype(np.float64))
        lo, hi = a.min(), a.max()
        a = ((a - lo) / (hi - lo if hi > lo else 1) * 255).astype(np.uint8)
    return Image.fromarray(a)


# ──────────────────────────────────────────────────────────────
#  Look: colours are (light theme, dark theme)
# ──────────────────────────────────────────────────────────────

BG      = ("#e9eef4", "#0b1520")
CARD    = ("#ffffff", "#122030")
FIELD   = ("#edf2f7", "#1b2d40")
BORDER  = ("#d3dde7", "#283d53")
RAISED  = ("#ffffff", "#35516c")
TEXT    = ("#14212e", "#e8eef5")
MUTED   = ("#56687a", "#9bb0c4")
CYAN    = ("#19809f", "#62c6e0")
KNOB    = ("#56687a", "#ffffff")
ERROR   = ("#c8372d", "#ff8a7a")
AMBER, AMBER_HOVER, INK = "#ffc857", "#f3b73a", "#14212e"

LINE_COLOURS = ["#000000", "#e41a1c", "#1f5fd0", "#1a8f3c", "#7b3fb5", "#e07b00"]
LINE_STYLES = {"Solid": "-", "Dashed": "--", "Dotted": ":", "Dash-dot": "-.", "None": "None"}
MARKERS = {"None": None, "Circle": "o", "Square": "s", "Triangle": "^",
           "Diamond": "D", "Plus": "+", "Cross": "x"}
FONTS = ["Arial", "Times New Roman", "Helvetica", "Calibri", "CMU Serif", "DejaVu Sans"]


def _icon(name, light, dark=None, size=18):
    """Draw a small line icon. It is drawn large and scaled down to stay smooth."""
    def draw(colour):
        im = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        pen = dict(fill=colour, width=8, joint="curve")
        if name == "open":
            d.line([(12, 78), (12, 20), (38, 20), (48, 32), (84, 32), (84, 78), (12, 78), (12, 70)], **pen)
        elif name == "table":
            d.rounded_rectangle([12, 16, 84, 80], 8, outline=colour, width=8)
            d.line([(12, 38), (84, 38)], **pen)
            d.line([(40, 38), (40, 80)], **pen)
        elif name == "chart":
            d.line([(14, 12), (14, 82), (86, 82)], **pen)
            d.line([(26, 64), (40, 36), (54, 54), (78, 18)], **pen)
        elif name == "clear":
            d.line([(24, 24), (72, 72)], **pen)
            d.line([(72, 24), (24, 72)], **pen)
        elif name == "sun":
            d.ellipse([32, 32, 64, 64], fill=colour)
            for a in np.arange(0, 2*np.pi, np.pi/4):
                c, s = np.cos(a), np.sin(a)
                d.line([(48 + 28*c, 48 + 28*s), (48 + 40*c, 48 + 40*s)], **pen)
        elif name == "moon":
            d.ellipse([16, 14, 82, 80], fill=colour)
            d.ellipse([36, 4, 96, 64], fill=(0, 0, 0, 0))
        return im
    return ctk.CTkImage(draw(light), draw(dark or light), size=(size, size))


def _logo():
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 255, 255], 60, fill=AMBER)
    x = np.linspace(40, 216, 80)
    y = 128 - 62*np.sin((x - 40)/176*4*np.pi)*np.exp(-(x - 40)/190)
    d.line(list(zip(x, y)), fill=INK, width=20, joint="curve")
    for px, py in ((x[0], y[0]), (x[-1], y[-1])):
        d.ellipse([px - 18, py - 18, px + 18, py + 18], fill=INK)
    return im


# ──────────────────────────────────────────────────────────────
#  Small widgets
# ──────────────────────────────────────────────────────────────

class TextField(ctk.CTkEntry):
    def __init__(self, master, value="", command=None, **kw):
        kw = {"height": 28, "corner_radius": 7, "border_width": 1, "fg_color": FIELD,
              "border_color": BORDER, "text_color": TEXT, "placeholder_text_color": MUTED} | kw
        super().__init__(master, **kw)
        self._on_change = command
        if value != "":
            self.insert(0, value)
        self._last_text = self.get()
        for event in ("<KeyRelease>", "<FocusOut>"):
            self.bind(event, lambda e: self._check())
        self.bind("<<Paste>>", lambda e: self.after_idle(self._check))

    def set(self, value):
        if self.get() != "":
            self.delete(0, "end")
        if value != "":
            self.insert(0, value)
        self._check()

    def _check(self):
        if self.get() != self._last_text:
            self._last_text = self.get()
            if self._on_change:
                self._on_change()


class NumberField(TextField):
    """A number entry. It turns red on bad input and keeps the last good value."""

    def __init__(self, master, value=None, lo=-np.inf, hi=np.inf, integer=False,
                 optional=False, command=None, **kw):
        self.lo, self.hi, self.integer, self.optional = lo, hi, integer, optional
        self.value = value
        super().__init__(master, "" if value is None else f"{value:g}", command,
                         justify="center", **({"width": 64} | kw))

    def set(self, value):
        super().set("" if value is None else f"{value:.6g}")

    def _parse(self):
        text = self.get().strip()
        if not text and self.optional:
            return None
        number = float(text)
        if self.integer and number != int(number):
            raise ValueError
        if not self.lo <= number <= self.hi:
            raise ValueError
        return int(number) if self.integer else number

    def _check(self):
        try:
            value = self._parse()
        except ValueError:
            self.configure(border_color=ERROR)
            return
        self.configure(border_color=BORDER)
        if value != self.value:
            self.value = value
            if self._on_change:
                self._on_change()


class Stepper(ctk.CTkFrame):
    """A number field with minus and plus buttons."""

    def __init__(self, master, value, lo, hi, step=1, integer=True, command=None):
        super().__init__(master, fg_color="transparent")
        self.step = step
        button = dict(width=26, height=28, corner_radius=7, fg_color=FIELD, text_color=TEXT,
                      hover_color=BORDER, font=ctk.CTkFont(size=15))
        ctk.CTkButton(self, text="−", command=lambda: self._move(-1), **button).pack(side="left")
        self.field = NumberField(self, value, lo, hi, integer, command=command, width=48)
        self.field.pack(side="left", padx=3)
        ctk.CTkButton(self, text="+", command=lambda: self._move(1), **button).pack(side="left")

    def _move(self, sign):
        f = self.field
        f.set(min(max(f.value + sign*self.step, f.lo), f.hi))

    def set(self, value):
        self.field.set(value)

    @property
    def value(self):
        return self.field.value


class SliderField(ctk.CTkFrame):
    """A slider next to a number field that shows and accepts the same value."""

    def __init__(self, master, value, lo, hi, slider_hi, step, command=None):
        super().__init__(master, fg_color="transparent")
        self._command = command
        self.slider = ctk.CTkSlider(
            self, from_=lo, to=slider_hi, number_of_steps=(slider_hi - lo)//step, height=16,
            fg_color=FIELD, progress_color=CYAN, button_color=CYAN, button_hover_color=CYAN,
            command=lambda v: self.field.set(int(round(v))))
        self.slider.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.field = NumberField(self, value, lo, hi, integer=True, command=self._typed, width=52)
        self.field.pack(side="left")
        self.slider.set(value)

    def _typed(self):
        self.slider.set(min(self.field.value, self.slider.cget("to")))
        if self._command:
            self._command()

    def set(self, value):
        self.field.set(value)

    @property
    def value(self):
        return self.field.value


# ──────────────────────────────────────────────────────────────
#  Main window
# ──────────────────────────────────────────────────────────────

class JournalLineProfiler(ctk.CTk):

    def __init__(self, theme="dark"):
        ctk.set_appearance_mode(theme)
        super().__init__(fg_color=BG)
        self.title("Journal Line Profiler")
        self._size_window()

        self.image_array = None
        self.image_name = "profile"
        self.points = []              # line ends in image pixels: start, end
        self.distances = None
        self.values = None
        self.line_color = LINE_COLOURS[0]
        self._plane = None            # the selected channel as one 2-D array
        self._view = (1.0, 0.0, 0.0)  # image scale and offset on the canvas
        self._drag = None             # index of the line end being dragged
        self._press = None
        self._hover = None
        self._job = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_image_card()
        self._build_side()
        self._bind_shortcuts()

        icon = ImageTk.PhotoImage(_logo().resize((64, 64), Image.LANCZOS))
        self._app_icon = icon
        self.iconphoto(True, icon)
        self.after(400, lambda: self.iconphoto(True, icon))  # after CustomTkinter sets its own
        self._render_preview()

    def _size_window(self):
        scale = ScalingTracker.get_window_scaling(self)
        width = min(1400, int(self.winfo_screenwidth()/scale*0.94))
        height = min(860, int(self.winfo_screenheight()/scale*0.91))
        self.geometry(f"{width}x{height}")
        self.minsize(min(1040, width), min(660, height))

    # ── header ────────────────────────────────────────────────

    def _build_header(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(14, 10))

        ctk.CTkLabel(bar, text="", image=ctk.CTkImage(_logo(), size=(38, 38))).pack(side="left")
        name = ctk.CTkFrame(bar, fg_color="transparent")
        name.pack(side="left", padx=12)
        ctk.CTkLabel(name, text="Journal Line Profiler", text_color=TEXT, height=22,
                     font=ctk.CTkFont(size=19, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(name, text="Publication-ready line profiles from any image", height=16,
                     text_color=MUTED, font=ctk.CTkFont(size=12)).pack(anchor="w")

        plain = dict(height=36, corner_radius=9, fg_color=CARD, hover_color=FIELD, text_color=TEXT,
                     text_color_disabled=MUTED, border_width=1, border_color=BORDER)
        self.open_btn = ctk.CTkButton(
            bar, text="Open image", image=_icon("open", INK), command=self._open_image, width=130,
            height=36, corner_radius=9, fg_color=AMBER, hover_color=AMBER_HOVER, text_color=INK,
            font=ctk.CTkFont(weight="bold"))
        self.open_btn.pack(side="right")
        self.fig_btn = ctk.CTkButton(bar, text="Export figure", image=_icon("chart", *CYAN), width=126,
                                     command=self._export_figure, state="disabled", **plain)
        self.fig_btn.pack(side="right", padx=8)
        self.csv_btn = ctk.CTkButton(bar, text="Export CSV", image=_icon("table", *CYAN), width=116,
                                     command=self._export_csv, state="disabled", **plain)
        self.csv_btn.pack(side="right")
        self._sun, self._moon = _icon("sun", AMBER), _icon("moon", MUTED[0])
        self.theme_btn = ctk.CTkButton(bar, text="", width=36, command=self._toggle_theme, **plain)
        self.theme_btn.pack(side="right", padx=8)

    def _toggle_theme(self):
        ctk.set_appearance_mode("light" if ctk.get_appearance_mode() == "Dark" else "dark")
        self._apply_theme()

    def _apply_theme(self):
        dark = ctk.get_appearance_mode() == "Dark"
        self.theme_btn.configure(image=self._sun if dark else self._moon)
        self.canvas.configure(bg=BG[dark])

    # ── image card ────────────────────────────────────────────

    def _build_image_card(self):
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        card.grid(row=1, column=0, sticky="nsew", padx=(18, 7), pady=(0, 18))
        card.grid_rowconfigure(1, weight=1)
        card.grid_columnconfigure(0, weight=1)

        self.name_label = ctk.CTkLabel(card, text="No image", text_color=TEXT, anchor="w",
                                       font=ctk.CTkFont(size=14, weight="bold"))
        self.name_label.grid(row=0, column=0, sticky="ew", padx=16, pady=(10, 6))
        self.clear_btn = ctk.CTkButton(
            card, text="Clear line", image=_icon("clear", *MUTED, size=13), width=96, height=28,
            corner_radius=8, fg_color=FIELD, hover_color=BORDER, text_color=TEXT,
            command=self._reset_line)
        self.clear_btn.grid(row=0, column=1, sticky="e", padx=12, pady=(10, 6))
        self.clear_btn.grid_remove()

        self.canvas = tk.Canvas(card, highlightthickness=0, cursor="crosshair")
        self.canvas.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=12)
        for event, handler in [("<ButtonPress-1>", self._on_press), ("<B1-Motion>", self._on_drag),
                               ("<ButtonRelease-1>", self._on_release), ("<Motion>", self._on_motion),
                               ("<Leave>", self._on_leave), ("<Configure>", lambda e: self._render_image())]:
            self.canvas.bind(event, handler)

        self.status = ctk.CTkLabel(card, text="", text_color=MUTED, anchor="w", font=ctk.CTkFont(size=13))
        self.status.grid(row=2, column=0, sticky="ew", padx=16, pady=(6, 10))
        self.readout = ctk.CTkLabel(card, text="", text_color=MUTED, anchor="e", font=ctk.CTkFont(size=13))
        self.readout.grid(row=2, column=1, sticky="e", padx=16, pady=(6, 10))

        self.welcome = ctk.CTkFrame(self.canvas, fg_color=BG, bg_color=BG)
        ctk.CTkLabel(self.welcome, text="", image=ctk.CTkImage(_logo(), size=(72, 72))).pack(pady=(0, 14))
        ctk.CTkLabel(self.welcome, text="Open an image, then draw a line on it", text_color=TEXT,
                     font=ctk.CTkFont(size=20, weight="bold")).pack()
        ctk.CTkLabel(self.welcome, text="The intensity profile appears as you draw.",
                     text_color=MUTED).pack(pady=(2, 18))
        row = ctk.CTkFrame(self.welcome, fg_color="transparent")
        row.pack()
        ctk.CTkButton(row, text="Open image", height=38, width=130, corner_radius=9, fg_color=AMBER,
                      hover_color=AMBER_HOVER, text_color=INK, font=ctk.CTkFont(weight="bold"),
                      command=self._open_image).pack(side="left", padx=5)
        ctk.CTkButton(row, text="Try the sample", height=38, width=130, corner_radius=9, fg_color=CARD,
                      hover_color=FIELD, text_color=TEXT, border_width=1, border_color=BORDER,
                      command=self._open_sample).pack(side="left", padx=5)
        self.welcome.place(relx=0.5, rely=0.5, anchor="center")
        self._apply_theme()

    # ── right side: preview and settings ──────────────────────

    def _build_side(self):
        side = ctk.CTkFrame(self, fg_color="transparent", width=470)
        side.grid(row=1, column=1, sticky="ns", padx=(7, 18), pady=(0, 18))
        side.grid_propagate(False)
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(side, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        card.grid(row=0, column=0, sticky="nsew", pady=(0, 4))
        card.grid_rowconfigure(0, weight=1)
        card.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="stat")

        self.paper = tk.Frame(card, bg="white")
        self.paper.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=12, pady=(12, 6))
        self.fig = Figure(facecolor="white")
        self.ax = self.fig.add_subplot(111)
        self.plot_canvas = FigureCanvasTkAgg(self.fig, master=self.paper)
        self.plot_canvas.get_tk_widget().configure(highlightthickness=0, bg="white")
        self.paper.bind("<Configure>", lambda e: self._schedule())
        self.plot_canvas.get_tk_widget().bind("<Map>", lambda e: self._schedule(), add="+")

        self.stats = {}
        for i, key in enumerate(("Length", "Min", "Max", "Mean")):
            cell = ctk.CTkFrame(card, fg_color="transparent")
            cell.grid(row=1, column=i, pady=(0, 8))
            ctk.CTkLabel(cell, text=key, text_color=MUTED, height=16, font=ctk.CTkFont(size=12)).pack()
            self.stats[key] = ctk.CTkLabel(cell, text="–", text_color=TEXT, height=20,
                                           font=ctk.CTkFont(size=14, weight="bold"))
            self.stats[key].pack()

        self.tabs = ctk.CTkTabview(
            side, height=312, corner_radius=14, border_width=1, border_color=BORDER, fg_color=CARD,
            segmented_button_fg_color=FIELD, segmented_button_unselected_color=FIELD,
            segmented_button_selected_color=RAISED, segmented_button_selected_hover_color=RAISED,
            segmented_button_unselected_hover_color=BORDER, text_color=TEXT)
        self.tabs.grid(row=1, column=0, sticky="ew")
        for name, build in [("Profile", self._build_profile_tab), ("Axes", self._build_axes_tab),
                            ("Style", self._build_style_tab), ("Export", self._build_export_tab)]:
            tab = self.tabs.add(name)
            tab.grid_columnconfigure(1, weight=1)
            build(tab)

    def _row(self, tab, row, label, *widgets, fill=False):
        """Put a label and its widgets on one settings row."""
        ctk.CTkLabel(tab, text=label, text_color=MUTED, anchor="w", width=104).grid(
            row=row, column=0, sticky="w", padx=(6, 8), pady=2)
        if fill:
            widgets[0].grid(row=row, column=1, sticky="ew", padx=(0, 6), pady=2)
            return
        holder = self._cells[row]
        holder.grid(row=row, column=1, sticky="ew", padx=(0, 6), pady=2)
        for i, w in enumerate(widgets):
            if isinstance(w, str):
                w = ctk.CTkLabel(holder, text=w, text_color=MUTED)
            w.pack(side="left", padx=(0 if i == 0 else 8, 0))

    def _holders(self, tab, n):
        self._cells = [ctk.CTkFrame(tab, fg_color="transparent", height=28) for _ in range(n)]
        return self._cells

    def _segmented(self, master, values, value, command):
        seg = ctk.CTkSegmentedButton(
            master, values=values, height=28, corner_radius=8, fg_color=FIELD, unselected_color=FIELD,
            selected_color=RAISED, selected_hover_color=RAISED, unselected_hover_color=BORDER,
            text_color=TEXT, text_color_disabled=MUTED, command=lambda v: command())
        seg.set(value)
        return seg

    def _menu(self, master, values, width=130):
        menu = ctk.CTkOptionMenu(
            master, values=values, width=width, height=28, corner_radius=7, fg_color=FIELD,
            button_color=FIELD, button_hover_color=BORDER, text_color=TEXT, dropdown_fg_color=CARD,
            dropdown_text_color=TEXT, dropdown_hover_color=FIELD, command=lambda v: self._schedule())
        return menu

    def _switch(self, master, text, command, on=False):
        switch = ctk.CTkSwitch(master, text=text, text_color=TEXT, progress_color=CYAN, fg_color=BORDER,
                               button_color=KNOB, button_hover_color=KNOB, command=command)
        if on:
            switch.select()
        return switch

    def _build_profile_tab(self, tab):
        h = self._holders(tab, 6)
        self.channel = self._segmented(tab, ["Luminance", "Red", "Green", "Blue"], "Luminance",
                                       self._channel_changed)
        self._row(tab, 0, "Channel", self.channel, fill=True)
        self.avg_width = SliderField(tab, 1, 1, 501, 101, 2, self._width_changed)
        self._row(tab, 1, "Averaging (px)", self.avg_width, fill=True)
        self.smooth = SliderField(tab, 0, 0, 1001, 101, 1, self._schedule)
        self._row(tab, 2, "Smoothing (pts)", self.smooth, fill=True)
        self.normalize = self._switch(h[3], "Scale intensity to 0–1", self._schedule)
        self._row(tab, 3, "Normalise", self.normalize)
        self.scale = NumberField(h[4], 1.0, lo=1e-12, command=self._schedule, width=84)
        self.unit = TextField(h[4], "px", self._unit_changed, width=64, justify="center")
        self._last_unit = "px"
        self._row(tab, 4, "Scale", "1 px =", self.scale, self.unit)
        self.origin_x = NumberField(h[5], 0.0, command=self._schedule)
        self.origin_y = NumberField(h[5], 0.0, command=self._schedule)
        self.origin_btn = ctk.CTkButton(
            h[5], text="Use A", width=62, height=28, corner_radius=7, fg_color=FIELD, text_color=TEXT,
            hover_color=BORDER, command=self._origin_at_start)
        self._row(tab, 5, "Zero at (px)", "x", self.origin_x, "y", self.origin_y, self.origin_btn)

    def _build_axes_tab(self, tab):
        h = self._holders(tab, 8)
        self.xlabel = TextField(tab, "Distance (px)", self._schedule)
        self.ylabel = TextField(tab, "Intensity (a.u.)", self._schedule)
        self.plot_title = TextField(tab, "", self._schedule, placeholder_text="none")
        self._row(tab, 0, "X label", self.xlabel, fill=True)
        self._row(tab, 1, "Y label", self.ylabel, fill=True)
        self._row(tab, 2, "Title", self.plot_title, fill=True)
        self.auto_range = self._switch(h[3], "Automatic", self._auto_range_changed, on=True)
        self._row(tab, 3, "Range", self.auto_range)
        auto = dict(optional=True, command=self._schedule, placeholder_text="auto", width=84)
        self.xmin, self.xmax = NumberField(h[4], **auto), NumberField(h[4], **auto)
        self.ymin, self.ymax = NumberField(h[5], **auto), NumberField(h[5], **auto)
        self._row(tab, 4, "X from", self.xmin, "to", self.xmax)
        self._row(tab, 5, "Y from", self.ymin, "to", self.ymax)
        self.xtick, self.ytick = NumberField(h[6], lo=1e-12, **auto), NumberField(h[6], lo=1e-12, **auto)
        self._row(tab, 6, "Tick every", "x", self.xtick, "y", self.ytick)
        self.minor = Stepper(h[7], 5, 0, 10, command=self._schedule)
        self.tick_dir = self._segmented(h[7], ["In", "Out", "Both"], "In", self._schedule)
        self._row(tab, 7, "Minor ticks", self.minor, self.tick_dir)
        self._auto_range_changed()

    def _build_style_tab(self, tab):
        h = self._holders(tab, 7)
        self.font = self._menu(h[0], FONTS, 160)
        self.bold = self._switch(h[0], "Bold labels", self._schedule, on=True)
        self._row(tab, 0, "Font", self.font, self.bold)
        self.label_size = Stepper(h[1], 14, 6, 32, command=self._schedule)
        self._row(tab, 1, "Label size", self.label_size)
        self.tick_size = Stepper(h[2], 12, 6, 28, command=self._schedule)
        self._row(tab, 2, "Tick size", self.tick_size)
        self.swatches = {}
        for c in LINE_COLOURS:
            self.swatches[c] = ctk.CTkButton(
                h[3], text="", width=26, height=26, corner_radius=8, fg_color=c, hover_color=c,
                border_width=2, border_color=BORDER, command=lambda c=c: self._set_line_color(c))
        self.custom_btn = ctk.CTkButton(h[3], text="Custom", width=70, height=28, corner_radius=7,
                                        fg_color=FIELD, hover_color=BORDER, text_color=TEXT,
                                        border_width=0, border_color=CYAN, command=self._pick_color)
        self._row(tab, 3, "Line colour", *self.swatches.values(), self.custom_btn)
        self.line_style = self._menu(h[4], list(LINE_STYLES), 110)
        self.line_width = Stepper(h[4], 1.5, 0.25, 8, 0.5, integer=False, command=self._schedule)
        self._row(tab, 4, "Line", self.line_style, "width", self.line_width)
        self.marker = self._menu(h[5], list(MARKERS), 110)
        self.mark_every = Stepper(h[5], 10, 1, 1000, command=self._schedule)
        self._row(tab, 5, "Marker", self.marker, "every", self.mark_every)
        self.frame_width = Stepper(h[6], 1.5, 0.25, 5, 0.5, integer=False, command=self._schedule)
        self._row(tab, 6, "Frame width", self.frame_width)
        self._set_line_color(self.line_color)

    def _build_export_tab(self, tab):
        h = self._holders(tab, 3)
        self.fig_w = Stepper(h[0], 6.0, 1, 20, 0.5, integer=False, command=self._size_changed)
        self._row(tab, 0, "Width", self.fig_w, "inches")
        self.fig_h = Stepper(h[1], 4.5, 1, 20, 0.5, integer=False, command=self._size_changed)
        self._row(tab, 1, "Height", self.fig_h, "inches")
        self.dpi = NumberField(h[2], 300, 50, 2400, integer=True, command=self._size_changed)
        self.dpi_preset = self._segmented(h[2], ["150", "300", "600", "1200"], "300",
                                          lambda: self.dpi.set(int(self.dpi_preset.get())))
        self._row(tab, 2, "DPI", self.dpi, self.dpi_preset)
        self.size_label = ctk.CTkLabel(tab, text="", text_color=TEXT, anchor="w", justify="left")
        self.size_label.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=(14, 0))
        self._size_changed()

    # ── reactions to settings ─────────────────────────────────

    def _schedule(self):
        """Redraw soon. Many quick changes lead to one redraw."""
        if self._job is None:
            self._job = self.after(25, self._refresh)

    def _refresh(self):
        self._job = None
        self._update_profile()

    def _channel_changed(self):
        self._plane = None
        self._schedule()

    def _width_changed(self):
        self._draw_line()
        self._schedule()

    def _unit_changed(self):
        unit = self.unit.get().strip()
        if self.xlabel.get() == f"Distance ({self._last_unit})":
            self.xlabel.set(f"Distance ({unit})")
        self._last_unit = unit
        self._schedule()

    def _origin_at_start(self):
        if self.points:
            self.origin_x.set(self.points[0][0])
            self.origin_y.set(self.points[0][1])

    def _auto_range_changed(self):
        fields = (self.xmin, self.xmax, self.ymin, self.ymax)
        auto = self.auto_range.get()
        if not auto and self.distances is not None and all(f.value is None for f in fields):
            for f, v in zip(fields, (*self.ax.get_xlim(), *self.ax.get_ylim())):
                f.set(v)
        for f in fields:
            f.configure(state="disabled" if auto else "normal", text_color=MUTED if auto else TEXT)
        self._schedule()

    def _set_line_color(self, colour):
        self.line_color = colour
        for c, b in self.swatches.items():
            b.configure(border_color=AMBER if c == colour else BORDER)
        self.custom_btn.configure(border_width=0 if colour in self.swatches else 2)
        self._schedule()

    def _pick_color(self):
        c = colorchooser.askcolor(initialcolor=self.line_color, title="Line colour")
        if c and c[1]:
            self._set_line_color(c[1])

    def _size_changed(self):
        w, h, dpi = self.fig_w.value, self.fig_h.value, self.dpi.value
        self.dpi_preset.set(str(dpi))
        self.size_label.configure(
            text=f"PNG and TIFF files will be {round(w*dpi)} × {round(h*dpi)} pixels.\n"
                 "PDF, SVG and EPS stay sharp at any size.")
        self._schedule()

    def _bind_shortcuts(self):
        self.bind("<Control-o>", lambda e: self._open_image())
        self.bind("<Control-s>", lambda e: self._export_csv())
        self.bind("<Control-e>", lambda e: self._export_figure())
        self.bind("<Escape>", lambda e: self._reset_line())

    def _say(self, text):
        self.status.configure(text=text)

    # ── image ─────────────────────────────────────────────────

    def _open_image(self):
        path = filedialog.askopenfilename(
            title="Open image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.gif *.webp"),
                       ("All files", "*.*")])
        if path:
            self.load_image(path)

    def load_image(self, path):
        try:
            with Image.open(path) as im:
                if im.mode in ("P", "CMYK", "YCbCr", "LAB", "HSV"):
                    im = im.convert("RGB")
                array = np.array(im)
        except Exception as exc:
            messagebox.showerror("Cannot open image", str(exc))
            return
        self._set_image(array, os.path.basename(path))

    def _open_sample(self):
        self._set_image(sample_image(), "sample.png")

    def _set_image(self, array, name):
        self.image_array = array
        self.image_name = name
        self._plane = None
        self.welcome.place_forget()
        h, w = array.shape[:2]
        self.name_label.configure(text=f"{name}   {w} × {h} px")
        self.channel.configure(state="normal" if array.ndim == 3 and array.shape[2] >= 3 else "disabled")
        self._reset_line()
        self._render_image()

    def _render_image(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self.image_array is None or cw < 10 or ch < 10:
            return
        ih, iw = self.image_array.shape[:2]
        scale = min(cw/iw, ch/ih)
        nw, nh = max(round(iw*scale), 1), max(round(ih*scale), 1)
        method = Image.LANCZOS if scale < 1 else Image.NEAREST if scale > 4 else Image.BICUBIC
        self._tk_image = ImageTk.PhotoImage(to_display(self.image_array).resize((nw, nh), method))
        self._view = (scale, (cw - nw)/2, (ch - nh)/2)
        self.canvas.delete("all")
        self.canvas.create_image(self._view[1], self._view[2], anchor="nw", image=self._tk_image)
        self._draw_line()

    # A pixel's value belongs to its centre, so pixel 0 is drawn from 0 to 1 and centred on 0.5.

    def _to_canvas(self, point):
        s, ox, oy = self._view
        return (point[0] + 0.5)*s + ox, (point[1] + 0.5)*s + oy

    def _to_image(self, x, y, clamp=False):
        s, ox, oy = self._view
        px, py = (x - ox)/s - 0.5, (y - oy)/s - 0.5
        ih, iw = self.image_array.shape[:2]
        inside = -0.5 <= px <= iw - 0.5 and -0.5 <= py <= ih - 0.5
        if not inside and not clamp:
            return None
        return min(max(px, 0), iw - 1), min(max(py, 0), ih - 1)

    def _channel_plane(self):
        if self._plane is None:
            self._plane = select_channel(self.image_array, self.channel.get().lower())
        return self._plane

    # ── drawing the line ──────────────────────────────────────

    def _snap(self, event, anchor):
        """Pointer position in the image. Shift keeps the line at a multiple of 45°."""
        p = self._to_image(event.x, event.y, clamp=True)
        if not event.state & 0x0001:
            return p
        dx, dy = p[0] - anchor[0], p[1] - anchor[1]
        angle = round(np.arctan2(dy, dx)/(np.pi/4))*(np.pi/4)
        ux, uy = np.cos(angle), np.sin(angle)
        length = max(dx*ux + dy*uy, 0)
        ih, iw = self.image_array.shape[:2]
        for start, u, last in ((anchor[0], ux, iw - 1), (anchor[1], uy, ih - 1)):
            if abs(u) > 1e-9:
                length = min(length, ((last if u > 0 else 0) - start)/u)
        return anchor[0] + length*ux, anchor[1] + length*uy

    def _end_at(self, x, y):
        reach = 13*ScalingTracker.get_window_scaling(self)
        if len(self.points) == 2:
            for i in (1, 0):
                cx, cy = self._to_canvas(self.points[i])
                if np.hypot(x - cx, y - cy) <= reach:
                    return i
        return None

    def _on_press(self, event):
        self.canvas.focus_set()
        if self.image_array is None:
            return
        self._drag = self._end_at(event.x, event.y)
        if self._drag is not None:
            return
        p = self._to_image(event.x, event.y)
        if p is None:
            return
        if len(self.points) == 1:
            self._place_end(self._snap(event, self.points[0]))
        else:
            self._forget_profile()
            self.points = [p]
            self._press = (event.x, event.y)
            self.clear_btn.grid()
            self._say("Click the end point. Hold Shift to keep the line level, upright or at 45°.")
            self._draw_line()

    def _place_end(self, p):
        if np.hypot(p[0] - self.points[0][0], p[1] - self.points[0][1]) < 1:
            return
        self.points = [self.points[0], p]
        self._drag, self._press, self._hover = 1, None, None
        self._line_changed()

    def _on_drag(self, event):
        self._show_readout(event)
        if self._press and len(self.points) == 1:
            if np.hypot(event.x - self._press[0], event.y - self._press[1]) > 5:
                self._place_end(self._snap(event, self.points[0]))
        elif self._drag is not None and len(self.points) == 2:
            other = self.points[1 - self._drag]
            p = self._snap(event, other)
            if np.hypot(p[0] - other[0], p[1] - other[1]) >= 1:
                self.points[self._drag] = p
                self._line_changed()

    def _on_release(self, event):
        self._drag = self._press = None

    def _on_motion(self, event):
        if self.image_array is None:
            return
        self._show_readout(event)
        self.canvas.configure(cursor="fleur" if self._end_at(event.x, event.y) is not None else "crosshair")
        if len(self.points) == 1:
            self._hover = self._snap(event, self.points[0])
            self._draw_line()

    def _on_leave(self, event):
        self.readout.configure(text="")

    def _show_readout(self, event):
        p = self._to_image(event.x, event.y)
        if p is None:
            self.readout.configure(text="")
            return
        x, y = round(p[0]), round(p[1])
        self.readout.configure(text=f"x {x}   y {y}   value {self._channel_plane()[y, x]:.4g}")

    def _line_changed(self):
        (x0, y0), (x1, y1) = self.points
        self._say(f"A ({x0:.0f}, {y0:.0f}) to B ({x1:.0f}, {y1:.0f}). Drag A or B to adjust.")
        self._draw_line()
        self._schedule()

    def _draw_line(self):
        c, s = self.canvas, ScalingTracker.get_window_scaling(self)
        c.delete("line")
        ends = self.points + ([self._hover] if len(self.points) == 1 and self._hover else [])
        if not ends:
            return
        spots = [self._to_canvas(p) for p in ends]
        if len(spots) == 2:
            (ax, ay), (bx, by) = spots
            length = np.hypot(bx - ax, by - ay)
            width = self.avg_width.value
            if width > 1 and length > 0:
                k = width/2*self._view[0]/length
                nx, ny = -(by - ay)*k, (bx - ax)*k
                band = [ax + nx, ay + ny, bx + nx, by + ny, bx - nx, by - ny, ax - nx, ay - ny]
                c.create_polygon(band, outline=INK, fill="", width=3*s, tags="line")
                c.create_polygon(band, outline=CYAN[1], fill="", width=1.4*s, tags="line")
            c.create_line(ax, ay, bx, by, fill=INK, width=4.5*s, tags="line")
            c.create_line(ax, ay, bx, by, fill="#ffffff", width=2*s, tags="line")
        r = 10*s
        for (x, y), letter in list(zip(spots, "AB"))[:len(self.points)]:
            c.create_oval(x - r, y - r, x + r, y + r, fill=AMBER, outline=INK, width=2*s, tags="line")
            c.create_text(x, y, text=letter, fill=INK, font=("Arial", -round(12*s), "bold"), tags="line")

    def _forget_profile(self):
        self.points = []
        self._hover = None
        self.distances = self.values = None
        for b in (self.csv_btn, self.fig_btn):
            b.configure(state="disabled")
        self._schedule()

    def _reset_line(self):
        self._forget_profile()
        self._drag = self._press = None
        self.canvas.delete("line")
        self.clear_btn.grid_remove()
        if self.image_array is not None:
            self._say("Click a start point, or drag a line across the image.")

    # ── profile and plot ──────────────────────────────────────

    def _update_profile(self):
        if self.image_array is not None and len(self.points) == 2:
            (x0, y0), (x1, y1) = self.points
            distances, values = extract_line_profile(
                self._channel_plane(), x0, y0, x1, y1, line_width=self.avg_width.value)

            # shift so that zero is the point on the line's axis nearest the chosen origin
            length = np.hypot(x1 - x0, y1 - y0)
            shift = ((x0 - self.origin_x.value)*(x1 - x0)
                     + (y0 - self.origin_y.value)*(y1 - y0))/length
            distances = (distances + shift)*self.scale.value

            if self.normalize.get() and values.max() > values.min():
                values = (values - values.min())/(values.max() - values.min())

            window = self.smooth.value
            if window >= 5:
                window += 1 - window % 2      # Savitzky-Golay needs an odd window
                if window <= len(values):
                    values = savgol_filter(values, window, 3)

            self.distances, self.values = distances, values
            for b in (self.csv_btn, self.fig_btn):
                b.configure(state="normal")
        self._show_stats()
        self._render_preview()

    def _show_stats(self):
        if self.distances is None:
            for label in self.stats.values():
                label.configure(text="–")
            return
        v = self.values
        length = self.distances[-1] - self.distances[0]
        self.stats["Length"].configure(text=f"{length:.4g} {self.unit.get().strip()}")
        for key, number in (("Min", v.min()), ("Max", v.max()), ("Mean", v.mean())):
            self.stats[key].configure(text=f"{number:.4g}")

    def _render_preview(self):
        """Draw the plot at its export size, scaled to fit the card."""
        box_w, box_h = self.paper.winfo_width() - 8, self.paper.winfo_height() - 8
        if box_w < 50 or box_h < 50:
            return
        fw, fh = self.fig_w.value, self.fig_h.value
        zoom = min(box_w/fw, box_h/fh)
        self.fig.set_dpi(zoom)
        self.fig.set_size_inches(fw, fh)
        self.plot_canvas.get_tk_widget().place(relx=0.5, rely=0.5, anchor="center",
                                               width=round(fw*zoom), height=round(fh*zoom))
        self.ax.clear()
        if self.distances is None:
            self.ax.set_axis_off()
            self.ax.text(0.5, 0.5, "Your profile will appear here", ha="center", va="center",
                         fontsize=15, color="#56687a", transform=self.ax.transAxes)
        else:
            self._plot(self.fig, self.ax)
        self.plot_canvas.draw_idle()

    def _plot(self, fig, ax):
        """Draw the profile with the chosen style. Used for the preview and for export."""
        font, weight = self.font.get(), "bold" if self.bold.get() else "normal"
        marker, frame = MARKERS[self.marker.get()], self.frame_width.value
        ax.set_axis_on()
        ax.plot(self.distances, self.values, color=self.line_color, linewidth=self.line_width.value,
                linestyle=LINE_STYLES[self.line_style.get()], marker=marker,
                markevery=self.mark_every.value, markersize=5, markerfacecolor="white",
                markeredgecolor=self.line_color, markeredgewidth=1.2)

        text = dict(fontfamily=font, fontweight=weight, color="black")
        ax.set_xlabel(self.xlabel.get(), fontsize=self.label_size.value, **text)
        ax.set_ylabel(self.ylabel.get(), fontsize=self.label_size.value, **text)
        if self.plot_title.get():
            ax.set_title(self.plot_title.get(), fontsize=self.label_size.value + 1, **text)

        if not self.auto_range.get():
            for low, high, setter in ((self.xmin, self.xmax, ax.set_xlim), (self.ymin, self.ymax, ax.set_ylim)):
                if low.value is None or high.value is None or low.value != high.value:
                    setter(low.value, high.value)

        for axis, limits, step in ((ax.xaxis, ax.get_xlim(), self.xtick.value),
                                   (ax.yaxis, ax.get_ylim(), self.ytick.value)):
            if step and abs(limits[1] - limits[0])/step <= 100:   # too many ticks would hang the plot
                axis.set_major_locator(MultipleLocator(step))
            if self.minor.value > 0:
                axis.set_minor_locator(AutoMinorLocator(self.minor.value))

        for spine in ax.spines.values():
            spine.set_linewidth(frame)
        direction = {"In": "in", "Out": "out", "Both": "inout"}[self.tick_dir.get()]
        ax.tick_params(which="both", direction=direction, top=True, right=True)
        ax.tick_params(which="major", length=6, width=frame, labelsize=self.tick_size.value)
        ax.tick_params(which="minor", length=3, width=frame*0.7)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontfamily(font)
        fig.tight_layout()

    # ── export ────────────────────────────────────────────────

    def _ask_save(self, title, ending, types):
        if self.distances is None:
            self._say("Draw a line first, then export.")
            return None
        base = os.path.splitext(self.image_name)[0]
        return filedialog.asksaveasfilename(
            title=title, defaultextension=ending[-4:], initialfile=base + ending, filetypes=types) or None

    def _export_csv(self):
        path = self._ask_save("Save CSV", "_profile.csv", [("CSV", "*.csv"), ("All files", "*.*")])
        if path:
            self._save(path, self.save_csv)

    def _export_figure(self):
        path = self._ask_save("Save figure", "_profile.png",
                              [("PNG", "*.png"), ("PDF", "*.pdf"), ("SVG", "*.svg"), ("EPS", "*.eps"),
                               ("TIFF", "*.tiff"), ("All files", "*.*")])
        if path:
            self._save(path, self.save_figure)

    def _save(self, path, write):
        try:
            write(path)
        except Exception as exc:
            messagebox.showerror("Cannot save the file", str(exc))
        else:
            self._say(f"Saved {os.path.basename(path)}")

    def save_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow([self.xlabel.get(), self.ylabel.get()])
            for d, v in zip(self.distances, self.values):
                w.writerow([f"{d:.6g}", f"{v:.6g}"])

    def save_figure(self, path):
        fig = Figure(figsize=(self.fig_w.value, self.fig_h.value), dpi=self.dpi.value, facecolor="white")
        self._plot(fig, fig.add_subplot(111))
        fig.savefig(path, dpi=self.dpi.value)


def self_check(app, folder):
    """Measure the sample image and save every file type. This tests the packed program."""
    app.update()
    app._open_sample()
    app.points = [(120, 300), (700, 300)]
    app._update_profile()
    app.save_csv(os.path.join(folder, "profile.csv"))
    for kind in ("png", "pdf", "svg", "eps", "tiff"):
        app.save_figure(os.path.join(folder, f"profile.{kind}"))


def main(args):
    app = JournalLineProfiler()
    try:
        import pyi_splash  # exists only in the packed program
        pyi_splash.close()
    except ImportError:
        pass
    if args[:1] == ["--self-check"]:
        try:
            self_check(app, args[1])
        except Exception:
            with open(os.path.join(args[1], "error.txt"), "w", encoding="utf-8") as f:
                traceback.print_exc(file=f)
            sys.exit(1)
        app.destroy()
        return
    if args:  # an image named on the command line, or dropped on the program's icon
        app.load_image(args[0])
    app.mainloop()


if __name__ == "__main__":
    main(sys.argv[1:])
