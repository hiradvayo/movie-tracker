import json
import os
import shutil
import time

FILE_NAME = "movies.json"

# The path is printed once per run, which helps when the app can't find its data.
_announced = False


def load_movies():
    global _announced
    if not _announced:
        print("Looking for JSON at:", os.path.abspath(FILE_NAME))
        _announced = True

    try:

        with open(FILE_NAME, "r", encoding="utf-8") as file:
            movies = json.load(file)

        if not isinstance(movies, list):
            raise ValueError("movies.json must contain a list")

        return movies

    except FileNotFoundError:

        return []

    except (json.JSONDecodeError, ValueError):

        # Do not let the app overwrite a damaged file with an empty list on
        # its next save: set the damaged copy aside first so nothing is lost.
        stamp = time.strftime("%Y%m%d-%H%M%S")
        damaged_name = f"movies.damaged-{stamp}.json"
        try:
            shutil.move(FILE_NAME, damaged_name)
            print("movies.json was damaged; kept a copy as", damaged_name)
        except OSError as error:
            print("movies.json is damaged and could not be set aside:", error)

        return []


def save_movies(movies):

    # Write to a temporary file first, then swap it in. If the program or the
    # computer stops half way, movies.json is still the last complete version.
    temp_name = FILE_NAME + ".tmp"

    with open(temp_name, "w", encoding="utf-8") as file:

        json.dump(
            movies,
            file,
            ensure_ascii=False,
            indent=4
        )

        file.flush()
        os.fsync(file.fileno())

    # Keep the previous version as movies.json.bak
    if os.path.exists(FILE_NAME):
        try:
            shutil.copy2(FILE_NAME, FILE_NAME + ".bak")
        except OSError:
            pass

    os.replace(temp_name, FILE_NAME)
