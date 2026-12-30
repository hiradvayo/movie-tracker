"""The PC app's welcome tour and Help window, in English and Persian.

Both can show either language at any time, whatever language the app is set to.
"""
import os
import tkinter as tk

import gui
import profiles
from i18n import get_lang

SEEN_FILE = "tour_seen.txt"          # in the app's data folder

WORDS = {
    "en": {"help": "Help — Movie Tracker", "tour": "Welcome", "back": "Back", "next": "Next", "skip": "Skip",
           "start": "Start", "close": "Close", "again": "Show the welcome tour"},
    "fa": {"help": "راهنمای Movie Tracker", "tour": "خوش آمدید", "back": "بازگشت", "next": "بعدی", "skip": "رد کردن",
           "start": "شروع", "close": "بستن", "again": "دیدن معرفی برنامه"},
}

TOUR = {
    "en": [
        ("🎬", "Welcome to Movie Tracker", "Keep every movie and series you have watched, or want to watch, in one place."),
        ("➕", "Add a movie", "Press + Add Movie, type the name and press Fill from OMDb. The poster and details are filled in for you."),
        ("🏷", "Keep it organised", "Mark it Saw, Watching, Later or Dropped, rate it with half stars, and add tags such as Weekend to make your own lists."),
        ("🔍", "Find something fast", "Search by name, use Filter (your tags are there too) and Sort."),
        ("✨", "Look back", "Stats has your Year in review. The menu with your name has Help, the language and your data folder."),
    ],
    "fa": [
        ("🎬", "به Movie Tracker خوش آمدید", "همه‌ی فیلم‌ها و سریال‌هایی که دیده‌اید یا می‌خواهید ببینید، یک‌جا."),
        ("➕", "افزودن فیلم", "«+ افزودن فیلم» را بزنید، نام را بنویسید و «پر کردن از OMDb» را بزنید. پوستر و مشخصات خودکار پر می‌شوند."),
        ("🏷", "مرتب نگه دارید", "وضعیتش را «دیده‌شده»، «در حال تماشا»، «بعداً» یا «رها شده» بگذارید، با نیم‌ستاره امتیاز بدهید و با برچسب‌ها فهرست‌های خودتان را بسازید."),
        ("🔍", "زود پیدا کنید", "با نام جستجو کنید و از «فیلتر» (برچسب‌هایتان هم آنجاست) و «مرتب‌سازی» استفاده کنید."),
        ("✨", "نگاهی به گذشته", "«مرور سال» در بخش آمار است. راهنما، زبان و پوشه‌ی داده‌ها در منوی نام شما هستند."),
    ],
}

GUIDE = {
    "en": [
        ("Profiles and accounts",
         "Each profile has its own movies, protected by a password. If you sign in with an email account instead, your movies are the same on your phone and every computer you sign in on."),
        ("Adding a movie",
         "Press + Add Movie, type a title and press Fill from OMDb. When many movies share the name you get a list with posters; pick the right one. You can also type everything yourself and choose your own picture."),
        ("Status, rating and tags",
         "Status is Saw, Watching, Later or Dropped. Click the stars to rate, in half steps. Tags are your own lists: type Weekend, Family and the movie is in both. Watched on is filled with today's date when you mark something Saw; you can change it."),
        ("Finding movies",
         "Type in the search box. Filter shows movies, series, what you are watching, what you dropped, or one of your tags. Sort orders by name, IMDb, year or runtime."),
        ("A movie's page",
         "Click a poster to open it. The heart marks a favorite. Watch on opens a search on Namava or Filimo. Edit changes it and Delete removes it."),
        ("Statistics and Year in review",
         "Stats shows totals and averages. Year in review shows one year: how much you watched, your top rated, favorite genres and each month. Save as web page keeps a copy you can open anywhere."),
        ("Your data",
         "The menu with your name has Change password, Open my data folder and the language. Copy that folder somewhere safe now and then as a backup."),
    ],
    "fa": [
        ("پروفایل‌ها و حساب‌ها",
         "هر پروفایل فیلم‌های خودش را دارد و با رمز محافظت می‌شود. اگر با حساب ایمیلی وارد شوید، فیلم‌هایتان روی گوشی و هر کامپیوتری که وارد شوید یکسان است."),
        ("افزودن فیلم",
         "«+ افزودن فیلم» را بزنید، نام را بنویسید و «پر کردن از OMDb» را بزنید. اگر چند فیلم نام یکسان داشته باشند، فهرستی با پوستر می‌بینید؛ فیلم درست را انتخاب کنید. می‌توانید همه‌چیز را دستی هم بنویسید و عکس خودتان را انتخاب کنید."),
        ("وضعیت، امتیاز و برچسب",
         "وضعیت یکی از «دیده‌شده»، «در حال تماشا»، «بعداً» یا «رها شده» است. برای امتیاز روی ستاره‌ها بزنید (با نیم‌ستاره). برچسب‌ها فهرست‌های خودتان هستند: بنویسید «آخر هفته، خانوادگی» تا فیلم در هر دو باشد. با علامت‌زدن «دیده‌شده»، تاریخ امروز ثبت می‌شود و می‌توانید تغییرش دهید."),
        ("پیدا کردن فیلم",
         "در کادر جستجو بنویسید. «فیلتر» فیلم‌ها، سریال‌ها، در حال تماشاها، رها شده‌ها یا یکی از برچسب‌هایتان را نشان می‌دهد. «مرتب‌سازی» بر اساس نام، IMDb، سال یا مدت است."),
        ("صفحه‌ی فیلم",
         "با زدن روی پوستر، فیلم باز می‌شود. قلب آن را به علاقه‌مندی‌ها اضافه می‌کند. «تماشا در» جستجوی آن را در نماوا یا فیلیمو باز می‌کند. «ویرایش» تغییرش می‌دهد و «حذف» پاکش می‌کند."),
        ("آمار و مرور سال",
         "بخش آمار جمع‌ها و میانگین‌ها را نشان می‌دهد. «مرور سال» یک سال را نشان می‌دهد: چقدر دیده‌اید، بالاترین امتیازها، ژانرهای محبوب و هر ماه. «ذخیره به صورت صفحه‌ی وب» نسخه‌ای می‌سازد که همه‌جا باز می‌شود."),
        ("داده‌های شما",
         "منوی نام شما «تغییر رمز»، «باز کردن پوشه‌ی داده‌ها» و زبان را دارد. گاهی از آن پوشه یک نسخه‌ی پشتیبان بردارید."),
    ],
}


def _seen_path():
    return os.path.join(profiles.data_root(), SEEN_FILE)


def tour_seen():
    return os.path.exists(_seen_path())


def _mark_seen():
    try:
        os.makedirs(profiles.data_root(), exist_ok=True)
        with open(_seen_path(), "w", encoding="utf-8") as file:
            file.write("1")
    except OSError:
        pass          # it will simply be shown again next time


def _button(parent, text, command, main=False):
    return gui.ColorButton(
        parent, text=text, command=command, font=gui.font_button,
        bg=gui.ACCENT_color if main else gui.INPUT_color, fg=gui.FG_color,
        activebackground=gui.ACCENT_HOVER if main else gui.BORDER_color, activeforeground=gui.FG_color,
        padx=18, pady=8)


def _language_row(parent, current, choose):
    row = tk.Frame(parent, bg=gui.BG_color)
    for code, name in (("en", "English"), ("fa", "فارسی")):
        _button(row, name, lambda c=code: choose(c), main=code == current).pack(side="left", padx=3)
    return row


def _window(parent, width, height):
    window = tk.Toplevel(parent, bg=gui.BG_color)
    window.rtl_skip = True      # these windows follow their own language buttons
    window.geometry(f"{width}x{height}")
    window.resizable(False, False)
    window.bind("<Escape>", lambda event: window.destroy())
    try:
        window.transient(parent.winfo_toplevel())
    except tk.TclError:
        pass
    window.lift()
    return window


def show_tour(parent):
    """Five short cards. Closing it in any way counts as seen."""
    window = _window(parent, 500, 420)
    state = {"language": get_lang(), "step": 0}

    def draw():
        language, step = state["language"], state["step"]
        words, steps = WORDS[language], TOUR[language]
        icon, title, text = steps[step]
        last = step == len(steps) - 1
        rtl = language == "fa"

        for child in window.winfo_children():
            child.destroy()
        window.title(words["tour"])

        _language_row(window, language, choose).pack(pady=(16, 0))
        tk.Label(window, text=icon, font=("Segoe UI", 48), bg=gui.BG_color, fg=gui.FG_color).pack(pady=(14, 4))
        tk.Label(window, text=title, font=("Segoe UI", 17, "bold"), bg=gui.BG_color, fg=gui.FG_color,
                 wraplength=440).pack()
        tk.Label(window, text=text, font=("Segoe UI", 12), bg=gui.BG_color, fg=gui.MUTED_color,
                 wraplength=420, justify="center").pack(pady=(12, 0), padx=30)

        buttons = tk.Frame(window, bg=gui.BG_color)
        buttons.pack(side="bottom", fill="x", padx=24, pady=18)
        forward = window.destroy if last else lambda: go(1)
        backward = window.destroy if step == 0 else lambda: go(-1)
        _button(buttons, words["start" if last else "next"], forward, main=True).pack(side="left" if rtl else "right")
        _button(buttons, words["skip" if step == 0 else "back"], backward).pack(side="right" if rtl else "left")

        dots = "  ".join("●" if i == step else "○" for i in range(len(steps)))
        tk.Label(window, text=dots, bg=gui.BG_color, fg=gui.ACCENT_color).pack(side="bottom")

    def go(amount):
        state["step"] += amount
        draw()

    def choose(language):
        state["language"] = language
        draw()

    draw()
    window.bind("<Destroy>", lambda event: _mark_seen() if event.widget is window else None)
    return window


def maybe_show_tour(parent):
    """The tour, the first time the app is opened on this computer."""
    if not tour_seen():
        return show_tour(parent)
    return None


def show_help(parent):
    window = _window(parent, 580, 680)
    state = {"language": get_lang()}

    top = tk.Frame(window, bg=gui.BG_color)
    top.pack(fill="x", padx=20, pady=(14, 6))
    bottom = tk.Frame(window, bg=gui.BG_color)
    bottom.pack(side="bottom", fill="x", padx=20, pady=14)

    canvas = tk.Canvas(window, bg=gui.BG_color, highlightthickness=0)
    canvas.pack(fill="both", expand=True, padx=(20, 6))
    body = tk.Frame(canvas, bg=gui.BG_color)
    item = canvas.create_window(0, 0, window=body, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(item, width=event.width - 14))
    body.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))

    def wheel(event):
        gui.scroll_canvas(canvas, gui.wheel_pixels(event))
        return "break"

    window.bind("<MouseWheel>", wheel)

    def draw():
        language = state["language"]
        rtl = language == "fa"
        words = WORDS[language]
        window.title(words["help"])
        for frame in (top, body, bottom):
            for child in frame.winfo_children():
                child.destroy()

        _language_row(top, language, choose).pack(side="right" if rtl else "left")

        for heading, text in GUIDE[language]:
            anchor = "e" if rtl else "w"
            tk.Label(body, text=heading, font=("Segoe UI", 13, "bold"), bg=gui.BG_color, fg=gui.ACCENT_HOVER,
                     anchor=anchor).pack(fill="x", pady=(14, 4))
            tk.Label(body, text=text, font=("Segoe UI", 11), bg=gui.BG_color, fg=gui.FG_color, anchor=anchor,
                     justify="right" if rtl else "left", wraplength=500).pack(fill="x")

        _button(bottom, words["close"], window.destroy).pack(side="left" if rtl else "right")
        _button(bottom, words["again"], lambda: show_tour(window), main=True).pack(side="right" if rtl else "left")
        canvas.yview_moveto(0)

    def choose(language):
        state["language"] = language
        draw()

    draw()
    return window
