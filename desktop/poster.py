"""Poster download and cache for the Movie Assistant bot.

Uses the same folder and file-name rules as the desktop app's
download_poster() in gui.py, so both apps share one posters/ cache.
Any failure returns "" so the caller can continue without a poster.
"""

import os

import requests

POSTERS_FOLDER = "posters"
TIMEOUT_SECONDS = 10


def _safe_name(title):
    return "".join(
        c for c in title if c.isalnum() or c in (" ", "_", "-")
    ).strip()


def cache_poster(tracker_folder, title, poster_url, fetch=requests.get):
    """Download the poster into posters/ and return the stored path.

    The returned value uses backslashes ("posters\\Name.jpg") to match the
    entries already in movies.json. Returns "" when there is no usable poster.
    """
    if not poster_url or poster_url == "N/A":
        return ""
    name = _safe_name(title)
    if not name:
        return ""

    folder = os.path.join(tracker_folder, POSTERS_FOLDER)
    file_name = f"{name}.jpg"
    local_path = os.path.join(folder, file_name)
    stored = f"{POSTERS_FOLDER}\\{file_name}"

    if os.path.isfile(local_path):
        return stored

    try:
        os.makedirs(folder, exist_ok=True)
        response = fetch(poster_url, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        with open(local_path, "wb") as file:
            file.write(response.content)
        return stored
    except (requests.exceptions.RequestException, OSError):
        return ""
