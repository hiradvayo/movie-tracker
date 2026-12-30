"""Login screens for the Movie Tracker: pick a profile, log in, or make a new one.

LoginScreen is built straight into the main window. When someone logs in (or
creates a profile), `profile` is set to {"name", "folder"} and `on_success`
is called (by default this ends the window's main loop).
"""

import os
import time
import tkinter as tk
from tkinter import ttk

import cloud_sync
import profiles
import rtl
from i18n import t, get_lang, set_lang, LANGUAGES
from constants import *
from gui import ColorButton, GradientStrip, scroll_canvas, wheel_pixels

AVATAR_COLORS = ["#8B5CF6", "#EC4899", "#3B82F6", "#10B981", "#F59E0B", "#EF4444"]


def avatar_color(name):
    """The same name always gets the same color."""
    return AVATAR_COLORS[sum(ord(c) for c in name.casefold()) % len(AVATAR_COLORS)]


def make_avatar(parent, name, size, bg=BG_color):
    """A colored circle with the first letter of the name."""
    canvas = tk.Canvas(
        parent, width=size, height=size, bg=bg, highlightthickness=0
    )
    canvas.create_oval(1, 1, size - 1, size - 1, fill=avatar_color(name), outline="")
    canvas.create_text(
        size / 2, size / 2, text=name.strip()[:1].upper() or "?",
        font=("Segoe UI", int(size * 0.42), "bold"), fill="white"
    )
    return canvas


def styled_entry(parent, show=None):
    return tk.Entry(
        parent,
        font=font_normal,
        show=show,
        bg=INPUT_color,
        fg=FG_color,
        insertbackground=FG_color,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER_color,
        highlightcolor=ACCENT_color
    )


def last_used_text(last_login):
    if not last_login:
        return t("New profile")
    return t("Last used {date}", date=last_login[:10])


class LoginScreen:

    WIDTH = 560
    HEIGHT = 740

    def __init__(self, root, app_folder, on_success=None):

        rtl.install(root)          # Persian reads right to left

        self.root = root
        self.app_folder = app_folder
        self.on_success = on_success or root.quit
        self.profile = None
        self.cloud_config = cloud_sync.load_config(app_folder)   # None when accounts are not set up

        self._selected = None
        self._failures = 0
        self._locked_until = 0.0

        root.title("Movie Tracker 🎬")
        root.configure(bg=BG_color)

        width = min(self.WIDTH, root.winfo_screenwidth() - 60)
        height = min(self.HEIGHT, root.winfo_screenheight() - 100)
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 3)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.resizable(False, False)

        self.frame = tk.Frame(root, bg=BG_color)
        self.frame.pack(fill="both", expand=True)

        GradientStrip(
            self.frame, [ACCENT_color, ACCENT_HOVER, "#F472B6"], bg=BG_color
        ).pack(side="top", fill="x")

        header = tk.Frame(self.frame, bg=BG_color)
        header.pack(fill="x", pady=(34, 0))

        badge = tk.Canvas(header, width=72, height=72, bg=BG_color, highlightthickness=0)
        badge.create_polygon(
            self._rounded_points(2, 2, 70, 70, 20),
            smooth=True, fill=ACCENT_color, outline=""
        )
        badge.create_text(36, 38, text="🎬", font=("Segoe UI", 28))
        badge.pack()

        tk.Label(
            header, text="Movie Tracker", font=font_title, bg=BG_color, fg=FG_color
        ).pack(pady=(14, 0))

        self.content = tk.Frame(self.frame, bg=BG_color)
        self.content.pack(fill="both", expand=True, padx=60)

        root.bind("<Escape>", self._on_escape)

        self._language_bar()

        if profiles.list_profiles():
            self.show_picker()
        else:
            self.show_create(first=True)

    # ---------------------------------------------------------------- language

    def _language_bar(self):
        """English / فارسی, shown under every login screen. Changing it redraws this screen."""
        bar = tk.Frame(self.frame, bg=BG_color)
        bar.pack(side="bottom", pady=(0, 16))

        def open_help(event):
            import help_window
            help_window.show_help(self.root)

        help_link = tk.Label(bar, text="❔ " + t("Help"), font=font_small, bg=BG_color, fg=MUTED_color,
                             cursor="hand2", padx=10)
        help_link.pack(side="right")
        help_link.bind("<Button-1>", open_help)

        for code, name in LANGUAGES:
            chosen = code == get_lang()
            choice = tk.Label(
                bar, text=name, font=font_small if not chosen else ("Segoe UI", 10, "bold"),
                bg=BG_color, fg=FG_color if chosen else MUTED_color,
                cursor="" if chosen else "hand2", padx=10,
            )
            choice.pack(side="left")
            if not chosen:
                choice.bind("<Button-1>", lambda event, c=code: self._set_language(c))

    def _set_language(self, code):
        set_lang(code)
        self.frame.destroy()
        self.__init__(self.root, self.app_folder, self.on_success)

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def _rounded_points(x1, y1, x2, y2, r):
        return [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
            x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]

    def _reset(self):
        for widget in self.content.winfo_children():
            widget.destroy()
        self.root.unbind("<MouseWheel>")

    def _label(self, parent, text, **kw):
        options = dict(bg=BG_color, fg=FG_color, font=font_normal)
        options.update(kw)
        return tk.Label(parent, text=text, **options)

    def _field(self, parent, label_text, entry):
        self._label(parent, label_text, font=font_small, fg=MUTED_color, anchor="w").pack(
            fill="x", pady=(0, 4)
        )
        entry.pack(fill="x", ipady=8, pady=(0, 14))
        return entry

    def _primary_button(self, parent, text, command):
        return ColorButton(
            parent, text=text, command=command, font=font_button,
            bg=ACCENT_color, fg=FG_color, activebackground=ACCENT_HOVER,
            activeforeground=FG_color, pady=11
        )

    def _secondary_button(self, parent, text, command):
        return ColorButton(
            parent, text=text, command=command, font=font_button,
            bg=ICON_bg, fg=FG_color, activebackground=BORDER_color,
            activeforeground=FG_color, relief="solid", bd=1, pady=10
        )

    def _on_escape(self, event=None):
        if self._selected is not None or self._can_go_back():
            self.show_picker()

    def _can_go_back(self):
        return bool(profiles.list_profiles())

    def close(self):
        """Remove the login screen so the app can use the window."""
        self.root.unbind("<Escape>")
        self.root.unbind("<MouseWheel>")
        self.frame.destroy()
        self.root.resizable(True, True)

    def _succeed(self, profile):
        self.profile = profile
        self.on_success()

    # --------------------------------------------------------- cloud account

    def _cloud_button(self, parent):
        """"Sign in with an account": only offered when cloud accounts are set up."""
        if not self.cloud_config:
            return None

        button = self._secondary_button(parent, t("☁  Sign in with an account"), self.show_cloud)
        button.pack(fill="x", pady=(10, 0))
        self.cloud_button = button
        return button

    def show_cloud(self, creating=False):
        self._reset()
        self._selected = None
        self._cloud_creating = creating

        self._label(
            self.content, t("Create your account") if creating else t("Sign in to your account"),
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(26, 4))
        self._label(
            self.content,
            t("Your movies are saved to your account, so they are the same on your PC, your phone and any other device you sign in on.")
            if creating else
            t("Sign in to see the same movies you have on your phone."),
            fg=MUTED_color, wraplength=420
        ).pack(pady=(0, 18))

        self.email_entry = self._field(self.content, t("Email"), styled_entry(self.content))
        self.password_entry = self._field(
            self.content,
            t("Password  (at least {n} characters)", n=cloud_sync.MIN_PASSWORD_LENGTH) if creating else t("Password"),
            styled_entry(self.content, show="•")
        )
        entries = [self.email_entry, self.password_entry]

        if creating:
            self.confirm_entry = self._field(self.content, t("Confirm password"), styled_entry(self.content, show="•"))
            entries.append(self.confirm_entry)

        for entry in entries:
            entry.bind("<Return>", lambda event: self.submit_cloud())

        self.error_label = self._label(self.content, "", font=font_small, fg="#F87171", wraplength=420)
        self.error_label.pack(fill="x", pady=(0, 10))

        self.cloud_submit_button = self._primary_button(
            self.content, t("Create account") if creating else t("Sign in"), self.submit_cloud
        )
        self.cloud_submit_button.pack(fill="x")

        self._secondary_button(
            self.content,
            t("I already have an account") if creating else t("Create an account"),
            lambda: self.show_cloud(not creating)
        ).pack(fill="x", pady=(10, 0))

        self._secondary_button(
            self.content, t("←  Back"), self._back_from_cloud
        ).pack(fill="x", pady=(10, 0))

        self.email_entry.focus_set()

    def _back_from_cloud(self):
        if profiles.list_profiles():
            self.show_picker()
        else:
            self.show_create(first=True)

    def _cloud_status(self, text, error=False):
        self.error_label.configure(text=text, fg="#F87171" if error else MUTED_color)
        self.root.update_idletasks()
        self.root.update()

    def submit_cloud(self):
        creating = self._cloud_creating

        if time.time() < self._locked_until:
            self.error_label.configure(text=t("Please wait a moment and try again."), fg="#F87171")
            return

        email = self.email_entry.get().strip()
        password = self.password_entry.get()

        if creating and password != self.confirm_entry.get():
            self.error_label.configure(text=t("The two passwords do not match."), fg="#F87171")
            return

        client = cloud_sync.Cloud(self.cloud_config["url"], self.cloud_config["anonKey"])

        try:
            self._cloud_status(t("Creating your account...") if creating else t("Signing in..."))
            user = client.sign_up(email, password) if creating else client.sign_in(email, password)

            if user is None:
                self._cloud_status(
                    t("We sent a confirmation link to {email}. Tap it, then come back and sign in.", email=email)
                )
                return

            folder = cloud_sync.profile_folder(profiles.profiles_dir(), user["id"])
            os.makedirs(folder, exist_ok=True)
            sync = cloud_sync.Sync(client, folder)

            self._cloud_status(t("Loading your movies..."))
            try:
                sync.pull()
            except cloud_sync.CloudError as problem:
                if not problem.offline:
                    raise
                # offline: use the copy already on this computer

        except cloud_sync.CloudError as problem:
            self._failures += 1
            self._locked_until = time.time() + min(5, self._failures)
            self._cloud_status(str(problem), error=True)
            return

        self._succeed({"name": user["email"], "folder": folder, "cloud": True, "sync": sync})

    # ------------------------------------------------------- 1. pick a profile

    def show_picker(self):
        self._reset()
        self._selected = None
        self._failures = 0

        people = profiles.list_profiles()

        if not people:
            self.show_create(first=True)
            return

        self._label(
            self.content, t("Who's watching?"), font=("Segoe UI", 18, "bold")
        ).pack(pady=(30, 4))
        self._label(
            self.content, t("Choose your profile to continue."), fg=MUTED_color
        ).pack(pady=(0, 20))

        visible_rows = min(len(people), 4)
        row_height = 84  # one profile card plus the gap below it

        holder = tk.Frame(self.content, bg=BG_color)
        holder.pack(fill="x")

        canvas = tk.Canvas(
            holder, bg=BG_color, highlightthickness=0, height=visible_rows * row_height
        )
        canvas.pack(side="left", fill="x", expand=True)

        inner = tk.Frame(canvas, bg=BG_color)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(window, width=e.width))

        if len(people) > 4:
            scrollbar = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
            scrollbar.pack(side="right", fill="y")
            canvas.configure(yscrollcommand=scrollbar.set)
            self.root.bind(
                "<MouseWheel>",
                lambda event: (scroll_canvas(canvas, wheel_pixels(event)), "break")[1]
            )

        for person in people:
            self._profile_row(inner, person)

        new_button = self._secondary_button(
            self.content, t("+  New profile"), self.show_create
        )
        new_button.pack(fill="x", pady=(20, 0))
        self.new_profile_button = new_button
        self._cloud_button(self.content)

    def _profile_row(self, parent, person):

        row = tk.Frame(
            parent, bg=CARD_color, highlightthickness=1,
            highlightbackground=BORDER_color, cursor="hand2"
        )
        row.pack(fill="x", pady=(0, 10))

        avatar = make_avatar(row, person["name"], 46, bg=CARD_color)
        avatar.pack(side="left", padx=(14, 14), pady=12)

        texts = tk.Frame(row, bg=CARD_color)
        texts.pack(side="left", fill="x", expand=True)

        name_label = tk.Label(
            texts, text=person["name"], font=("Segoe UI", 13, "bold"),
            bg=CARD_color, fg=FG_color, anchor="w"
        )
        name_label.pack(fill="x")

        when_label = tk.Label(
            texts, text=last_used_text(person["last_login"]), font=font_small,
            bg=CARD_color, fg=MUTED_color, anchor="w"
        )
        when_label.pack(fill="x")

        arrow = tk.Label(
            row, text="›", font=("Segoe UI", 20), bg=CARD_color, fg=MUTED_color
        )
        arrow.pack(side="right", padx=18)

        everything = (row, avatar, texts, name_label, when_label, arrow)

        for widget in everything:
            widget.bind("<Button-1>", lambda event, n=person["name"]: self.choose(n))
            widget.bind("<Enter>", lambda event, r=row: r.configure(highlightbackground=ACCENT_color))
            widget.bind("<Leave>", lambda event, r=row: r.configure(highlightbackground=BORDER_color))

    # ------------------------------------------------------------- 2. password

    def choose(self, name):
        self.show_password(name)

    def show_password(self, name):
        self._reset()
        self._selected = name

        make_avatar(self.content, name, 84).pack(pady=(40, 12))

        self._label(
            self.content, t("Welcome back, {name}", name=name), font=("Segoe UI", 16, "bold")
        ).pack()
        self._label(
            self.content, t("Enter your password to continue."), fg=MUTED_color
        ).pack(pady=(4, 22))

        self.password_entry = styled_entry(self.content, show="•")
        self._field(self.content, t("Password"), self.password_entry)
        self.password_entry.bind("<Return>", lambda event: self.submit_login())

        self.error_label = self._label(
            self.content, "", font=font_small, fg="#F87171", wraplength=420
        )
        self.error_label.pack(fill="x", pady=(0, 10))

        self.login_button = self._primary_button(
            self.content, t("Log in"), self.submit_login
        )
        self.login_button.pack(fill="x")

        self._secondary_button(
            self.content, t("←  Back to profiles"), self.show_picker
        ).pack(fill="x", pady=(10, 0))

        self.password_entry.focus_set()

    def submit_login(self):

        if time.time() < self._locked_until:
            self.error_label.configure(text=t("Please wait a moment and try again."))
            return

        person = profiles.authenticate(self._selected, self.password_entry.get())

        if person is None:
            self._failures += 1
            self._locked_until = time.time() + min(5, self._failures)
            self.password_entry.delete(0, tk.END)
            self.error_label.configure(text=t("That password is not right. Try again."))
            return

        self._succeed(person)

    # ----------------------------------------------------------- 3. new profile

    def show_create(self, first=False):
        self._reset()
        self._selected = None

        first = first or not profiles.list_profiles()

        self._label(
            self.content,
            t("Create your profile") if first else t("Create a profile"),
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(26, 4))

        self._label(
            self.content,
            t("Your movies and posters are stored separately for each profile.")
            if first else t("Each profile has its own movies and posters."),
            fg=MUTED_color, wraplength=420
        ).pack(pady=(0, 18))

        self.name_entry = self._field(self.content, t("Profile name"), styled_entry(self.content))
        self.password_entry = self._field(
            self.content, t("Password  (at least {n} characters)", n=4), styled_entry(self.content, show="•")
        )
        self.confirm_entry = self._field(
            self.content, t("Confirm password"), styled_entry(self.content, show="•")
        )

        for entry in (self.name_entry, self.password_entry, self.confirm_entry):
            entry.bind("<Return>", lambda event: self.submit_create())

        # Offer to bring the old single-collection movies.json along (once).
        self.import_var = tk.BooleanVar(value=False)
        legacy_count = profiles.legacy_movie_count(self.app_folder)

        self.import_toggle = None

        if legacy_count is not None:
            self.import_var.set(True)

            self.import_toggle = tk.Label(
                self.content, font=font_normal, bg=BG_color, fg=FG_color,
                cursor="hand2", anchor="w"
            )
            self.import_toggle.pack(fill="x", pady=(0, 10))

            def refresh_toggle(*_args):
                box = "☑" if self.import_var.get() else "☐"
                self.import_toggle.configure(
                    text=f"{box}  " + t("Import my existing collection ({count} movies)", count=legacy_count)
                )

            self.import_var.trace_add("write", refresh_toggle)
            self.import_toggle.bind(
                "<Button-1>", lambda event: self.import_var.set(not self.import_var.get())
            )
            refresh_toggle()

        self.error_label = self._label(
            self.content, "", font=font_small, fg="#F87171", wraplength=420
        )
        self.error_label.pack(fill="x", pady=(0, 10))

        self.create_button = self._primary_button(
            self.content, t("Create profile"), self.submit_create
        )
        self.create_button.pack(fill="x")

        if first:
            self._cloud_button(self.content)

        if not first:
            self._secondary_button(
                self.content, t("←  Back to profiles"), self.show_picker
            ).pack(fill="x", pady=(10, 0))

        self.name_entry.focus_set()

    def submit_create(self):

        name = self.name_entry.get().strip()
        password = self.password_entry.get()

        if password != self.confirm_entry.get():
            self.error_label.configure(text=t("The two passwords do not match."))
            return

        try:
            profiles.create_profile(
                name,
                password,
                import_legacy_from=self.app_folder if self.import_var.get() else None
            )
        except profiles.ProfileError as error:
            self.error_label.configure(text=str(error))
            return

        person = profiles.authenticate(name, password)

        if person is None:
            self.error_label.configure(text=t("The profile was created, but logging in failed."))
            return

        self._succeed(person)


# ---------------------------------------------------------------- change password

def change_password_dialog(root, name):
    """A small window for changing a profile's password."""

    dialog = tk.Toplevel(root, bg=BG_color)
    dialog.title(t("Change password"))
    dialog.transient(root)
    dialog.resizable(False, False)

    width, height = 420, 440
    x = max(0, root.winfo_rootx() + (root.winfo_width() - width) // 2)
    y = max(0, root.winfo_rooty() + (root.winfo_height() - height) // 3)
    dialog.geometry(f"{width}x{height}+{x}+{y}")
    dialog.bind("<Escape>", lambda event: dialog.destroy())

    body = tk.Frame(dialog, bg=BG_color)
    body.pack(fill="both", expand=True, padx=36, pady=28)

    tk.Label(
        body, text=t("Change password"), font=("Segoe UI", 16, "bold"),
        bg=BG_color, fg=FG_color, anchor="w"
    ).pack(fill="x")
    tk.Label(
        body, text=t("Profile: {name}", name=name), font=font_small, bg=BG_color,
        fg=MUTED_color, anchor="w"
    ).pack(fill="x", pady=(2, 18))

    entries = {}

    for key, label_text in (("old", t("Current password")),
                            ("new", t("New password  (at least 4 characters)")),
                            ("confirm", t("Confirm new password"))):
        tk.Label(
            body, text=label_text, font=font_small, bg=BG_color,
            fg=MUTED_color, anchor="w"
        ).pack(fill="x", pady=(0, 4))
        entry = styled_entry(body, show="•")
        entry.pack(fill="x", ipady=7, pady=(0, 12))
        entries[key] = entry

    message = tk.Label(
        body, text="", font=font_small, bg=BG_color, fg="#F87171",
        anchor="w", wraplength=340, justify="left"
    )
    message.pack(fill="x", pady=(0, 8))

    def save():
        if entries["new"].get() != entries["confirm"].get():
            message.configure(text=t("The new passwords do not match."), fg="#F87171")
            return

        try:
            profiles.change_password(name, entries["old"].get(), entries["new"].get())
        except profiles.ProfileError as error:
            message.configure(text=str(error), fg="#F87171")
            return

        dialog.destroy()

    buttons = tk.Frame(body, bg=BG_color)
    buttons.pack(fill="x")

    ColorButton(
        buttons, text=t("Save"), command=save, font=font_button, bg=ACCENT_color,
        fg=FG_color, activebackground=ACCENT_HOVER, activeforeground=FG_color,
        padx=26, pady=10
    ).pack(side="right")

    ColorButton(
        buttons, text=t("Cancel"), command=dialog.destroy, font=font_button,
        bg=ICON_bg, fg=FG_color, activebackground=BORDER_color,
        activeforeground=FG_color, relief="solid", bd=1, padx=22, pady=9
    ).pack(side="right", padx=(0, 10))

    for entry in entries.values():
        entry.bind("<Return>", lambda event: save())

    entries["old"].focus_set()

    dialog.error_label = message
    dialog.entries = entries
    dialog.save = save

    return dialog
