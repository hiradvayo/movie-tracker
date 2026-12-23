"""Export a collection, WITH its poster pictures, as one file the phone app can import.

movies.json only stores poster file names (the pictures live in the posters folder),
so importing it on a phone shows no posters. This script reads movies.json, finds each
poster picture, shrinks it, and writes everything into one self-contained file:

    python3 export_for_phone.py                      # the movies.json in this folder
    python3 export_for_phone.py --profile Sara       # one of the app's profiles
    python3 export_for_phone.py --folder "path/to/folder"

Then, on the phone: Profile -> Add movies from a file -> choose movie-tracker-with-posters.json

Your movies.json is only read, never changed.
"""
import argparse
import base64
import io
import json
import os
import sys

from PIL import Image

OUTPUT_NAME = "movie-tracker-with-posters.json"
MAX_SIDE = 420          # the same size the phone app stores posters at
JPEG_QUALITY = 82


def poster_path(folder, value):
    """The poster file for a movie, or None. File names written on Windows use backslashes."""
    name = str(value or "").strip().replace("\\", "/")

    if not name or name.lower().startswith(("http://", "https://", "data:")):
        return None

    path = os.path.normpath(os.path.join(folder, name))
    return path if os.path.isfile(path) else None


def poster_data_url(path, max_side=MAX_SIDE):
    """A small JPEG of the picture as a data: address, or "" when the file cannot be read."""
    try:
        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((max_side, max_side))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=JPEG_QUALITY)
    except Exception:
        return ""

    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def build_export(folder):
    """Returns (movies, found, missing): each movie gains a PosterData field when its picture exists."""
    with open(os.path.join(folder, "movies.json"), "r", encoding="utf-8") as file:
        movies = json.load(file)

    if not isinstance(movies, list):
        raise ValueError("movies.json must contain a list")

    found = missing = 0
    result = []

    for movie in movies:
        if not isinstance(movie, dict):
            continue

        movie = dict(movie)
        path = poster_path(folder, movie.get("Poster"))
        data = poster_data_url(path) if path else ""

        if data:
            movie["PosterData"] = data
            found += 1
        else:
            missing += 1

        result.append(movie)

    return result, found, missing


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export movies and posters for the phone app.")
    parser.add_argument("--profile", help="name of one of the app's profiles")
    parser.add_argument("--folder", help="folder that contains movies.json and posters/")
    parser.add_argument("--out", help="where to write the file (default: next to movies.json)")
    args = parser.parse_args(argv)

    if args.profile:
        import profiles
        folder = profiles.profile_folder(args.profile)
        if not folder:
            names = ", ".join(p["name"] for p in profiles.list_profiles()) or "(none)"
            print(f"No profile named '{args.profile}'. Profiles: {names}")
            return 1
    else:
        folder = args.folder or os.getcwd()

    if not os.path.isfile(os.path.join(folder, "movies.json")):
        print(f"No movies.json in {folder}")
        return 1

    movies, found, missing = build_export(folder)
    out = args.out or os.path.join(folder, OUTPUT_NAME)

    with open(out, "w", encoding="utf-8") as file:
        json.dump(movies, file, ensure_ascii=False, indent=2)

    print(f"{len(movies)} movies, {found} with a poster picture, {missing} without.")
    print("Wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
