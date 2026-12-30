"""Safe writes to movies.json for the Movie Assistant bot.

Two rules protect the data:

1. The bot refuses to write while the desktop Movie Tracker is running. The
   desktop app keeps its own copy of the list and saves it whole, so a write
   from the bot could be overwritten by its next save.
2. Before every write the bot reloads movies.json, makes a backup copy in
   backups/, and only then saves.

Writes are never done without a change function that the caller provides.
"""

import extras
import datetime
import os
import shutil

import psutil

import movie_adapter

BACKUP_FOLDER = "backups"

# Names that identify the desktop app's process: the source run as main.py,
# the PyInstaller build named main.exe, and the MovieTracker scripts.
DESKTOP_PROCESS_NAMES = ("main.exe",)
DESKTOP_COMMAND_MARKERS = ("main.py", "movietracker")


class WriteBlocked(Exception):
    """The desktop app is running, so the bot must not write."""


class DuplicateTitle(Exception):
    """A movie with the same title already exists."""


def desktop_app_running(own_pid=None):
    """True if a Movie Tracker desktop process is running (not this bot)."""
    own_pid = own_pid if own_pid is not None else os.getpid()
    for process in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if process.info["pid"] == own_pid:
                continue
            name = (process.info.get("name") or "").lower()
            if name in DESKTOP_PROCESS_NAMES:
                return True
            command = " ".join(process.info.get("cmdline") or []).lower()
            if any(marker in command for marker in DESKTOP_COMMAND_MARKERS):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return False


def backup_movies(tracker_folder):
    """Copy movies.json into backups/ with a timestamp. Returns the copy path."""
    source = os.path.join(tracker_folder, movie_adapter.MOVIES_FILE)
    folder = os.path.join(tracker_folder, BACKUP_FOLDER)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = os.path.join(folder, f"movies-{stamp}.json")
    shutil.copy2(source, target)
    return target


def mutate_collection(tracker_folder, change, is_desktop_running=None):
    """Apply `change(movies)` to a freshly loaded list and save it.

    `change` edits the list in place and returns a short result value. It may
    raise ValueError or DuplicateTitle to stop without saving.
    Returns (result, backup_path).
    """
    check = is_desktop_running or desktop_app_running
    if check():
        raise WriteBlocked("The desktop Movie Tracker is running.")

    movies = movie_adapter.load_collection(tracker_folder)
    result = change(movies)
    backup_path = backup_movies(tracker_folder)
    movie_adapter.save_collection(tracker_folder, movies)
    return result, backup_path


def add_movie(movie):
    """Build a change function that appends a new movie if the title is free."""

    def change(movies):
        wanted = movie["Title"].strip().casefold()
        if any(m.get("Title", "").strip().casefold() == wanted for m in movies):
            raise DuplicateTitle(movie["Title"])
        movies.append(movie)
        return movie["Title"]

    return change


def update_movie(key, changes):
    """Build a change function that updates one movie found by its key."""

    def change(movies):
        target = movie_adapter.find_by_key(movies, key)
        if target is None:
            raise ValueError("movie not found")
        previous = target.get("status")
        target.update(changes)
        if "status" in changes:
            extras.stamp_watched(target, previous)
        return target.get("Title", "")

    return change
