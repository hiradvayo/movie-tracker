import re
import datetime
import concurrent.futures
import os

import requests



def _default_key():
    """Your own key (OMDB_API_KEY environment variable), else the one built into a release
    (written to omdb_key.txt next to this file when a release is made), else none."""
    key = os.environ.get("OMDB_API_KEY", "").strip()
    if key:
        return key

    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "omdb_key.txt"), encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return ""


# A free key is available at omdbapi.com/apikey.aspx
API_KEY = _default_key()

def fetch_movie_data(title):

    title = (title or "").strip()

    if not title:
        return None

    try:

        # params= encodes the title, so characters like & # or ? are safe.
        response = requests.get(
            "https://www.omdbapi.com/",
            params={"apikey": API_KEY, "t": title},
            timeout=5
        )

        response.raise_for_status()

        data = response.json()

        if data.get("Response") == "False":
            return None

        return data

    except requests.exceptions.ConnectionError:
        return "NO_INTERNET"

    except requests.exceptions.Timeout:
        return "TIMEOUT"

    except (requests.exceptions.RequestException, ValueError, AttributeError):
        return "ERROR"


# ---------------------------------------------------------------------------
# Searching: many movies can share one title, so a search lists every match and
# lets the person choose. Both calls use the same answers as fetch_movie_data:
# a result, None when nothing matches, or "NO_INTERNET" / "TIMEOUT" / "ERROR".
# ---------------------------------------------------------------------------

def _ask_omdb(params):
    """One OMDb call. Returns the parsed answer, or an error string."""

    try:
        response = requests.get(
            "https://www.omdbapi.com/",
            params={"apikey": API_KEY, **params},
            timeout=6
        )

        response.raise_for_status()

        data = response.json()

        return data if isinstance(data, dict) else "ERROR"

    except requests.exceptions.ConnectionError:
        return "NO_INTERNET"

    except requests.exceptions.Timeout:
        return "TIMEOUT"

    except (requests.exceptions.RequestException, ValueError, AttributeError):
        return "ERROR"


def rank_results(query, results):
    """Put the best-known matches first.

    Exact title matches come first, then titles that have a poster (a good sign
    that a title is well known), then the rest. OMDb's own order is kept inside
    each group.
    """

    wanted = (query or "").strip().casefold()

    def rank(item):
        exact = str(item.get("Title", "")).strip().casefold() == wanted
        has_poster = item.get("Poster") not in (None, "", "N/A")
        return (0 if exact else 1, 0 if has_poster else 1)

    return sorted(results, key=rank)


def search_movies(title, page=1):
    """Every movie or series whose title matches.

    Returns {"results": [...], "total": N} where each result has Title, Year,
    Type, imdbID and Poster ("N/A" when there is none), best-known first.
    One call returns up to 10 matches; ask for page=2, 3 ... for more.
    Returns None when nothing matches, "TOO_MANY" when the text is too short
    to search, or an error string.
    """

    title = (title or "").strip()

    if not title:
        return None

    data = _ask_omdb({"s": title, "page": page})
    name = title

    # "the body 2026": a year typed after the name narrows the search. The whole text is
    # tried first, so titles such as "Blade Runner 2049" still work.
    typed = re.fullmatch(r"(.*\S)\s+\(?((?:19|20)\d\d)\)?", title)
    year = None
    if typed and isinstance(data, dict) and data.get("Response") == "False":
        name, year = typed.group(1), typed.group(2)
        data = _ask_omdb({"s": name, "y": year, "page": page})

    if isinstance(data, str):
        return data

    if data.get("Response") == "False":
        if "too many" in str(data.get("Error", "")).lower():
            return "TOO_MANY"
        return None

    results = data.get("Search")

    if not isinstance(results, list) or not results:
        return None

    try:
        total = int(data.get("totalResults", len(results)))
    except (TypeError, ValueError):
        total = len(results)

    if page == 1 and year is None and total > len(results):
        results = results + _recent_namesakes(name, results)

    return {"results": rank_results(name, results), "total": total}


def _recent_namesakes(name, found):
    """New titles with exactly this name.

    A common name has hundreds of matches and OMDb sends ten at a time, in its own order,
    so a film from this year can be dozens of pages down. Ask for the recent years too.
    """
    seen = {item.get("imdbID") for item in found}
    now = datetime.date.today().year
    years = (now + 1, now, now - 1)

    with concurrent.futures.ThreadPoolExecutor(len(years)) as pool:
        answers = list(pool.map(lambda y: _ask_omdb({"s": name, "y": y}), years))

    extra = []
    for data in answers:
        matches = data.get("Search") if isinstance(data, dict) else None
        for item in matches if isinstance(matches, list) else []:
            if str(item.get("Title", "")).strip().casefold() == name.casefold() and item.get("imdbID") not in seen:
                seen.add(item.get("imdbID"))
                extra.append(item)
    return extra


def fetch_movie_by_id(imdb_id):
    """The full details of one movie, found by its IMDb id (from a search)."""

    imdb_id = (imdb_id or "").strip()

    if not imdb_id:
        return None

    data = _ask_omdb({"i": imdb_id})

    if isinstance(data, str):
        return data

    if data.get("Response") == "False":
        return None

    return data
