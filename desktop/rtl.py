"""Right-to-left layout for the PC app in Persian.

Tk cannot mirror a window by itself, so this does it: every widget is flipped left-to-right
when it first appears on screen (pack sides, grid columns, place positions, text alignment).
The layout code stays written left to right, and in English nothing here does anything.

To switch it off completely, make install() return straight away.

A window that already lays itself out by language (Help, the welcome tour) is left alone by
setting  window.rtl_skip = True .
"""
import tkinter as tk

from i18n import get_lang

_SIDES = {"left": "right", "right": "left"}
_ANCHORS = {"w": "e", "e": "w", "nw": "ne", "ne": "nw", "sw": "se", "se": "sw"}


def is_rtl():
    return get_lang() == "fa"


def install(root):
    """Start mirroring this application's windows. Safe to call more than once."""
    if getattr(root, "_rtl_installed", False):
        return
    root._rtl_installed = True
    root.bind_all("<Map>", _on_map, add="+")


def _on_map(event):
    widget = event.widget
    if not is_rtl() or not isinstance(widget, tk.Misc) or _skipped(widget):
        return
    try:
        _mirror(widget)
    except tk.TclError:
        pass          # the widget vanished while we were looking at it


def _skipped(widget):
    while widget is not None:
        if getattr(widget, "rtl_skip", False):
            return True
        widget = widget.master
    return False


def _pair(value):
    """A padx value in any of Tk's shapes, swapped: (0, 14) -> (14, 0)."""
    if isinstance(value, (tuple, list)):
        parts = [str(part) for part in value]
    else:
        parts = str(value).split()
    if len(parts) == 2:
        return (int(parts[1]), int(parts[0]))
    return value


def _mirror(widget):
    manager = widget.winfo_manager()

    if manager == "grid":
        _mirror_grid(widget.master)        # the whole grid at once, so columns do not collide
    elif manager in ("pack", "place"):
        info = widget.pack_info() if manager == "pack" else widget.place_info()
        if str(info) != getattr(widget, "_rtl_layout", None):
            (_mirror_pack if manager == "pack" else _mirror_place)(widget, info)
            widget._rtl_layout = str(widget.pack_info() if manager == "pack" else widget.place_info())

    if not getattr(widget, "_rtl_text", False):
        widget._rtl_text = True
        _mirror_text(widget)


def _mirror_pack(widget, info):
    changes = {"padx": _pair(info.get("padx", 0))}
    side = str(info.get("side", "top"))
    if side in _SIDES:
        changes["side"] = _SIDES[side]
    anchor = str(info.get("anchor", "center"))
    if anchor in _ANCHORS:
        changes["anchor"] = _ANCHORS[anchor]
    widget.pack_configure(**changes)


def _mirror_place(widget, info):
    changes = {}
    relx = float(info.get("relx") or 0)
    changes["relx"] = 1.0 - relx
    changes["x"] = -int(float(info.get("x") or 0))
    anchor = str(info.get("anchor", "nw"))
    changes["anchor"] = _ANCHORS.get(anchor, anchor)
    widget.place_configure(**changes)


def _mirror_grid(master):
    slaves = master.grid_slaves()
    new = [s for s in slaves if str(s.grid_info()) != getattr(s, "_rtl_layout", None)]
    if not new:
        return

    columns = master.grid_size()[0]
    if str(master.grid_anchor() or "nw") == "nw":        # a short row hugs the right edge
        master.grid_anchor("ne")
    infos = [(s, s.grid_info()) for s in new]

    if len(new) == len(slaves):                        # a fresh grid: flip the column settings too
        settings = [master.grid_columnconfigure(i) for i in range(columns)]
        for index, setting in enumerate(reversed(settings)):
            master.grid_columnconfigure(index, weight=setting["weight"], minsize=setting["minsize"],
                                        uniform=setting["uniform"] or "")

    for slave, info in infos:
        span = int(info.get("columnspan", 1))
        sticky = str(info.get("sticky", "")).translate(str.maketrans("ew", "we"))
        slave.grid_configure(column=columns - int(info["column"]) - span,
                             sticky=sticky, padx=_pair(info.get("padx", 0)))
    for slave, _info in infos:
        slave._rtl_layout = str(slave.grid_info())


def _mirror_text(widget):
    """Persian lines start on the right."""
    if isinstance(widget, tk.Entry):
        if str(widget.cget("justify")) == "left":
            widget.configure(justify="right")
        return

    if isinstance(widget, (tk.Label, tk.Button, tk.Checkbutton)):
        anchor = str(widget.cget("anchor"))
        if anchor in _ANCHORS:
            widget.configure(anchor=_ANCHORS[anchor])
        if str(widget.cget("justify")) == "left":
            widget.configure(justify="right")
