"""The two optional movie fields, shared by the PC app, the cloud sync and the bot.

Watched  the day a movie was watched, as text: "2026-12-31"
Tags     your own lists, as text: "Weekend, Family"

The phone app follows the same rules (android_app/js/movies.js).
"""
import datetime
import re

MAX_TAG_LENGTH = 24
MAX_TAGS = 12

# Persian and Arabic digits typed on a Persian keyboard become ordinary ones.
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def split_tags(value):
    """'a, b، c' -> ['a', 'b', 'c'] without blanks or repeats (ignoring case)."""
    tags, seen = [], set()
    for part in re.split(r"[,،;\n]", str(value or "")):
        tag = " ".join(part.split())[:MAX_TAG_LENGTH].strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)
    return tags[:MAX_TAGS]


def normalize_tags(value):
    return ", ".join(split_tags(value))


def all_tags(movies):
    """[(tag, how many movies)], most used first. 'Weekend' and 'weekend' are one tag."""
    counts, names = {}, {}
    for movie in movies:
        for tag in split_tags(movie.get("Tags")):
            key = tag.lower()
            names.setdefault(key, tag)
            counts[key] = counts.get(key, 0) + 1
    return [(names[key], counts[key]) for key in sorted(counts, key=lambda k: (-counts[k], k))]


def has_tag(movie, tag):
    wanted = tag.lower()
    return any(one.lower() == wanted for one in split_tags(movie.get("Tags")))


def clean_date(value):
    return str(value or "").translate(_DIGITS).strip()


def is_real_date(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def today():
    return datetime.date.today().isoformat()


def stamp_watched(movie, previous_status=None):
    """Fill in today's date when a movie has just been marked Saw and has no date yet.

    A movie that was already Saw keeps its empty date: we do not know when it was watched.
    """
    if movie.get("status") == "Saw" and previous_status != "Saw" and not movie.get("Watched"):
        movie["Watched"] = today()


# ---------------------------------------------------------------- year in review
# The same sums as the phone app's review() in android_app/js/movies.js.

def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _minutes(movie):
    found = re.search(r"\d+", str(movie.get("Runtime", "")))
    return int(found.group()) if found else 0


def _seen_on(movie):
    date = str(movie.get("Watched", ""))
    return date if movie.get("status") == "Saw" and is_real_date(date) else ""


def review_years(movies):
    """The years that have something to show, newest first."""
    return sorted({_seen_on(m)[:4] for m in movies} - {""}, reverse=True)


def review(movies, year):
    """Everything the "Year in review" window says about one year."""
    seen = [m for m in movies if _seen_on(m).startswith(f"{year}-")]
    months, genres = [0] * 12, {}

    for movie in seen:
        months[int(_seen_on(movie)[5:7]) - 1] += 1
        for genre in str(movie.get("Genre", "")).split(","):
            genre = genre.strip()
            if genre and genre != "N/A":
                genres[genre] = genres.get(genre, 0) + 1

    def score(movie):
        return _number(movie.get("Personal Rating"))

    rated = [m for m in seen if score(m) > 0]
    films = [m for m in seen if m.get("Movie_type") != "series"]

    return {
        "total": len(seen),
        "films": len(films),
        "series": len(seen) - len(films),
        "hours": int(sum(_minutes(m) for m in films) / 60 + 0.5),     # a series' runtime is one episode
        "average": sum(score(m) for m in rated) / len(rated) if rated else None,
        "favorites": sum(1 for m in seen if m.get("Favorite") is True),
        "genres": sorted(genres.items(), key=lambda item: (-item[1], item[0]))[:3],
        "months": months,
        "top": sorted(rated, key=lambda m: (-score(m), str(m.get("Title", ""))))[:3],
    }
