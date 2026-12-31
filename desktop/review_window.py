"""The PC app's "Year in review" window.

"Save as web page" writes a small self-contained page: it opens in any browser on any
computer and shows Persian correctly, which a picture drawn here could not do without
extra packages. (The phone app saves a real picture.)
"""
import html
import tkinter as tk
from tkinter import filedialog, messagebox

import extras
import gui
from i18n import t, get_lang

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def figures(data):
    average = "—" if data["average"] is None else f"{data['average']:.1f}"
    return [(data["films"], t("Movies")), (data["series"], t("Series")),
            (data["hours"], t("Hours of movies")), (average, t("Your average rating"))]


def web_page(year, data):
    """The saved review, as HTML. Everything typed by the user is escaped."""
    e = lambda value: html.escape(str(value))
    rtl = get_lang() == "fa"
    most = max(data["months"] + [1])

    cards = "".join(f"<div class=c><b>{e(v)}</b><span>{e(label)}</span></div>" for v, label in figures(data))
    top = "".join(f"<li><bdi>{e(m.get('Title', ''))}</bdi><b>★ {float(m['Personal Rating']):.1f}</b></li>"
                  for m in data["top"])
    genres = "".join(f"<li><bdi>{e(t(name))}</bdi><b>{count}</b></li>" for name, count in data["genres"])
    months = "".join(
        f"<div class=m><span>{e(t(name))}</span><i><u style='width:{round(count / most * 100)}%'></u></i><b>{count}</b></div>"
        for name, count in zip(MONTHS, data["months"]))

    parts = [f"<h1>{e(t('My {year} in movies', year=year))}</h1>",
             f"<p class=big>{data['total']}</p><p>{e(t('titles watched in {year}', year=year))}</p>",
             f"<div class=grid>{cards}</div>"]
    if top:
        parts.append(f"<h2>{e(t('YOUR TOP RATED'))}</h2><ul>{top}</ul>")
    if genres:
        parts.append(f"<h2>{e(t('FAVOURITE GENRES'))}</h2><ul>{genres}</ul>")
    parts.append(f"<h2>{e(t('MONTH BY MONTH'))}</h2>{months}")

    return f"""<!DOCTYPE html>
<html lang="{'fa' if rtl else 'en'}">
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t('My {year} in movies', year=year))}</title>
<style>
{'*{{unicode-bidi:plaintext}}' if rtl else ''}
body{{margin:0 auto;max-width:520px;padding:32px 24px;background:#0b0b12;color:#f5f3ff;font:16px system-ui,Tahoma,sans-serif;text-align:center}}
h2{{font-size:13px;color:#a78bfa;text-align:start;margin:28px 0 8px}}
.big{{font-size:96px;font-weight:800;color:#a78bfa;margin:0;line-height:1.1}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
.c{{background:#151522;border:1px solid #302b48;border-radius:14px;padding:14px}}
.c b{{display:block;font-size:28px}}.c span{{color:#a8a5b8;font-size:13px}}
ul{{list-style:none;padding:0;margin:0}}
li{{display:flex;justify-content:space-between;gap:12px;background:#151522;border-radius:10px;padding:10px 14px;margin-bottom:6px}}
.m{{display:grid;grid-template-columns:90px 1fr 28px;gap:10px;align-items:center;text-align:start;font-size:14px;margin-bottom:6px}}
.m i{{height:8px;background:#202035;border-radius:9px;overflow:hidden}}.m u{{display:block;height:100%;background:#8b5cf6}}
</style>
{''.join(parts)}
</html>
"""


def open_review(app):
    """Show the window for the person's movies (app is the MovieTrackerGUI)."""
    window = tk.Toplevel(app.root, bg=gui.BG_color)
    window.title(t("Year in review"))
    window.geometry("520x720")
    window.bind("<Escape>", lambda event: window.destroy())
    side, other, anchor = "left", "right", "w"      # rtl.py mirrors these for Persian

    def label(parent, text, font=None, fg=None, bg=None, **options):
        return tk.Label(parent, text=text, font=font or gui.font_normal,
                        fg=fg or gui.FG_color, bg=bg or gui.BG_color, **options)

    years = extras.review_years(app.movies)
    if not years:
        label(window, t("Nothing to review yet."), font=gui.font_title, wraplength=440).pack(pady=(120, 12))
        label(window, t("Mark a movie as Saw and it gets today's date. You can change the date on the edit screen."),
              fg=gui.MUTED_color, wraplength=420, justify="center").pack(padx=30)
        return window

    header = tk.Frame(window, bg=gui.BG_color)
    header.pack(fill="x", padx=24, pady=(18, 8))
    holder = {"year": years[0]}

    footer = tk.Frame(window, bg=gui.BG_color)
    footer.pack(side="bottom", fill="x", padx=24, pady=14)

    canvas = tk.Canvas(window, bg=gui.BG_color, highlightthickness=0)
    canvas.pack(fill="both", expand=True, padx=(24, 8))
    body = tk.Frame(canvas, bg=gui.BG_color)
    item = canvas.create_window(0, 0, window=body, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(item, width=event.width - 16))
    body.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))

    def wheel(event):
        gui.scroll_canvas(canvas, gui.wheel_pixels(event))
        return "break"

    window.bind("<MouseWheel>", wheel)

    def heading(text):
        label(body, text, font=("Segoe UI", 10, "bold"), fg=gui.ACCENT_HOVER, anchor=anchor).pack(fill="x", pady=(20, 6))

    def line(name, value):
        row = tk.Frame(body, bg=gui.CARD_color)
        row.pack(fill="x", pady=2)
        label(row, name, bg=gui.CARD_color, anchor=anchor, wraplength=340).pack(side=side, padx=12, pady=8)
        label(row, value, font=gui.font_button, fg=gui.ACCENT_HOVER, bg=gui.CARD_color).pack(side=other, padx=12)

    def draw(year):
        holder["year"] = year
        data = extras.review(app.movies, year)
        for child in body.winfo_children():
            child.destroy()

        label(body, str(data["total"]), font=("Segoe UI", 56, "bold"), fg=gui.ACCENT_color).pack(pady=(4, 0))
        label(body, t("titles watched in {year}", year=year), fg=gui.MUTED_color).pack()

        grid = tk.Frame(body, bg=gui.BG_color)
        grid.pack(fill="x", pady=(14, 0))
        grid.columnconfigure((0, 1), weight=1, uniform="tiles")
        for index, (value, name) in enumerate(figures(data)):
            tile = tk.Frame(grid, bg=gui.CARD_color)
            tile.grid(row=index // 2, column=index % 2, sticky="ew", padx=3, pady=3)
            label(tile, str(value), font=("Segoe UI", 20, "bold"), bg=gui.CARD_color).pack(pady=(10, 0))
            label(tile, name, font=gui.font_small, fg=gui.MUTED_color, bg=gui.CARD_color).pack(pady=(0, 10))

        if data["top"]:
            heading(t("YOUR TOP RATED"))
            for movie in data["top"]:
                line(movie.get("Title", ""), f"★ {float(movie['Personal Rating']):.1f}")
        if data["genres"]:
            heading(t("FAVOURITE GENRES"))
            for name, count in data["genres"]:
                line(t(name), str(count))

        heading(t("MONTH BY MONTH"))
        most = max(data["months"] + [1])
        for name, count in zip(MONTHS, data["months"]):
            row = tk.Frame(body, bg=gui.BG_color)
            row.pack(fill="x", pady=2)
            label(row, t(name), font=gui.font_small, width=11, anchor=anchor).pack(side=side)
            label(row, str(count), font=gui.font_small, width=3).pack(side=other)
            track = tk.Frame(row, bg=gui.INPUT_color, height=8)
            track.pack(side=side, fill="x", expand=True, padx=8)
            if count:
                tk.Frame(track, bg=gui.ACCENT_color).place(relx=0, y=0, anchor="nw", relheight=1, relwidth=count / most)

        canvas.yview_moveto(0)

    def save():
        year = holder["year"]
        path = filedialog.asksaveasfilename(
            parent=window, defaultextension=".html", initialfile=f"movie-tracker-{year}.html",
            filetypes=[(t("Web page"), "*.html")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(web_page(year, extras.review(app.movies, year)))
        except OSError as error:
            messagebox.showerror(t("Year in review"), str(error), parent=window)

    year_box = gui.DropdownButton(header, t("Year"), [(y, y) for y in years], command=draw)
    year_box.pack(side=side)

    gui.ColorButton(footer, text=t("Close"), command=window.destroy, font=gui.font_button, bg=gui.ICON_bg,
                    fg=gui.FG_color, activebackground=gui.BORDER_color, activeforeground=gui.FG_color,
                    padx=20, pady=9).pack(side=other)
    gui.ColorButton(footer, text=t("Save as web page"), command=save, font=gui.font_button, bg=gui.ACCENT_color,
                    fg=gui.FG_color, activebackground=gui.ACCENT_HOVER, activeforeground=gui.FG_color,
                    padx=20, pady=9).pack(side=side)

    draw(years[0])
    return window
