import os
import sys
import tkinter as tk


# Everything below is found relative to the current folder, so start from the
# folder this app lives in, wherever it was launched from. After you log in the
# app moves into your profile's own folder (see run_session).
if getattr(sys, "frozen", False):
    APP_FOLDER = os.path.dirname(sys.executable)
else:
    APP_FOLDER = os.path.dirname(os.path.abspath(__file__))

os.chdir(APP_FOLDER)


from storage import load_movies, save_movies
from gui import MovieTrackerGUI
import login
import help_window


def run_session():
    """One login followed by one use of the app.

    Returns True when the user chose "Switch profile" (so the login screen
    should come back), False when the app was closed.
    """

    root = tk.Tk()

    screen = login.LoginScreen(root, APP_FOLDER)
    root.after(300, lambda: help_window.maybe_show_tour(root))
    root.mainloop()

    profile = screen.profile

    if profile is None:
        # the window was closed on the login screen
        _destroy(root)
        return False

    screen.close()

    # Each profile has its own folder holding movies.json and posters/.
    os.chdir(profile["folder"])

    movies = load_movies()
    print("Loaded movies:", len(movies), "for profile", profile["name"])

    sync = profile.get("sync")          # only for cloud accounts

    if sync:
        sync.record(movies, allow_wipe=False)   # anything changed while offline is queued now
        sync.flush_in_background()

    def save():
        save_movies(movies)
        if sync:
            sync.after_save(movies)

    state = {"switch": False}

    def log_out():
        state["switch"] = True
        root.quit()

    MovieTrackerGUI(
        root,
        movies,
        save,
        profile_name=profile["name"],
        on_logout=log_out,
        data_folder=profile["folder"],
    )

    root.mainloop()

    if sync:
        sync.finish()                   # send what is left before closing

    _destroy(root)
    os.chdir(APP_FOLDER)

    return state["switch"]


def _destroy(root):
    try:
        root.destroy()
    except tk.TclError:
        pass  # already closed


def main():
    while run_session():
        pass


if __name__ == "__main__":
    main()
