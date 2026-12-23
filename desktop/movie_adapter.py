"""Read-only access to the Movie Tracker collection.

The adapter reuses the Movie Tracker's own storage.py so the JSON handling is
defined in one place. It never writes to movies.json.

Note: storage.load_movies() opens "movies.json" relative to the current
directory and returns [] for a missing or corrupt file. This module changes
into the tracker folder only for the duration of that call, and raises an
error when the file is missing so an empty result is never mistaken for an
empty collection.
"""

import contextlib
import hashlib
import importlib.util
import os
from collections import Counter

MOVIES_FILE = "movies.json"

REQUIRED_KEYS = (
    "Title", "Movie_type", "IMDB", "Rotten Tomatoes", "Personal Rating",
    "Genre", "Year", "status", "Runtime", "Director", "Favorite",
    "Poster", "season", "episode",
)


class CollectionError(Exception):
    """Raised when the Movie Tracker folder or movies.json is unusable."""


_storage_modules = {}


def _load_storage_module(tracker_folder):
    """Import storage.py by file path, once.

    A profile's data folder holds only movies.json and posters/, so when there
    is no storage.py in the folder, the one next to this file is used.
    """
    path = os.path.join(tracker_folder, "storage.py")
    if not os.path.isfile(path):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storage.py")
    if not os.path.isfile(path):
        raise CollectionError(f"storage.py not found in {tracker_folder}")
    module = _storage_modules.get(path)
    if module is None:
        spec = importlib.util.spec_from_file_location("tracker_storage", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _storage_modules[path] = module
    return module


@contextlib.contextmanager
def _working_folder(folder):
    previous = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(previous)


def load_collection(tracker_folder):
    """Return the list of movie/series dicts stored in the tracker folder."""
    if not os.path.isfile(os.path.join(tracker_folder, MOVIES_FILE)):
        raise CollectionError(f"{MOVIES_FILE} not found in {tracker_folder}")
    storage = _load_storage_module(tracker_folder)
    with _working_folder(tracker_folder):
        movies = storage.load_movies()
    if not isinstance(movies, list):
        raise CollectionError("movies.json does not contain a list")
    return movies


def validate(movies):
    """Return a list of human-readable schema problems (empty means OK)."""
    problems = []
    for index, movie in enumerate(movies):
        title = movie.get("Title", f"entry #{index}")
        missing = [key for key in REQUIRED_KEYS if key not in movie]
        if missing:
            problems.append(f"{title}: missing keys {missing}")
        if movie.get("Movie_type") != "series" and (
            movie.get("season") not in ("", None) or movie.get("episode") not in ("", None)
        ):
            problems.append(f"{title}: season/episode should be empty for non-series")
    return problems


def find_by_title(movies, title):
    """Exact title match, ignoring case and surrounding spaces."""
    wanted = title.strip().casefold()
    for movie in movies:
        if movie.get("Title", "").strip().casefold() == wanted:
            return movie
    return None


def search(movies, text):
    """Movies whose Title, Genre or Director contains the text."""
    needle = text.strip().casefold()
    if not needle:
        return []
    results = []
    for movie in movies:
        haystack = " ".join(
            str(movie.get(key, "")) for key in ("Title", "Genre", "Director")
        ).casefold()
        if needle in haystack:
            results.append(movie)
    return results


def favorites(movies):
    return [movie for movie in movies if movie.get("Favorite") is True]


def by_status(movies, status):
    wanted = status.strip().casefold()
    return [m for m in movies if str(m.get("status", "")).strip().casefold() == wanted]


def _to_float(value):
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def summary(movies):
    """Counts and averages for the whole collection."""
    imdb_values = [v for v in (_to_float(m.get("IMDB")) for m in movies) if v is not None]
    rated = [v for v in (_to_float(m.get("Personal Rating")) for m in movies) if v]
    return {
        "total": len(movies),
        "movies": sum(1 for m in movies if m.get("Movie_type") == "movie"),
        "series": sum(1 for m in movies if m.get("Movie_type") == "series"),
        "favorites": len(favorites(movies)),
        "avg_imdb": round(sum(imdb_values) / len(imdb_values), 2) if imdb_values else None,
        "avg_personal_rating": round(sum(rated) / len(rated), 2) if rated else None,
    }


def poster_path(tracker_folder, movie):
    """Absolute path of the cached poster, or None if it is missing.

    The stored value uses Windows separators (posters\\Name.jpg), so both
    separators are normalised before joining.
    """
    stored = str(movie.get("Poster", "")).strip()
    if not stored:
        return None
    relative = stored.replace("\\", "/").replace("/", os.sep)
    path = os.path.join(tracker_folder, relative)
    return path if os.path.isfile(path) else None


def movie_key(movie):
    """Short stable id for a movie, safe to put in a Telegram callback."""
    text = movie.get("Title", "").strip().casefold().encode("utf-8")
    return hashlib.sha1(text).hexdigest()[:12]


def find_by_key(movies, key):
    for movie in movies:
        if movie_key(movie) == key:
            return movie
    return None


def save_collection(tracker_folder, movies):
    """Write the whole list back with the tracker's own storage.save_movies."""
    storage = _load_storage_module(tracker_folder)
    with _working_folder(tracker_folder):
        storage.save_movies(movies)


def _genres(movie):
    return [g.strip() for g in str(movie.get("Genre", "")).split(",") if g.strip()]


def recommend(movies, limit=3):
    """Pick unwatched ('Later') titles that share genres with favorites.

    Score = 10 points per favorite that shares a genre, plus the IMDb rating.
    Ties keep the collection order. Returns at most `limit` movies.
    """
    liked_genres = Counter()
    for movie in movies:
        personal = _to_float(movie.get("Personal Rating"))
        if movie.get("Favorite") is True or (personal is not None and personal >= 7):
            liked_genres.update(_genres(movie))

    def score(movie):
        shared = sum(liked_genres[g] for g in _genres(movie))
        return shared * 10 + (_to_float(movie.get("IMDB")) or 0)

    candidates = [m for m in movies if m.get("status") == "Later"]
    candidates.sort(key=score, reverse=True)
    return candidates[:limit]
