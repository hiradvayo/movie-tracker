import extras
import rtl
import tkinter as tk
from tkinter import ttk, messagebox
import requests
from PIL import Image, ImageTk, ImageDraw, ImageOps
import io
import math
import os
import re
import subprocess
import sys
import threading
import urllib.parse
import webbrowser


from constants import *
from api import fetch_movie_data, search_movies, fetch_movie_by_id
from i18n import t, get_lang, set_lang


def sort_number(value):
    """First number found in a stored value, for sorting.

    Handles values like "8.5", "N/A", "" and year ranges such as "2015–2019".
    Values with no number sort as 0, so they end up last when sorting high to low.
    """
    match = re.search(r"\d+(\.\d+)?", str(value or ""))
    return float(match.group()) if match else 0



APP_FOLDER = os.path.dirname(os.path.abspath(__file__))


def resolve_poster(path):
    """Full path of a poster file, or "" if it is missing.

    movies.json stores Windows-style paths (posters\\Name.jpg). This turns
    them into a path that works on every platform, looking in the current
    folder first and then in the folder this file lives in.
    """
    if not path:
        return ""
    cleaned = str(path).replace("\\", "/")
    for candidate in (cleaned, os.path.join(APP_FOLDER, cleaned)):
        candidate = os.path.normpath(candidate)
        if os.path.isfile(candidate):
            return candidate
    return ""


# Where to look for a title on each streaming service: (name, search address,
# color the button lights up in when the pointer is over it).
WATCH_SERVICES = [
    ("Namava", "https://www.namava.ir/search?query={}", "#F97316"),
    ("Filimo", "https://www.filimo.com/search/{}", "#EAB308"),
    # Netflix is paused for now. To bring it back, add this line to the list:
    #     ("Netflix", "https://www.netflix.com/search?q={}", "#E50914"),
]


def watch_links(title):
    """[(service, url)] that open each service's search page for a title."""
    # Spaces become %20, not "+": Namava would show the plus signs literally.
    query = urllib.parse.quote(str(title).strip(), safe="")
    return [(name, address.format(query)) for name, address, _color in WATCH_SERVICES]


# How far one wheel "unit" scrolls. Tune these two numbers if scrolling feels
# too fast or too slow on your computer.
SCROLL_PIXELS_MAC = 12        # macOS: pixels per wheel unit (touchpad and mouse)
SCROLL_PIXELS_NOTCH = 60      # Windows: pixels per full mouse-wheel notch (120)


def wheel_pixels(event):
    """How many pixels a wheel or touchpad event should scroll (negative = up).

    Pixel based, so a touchpad's many small events scroll smoothly instead of
    jumping a whole step each time.
    """
    if event.delta == 0:
        return 0
    if sys.platform == "darwin":
        return -event.delta * SCROLL_PIXELS_MAC
    return -event.delta * SCROLL_PIXELS_NOTCH / 120


def scroll_canvas(canvas, pixels):
    """Scroll a canvas vertically by a number of pixels."""
    region = str(canvas.cget("scrollregion")).split()
    if len(region) != 4:
        return
    total = float(region[3]) - float(region[1])
    if total <= canvas.winfo_height():
        return  # everything already fits, nothing to scroll
    first, _last = canvas.yview()
    canvas.yview_moveto(first + pixels / total)


class ColorButton(tk.Label):
    """A button that shows its colors on every platform.

    tk.Button ignores bg/fg on macOS (it draws white buttons with white text),
    so this is a Label that behaves like a button: hover color, press color,
    and a command that runs when the mouse is released over it.
    """

    def __init__(self, parent, text="", command=None, font=None, bg=None,
                 fg=None, activebackground=None, activeforeground=None,
                 relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
                 width=None, height=None, **kwargs):
        options = dict(text=text, font=font, bg=bg, fg=fg, padx=padx,
                       pady=pady, cursor=cursor, bd=0, relief="flat")
        if relief == "solid":
            # A thin border, drawn the same way on every platform.
            options.update(highlightthickness=max(bd, 1),
                           highlightbackground=BORDER_color,
                           highlightcolor=BORDER_color)
        if width:
            options["width"] = width
        if height:
            options["height"] = height
        options.update(kwargs)
        super().__init__(parent, **options)

        self._command = command
        self._normal_bg = bg
        self._normal_fg = fg
        self._active_bg = activebackground or bg
        self._active_fg = activeforeground or fg

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _on_enter(self, event=None):
        self.configure(bg=self._active_bg, fg=self._active_fg)

    def _on_leave(self, event=None):
        self.configure(bg=self._normal_bg, fg=self._normal_fg)

    def _on_release(self, event):
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if inside and self._command:
            self._command()

    def invoke(self):
        if self._command:
            self._command()

    def set_style(self, bg, fg, activebackground=None, activeforeground=None):
        """Change the button's colors (for toggle-style buttons)."""
        self._normal_bg = bg
        self._normal_fg = fg
        self._active_bg = activebackground or bg
        self._active_fg = activeforeground or fg
        self.configure(bg=bg, fg=fg)


class ChoiceChips(tk.Frame):
    """A row of selectable chips (like radio buttons) that looks the same everywhere.

    Has get() and set() like a Combobox, so the form code can treat it the same.
    """

    def __init__(self, parent, options, command=None, bg=BG_color):
        super().__init__(parent, bg=bg)

        self._command = command
        self._value = ""
        self._chips = {}

        for value, label in options:
            chip = tk.Label(
                self,
                text=label,
                font=font_normal,
                padx=14,
                pady=7,
                cursor="hand2",
                bd=0
            )
            chip.pack(side="left", padx=(0, 8))
            chip.bind("<Button-1>", lambda event, v=value: self.set(v))
            chip.bind("<Enter>", lambda event, v=value: self._hover(v, True))
            chip.bind("<Leave>", lambda event, v=value: self._hover(v, False))
            self._chips[value] = chip

        self._refresh()

    def get(self):
        return self._value

    def set(self, value, notify=True):
        changed = value != self._value
        self._value = value
        self._refresh()
        if changed and notify and self._command:
            self._command(value)

    def _refresh(self):
        for value, chip in self._chips.items():
            selected = value == self._value
            chip.configure(
                bg=ACCENT_color if selected else INPUT_color,
                fg=FG_color if selected else MUTED_color
            )

    def _hover(self, value, entering):
        if value == self._value:
            return
        self._chips[value].configure(
            bg=BORDER_color if entering else INPUT_color
        )


def star_points(center_x, center_y, outer_radius):
    """The ten corner points of a five-pointed star, point up."""
    inner_radius = outer_radius * 0.45
    points = []
    for corner in range(10):
        angle = -math.pi / 2 + corner * math.pi / 5
        radius = outer_radius if corner % 2 == 0 else inner_radius
        points.append((
            center_x + radius * math.cos(angle),
            center_y + radius * math.sin(angle)
        ))
    return points


def clip_left(points, limit_x):
    """The part of a polygon that lies left of a vertical line (for half stars)."""
    result = []
    for index, current in enumerate(points):
        previous = points[index - 1]
        current_in = current[0] <= limit_x
        previous_in = previous[0] <= limit_x
        if current_in != previous_in:
            t = (limit_x - previous[0]) / (current[0] - previous[0])
            result.append((limit_x, previous[1] + t * (current[1] - previous[1])))
        if current_in:
            result.append(current)
    return result


class StarRating(tk.Frame):
    """Five stars you can click for a rating from 0 to 10, in half-star steps.

    Click the left half of a star for a half star (1 point) or the right half
    for a whole star (2 points). Click the same spot again to clear. Moving the
    mouse over the stars previews the rating. The number box next to the stars
    takes exact values such as 7.5. It has get(), set(), delete() and insert()
    like an Entry, so the form code can treat it the same.
    """

    CELL = 34

    def __init__(self, parent, bg=BG_color):
        super().__init__(parent, bg=bg)

        self._preview = None  # points shown while the mouse is over the stars

        self.canvas = tk.Canvas(
            self,
            width=self.CELL * 5,
            height=self.CELL,
            bg=bg,
            highlightthickness=0,
            cursor="hand2"
        )
        self.canvas.pack(side="left")
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)

        self.entry = tk.Entry(
            self,
            width=6,
            font=font_normal,
            bg=INPUT_color,
            fg=FG_color,
            insertbackground=FG_color,
            relief="flat",
            bd=0,
            justify="center",
            highlightthickness=1,
            highlightbackground=BORDER_color,
            highlightcolor=ACCENT_color
        )
        self.entry.pack(side="left", padx=(14, 0), ipady=6)
        self.entry.bind("<KeyRelease>", lambda event: self._refresh())

        self._refresh()

    # ---- Entry-like API
    def get(self):
        return self.entry.get()

    def delete(self, first, last=None):
        self.entry.delete(first, last)
        self._refresh()

    def insert(self, index, text):
        self.entry.insert(index, text)
        self._refresh()

    def set(self, value):
        self.delete(0, tk.END)
        self.insert(0, str(value))

    # ---- helpers
    def _number(self):
        try:
            return max(0.0, min(10.0, float(self.entry.get().replace(",", "."))))
        except ValueError:
            return 0.0

    def _points(self):
        """The rating in half-star steps: 0 to 10 (each point is half a star)."""
        return int(self._number() + 0.5)

    def _points_at(self, x):
        x = max(0, min(self.CELL * 5 - 1, x))
        star = int(x // self.CELL)
        left_half = (x - star * self.CELL) < self.CELL / 2
        return star * 2 + (1 if left_half else 2)

    def _on_motion(self, event):
        self._preview = self._points_at(event.x)
        self._refresh()

    def _on_leave(self, event):
        self._preview = None
        self._refresh()

    def _on_click(self, event):
        points = self._points_at(event.x)
        if points == self._points():
            points = 0  # clicking the current rating again clears it
        self._preview = None
        self.set(f"{points:.1f}")

    def _refresh(self):
        points = self._points() if self._preview is None else self._preview
        self.shown_points = points

        self.canvas.delete("all")

        radius = self.CELL * 0.42

        for index in range(5):
            center_x = index * self.CELL + self.CELL / 2
            center_y = self.CELL / 2
            corners = star_points(center_x, center_y, radius)

            # empty star
            self.canvas.create_polygon(
                [c for corner in corners for c in corner],
                fill=INPUT_color,
                outline=MUTED_color,
                width=1.5
            )

            stars_here = points - index * 2

            if stars_here >= 2:
                self.canvas.create_polygon(
                    [c for corner in corners for c in corner],
                    fill=star_yellow,
                    outline=star_yellow,
                    width=1.5
                )
            elif stars_here == 1:
                half = clip_left(corners, center_x)
                self.canvas.create_polygon(
                    [c for corner in half for c in corner],
                    fill=star_yellow,
                    outline=""
                )


def blend_colors(color_a, color_b, amount):
    """A color between two "#rrggbb" colors (amount 0 = first, 1 = second)."""
    a = [int(color_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i:i + 2], 16) for i in (1, 3, 5)]
    mixed = [round(a[k] + (b[k] - a[k]) * amount) for k in range(3)]
    return "#%02x%02x%02x" % tuple(mixed)


class GradientStrip(tk.Canvas):
    """A thin horizontal color gradient that stretches with the window."""

    def __init__(self, parent, colors, height=3, bg=CARD_color):
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0)

        self._colors = colors
        self._strip_height = height
        self._width = 0
        self._job = None
        self._photo = None

        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event):
        if event.width == self._width:
            return
        self._width = event.width
        if self._job is not None:
            self.after_cancel(self._job)
        self._job = self.after(60, self._render)

    def _render(self):
        self._job = None
        width = max(2, self._width)

        image = Image.new("RGB", (width, self._strip_height))
        draw = ImageDraw.Draw(image)
        last = len(self._colors) - 1

        for x in range(width):
            position = x / (width - 1) * last
            index = min(int(position), last - 1)
            color = blend_colors(
                self._colors[index], self._colors[index + 1], position - index
            )
            draw.line([(x, 0), (x, self._strip_height)], fill=color)

        self._photo = ImageTk.PhotoImage(image)
        self.delete("all")
        self.create_image(0, 0, image=self._photo, anchor="nw")


class DropdownButton(tk.Frame):
    """A dropdown that looks the same on every platform.

    Shows a caption, the chosen value and an arrow; clicking opens a list.
    Has get() and set() like a Combobox. `options` is a list of
    (value, label) pairs; get() returns the value, the button shows the label.

    With fixed_text the button always shows that text (and the list works as a
    menu: no check mark, the choice is only passed to `command`).
    """

    def __init__(self, parent, caption, options, command=None, bg=INPUT_color,
                 fixed_text=None):
        super().__init__(
            parent, bg=bg, highlightthickness=1,
            highlightbackground=BORDER_color, cursor="hand2"
        )

        self._choices = list(options)
        self._value = self._choices[0][0]
        self._command = command
        self._bg = bg
        self._fixed_text = fixed_text
        self._popup = None
        self._outside_binding = None

        self._caption = tk.Label(
            self, text=caption, font=font_small, bg=bg, fg=MUTED_color
        )
        if caption:
            self._caption.pack(side="left", padx=(14, 6), pady=8)

        self._text = tk.Label(self, font=font_button, bg=bg, fg=FG_color)
        self._text.pack(side="left", padx=(0 if caption else 14, 0), pady=0 if caption else 8)

        self._arrow = tk.Label(
            self, text="▾", font=font_normal, bg=bg, fg=MUTED_color
        )
        self._arrow.pack(side="left", padx=(8, 14))

        for widget in (self, self._caption, self._text, self._arrow):
            widget.bind("<Button-1>", self._toggle)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

        self.bind("<Destroy>", lambda event: self._close() if event.widget is self else None)

        self._refresh()

    def get(self):
        return self._value

    def set(self, value, notify=False):
        self._value = value
        self._refresh()
        if notify and self._command:
            self._command(value)

    def _label_for(self, value):
        for option_value, label in self._choices:
            if option_value == value:
                return label
        return str(value)

    def _refresh(self):
        if self._fixed_text is not None:
            self._text.configure(text=self._fixed_text)
        else:
            self._text.configure(text=self._label_for(self._value))

    def _on_enter(self, event=None):
        self.configure(highlightbackground=ACCENT_color)

    def _on_leave(self, event=None):
        if self._popup is None:
            self.configure(highlightbackground=BORDER_color)

    def _toggle(self, event=None):
        if self._popup is not None:
            self._close()
        else:
            self._open()

    def _open(self):
        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        popup.configure(bg=ACCENT_color)

        inner = tk.Frame(popup, bg=CARD_color)
        inner.pack(padx=1, pady=1)

        for value, label in self._choices:
            selected = self._fixed_text is None and value == self._value

            if self._fixed_text is None:
                text = ("✓  " if selected else "     ") + label
            else:
                text = label

            item = tk.Label(
                inner,
                text=text,
                font=font_normal,
                bg=CARD_color,
                fg=ACCENT_HOVER if selected else FG_color,
                anchor="w",
                padx=14,
                pady=8,
                cursor="hand2"
            )
            item.pack(fill="x")
            item.bind("<Button-1>", lambda event, v=value: self._choose(v))
            item.bind("<Enter>", lambda event, w=item: w.configure(bg=INPUT_color))
            item.bind("<Leave>", lambda event, w=item: w.configure(bg=CARD_color))

        popup.update_idletasks()

        width = max(popup.winfo_reqwidth(), self.winfo_width())

        # Line the list up with the button's right edge when it is wider than
        # the button, so a menu on the far right never runs off the screen.
        x = self.winfo_rootx() + self.winfo_width() - width
        x = max(0, min(x, self.winfo_rootx()))
        y = self.winfo_rooty() + self.winfo_height() + 4
        popup.geometry(f"{width}x{popup.winfo_reqheight()}+{x}+{y}")

        try:
            popup.attributes("-topmost", True)
        except tk.TclError:
            pass

        popup.bind("<Escape>", lambda event: self._close())

        self._popup = popup
        self.configure(highlightbackground=ACCENT_color)

        # A click anywhere else in the app closes the list.
        self._outside_binding = self.winfo_toplevel().bind(
            "<Button-1>", self._on_outside_click, add="+"
        )

    def _on_outside_click(self, event):
        path = str(event.widget)
        if path.startswith(str(self)):
            return
        self._close()

    def _close(self):
        popup, self._popup = self._popup, None

        if self._outside_binding is not None:
            try:
                self.winfo_toplevel().unbind("<Button-1>", self._outside_binding)
            except tk.TclError:
                pass
            self._outside_binding = None

        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass

        try:
            self.configure(highlightbackground=BORDER_color)
        except tk.TclError:
            pass

    def _choose(self, value):
        if self._fixed_text is None:
            self.set(value)
        self._close()
        if self._command:
            self._command(value)


# Font system - use Segoe UI for consistent look, fallback to system default
def get_font(family="Segoe UI", size=10, weight="normal"):
    try:
        return (family, size, weight) if weight != "normal" else (family, size)
    except:
        return ("TkDefaultFont", size) if weight == "normal" else ("TkDefaultFont", size, weight)



class MovieTrackerGUI:

    def __init__(self, root, movies, save, profile_name=None, on_logout=None,
                 data_folder=None):

        rtl.install(root)          # Persian reads right to left

        self.root = root
        self.profile_name = profile_name
        self.on_logout = on_logout
        self.data_folder = data_folder
        self.movies = movies
        self.movies_show = self.movies.copy()
        self.current_columns = 0
        self.save = save
        self._resize_job = None
        self._search_job = None
        self._poster_cache = {}

        self.setup_window()

        if self.profile_name:
            self.root.title(f"Movie Tracker 🎬 — {self.profile_name}")

        self.setup_ttk_style()
        self.create_main_widgets()
        self.create_footer()

        # Never let the window get narrower than the top bar needs, otherwise
        # the filter and search controls are cut off.
        self.root.update_idletasks()
        self.root.minsize(
            min(self.root.winfo_reqwidth(), self.root.winfo_screenwidth()),
            500
        )


    def setup_ttk_style(self):

        style = ttk.Style()

        style.theme_use("clam")

        style.configure(
            "Vertical.TScrollbar",
            background=BORDER_color,
            troughcolor=BG_color,
            bordercolor=BG_color,
            arrowcolor=FG_color,
            lightcolor=BORDER_color,
            darkcolor=BORDER_color
        )
        style.map(
            "Vertical.TScrollbar",
            background=[("active", ACCENT_color)]
        )

        style.configure(
            "Movie.TCombobox",
            fieldbackground=INPUT_color,
            background=INPUT_color,
            foreground=FG_color,
            borderwidth=0,
            padding=6
        )

        style.map(
            "Movie.TCombobox",
            fieldbackground=[
                ("readonly", INPUT_color)
            ],
            foreground=[
                ("readonly", FG_color)
            ]
        )


    def setup_window(self):

        self.root.title("Movie Tracker 🎬")
        # Set the size first, then maximize. (Setting the size after maximizing
        # shrank the window to 800x600 and clipped the top bar controls.)
        self.root.geometry(
            f"{min(1280, self.root.winfo_screenwidth())}x"
            f"{min(800, self.root.winfo_screenheight() - 80)}"
        )
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass  # maximizing is not supported on every platform
        self.root.resizable(True, True)
        self.root.configure(bg=BG_color)
        self.root.columnconfigure(
            1,
            weight=1
        )
        self.root.rowconfigure(
        0,
        weight=1
        )


    def create_main_widgets(self):

        main_frame = tk.Frame(
            self.root,
            bg=BG_color
        )
        main_frame.pack(
            fill="both",
            expand=True
        )

        # ---------------- TOP BAR ----------------

        topbar_outer = tk.Frame(
            main_frame,
            bg=CARD_color,
            highlightthickness=1,
            highlightbackground=BORDER_color
        )
        topbar_outer.pack(
            fill="x",
            padx=25,
            pady=(20, 10)
        )

        # a thin purple-to-pink line along the top edge
        GradientStrip(
            topbar_outer,
            [ACCENT_color, ACCENT_HOVER, "#F472B6"]
        ).pack(side="top", fill="x")

        topbar = tk.Frame(
            topbar_outer,
            bg=CARD_color
        )
        topbar.pack(
            side="top",
            fill="x"
        )

        # ----- brand: badge, name, and a live summary -----
        brand_frame = tk.Frame(
            topbar,
            bg=CARD_color
        )
        brand_frame.pack(
            side="left",
            padx=(18, 0),
            pady=14
        )

        badge = tk.Canvas(
            brand_frame,
            width=46,
            height=46,
            bg=CARD_color,
            highlightthickness=0
        )
        self.draw_rounded_rect(
            badge, 1, 1, 45, 45, radius=14, fill=ACCENT_color, outline=""
        )
        badge.create_text(23, 24, text="🎬", font=("Segoe UI", 18))
        badge.pack(side="left", padx=(0, 12))

        brand_text = tk.Frame(
            brand_frame,
            bg=CARD_color
        )
        brand_text.pack(side="left")

        tk.Label(
            brand_text,
            text="Movie Tracker",
            font=("Segoe UI", 14, "bold"),
            bg=CARD_color,
            fg=FG_color,
            anchor="w"
        ).pack(anchor="w")

        self.brand_subtitle = tk.Label(
            brand_text,
            text="",
            font=font_small,
            bg=CARD_color,
            fg=MUTED_color,
            anchor="w"
        )
        self.brand_subtitle.pack(anchor="w")

        # ----- right side: packed right-to-left, so the visual order is
        #       Filter, Sort, + Add Movie, Stats -----
        if self.profile_name:
            self.profile_box = DropdownButton(
                topbar,
                "",
                [
                    ("switch", t("Switch profile")),
                    ("password", t("Change password")),
                    ("folder", t("Open my data folder")),
                    ("language", "English" if get_lang() == "fa" else "فارسی"),
                    ("help", t("Help")),
                ],
                command=self.on_profile_action,
                fixed_text=f"👤  {self.profile_name}"
            )
            self.profile_box.pack(side="right", padx=(10, 18), pady=16)

        self.stats_button = ColorButton(
            topbar,
            text=t("📊  Stats"),
            command=self.statistics,
            font=font_button,
            bg=INPUT_color,
            fg=FG_color,
            activebackground=BORDER_color,
            activeforeground=FG_color,
            relief="solid",
            bd=1,
            padx=16,
            pady=9
        )
        self.stats_button.pack(
            side="right", padx=(10, 0 if self.profile_name else 18), pady=16
        )

        self.add_button = ColorButton(
            topbar,
            text=t("+  Add Movie"),
            font=font_button,
            bg=ACCENT_color,
            fg=FG_color,
            activebackground=ACCENT_HOVER,
            activeforeground=FG_color,
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=10,
            command=self.add_movie_window
        )
        self.add_button.pack(side="right", padx=(10, 0), pady=16)

        self.sort_box = DropdownButton(
            topbar,
            t("Sort"),
            [
                ("(A-Z)", t("A → Z")),
                ("(Z-A)", t("Z → A")),
                ("IMDB", t("IMDb rating")),
                ("Year", t("Year")),
                ("Runtime", t("Runtime")),
            ],
            command=lambda value: self.update_movies_view()
        )
        self.sort_box.pack(side="right", padx=(10, 0), pady=16)

        self.filter_box = DropdownButton(
            topbar,
            t("Filter"),
            [
                ("All", t("All")),
                ("movie", t("Movies")),
                ("series", t("Series")),
                ("Watching", t("Watching")),
                ("Dropped", t("Dropped")),
            ],
            command=lambda value: self.update_movies_view()
        )
        self.filter_box.pack(side="right", padx=(10, 0), pady=16)

        # ----- search: a rounded pill that takes whatever space remains,
        #       so it is packed last -----
        self._search_placeholder = t("Search movies...")

        search_height = 44

        search_box = tk.Canvas(
            topbar,
            width=200,
            height=search_height,
            bg=CARD_color,
            highlightthickness=0
        )
        search_box.pack(
            side="left",
            fill="x",
            expand=True,
            padx=24,
            pady=16
        )

        self.search_entry = tk.Entry(
            search_box,
            font=font_normal,
            bg=INPUT_color,
            fg=MUTED_color,
            insertbackground=FG_color,
            relief="flat",
            bd=0,
            highlightthickness=0
        )

        entry_window = search_box.create_window(
            0, 0, window=self.search_entry, anchor="w", height=28
        )

        icon_item = search_box.create_text(
            26, search_height / 2, text="🔍", font=font_normal, fill=MUTED_color
        )

        clear_item = search_box.create_text(
            0, search_height / 2, text="✕", font=font_normal,
            fill=MUTED_color, state="hidden"
        )

        search_state = {"focused": False}

        def draw_search(event=None):
            width = search_box.winfo_width()
            if width < 80:
                return

            search_box.delete("pill")

            border = ACCENT_color if search_state["focused"] else BORDER_color

            self.draw_rounded_rect(
                search_box, 1, 1, width - 1, search_height - 1,
                radius=20, fill=border, outline="", tags="pill"
            )
            self.draw_rounded_rect(
                search_box, 2, 2, width - 2, search_height - 2,
                radius=19, fill=INPUT_color, outline="", tags="pill"
            )
            search_box.tag_lower("pill")

            if rtl.is_rtl():      # the magnifier on the right, the ✕ on the left
                search_box.coords(entry_window, 44, search_height / 2)
                search_box.itemconfigure(entry_window, width=max(20, width - 48 - 44))
                search_box.coords(icon_item, width - 26, search_height / 2)
                search_box.coords(clear_item, 26, search_height / 2)
                return

            search_box.coords(entry_window, 48, search_height / 2)
            search_box.itemconfigure(entry_window, width=max(20, width - 48 - 44))
            search_box.coords(clear_item, width - 26, search_height / 2)

        search_box.bind("<Configure>", draw_search)

        def update_clear_button():
            text = self.search_entry.get()
            visible = bool(text) and text != self._search_placeholder
            search_box.itemconfigure(
                clear_item, state="normal" if visible else "hidden"
            )

        def clear_search(event=None):
            self.search_entry.delete(0, tk.END)
            self.search_entry.config(fg=FG_color)
            self.search_entry.focus_set()
            update_clear_button()
            self.update_movies_view()

        search_box.tag_bind(clear_item, "<Button-1>", clear_search)
        search_box.tag_bind(
            clear_item, "<Enter>",
            lambda event: search_box.itemconfigure(clear_item, fill=ACCENT_HOVER)
        )
        search_box.tag_bind(
            clear_item, "<Leave>",
            lambda event: search_box.itemconfigure(clear_item, fill=MUTED_color)
        )

        self.search_entry.insert(0, self._search_placeholder)

        def on_search_focus_in(event):
            search_state["focused"] = True
            if self.search_entry.get() == self._search_placeholder:
                self.search_entry.delete(0, tk.END)
                self.search_entry.config(fg=FG_color)
            draw_search()

        def on_search_focus_out(event):
            search_state["focused"] = False
            if not self.search_entry.get():
                self.search_entry.insert(0, self._search_placeholder)
                self.search_entry.config(fg=MUTED_color)
            draw_search()

        def on_search_key(event):
            update_clear_button()
            self.schedule_view_update()

        self.search_entry.bind("<FocusIn>", on_search_focus_in)
        self.search_entry.bind("<FocusOut>", on_search_focus_out)
        self.search_entry.bind("<KeyRelease>", on_search_key)
        self.search_entry.bind("<Escape>", clear_search)

        # Cmd+F on macOS, Ctrl+F elsewhere, jumps to the search box.
        find_shortcut = "<Command-f>" if sys.platform == "darwin" else "<Control-f>"
        self.root.bind(find_shortcut, lambda event: self.search_entry.focus_set())

        # ---------------- CARDS AREA ----------------

        cards_container = tk.Frame(
            main_frame,
            bg=BG_color
        )

        cards_container.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10
        )

        self.canvas = tk.Canvas(
            cards_container,
            bg=BG_color,
            highlightthickness=0
        )

        self.canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            cards_container,
            orient="vertical",
            command=self.canvas.yview
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.canvas.configure(
            yscrollcommand=scrollbar.set
        )

        self.cards_frame = tk.Frame(
            self.canvas,
            bg=BG_color
        )

        canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.cards_frame,
            anchor="nw"
        )

        def update_scroll_region(event):
            self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )

        def update_canvas_width(event):
            self.canvas.itemconfig(
                canvas_window,
                width=event.width
            )

            # Only redraw the cards when the number of columns changes.
            if max(1, event.width // (card_width + 20)) == self.current_columns:
                return

            if self._resize_job is not None:
                self.root.after_cancel(self._resize_job)

            self._resize_job = self.root.after(
                150,
                self.refresh_cards
            )

        def on_mousewheel(event):
            scroll_canvas(self.canvas, wheel_pixels(event))
            return "break"

        self.cards_frame.bind(
            "<Configure>",
            update_scroll_region
        )

        self.canvas.bind(
            "<Configure>",
            update_canvas_width
        )

        # Bound to the main window only (not every window in the app), so the
        # grid no longer scrolls while Show Movie or Statistics is in front.
        self.root.bind("<MouseWheel>", on_mousewheel)

        # Dropdowns would otherwise use the wheel to change their value.
        self.sort_box.bind("<MouseWheel>", on_mousewheel)
        self.filter_box.bind("<MouseWheel>", on_mousewheel)
        
        self.root.after(
            100,
            self.update_movies_view
        )

    def round_image(self, image, radius):

        image = image.convert("RGBA")

        mask = Image.new("L", image.size, 0)

        draw = ImageDraw.Draw(mask)

        draw.rounded_rectangle(
            [0, 0, image.size[0] - 1, image.size[1] - 1],
            radius=radius,
            fill=255
        )

        image.putalpha(mask)

        return image


    def draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius=16, **kwargs):

        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]

        return canvas.create_polygon(
            points,
            smooth=True,
            **kwargs
        )


    def create_footer(self):

        # Separator line
        separator = tk.Frame(
            self.root,
            bg=BORDER_color,
            height=1
        )
        separator.pack(
            side="bottom",
            fill="x"
        )

        footer = tk.Frame(
            self.root,
            bg=CARD_color
        )
        footer.pack(
            side="bottom",
            fill="x",
            padx=25,
            pady=(20, 25)
        )

        def build_stat(parent, icon, caption, number_color):

            wrapper = tk.Frame(parent, bg=CARD_color)

            icon_label = tk.Label(
                wrapper,
                text=icon,
                font=("Segoe UI", 13),
                bg=ICON_bg,
                fg=FG_color,
                width=3,
                height=1
            )
            icon_label.pack(side="left", padx=(0, 10))

            text_frame = tk.Frame(wrapper, bg=CARD_color)
            text_frame.pack(side="left")

            number_label = tk.Label(
                text_frame,
                text="0",
                font=("Segoe UI", 14, "bold"),
                bg=CARD_color,
                fg=number_color,
                anchor="w"
            )
            number_label.pack(anchor="w")

            caption_label = tk.Label(
                text_frame,
                text=caption,
                font=font_small,
                bg=CARD_color,
                fg=MUTED_color,
                anchor="w"
            )
            caption_label.pack(anchor="w")

            return wrapper, number_label

        total_wrapper, self.stat_total_number = build_stat(
            footer, "🎞", t("Total Movies"), FG_color
        )
        total_wrapper.pack(side="left", expand=True, pady=16)

        divider_1 = tk.Frame(footer, bg=BORDER_color, width=1)
        divider_1.pack(side="left", fill="y", pady=14)

        watched_wrapper, self.stat_watched_number = build_stat(
            footer, "✅", t("Watched"), ACCENT_HOVER
        )
        watched_wrapper.pack(side="left", expand=True, pady=16)

        divider_2 = tk.Frame(footer, bg=BORDER_color, width=1)
        divider_2.pack(side="left", fill="y", pady=14)

        plan_wrapper, self.stat_plan_number = build_stat(
            footer, "⏰", t("Plan to Watch"), FG_color
        )
        plan_wrapper.pack(side="left", expand=True, pady=16)


    def update_stats(self):

        total = len(self.movies)

        watched = sum(
            1 for movie in self.movies
            if movie.get("status") == "Saw"
        )

        plan = sum(
            1 for movie in self.movies
            if movie.get("status") == "Later"
        )

        if hasattr(self, "stat_total_number"):

            self.stat_total_number.config(text=str(total))
            self.stat_watched_number.config(text=str(watched))
            self.stat_plan_number.config(text=str(plan))

        if hasattr(self, "brand_subtitle"):
            self.brand_subtitle.config(
                text=t("{total} titles  •  {watched} watched", total=total, watched=watched)
            )


    def toggle_favorite_from_card(self, movie):

        movie["Favorite"] = not movie.get("Favorite", False)

        for shown_movie in self.movies_show:
            if shown_movie is movie or shown_movie["Title"] == movie["Title"]:
                shown_movie["Favorite"] = movie["Favorite"]
                break

        self.save()

        self.refresh_view()


    def create_movie_card(self, parent, movie):

        card = tk.Frame(
                parent,
                bg=CARD_color,
                width=card_width,
                height=320
            )

        card.pack_propagate(False)

        # ---------------- Poster ----------------

        poster_area = tk.Frame(
            card,
            bg=CARD_color,
            width=card_width,
            height=200
        )

        poster_area.pack(fill="x")

        poster_area.pack_propagate(False)

        poster_shown = False
        poster_photo = self.load_poster(
            movie.get("Poster", ""), card_width, 200
        )

        if poster_photo is not None:

            poster = tk.Label(
                poster_area,
                image=poster_photo,
                bg=CARD_color,
                bd=0
            )

            poster.image = poster_photo

            poster.place(
                x=0,
                y=0,
                width=card_width,
                height=200
            )

            poster_shown = True

        if not poster_shown:

            placeholder_canvas = tk.Canvas(
                poster_area,
                width=card_width,
                height=200,
                bg=CARD_color,
                highlightthickness=0
            )

            placeholder_canvas.place(
                x=0,
                y=0,
                width=card_width,
                height=200
            )

            self.draw_rounded_rect(
                placeholder_canvas,
                2, 2, card_width - 2, 198,
                radius=CARD_RADIUS,
                fill=PLACEHOLDER_bg,
                outline=""
            )

            placeholder_canvas.create_text(
                card_width // 2, 100,
                text="🎬",
                font=("Segoe UI", 34),
                fill=MUTED_color
            )

        # ---------------- Favorite badge (overlaid on poster) ----------------

        is_favorite = movie.get("Favorite", False)

        badge_size = 26

        favorite_badge = tk.Label(
            poster_area,
            text="♥" if is_favorite else "♡",
            font=("Segoe UI", 11),
            bg=ACCENT_color if is_favorite else BADGE_INACTIVE_bg,
            fg="white",
            cursor="hand2"
        )

        favorite_badge.place(
            relx=1.0,
            x=-10,
            y=10,
            anchor="ne",
            width=badge_size,
            height=badge_size
        )

        favorite_badge.bind(
            "<Button-1>",
            lambda event: self.toggle_favorite_from_card(movie)
        )

        # ---------------- Title ----------------

        title = tk.Label(
            card,
            text=movie.get("Title", ""),
            font=font_button,
            bg=CARD_color,
            fg=FG_color,
            anchor="w",
            justify="left",
            wraplength=card_width - 24
        )

        title.pack(
            fill="x",
            padx=14,
            pady=(12, 0)
        )

        # ---------------- Subtitle: Year • Genre ----------------

        genre = (movie.get("Genre", "") or "").split(",")[0].strip()

        subtitle_parts = [
            part for part in [movie.get("Year", ""), genre]
            if part
        ]

        subtitle = tk.Label(
            card,
            text=" • ".join(subtitle_parts),
            font=font_small,
            bg=CARD_color,
            fg=MUTED_color,
            anchor="w"
        )

        subtitle.pack(
            fill="x",
            padx=14,
            pady=(2, 8)
        )

        # ---------------- Bottom row: IMDB pill, status, menu ----------------

        bottom_row = tk.Frame(
            card,
            bg=CARD_color
        )

        bottom_row.pack(
            fill="x",
            padx=14,
            pady=(0, 14)
        )

        left_badges = tk.Frame(
            bottom_row,
            bg=CARD_color
        )

        left_badges.pack(side="left")

        imdb_value = movie.get("IMDB", "") or "-"

        imdb_pill = tk.Label(
            left_badges,
            text=f"IMDB {imdb_value}",
            font=font_small,
            bg=ICON_bg,
            fg=ACCENT_HOVER,
            relief="solid",
            bd=1,
            padx=8,
            pady=3
        )

        imdb_pill.pack(side="left")

        status_pill = tk.Label(
            left_badges,
            text=t(movie.get("status", "-")),
            font=font_small,
            bg=ACCENT_color,
            fg=FG_color,
            padx=8,
            pady=3
        )

        status_pill.pack(side="left", padx=(6, 0))

        menu_button = ColorButton(
            bottom_row,
            text="...",
            font=("Segoe UI", 12),
            bg=ICON_bg,
            fg=FG_color,
            activebackground=ACCENT_color,
            activeforeground=FG_color,
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=6,
            pady=2
        )

        menu_button.pack(side="right")

        menu_button.bind(
            "<Button-1>",
            lambda event: self.show_movie_menu(
                event,
                movie
            )
        )

        return card


    def show_movie_menu(self, event, movie):

        menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=CARD_color,
            fg=FG_color,
            activebackground=ACCENT_color,
            activeforeground=FG_color,
            bd=0,
            relief="flat",
            font=font_normal
        )

        menu.add_command(
            label=t("Show Movie"),
            command=lambda: self.show_movie(movie)
        )

        menu.add_command(
            label=t("Edit"),
            command=lambda: self.edit_movie(movie)
        )

        menu.add_separator()

        menu.add_command(
            label=t("Delete"),
            command=lambda: self.delete_movie(movie)
        )

        menu.tk_popup(
            event.x_root,
            event.y_root
        )


    def create_movie_form(self, parent):
        """Build the form shared by the Add and Edit windows.

        Left: a poster preview with the favorite button. Right: a scrollable
        column of sections. Returns a dict of the field widgets, with the same
        keys as always (Title, Movie_type, Genre, Year, IMDB, Rotten Tomatoes,
        Personal Rating, Runtime, Director, status, season, episode, Favorite,
        Poster) plus "_side", a frame under the poster for window buttons.
        """

        parent.configure(bg=BG_color)

        poster_width, poster_height = 240, 360

        body = tk.Frame(parent, bg=BG_color)
        body.pack(fill="both", expand=True, padx=(30, 14), pady=(0, 6))

        # ---------------- Left: poster preview ----------------
        side = tk.Frame(body, bg=BG_color)
        side.pack(side="left", fill="y", padx=(0, 28))

        poster_box = tk.Frame(
            side, bg=PLACEHOLDER_bg, width=poster_width, height=poster_height
        )
        poster_box.pack()
        poster_box.pack_propagate(False)

        poster_label = tk.Label(
            poster_box,
            text=t("🎬\n\nNo poster yet"),
            font=("Segoe UI", 14),
            justify="center",
            bg=PLACEHOLDER_bg,
            fg=MUTED_color
        )
        poster_label.pack(fill="both", expand=True)

        poster_var = tk.StringVar()

        def update_poster(*_args):
            photo = self.load_poster(poster_var.get(), poster_width, poster_height)
            color = BG_color if photo is not None else PLACEHOLDER_bg
            poster_box.configure(bg=color)
            poster_label.configure(bg=color)
            if photo is None:
                poster_label.configure(image="", text=t("🎬\n\nNo poster yet"))
                poster_label.image = None
            else:
                poster_label.configure(image=photo, text="")
                poster_label.image = photo

        poster_var.trace_add("write", update_poster)

        fav_var = tk.BooleanVar(value=False)

        fav_button = ColorButton(
            side,
            text=t("♡  Add to favorites"),
            command=lambda: fav_var.set(not fav_var.get()),
            font=font_button,
            bg=INPUT_color,
            fg=FG_color,
            activebackground=BORDER_color,
            activeforeground=FG_color,
            pady=9
        )
        fav_button.pack(fill="x", pady=(14, 0))

        def update_favorite(*_args):
            if fav_var.get():
                fav_button.configure(text=t("❤️  Favorite"))
                fav_button.set_style(ACCENT_color, FG_color, ACCENT_HOVER, FG_color)
            else:
                fav_button.configure(text=t("♡  Add to favorites"))
                fav_button.set_style(INPUT_color, FG_color, BORDER_color, FG_color)

        fav_var.trace_add("write", update_favorite)

        window_side = tk.Frame(side, bg=BG_color)
        window_side.pack(fill="x", pady=(10, 0))

        # ---------------- Right: scrollable form ----------------
        form_area = tk.Frame(body, bg=BG_color)
        form_area.pack(side="left", fill="both", expand=True)

        form_canvas = tk.Canvas(
            form_area, bg=BG_color, highlightthickness=0, height=200
        )
        form_scrollbar = ttk.Scrollbar(
            form_area, orient="vertical", command=form_canvas.yview
        )
        form_canvas.configure(yscrollcommand=form_scrollbar.set)
        form_scrollbar.pack(side="right", fill="y")
        form_canvas.pack(side="left", fill="both", expand=True)

        content = tk.Frame(form_canvas, bg=BG_color)
        form_window = form_canvas.create_window(
            (0, 0), window=content, anchor="nw"
        )

        content.bind(
            "<Configure>",
            lambda event: form_canvas.configure(
                scrollregion=form_canvas.bbox("all")
            )
        )
        form_canvas.bind(
            "<Configure>",
            lambda event: form_canvas.itemconfig(form_window, width=event.width)
        )

        def on_form_wheel(event):
            scroll_canvas(form_canvas, wheel_pixels(event))
            # "break" stops the main window's handler from also scrolling.
            return "break"

        # Bound to this window only, so the form scrolls and the movie grid
        # behind it does not.
        parent.winfo_toplevel().bind("<MouseWheel>", on_form_wheel)

        # ---------------- Building blocks ----------------
        holder = {}

        def make_entry(parent_frame):
            return tk.Entry(
                parent_frame,
                font=font_normal,
                bg=INPUT_color,
                fg=FG_color,
                insertbackground=FG_color,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=BORDER_color,
                highlightcolor=ACCENT_color
            )

        def section(title):
            frame = tk.Frame(content, bg=BG_color)
            frame.pack(fill="x", pady=(0, 18), padx=(0, 14))

            header = tk.Frame(frame, bg=BG_color)
            header.pack(fill="x", pady=(0, 10))

            tk.Label(
                header, text=title, font=("Segoe UI", 10, "bold"),
                bg=BG_color, fg=ACCENT_HOVER
            ).pack(side="left")

            tk.Frame(header, bg=BORDER_color, height=1).pack(
                side="left", fill="x", expand=True, padx=(12, 0), pady=(3, 0)
            )

            return frame

        def field(parent_frame, label_text, factory):
            wrapper = tk.Frame(parent_frame, bg=BG_color)

            tk.Label(
                wrapper, text=label_text, font=font_small,
                bg=BG_color, fg=MUTED_color, anchor="w"
            ).pack(fill="x", pady=(0, 4))

            widget = factory(wrapper)

            if isinstance(widget, tk.Entry):
                widget.pack(fill="x", ipady=7)
            else:
                widget.pack(anchor="w")

            return wrapper, widget

        def row(parent_frame, *specs):
            line = tk.Frame(parent_frame, bg=BG_color)
            line.pack(fill="x", pady=(0, 14))

            widgets = []

            for column, (label_text, factory) in enumerate(specs):
                line.columnconfigure(column, weight=1, uniform="cols")
                wrapper, widget = field(line, label_text, factory)
                wrapper.grid(
                    row=0, column=column, sticky="ew",
                    padx=(0 if column == 0 else 14, 0)
                )
                widgets.append(widget)

            return widgets if len(widgets) > 1 else widgets[0]

        def on_type_change(value):
            series_frame = holder.get("series")

            if series_frame is None:
                return

            # Season and episode only matter for series.
            if value == "series":
                series_frame.pack(fill="x", pady=(0, 18), padx=(0, 14))
            else:
                series_frame.pack_forget()

        # ---------------- Sections ----------------
        details = section(t("DETAILS"))

        title_entry = row(details, (t("Title  *"), make_entry))

        type_chips = row(details, (t("Type"), lambda p: ChoiceChips(
            p,
            [("movie", t("🎬 Movie")), ("series", t("📺 Series")), ("Other", t("🗂 Other"))],
            command=on_type_change
        )))

        year_entry, runtime_entry = row(
            details, (t("Year"), make_entry), (t("Runtime  (e.g. 120)"), make_entry)
        )

        genre_entry = row(details, (t("Genre  (separate with commas)"), make_entry))

        director_entry = row(details, (t("Director"), make_entry))

        tags_entry = row(details, (t("Tags  (separate with commas)"), make_entry))

        ratings = section(t("RATINGS"))

        imdb_entry, rotten_entry = row(
            ratings,
            (t("IMDb  (0 - 10)"), make_entry),
            (t("Rotten Tomatoes  (0 - 100)"), make_entry)
        )

        stars = row(ratings, (t("Your rating"), lambda p: StarRating(p)))

        status_section = section(t("STATUS"))

        status_chips = row(status_section, (t("Watch status"), lambda p: ChoiceChips(
            p,
            [("Saw", t("✅ Saw")), ("Watching", t("▶ Watching")),
             ("Later", t("⏰ Later")), ("Dropped", t("⏹ Dropped"))]
        )))

        watched_entry = row(status_section, (t("Watched on  (like 2026-12-31)"), make_entry))

        series_frame = section(t("SERIES"))
        holder["series"] = series_frame

        season_entry, episode_entry = row(
            series_frame, (t("Season"), make_entry), (t("Episode"), make_entry)
        )

        # Defaults for a new movie (Edit overwrites these when it fills the form).
        type_chips.set("movie")
        status_chips.set("Later")

        return {
            "Title": title_entry,
            "Movie_type": type_chips,
            "Genre": genre_entry,
            "Year": year_entry,
            "IMDB": imdb_entry,
            "Rotten Tomatoes": rotten_entry,
            "Personal Rating": stars,
            "Runtime": runtime_entry,
            "Director": director_entry,
            "Tags": tags_entry,
            "Watched": watched_entry,
            "status": status_chips,
            "season": season_entry,
            "episode": episode_entry,
            "Favorite": fav_var,
            "Poster": poster_var,
            "_side": window_side,
        }


    def check_movie_data(self, movie, ignore=None):
        """Return a message describing what is wrong with a movie, or "".

        `ignore` is the movie being edited, so it is not a duplicate of itself.
        """
        title = movie["Title"].strip()

        if not title:
            return t("Please enter a title.")

        wanted = title.lower()
        for other in self.movies:
            if other is ignore:
                continue
            if str(other.get("Title", "")).strip().lower() == wanted:
                return t("'{title}' is already in your collection.", title=title)

        year = str(movie.get("Year", "")).strip()
        if year and not re.fullmatch(r"\d{4}([-\u2013]\d{0,4})?", year):
            return t("Year must be a 4-digit year, for example 2010.")

        watched = str(movie.get("Watched", "")).strip()
        if watched and not extras.is_real_date(watched):
            return t("Watched date must look like 2026-12-31.")

        for key, label, high in (("IMDB", t("IMDb"), 10),
                                 ("Rotten Tomatoes", t("Rotten Tomatoes"), 100),
                                 ("Personal Rating", t("Personal rating"), 10)):
            value = str(movie.get(key, "")).strip()
            if value and value != "N/A":
                try:
                    number = float(value)
                except ValueError:
                    return t("{label} must be a number.", label=label)
                if not 0 <= number <= high:
                    return t("{label} must be between 0 and {high}.", label=label, high=high)

        if movie.get("Movie_type") == "series":
            for key, label in (("season", t("Season")), ("episode", t("Episode"))):
                value = str(movie.get(key, "")).strip()
                if value and not value.isdigit():
                    return t("{label} must be a whole number.", label=label)

        return ""


    def get_movie_data(self, form):

        movie = {
            "Title": form["Title"].get().strip(),
            "Movie_type": form["Movie_type"].get(),
            "IMDB": form["IMDB"].get(),
            "Rotten Tomatoes": form["Rotten Tomatoes"].get(),
            "Personal Rating": form["Personal Rating"].get(),
            "Genre": form["Genre"].get().strip(),
            "Year": form["Year"].get().strip(),
            "status": form["status"].get(),
            "Runtime": form["Runtime"].get().strip(),
            "Director": form["Director"].get().strip(),
            "Favorite": form["Favorite"].get(),
            "Poster": form["Poster"].get(),
            "Tags": extras.normalize_tags(form["Tags"].get()),
            "Watched": extras.clean_date(form["Watched"].get()),
        }
        if form["Movie_type"].get() == "series" :

            movie["season"] =form["season"].get()

            movie["episode"] =form["episode"].get()
        else:

            movie["season"] = ""

            movie["episode"] = "" 

        # Keep the same look as data from OMDb: "120" becomes "120 min".
        if movie["Runtime"].isdigit():
            movie["Runtime"] += " min"

        # Ratings are stored like "8.0"; an empty personal rating is "0.0".
        try:
            movie["Personal Rating"] = f"{float(movie['Personal Rating']):.1f}"
        except ValueError:
            pass

        if movie["Personal Rating"] == "":
            movie["Personal Rating"] = "0.0"

        return(movie)


    def fill_form(self, form, movie) :

        # Old entries may lack some keys; fill them in so nothing crashes.
        defaults = dict.fromkeys(
            ("Title", "Movie_type", "Genre", "Year", "IMDB", "Rotten Tomatoes",
             "Personal Rating", "status", "Runtime", "Director", "season",
             "episode", "Poster", "Tags", "Watched"),
            ""
        )
        defaults["Favorite"] = False
        movie = {**defaults, **movie}

        form["Title"].insert(
            0,
            movie["Title"]
        )
        
        form["Movie_type"].set(movie["Movie_type"])


        form["Genre"].insert(
            0,
            movie["Genre"]
        )


        form["Year"].delete(0,tk.END)

        form["Year"].insert(
                0,
                movie["Year"]
            )


        form["IMDB"].delete(0,tk.END)

        form["IMDB"].insert(
                0,
                movie["IMDB"]
            )


        form["Rotten Tomatoes"].delete(0,tk.END)

        form["Rotten Tomatoes"].insert(
                0,
                movie["Rotten Tomatoes"]
            )


        form["Personal Rating"].delete(0,tk.END)

        form["Personal Rating"].insert(
                0,
                movie["Personal Rating"]
            )


        form["status"].set(movie["status"])


        form["Runtime"].delete(0,tk.END)

        form["Runtime"].insert(
                0,
                movie["Runtime"]
            )


        form["Director"].insert(
                0,
                movie["Director"]
            )

            
        form["season"].delete(0,tk.END)

        form["season"].insert(
                0,
                movie["season"]
            )

            
        form["episode"].delete(0,tk.END)

        form["episode"].insert(
                0,
                movie["episode"]
            
            )


        form["Tags"].insert(0, movie["Tags"])
        form["Watched"].insert(0, movie["Watched"])

        form["Favorite"].set(movie["Favorite"])

        form["Poster"].set(movie["Poster"])


    def setup_form_window(self, window, title):
        """Size, position and keys shared by the Add and Edit windows."""

        window.title(title)
        window.configure(bg=BG_color)

        width = min(1000, window.winfo_screenwidth() - 80)
        height = min(720, window.winfo_screenheight() - 120)

        x = max(0, self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2)
        y = max(0, self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2)

        window.geometry(f"{width}x{height}+{x}+{y}")
        window.minsize(min(860, width), min(540, height))
        window.transient(self.root)
        window.bind("<Escape>", lambda event: window.destroy())


    def create_form_header(self, window, title, subtitle):

        header = tk.Frame(window, bg=BG_color)
        header.pack(fill="x", padx=30, pady=(22, 14))

        tk.Label(
            header,
            text=title,
            font=font_title,
            bg=BG_color,
            fg=FG_color,
            anchor="w"
        ).pack(fill="x")

        tk.Label(
            header,
            text=subtitle,
            font=font_small,
            bg=BG_color,
            fg=MUTED_color,
            anchor="w"
        ).pack(fill="x", pady=(2, 0))


    def create_form_actions(self, window, on_save, save_text=None):
        """Bottom bar with an inline error message, Cancel and Save.

        Packed before the form, so it is always visible, even in a small window.
        Returns show_error(message), which writes into the bar.
        """

        if save_text is None:
            save_text = t("✓ Save")


        bar = tk.Frame(window, bg=BG_color)
        bar.pack(side="bottom", fill="x", padx=30, pady=(10, 20))

        tk.Frame(window, bg=BORDER_color, height=1).pack(
            side="bottom", fill="x", padx=30
        )

        error_label = tk.Label(
            bar,
            text="",
            font=font_small,
            bg=BG_color,
            fg="#F87171",
            anchor="w",
            justify="left",
            wraplength=520
        )
        error_label.pack(side="left", fill="x", expand=True)

        save_button = ColorButton(
            bar,
            text=save_text,
            command=on_save,
            font=font_button,
            bg=ACCENT_color,
            fg=FG_color,
            activebackground=ACCENT_HOVER,
            activeforeground=FG_color,
            padx=28,
            pady=10
        )
        save_button.pack(side="right")

        cancel_button = ColorButton(
            bar,
            text=t("Cancel"),
            command=window.destroy,
            font=font_button,
            bg=ICON_bg,
            fg=FG_color,
            activebackground=BORDER_color,
            activeforeground=FG_color,
            relief="solid",
            bd=1,
            padx=24,
            pady=10
        )
        cancel_button.pack(side="right", padx=(0, 10))

        # Cmd+S on macOS, Ctrl+S elsewhere
        shortcut = "<Command-s>" if sys.platform == "darwin" else "<Control-s>"
        window.bind(shortcut, lambda event: on_save())

        window.error_label = error_label

        def show_error(message):
            error_label.configure(text=message)

        return show_error


    def add_movie_window(self):

        # Only one Add window at a time: bring the open one forward instead.
        existing = getattr(self, "_add_window", None)

        if existing is not None and existing.winfo_exists():
            existing.lift()
            existing.focus_force()
            return

        add_window = tk.Toplevel(self.root, bg=BG_color)
        self._add_window = add_window

        self.setup_form_window(add_window, t("Add Movie"))

        self.create_form_header(
            add_window,
            t("🎬  Add Movie"),
            t("Type a title and press Fill from OMDb, or enter the details yourself.")
        )

        fetching = {"busy": False}

        def set_movie():

            show_error("")

            new_movie = self.get_movie_data(form)

            problem = self.check_movie_data(new_movie)

            if problem:
                # Stay open so nothing that was typed is lost.
                show_error(problem)
                return

            extras.stamp_watched(new_movie)
            self.movies.append(new_movie)
            self.save()
            self.refresh_view()

            add_window.destroy()

        show_error = self.create_form_actions(
            add_window, set_movie, t("✓ Add to collection")
        )

        form = self.create_movie_form(add_window)

        fill_button = ColorButton(
            form["_side"],
            text=t("🔍  Fill from OMDb"),
            command=lambda: fill(),
            font=font_button,
            bg=ACCENT_color,
            fg=FG_color,
            activebackground=ACCENT_HOVER,
            activeforeground=FG_color,
            pady=9
        )
        fill_button.pack(fill="x")

        tk.Label(
            form["_side"],
            text=t("Looks up the details and\ndownloads the poster."),
            font=font_small,
            bg=BG_color,
            fg=MUTED_color,
            justify="center"
        ).pack(pady=(8, 0))

        problems = {
            "NO_INTERNET": t("Please check your internet connection."),
            "TIMEOUT": t("The server didn't respond."),
            "TOO_MANY": t("Too many matches. Type more of the title."),
            "ERROR": t("Something went wrong."),
        }

        def finish_searching():
            fetching["busy"] = False
            if add_window.winfo_exists():
                fill_button.configure(text=t("🔍  Fill from OMDb"))

        def fill():
            """Search OMDb. One match fills the form; several open the chooser."""

            if fetching["busy"]:
                return

            movie_name = form["Title"].get().strip()

            if not movie_name:
                show_error(t("Type a title first, then press Fill from OMDb."))
                return

            show_error("")
            fetching["busy"] = True
            fill_button.configure(text="Searching...")

            def done(result, error):

                if not add_window.winfo_exists():
                    fetching["busy"] = False
                    return

                if error is not None:
                    finish_searching()
                    show_error("Something went wrong.")
                    return

                if isinstance(result, str):
                    finish_searching()
                    show_error(problems.get(result, problems["ERROR"]))
                    return

                if result is None:
                    finish_searching()
                    show_error(
                        t("No movie was found with that title. Please check the spelling and try again.")
                    )
                    return

                matches = result["results"]

                if len(matches) == 1:
                    choose(matches[0])          # only one match, nothing to ask
                else:
                    finish_searching()
                    self.show_search_results(add_window, movie_name, result, choose)

            self.run_in_background(lambda: search_movies(movie_name), done)

        def choose(match):
            """Load the match that was picked and fill the form with it."""

            fetching["busy"] = True
            fill_button.configure(text="Loading...")

            title = match.get("Title", "")
            year_match = re.search(r"\d{4}", str(match.get("Year", "")))
            year = year_match.group() if year_match else ""

            # Titles are unique in the library. If this one is taken, add the
            # year so both can be kept: "Alien" and "Alien (2023)".
            taken = {str(m.get("Title", "")).strip().lower() for m in self.movies}
            renamed = bool(year) and title.strip().lower() in taken
            shown_title = f"{title} ({year})" if renamed else title

            def work():
                data = fetch_movie_by_id(match.get("imdbID", ""))
                poster_path = ""
                if isinstance(data, dict):
                    poster_path = self.download_poster(
                        data.get("Poster", ""), shown_title,
                        unique=match.get("imdbID", "")
                    )
                return data, poster_path

            def done(result, error):

                finish_searching()

                if not add_window.winfo_exists():
                    return

                if error is not None:
                    show_error("Something went wrong.")
                    return

                data, poster_path = result

                if isinstance(data, str):
                    show_error(problems.get(data, problems["ERROR"]))
                    return

                if data is None:
                    show_error(t("Could not load the details of that movie."))
                    return

                self.apply_omdb_data(form, data, poster_path)

                if renamed:
                    form["Title"].delete(0, tk.END)
                    form["Title"].insert(0, shown_title)
                    show_error(
                        t("'{title}' is already in your collection, so the year was added to the title.", title=title)
                    )

            self.run_in_background(work, done)

        form["Title"].bind("<Return>", lambda event: fill())
        form["Title"].focus_set()


    def show_movie(self, movie):

        window = tk.Toplevel(self.root)
        window.title(movie.get("Title", t("Movie Details")))
        window.configure(bg=BG_color)
        window.resizable(False, False)

        window_width = 880
        window_height = 640
        window.update_idletasks()
        x = max(0, self.root.winfo_rootx() + (self.root.winfo_width() - window_width) // 2)
        y = max(0, self.root.winfo_rooty() + (self.root.winfo_height() - window_height) // 2)
        window.geometry(f"{window_width}x{window_height}+{x}+{y}")
        window.bind("<Escape>", lambda event: window.destroy())

        status_colors = {
            "Saw": "#22C55E",
            "Watching": ACCENT_color,
            "Later": star_yellow,
            "Dropped": "#F87171",
        }

        def clean(key, default="—"):
            value = str(movie.get(key, "")).strip()
            return default if value in ("", "N/A") else value

        outer = tk.Frame(window, bg=BG_color)
        outer.pack(fill="both", expand=True, padx=32, pady=(28, 22))

        body = tk.Frame(outer, bg=BG_color)
        body.pack(fill="both", expand=True)

        # ---------------- Poster (left) ----------------
        poster_width, poster_height = 270, 405

        poster_frame = tk.Frame(
            body, bg=BG_color, width=poster_width, height=poster_height
        )
        poster_frame.pack(side="left", anchor="n", padx=(0, 32))
        poster_frame.pack_propagate(False)

        poster_photo = self.load_poster(
            movie.get("Poster", ""), poster_width, poster_height
        )
        poster_shown = poster_photo is not None

        if poster_shown:
            poster_label = tk.Label(
                poster_frame, image=poster_photo, bg=BG_color
            )
            poster_label.image = poster_photo
            poster_label.pack()

        if not poster_shown:
            tk.Label(
                poster_frame,
                text="🎬",
                font=("Segoe UI", 64),
                bg=PLACEHOLDER_bg,
                fg=MUTED_color
            ).pack(fill="both", expand=True)

        # ---------------- Details (right) ----------------
        info = tk.Frame(body, bg=BG_color)
        info.pack(side="left", fill="both", expand=True)

        header = tk.Frame(info, bg=BG_color)
        header.pack(fill="x")

        favorite_text = "❤️" if movie.get("Favorite", False) else "♡"

        favorite_label = tk.Label(
            header,
            text=favorite_text,
            font=("Arial", 24),
            bg=BG_color,
            fg=FG_color,
            cursor="hand2"
        )
        favorite_label.pack(side="right", anchor="n")
        favorite_label.bind(
            "<Button-1>",
            lambda event: self.toggle_favorite(movie, favorite_label)
        )

        tk.Label(
            header,
            text=movie.get("Title", "-"),
            font=font_title,
            bg=BG_color,
            fg=FG_color,
            justify="left",
            anchor="w",
            wraplength=430
        ).pack(side="left", fill="x", expand=True)

        subtitle_parts = [
            clean("Year", ""),
            t(clean("Movie_type", "").capitalize()),
            clean("Runtime", "").replace(" min", " " + t("min")),
        ]
        subtitle = "  •  ".join(part for part in subtitle_parts if part)

        tk.Label(
            info,
            text=subtitle,
            font=font_normal,
            bg=BG_color,
            fg=MUTED_color,
            anchor="w"
        ).pack(fill="x", pady=(4, 14))

        # Genre chips and the status chip
        chips = tk.Frame(info, bg=BG_color)
        chips.pack(fill="x")

        for genre in [g.strip() for g in str(movie.get("Genre", "")).split(",") if g.strip()]:
            tk.Label(
                chips,
                text=t(genre),
                font=font_small,
                bg=BADGE_INACTIVE_bg,
                fg=ACCENT_HOVER,
                padx=10,
                pady=3
            ).pack(side="left", padx=(0, 6))

        status = clean("status")
        tk.Label(
            chips,
            text=t(status),
            font=font_small,
            bg=status_colors.get(status, ACCENT_color),
            fg="#0B0B12",
            padx=10,
            pady=3
        ).pack(side="right")

        tags = extras.split_tags(movie.get("Tags"))
        if tags:
            tk.Label(
                info, text="   ".join(f"🏷 {tag}" for tag in tags), font=font_small,
                bg=BG_color, fg=ACCENT_HOVER, anchor="w", justify="left", wraplength=480
            ).pack(fill="x", pady=(10, 0))

        # Rating tiles
        tiles = tk.Frame(info, bg=BG_color)
        tiles.pack(fill="x", pady=(22, 0))

        rotten = clean("Rotten Tomatoes")
        if rotten != "—" and not rotten.endswith("%"):
            rotten += "%"

        try:
            personal = float(movie.get("Personal Rating", 0) or 0)
        except ValueError:
            personal = 0.0

        if personal > 0:
            # each point is half a star: 7 points = 3 whole stars and a half
            points = max(0, min(10, int(personal + 0.5)))
            whole, half = divmod(points, 2)
            personal_value = f"{personal:.1f}"
            personal_caption = (
                "★" * whole + ("½" if half else "") + "☆" * (5 - whole - half)
            )
        else:
            personal_value = "—"
            personal_caption = t("Not rated yet")

        def rating_tile(parent, value, caption, value_color):
            tile = tk.Frame(
                parent, bg=CARD_color, highlightthickness=1,
                highlightbackground=BORDER_color
            )
            tile.pack(side="left", fill="both", expand=True, padx=(0, 10))
            tk.Label(
                tile, text=value, font=("Segoe UI", 20, "bold"),
                bg=CARD_color, fg=value_color
            ).pack(pady=(14, 0))
            tk.Label(
                tile, text=caption, font=font_small,
                bg=CARD_color, fg=MUTED_color
            ).pack(pady=(0, 14))

        rating_tile(tiles, clean("IMDB"), "IMDb", star_yellow)
        rating_tile(tiles, rotten, "🍅 Rotten Tomatoes", "#F87171")
        rating_tile(tiles, personal_value, personal_caption, ACCENT_HOVER)

        # Facts
        facts = tk.Frame(info, bg=BG_color)
        facts.pack(fill="x", pady=(24, 0))

        fact_rows = [(t("Director"), clean("Director"))]
        if str(movie.get("Watched", "")).strip():
            fact_rows.append((t("Watched on"), clean("Watched")))

        if movie.get("Movie_type", "").lower() == "series":
            fact_rows.append((t("Season"), clean("season")))
            fact_rows.append((t("Episode"), clean("episode")))

        for row_index, (name, value) in enumerate(fact_rows):
            tk.Label(
                facts, text=name, font=font_small, bg=BG_color,
                fg=MUTED_color, anchor="w", width=10
            ).grid(row=row_index, column=0, sticky="w", pady=3)
            tk.Label(
                facts, text=value, font=font_normal, bg=BG_color,
                fg=FG_color, anchor="w"
            ).grid(row=row_index, column=1, sticky="w", pady=3)

        # Watch on: each button opens that service's search page for the title.
        tk.Label(
            info, text=t("WATCH ON"), font=("Segoe UI", 9, "bold"),
            bg=BG_color, fg=ACCENT_HOVER, anchor="w"
        ).pack(fill="x", pady=(24, 8))

        watch_row = tk.Frame(info, bg=BG_color)
        watch_row.pack(fill="x")

        movie_title = movie.get("Title", "")

        for (service, url), (_name, _address, brand_color) in zip(
                watch_links(movie_title), WATCH_SERVICES):

            ColorButton(
                watch_row,
                text=f"▶  {service}",
                command=lambda address=url: webbrowser.open(address),
                font=font_button,
                bg=INPUT_color,
                fg=FG_color,
                activebackground=brand_color,
                activeforeground="white",
                relief="solid",
                bd=1,
                padx=18,
                pady=9
            ).pack(side="left", padx=(0, 10))

        # ---------------- Actions ----------------
        tk.Frame(outer, bg=BORDER_color, height=1).pack(fill="x", pady=(18, 0))

        actions_frame = tk.Frame(outer, bg=BG_color)
        actions_frame.pack(fill="x", pady=(16, 0))

        close_button = ColorButton(
            actions_frame,
            text=t("Close"),
            command=window.destroy,
            font=font_button,
            bg=ICON_bg,
            fg=FG_color,
            activebackground=BORDER_color,
            activeforeground=FG_color,
            relief="solid",
            width=button_width,
            pady=10
        )
        close_button.pack(side="right")

        def edit_and_close():
            window.destroy()
            self.edit_movie(movie)

        edit_button = ColorButton(
            actions_frame,
            text=t("Edit"),
            command=edit_and_close,
            font=font_button,
            bg=ACCENT_color,
            fg=FG_color,
            activebackground=ACCENT_HOVER,
            activeforeground=FG_color,
            width=button_width,
            pady=10
        )
        edit_button.pack(side="right", padx=(0, 10))

        def delete_and_close():
            self.delete_movie(movie)
            if movie not in self.movies:
                window.destroy()

        delete_button = ColorButton(
            actions_frame,
            text=t("Delete"),
            command=delete_and_close,
            font=font_button,
            bg=BG_color,
            fg="#F87171",
            activebackground="#2A1218",
            activeforeground="#F87171",
            relief="solid",
            width=button_width,
            pady=10
        )
        delete_button.configure(highlightbackground="#F87171", highlightcolor="#F87171")
        delete_button.pack(side="left")


    def toggle_favorite(self, movie, favorite_label):

        movie["Favorite"] = not movie.get("Favorite", False)

        favorite_text = "❤️" if movie["Favorite"] else "♡"

        favorite_label.config(
            text=favorite_text
        )

        for shown_movie in self.movies_show:
            if shown_movie is movie:
                break
            if shown_movie.get("Title") == movie.get("Title"):
                shown_movie["Favorite"] = movie["Favorite"]
                break

        self.save()

        self.refresh_view()


    def delete_movie(self, movie):

        confirm = messagebox.askyesno(
            t("Delete Movie"),
            t("Are you sure you want to delete\n'{title}'?", title=movie.get("Title", "-"))
        )

        if not confirm:
            return

        # Remove by identity: two entries can look equal, and we must only
        # remove the one that was chosen.
        for index, existing in enumerate(self.movies):
            if existing is movie:
                del self.movies[index]
                break

        self.movies_show = [m for m in self.movies_show if m is not movie]

        # Always save, even if the movie was hidden by a filter at the time.
        self.save()

        self.refresh_view()


    def edit_movie(self, movie):

        edit_window = tk.Toplevel(self.root, bg=BG_color)

        self.setup_form_window(edit_window, t("Edit Movie"))

        self.create_form_header(
            edit_window,
            t("✏️  Edit — {title}", title=movie.get("Title", t("Movie"))),
            t("Change anything you like, then press Save changes.")
        )

        def save_edit():

            show_error("")

            updated_movie = self.get_movie_data(edit_form)

            problem = self.check_movie_data(updated_movie, ignore=movie)

            if problem:
                show_error(problem)
                return

            poster_path = movie.get("Poster", "")

            extras.stamp_watched(updated_movie, movie.get("status"))
            movie.update(updated_movie)

            if poster_path:
                movie["Poster"] = poster_path

            self.save()

            self.refresh_view()

            edit_window.destroy()

        show_error = self.create_form_actions(
            edit_window, save_edit, t("✓ Save changes")
        )

        edit_form = self.create_movie_form(edit_window)

        self.fill_form(
            edit_form,
            movie
        )

        edit_form["Title"].focus_set()
        edit_form["Title"].icursor(tk.END)


    def statistics(self) :

        statistics_window = tk.Toplevel(self.root, bg=BG_color)

        statistics_window.title(t("Statistics"))

        statistics_window.geometry("420x680")
        statistics_window.configure(bg=BG_color)

        movie_cou = 0
        series_cou = 0
        other_cou = 0

        saw_cou = 0
        watch_cou = 0
        later_cou = 0
        dropped_cou = 0

        total_imdb = 0
        imdb_cou = 0
        avg_imdb = 0

        for movie in self.movies :
            
            if movie.get("Movie_type") == "movie" :
                movie_cou += 1 
            elif movie.get("Movie_type") == "series" :
                series_cou += 1 
            elif movie.get("Movie_type") == "Other" :
                other_cou += 1

            if movie.get("status") == "Saw" :
                saw_cou += 1
            elif movie.get("status") == "Watching" :
                watch_cou += 1
            elif movie.get("status") == "Later" :
                later_cou += 1
            elif movie.get("status") == "Dropped" :
                dropped_cou += 1

            try:
                total_imdb += float(movie.get("IMDB"))
                imdb_cou += 1
            except (ValueError, TypeError):
                pass

        try:
            avg_imdb = round(total_imdb / imdb_cou , 1)
        except ZeroDivisionError:
            avg_imdb = 0

        header_label = tk.Label(
            statistics_window,
            text=t("📊  Statistics"),
            font=font_title,
            bg=BG_color,
            fg=FG_color
        )
        header_label.pack(anchor="w", padx=25, pady=(20, 10))

        ColorButton(
            statistics_window, text=t("✨ Year in review"), command=self.year_in_review,
            font=font_button, bg=ACCENT_color, fg=FG_color,
            activebackground=ACCENT_HOVER, activeforeground=FG_color, pady=8
        ).pack(fill="x", padx=25, pady=(0, 12))

        # ---- Highlight card: total movies + average IMDb ----

        highlight_card = tk.Frame(statistics_window, bg=CARD_color)
        highlight_card.pack(fill="x", padx=25, pady=(0, 15))

        total_label = tk.Label(
            highlight_card,
            text=str(len(self.movies)),
            font=("Segoe UI", 28, "bold"),
            bg=CARD_color,
            fg=ACCENT_color
        )
        total_label.pack(side="left", expand=True, pady=20)

        total_caption = tk.Label(
            highlight_card,
            text=t("Total Titles"),
            font=font_small,
            bg=CARD_color,
            fg=MUTED_color
        )
        total_caption.place(relx=0.25, rely=0.78, anchor="center")

        avg_label = tk.Label(
            highlight_card,
            text=f"⭐ {avg_imdb}",
            font=("Segoe UI", 28, "bold"),
            bg=CARD_color,
            fg=star_yellow
        )
        avg_label.pack(side="left", expand=True, pady=20)

        avg_caption = tk.Label(
            highlight_card,
            text=t("Average IMDb"),
            font=font_small,
            bg=CARD_color,
            fg=MUTED_color
        )
        avg_caption.place(relx=0.75, rely=0.78, anchor="center")

        def build_section(title, rows):

            section_card = tk.Frame(statistics_window, bg=CARD_color)
            section_card.pack(fill="x", padx=25, pady=(0, 15))

            section_title = tk.Label(
                section_card,
                text=title,
                font=font_button,
                bg=CARD_color,
                fg=ACCENT_color
            )
            section_title.pack(anchor="w", padx=18, pady=(15, 8))

            for label_text, value in rows:

                row = tk.Frame(section_card, bg=CARD_color)
                row.pack(fill="x", padx=18, pady=4)

                name_label = tk.Label(
                    row,
                    text=label_text,
                    font=font_normal,
                    bg=CARD_color,
                    fg=FG_color,
                    anchor="w"
                )
                name_label.pack(side="left")

                value_label = tk.Label(
                    row,
                    text=str(value),
                    font=font_button,
                    bg=CARD_color,
                    fg=ACCENT_HOVER,
                    anchor="e"
                )
                value_label.pack(side="right")

            spacer = tk.Frame(section_card, bg=CARD_color, height=10)
            spacer.pack()

        build_section(
            t("BY TYPE"),
            [
                (t("🎬 Movies"), movie_cou),
                (t("📺 Series"), series_cou),
                (t("🗂 Other"), other_cou),
            ]
        )

        build_section(
            t("BY STATUS"),
            [
                (t("✅ Saw"), saw_cou),
                (t("▶ Watching"), watch_cou),
                (t("⏰ Later"), later_cou),
                (t("⏹ Dropped"), dropped_cou),
            ]
        )


    def year_in_review(self):
        import review_window  # imported here: review_window.py imports this file
        return review_window.open_review(self)


    def refresh_cards(self):

        canvas_width = self.canvas.winfo_width()
        card_spacing = 20

        columns = max(
            1,
            canvas_width // (card_width + card_spacing)
        )

        self.current_columns = columns

        for card in self.cards_frame.winfo_children():
            card.destroy()

        for index, movie in enumerate(self.movies_show):

            row = index // columns
            column = index % columns

            card = self.create_movie_card(
                self.cards_frame,
                movie
            )

            card.grid(
                row=row,
                column=column,
                padx=10,
                pady=10
            )

        self.update_stats()


    def search(self, event=None):
        self.current_columns = 0
        query = self.search_entry.get().strip().lower()

        if not query:
            self.movies_show = self.movies.copy()

        else:
            self.movies_show = [
                movie
                for movie in self.movies
                if query in movie["Title"].lower()
            ]

        self.current_columns = 0
        self.refresh_cards()


    def on_profile_action(self, value):
        """The profile menu in the top bar."""

        if value == "help":
            import help_window  # imported here: help_window.py imports this file
            help_window.show_help(self.root)

        elif value == "switch":
            if self.on_logout:
                self.on_logout()

        elif value == "password":
            import login  # imported here: login.py imports this file
            login.change_password_dialog(self.root, self.profile_name)

        elif value == "folder":
            self.open_data_folder()

        elif value == "language":
            # Switching language redraws everything: go back to the login screen in the new language.
            set_lang("en" if get_lang() == "fa" else "fa")
            if self.on_logout:
                self.on_logout()


    def open_data_folder(self):
        """Show this profile's storage folder in Explorer / Finder."""

        folder = self.data_folder or os.getcwd()

        try:
            if sys.platform == "win32":
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.run(["open", folder], check=False)
            else:
                subprocess.run(["xdg-open", folder], check=False)
        except OSError:
            messagebox.showinfo(t("Your data folder"), folder, parent=self.root)


    def schedule_view_update(self, event=None):
        """Re-run the search a moment after typing stops, not on every key."""

        if self._search_job is not None:
            self.root.after_cancel(self._search_job)

        self._search_job = self.root.after(150, self.update_movies_view)


    def refresh_view(self):
        """Re-apply search, filter and sort, and keep the scroll position."""

        top = self.canvas.yview()[0]

        self.update_movies_view()

        self.root.after(40, lambda: self.canvas.yview_moveto(top))


    def _update_filter_options(self):
        """Offer your own tags under the fixed filters."""
        fixed = [(v, text) for v, text in self.filter_box._choices if not v.startswith("tag:")]
        tags = [("tag:" + tag, f"🏷 {tag} ({count})") for tag, count in extras.all_tags(self.movies)]
        self.filter_box._choices = fixed + tags

        chosen = self.filter_box.get()
        if chosen.startswith("tag:"):
            same = [v for v, _text in tags if v.lower() == chosen.lower()]
            self.filter_box.set(same[0] if same else "All")     # the tag may be gone

    def update_movies_view(self, event=None):
        """Apply the search, filter and sort controls and redraw the cards."""

        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None

        query = self.search_entry.get().strip().lower()

        if query == self._search_placeholder.lower():
            query = ""

        movies_show = list(self.movies)

        if query:
            movies_show = [
                movie for movie in movies_show
                if query in str(movie.get("Title", "")).lower()
            ]

        self._update_filter_options()
        filter_value = self.filter_box.get()

        if filter_value.startswith("tag:"):
            movies_show = [m for m in movies_show if extras.has_tag(m, filter_value[4:])]

        elif filter_value in ("movie", "series"):
            movies_show = [
                movie for movie in movies_show
                if str(movie.get("Movie_type", "")).lower() == filter_value
            ]

        elif filter_value in ("Watching", "Dropped"):
            movies_show = [
                movie for movie in movies_show
                if movie.get("status") == filter_value
            ]

        sort_value = self.sort_box.get()

        def title_key(movie):
            return str(movie.get("Title", "")).lower()

        if sort_value == "(A-Z)":
            movies_show.sort(key=title_key)

        elif sort_value == "(Z-A)":
            movies_show.sort(key=title_key, reverse=True)

        elif sort_value == "IMDB":
            movies_show.sort(
                key=lambda movie: sort_number(movie.get("IMDB")),
                reverse=True
            )

        elif sort_value == "Year":
            movies_show.sort(
                key=lambda movie: sort_number(movie.get("Year")),
                reverse=True
            )

        elif sort_value == "Runtime":
            movies_show.sort(
                key=lambda movie: sort_number(movie.get("Runtime")),
                reverse=True
            )

        self.movies_show = movies_show

        self.current_columns = 0

        self.refresh_cards()


    def load_poster(self, stored_path, width, height):
        """A rounded poster image cropped to fill width x height, or None.

        Decoded posters are cached, so redrawing the grid (search, sort,
        resize) does not read and resize the image files again.
        """

        path = resolve_poster(stored_path)

        if not path:
            return None

        try:
            modified = os.path.getmtime(path)
        except OSError:
            return None

        key = (path, modified, width, height)

        photo = self._poster_cache.get(key)

        if photo is not None:
            return photo

        try:
            with Image.open(path) as source:
                # Crop (instead of stretching) to fill the box, keeping the top
                # of the poster, where faces and titles usually are.
                image = ImageOps.fit(
                    source.convert("RGB"),
                    (width, height),
                    Image.Resampling.LANCZOS,
                    centering=(0.5, 0.2)
                )

            image = self.round_image(image, radius=CARD_RADIUS)
            photo = ImageTk.PhotoImage(image)

        except Exception as e:
            print("Poster Error:", e)
            return None

        if len(self._poster_cache) > 200:
            self._poster_cache.clear()

        self._poster_cache[key] = photo

        return photo


    def show_search_results(self, parent, name, first_page, on_pick):
        """A window listing every match with its poster, to pick the right one.

        `first_page` is what search_movies() returned. `on_pick(match)` is called
        with the chosen entry (Title, Year, Type, imdbID, Poster).
        """

        # only one chooser at a time
        old = getattr(self, "_results_window", None)
        if old is not None and old.winfo_exists():
            old.destroy()

        window = tk.Toplevel(self.root, bg=BG_color)
        self._results_window = window

        window.title(t("Choose the right one"))
        window.transient(parent)

        width = min(560, window.winfo_screenwidth() - 80)
        height = min(700, window.winfo_screenheight() - 120)
        x = max(0, parent.winfo_rootx() + (parent.winfo_width() - width) // 2)
        y = max(0, parent.winfo_rooty() + (parent.winfo_height() - height) // 3)
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.minsize(440, 420)
        window.bind("<Escape>", lambda event: window.destroy())

        state = {"page": 1, "total": first_page["total"], "count": 0, "loading": False}
        taken = {str(m.get("Title", "")).strip().lower() for m in self.movies}

        thumb_width, thumb_height = 62, 92

        # ---------------- header ----------------
        header = tk.Frame(window, bg=BG_color)
        header.pack(side="top", fill="x", padx=24, pady=(20, 8))

        tk.Label(
            header, text=t("Which one?"), font=font_title,
            bg=BG_color, fg=FG_color, anchor="w"
        ).pack(fill="x")

        summary = tk.Label(
            header, text="", font=font_small, bg=BG_color,
            fg=MUTED_color, anchor="w", justify="left", wraplength=width - 60
        )
        summary.pack(fill="x", pady=(2, 0))

        # ---------------- footer (packed before the list so it stays visible) ----------------
        footer = tk.Frame(window, bg=BG_color)
        footer.pack(side="bottom", fill="x", padx=24, pady=(10, 18))

        tk.Frame(window, bg=BORDER_color, height=1).pack(side="bottom", fill="x", padx=24)

        cancel_button = ColorButton(
            footer, text=t("Cancel"), command=window.destroy, font=font_button,
            bg=ICON_bg, fg=FG_color, activebackground=BORDER_color,
            activeforeground=FG_color, relief="solid", bd=1, padx=24, pady=9
        )
        cancel_button.pack(side="right")

        more_button = ColorButton(
            footer, text=t("Show more results"), command=lambda: load_more(),
            font=font_button, bg=INPUT_color, fg=FG_color,
            activebackground=BORDER_color, activeforeground=FG_color,
            relief="solid", bd=1, padx=20, pady=9
        )

        # ---------------- the list ----------------
        body = tk.Frame(window, bg=BG_color)
        body.pack(side="top", fill="both", expand=True, padx=(24, 12), pady=(6, 0))

        canvas = tk.Canvas(body, bg=BG_color, highlightthickness=0, height=200)
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        rows = tk.Frame(canvas, bg=BG_color)
        rows_window = canvas.create_window((0, 0), window=rows, anchor="nw")
        rows.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfig(rows_window, width=event.width))

        window.bind(
            "<MouseWheel>",
            lambda event: (scroll_canvas(canvas, wheel_pixels(event)), "break")[1]
        )

        def pick(match):
            window.destroy()
            on_pick(match)

        def load_thumbnail(url, label):
            if not url or url == "N/A":
                return

            def work():
                response = requests.get(url, timeout=8)
                response.raise_for_status()
                with Image.open(io.BytesIO(response.content)) as source:
                    return ImageOps.fit(
                        source.convert("RGB"), (thumb_width, thumb_height),
                        Image.Resampling.LANCZOS
                    )

            def done(picture, error):
                if error is not None or picture is None or not label.winfo_exists():
                    return   # keep the clapperboard placeholder
                photo = ImageTk.PhotoImage(self.round_image(picture, radius=8))
                label.configure(image=photo, text="", bg=BG_color)
                label.image = photo

            self.run_in_background(work, done)

        def add_row(match):
            row = tk.Frame(
                rows, bg=CARD_color, highlightthickness=1,
                highlightbackground=BORDER_color, cursor="hand2"
            )
            row.pack(fill="x", pady=(0, 10), padx=(0, 6))

            box = tk.Frame(row, bg=PLACEHOLDER_bg, width=thumb_width, height=thumb_height)
            box.pack(side="left", padx=(12, 14), pady=12)
            box.pack_propagate(False)

            picture = tk.Label(
                box, text="🎬", font=("Segoe UI", 18), bg=PLACEHOLDER_bg, fg=MUTED_color
            )
            picture.pack(fill="both", expand=True)

            texts = tk.Frame(row, bg=CARD_color)
            texts.pack(side="left", fill="x", expand=True, pady=12)

            title = match.get("Title", "")
            kind = t(str(match.get("Type", "")).capitalize())
            details = "  •  ".join(part for part in (str(match.get("Year", "")), kind) if part)

            tk.Label(
                texts, text=title, font=("Segoe UI", 12, "bold"), bg=CARD_color,
                fg=FG_color, anchor="w", justify="left", wraplength=width - 270
            ).pack(fill="x")

            tk.Label(
                texts, text=details, font=font_small, bg=CARD_color,
                fg=MUTED_color, anchor="w"
            ).pack(fill="x", pady=(2, 0))

            if title.strip().lower() in taken:
                tk.Label(
                    texts, text=t("Already in your collection (the year will be added)"),
                    font=font_small, bg=CARD_color, fg=star_yellow, anchor="w",
                    justify="left", wraplength=width - 270
                ).pack(fill="x", pady=(4, 0))

            choose_button = ColorButton(
                row, text=t("Choose"), command=lambda: pick(match), font=font_button,
                bg=ACCENT_color, fg=FG_color, activebackground=ACCENT_HOVER,
                activeforeground=FG_color, padx=16, pady=8
            )
            choose_button.pack(side="right", padx=14)

            for widget in (row, box, picture, texts):
                widget.bind("<Button-1>", lambda event, m=match: pick(m))

            state["count"] += 1
            load_thumbnail(match.get("Poster"), picture)

        def update_footer():
            summary.configure(
                text=t("{total} matches for “{name}”. Showing {count}, the best-known first.", total=state["total"], name=name, count=state["count"])
            )
            if state["count"] < state["total"]:
                more_button.pack(side="left")
            else:
                more_button.pack_forget()

        def load_more():
            if state["loading"]:
                return

            state["loading"] = True
            more_button.configure(text="Loading...")

            def done(result, error):
                state["loading"] = False

                if not window.winfo_exists():
                    return

                more_button.configure(text=t("Show more results"))

                if error is not None or not isinstance(result, dict):
                    summary.configure(text=t("Could not load more. Please try again."))
                    return

                state["page"] += 1
                state["total"] = result["total"]

                for match in result["results"]:
                    add_row(match)

                update_footer()

            self.run_in_background(
                lambda: search_movies(name, state["page"] + 1), done
            )

        for match in first_page["results"]:
            add_row(match)

        update_footer()
        window.focus_set()

        return window


    def run_in_background(self, work, done):
        """Run work() in a thread, then call done(result, error) on the Tk thread."""

        outcome = {"result": None, "error": None}

        def target():
            try:
                outcome["result"] = work()
            except Exception as error:
                outcome["error"] = error

        thread = threading.Thread(target=target, daemon=True)
        thread.start()

        def check():
            if thread.is_alive():
                self.root.after(50, check)
            else:
                done(outcome["result"], outcome["error"])

        self.root.after(50, check)


    def apply_omdb_data(self, form, data, poster_path):
        """Copy a movie looked up on OMDb into the Add Movie form."""

        form["Poster"].set(poster_path)

        form["Title"].delete(0, tk.END)
        form["Title"].insert(0, data.get("Title", ""))

        kind = data.get("Type", "movie")
        form["Movie_type"].set(kind if kind in ("movie", "series") else "Other")

        form["Genre"].delete(0, tk.END)
        form["Genre"].insert(0, data.get("Genre", ""))

        # Series come back as "2015-2019"; keep the first year.
        year = re.search(r"\d{4}", str(data.get("Year", "")))
        form["Year"].delete(0, tk.END)
        form["Year"].insert(0, year.group() if year else "")

        imdb = data.get("imdbRating", "")
        form["IMDB"].delete(0, tk.END)
        form["IMDB"].insert(0, "" if imdb == "N/A" else imdb)

        tomato = ""

        for rating in data.get("Ratings") or []:
            if rating.get("Source") == "Rotten Tomatoes":
                tomato = rating.get("Value", "")
                break

        form["Rotten Tomatoes"].delete(0, tk.END)
        form["Rotten Tomatoes"].insert(0, tomato.replace("%", ""))

        form["Runtime"].delete(0, tk.END)
        form["Runtime"].insert(0, data.get("Runtime", ""))

        form["Director"].delete(0, tk.END)
        form["Director"].insert(0, data.get("Director", ""))


    def download_poster(self, poster_url, title, unique=""):
        """Download a poster into posters/ and return its stored path, or "".

        The returned path always uses "posters\\Name.jpg", the same form as the
        entries already in movies.json. `unique` (an IMDb id) is added to the
        file name, so two different movies with the same title never share a poster.
        """

        if not poster_url or poster_url == "N/A":
            return ""

        safe_title = "".join(
            c for c in title
            if c.isalnum() or c in (" ", "_", "-")
        ).strip() or "poster"

        unique = "".join(c for c in str(unique) if c.isalnum())
        file_name = f"{safe_title} {unique}.jpg" if unique else f"{safe_title}.jpg"
        file_path = os.path.join("posters", file_name)
        stored_path = "posters\\" + file_name

        if os.path.exists(file_path):
            return stored_path

        temp_path = file_path + ".part"

        try:
            os.makedirs("posters", exist_ok=True)

            response = requests.get(
                poster_url,
                timeout=10
            )

            response.raise_for_status()

            # Write to a temporary name first, so an interrupted download never
            # leaves a broken file that would be treated as a finished poster.
            with open(temp_path, "wb") as file:
                file.write(response.content)

            os.replace(temp_path, file_path)

            return stored_path

        except (requests.exceptions.RequestException, OSError) as e:

            print("Poster Download Error:", e)

            try:
                os.remove(temp_path)
            except OSError:
                pass

            return ""


    def add_button_hover(self, button, normal_color, hover_color):

        button.bind(
            "<Enter>",
            lambda event: button.configure(
                bg=hover_color
            )
        )

        button.bind(
            "<Leave>",
            lambda event: button.configure(
                bg=normal_color
            )
        )


    def add_entry_focus(self, entry):

        entry.bind(
            "<FocusIn>",
            lambda event: entry.configure(
                highlightthickness=1,
                highlightbackground=ACCENT_color,
                highlightcolor=ACCENT_color
            )
        )

        entry.bind(
            "<FocusOut>",
            lambda event: entry.configure(
                highlightthickness=0
            )
        )