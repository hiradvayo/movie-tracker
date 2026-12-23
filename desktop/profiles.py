"""Profiles for the Movie Tracker: a login, and a separate storage folder per profile.

Where things live
-----------------
Profile data is kept in your user data folder, NOT inside the app folder, so
installing a new version of the app never overwrites it and a zip of the app
never contains anyone's movies or password hashes:

    Windows  %APPDATA%\\MovieTracker
    macOS    ~/Library/Application Support/MovieTracker
    Linux    ~/.local/share/MovieTracker

(Set the MOVIE_TRACKER_DATA environment variable to use another folder.)

    <data folder>/users.json                      the list of profiles
    <data folder>/profiles/<name>/movies.json     that profile's movies
    <data folder>/profiles/<name>/posters/        that profile's cached posters

Passwords are never stored. Only a random salt and a PBKDF2-SHA256 hash are
written to users.json. This keeps casual visitors out of a profile; it is not
protection against someone who can read your files.
"""

import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sys
import time

ITERATIONS = 200_000
MIN_PASSWORD_LENGTH = 4
MAX_PASSWORD_LENGTH = 128
USERS_FILE = "users.json"


class ProfileError(Exception):
    """A problem the user can fix; the message is safe to show on screen."""


# ------------------------------------------------------------------ locations

def data_root():
    override = os.environ.get("MOVIE_TRACKER_DATA")
    if override:
        return override

    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")

    return os.path.join(base, "MovieTracker")


def profiles_dir():
    return os.path.join(data_root(), "profiles")


def _users_path():
    return os.path.join(data_root(), USERS_FILE)


# ----------------------------------------------------------------- users file

def _empty():
    return {"version": 1, "legacy_imported": False, "users": {}}


def _load():
    path = _users_path()

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return _empty()
    except (json.JSONDecodeError, OSError):
        data = None

    if not isinstance(data, dict) or not isinstance(data.get("users"), dict):
        # Keep the unreadable file instead of overwriting it.
        try:
            shutil.move(path, path.replace(".json", f".damaged-{time.strftime('%Y%m%d-%H%M%S')}.json"))
        except OSError:
            pass
        return _empty()

    data.setdefault("legacy_imported", False)
    return data


def _save(data):
    os.makedirs(data_root(), exist_ok=True)

    path = _users_path()
    temp = path + ".tmp"

    with open(temp, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temp, path)


# ------------------------------------------------------------------- helpers

def _key(name):
    return name.strip().casefold()


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def _unique_folder_name(name, data):
    slug = re.sub(r"[^\w\-]+", "_", name.strip().casefold()).strip("_") or "profile"

    if slug.upper() in _RESERVED:
        slug += "_"

    taken = {user["folder"].casefold() for user in data["users"].values()}

    try:
        taken |= {entry.casefold() for entry in os.listdir(profiles_dir())}
    except OSError:
        pass

    candidate, number = slug, 2

    while candidate.casefold() in taken:
        candidate = f"{slug}-{number}"
        number += 1

    return candidate


# ---------------------------------------------------------------- validation

def validate_name(name):
    """A message describing what is wrong with a profile name, or ""."""
    name = (name or "").strip()

    if len(name) < 2:
        return "Name must be at least 2 characters."

    if len(name) > 24:
        return "Name can be at most 24 characters."

    if not re.fullmatch(r"\w[\w \-]*", name):
        return "Use letters, numbers, spaces, - and _ only."

    return ""


def validate_password(password):
    password = password or ""

    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."

    if len(password) > MAX_PASSWORD_LENGTH:
        return f"Password can be at most {MAX_PASSWORD_LENGTH} characters."

    return ""


# ----------------------------------------------------------------- the legacy

def legacy_movie_count(app_folder):
    """How many movies the old single-collection movies.json has, or None.

    None when there is no such file, it is unreadable, or it was already
    imported into a profile.
    """
    if _load().get("legacy_imported"):
        return None

    try:
        with open(os.path.join(app_folder, "movies.json"), "r", encoding="utf-8") as file:
            movies = json.load(file)
    except (OSError, json.JSONDecodeError):
        return None

    return len(movies) if isinstance(movies, list) else None


def _import_legacy(app_folder, destination):
    """Copy the old movies.json and posters/ into a profile folder."""
    shutil.copy2(os.path.join(app_folder, "movies.json"), os.path.join(destination, "movies.json"))

    posters = os.path.join(app_folder, "posters")

    if os.path.isdir(posters):
        shutil.copytree(posters, os.path.join(destination, "posters"), dirs_exist_ok=True)


# ------------------------------------------------------------------ the API

def list_profiles():
    """Profiles for the login screen: dicts with name, folder, last_login.

    Most recently used first. Never includes password data.
    """
    users = _load()["users"].values()

    people = [
        {
            "name": user["name"],
            "folder": os.path.join(profiles_dir(), user["folder"]),
            "last_login": user.get("last_login", ""),
        }
        for user in users
    ]

    people.sort(key=lambda p: p["name"].casefold())
    people.sort(key=lambda p: p["last_login"], reverse=True)

    return people


def profile_folder(name):
    """The storage folder of a profile, or None if there is no such profile."""
    user = _load()["users"].get(_key(name or ""))

    if user is None:
        return None

    return os.path.join(profiles_dir(), user["folder"])


def create_profile(name, password, import_legacy_from=None):
    """Create a profile and its storage folder; returns the folder path.

    If import_legacy_from is the app folder, its movies.json and posters/ are
    copied into the new profile (the originals are left where they are).
    """
    problem = validate_name(name) or validate_password(password)

    if problem:
        raise ProfileError(problem)

    name = name.strip()
    data = _load()
    key = _key(name)

    if key in data["users"]:
        raise ProfileError(f"A profile named '{name}' already exists.")

    folder_name = _unique_folder_name(name, data)
    folder = os.path.join(profiles_dir(), folder_name)

    try:
        os.makedirs(os.path.join(folder, "posters"), exist_ok=True)

        if import_legacy_from:
            _import_legacy(import_legacy_from, folder)
            data["legacy_imported"] = True

        salt = secrets.token_bytes(16)

        data["users"][key] = {
            "name": name,
            "folder": folder_name,
            "salt": salt.hex(),
            "hash": _hash(password, salt).hex(),
            "created": _now(),
            "last_login": "",
        }

        _save(data)

    except OSError as error:
        shutil.rmtree(folder, ignore_errors=True)
        raise ProfileError(f"Could not create the profile: {error.strerror or error}")

    return folder


def _password_matches(user, password):
    expected = bytes.fromhex(user["hash"])
    actual = _hash(password or "", bytes.fromhex(user["salt"]))
    return hmac.compare_digest(expected, actual)


def authenticate(name, password):
    """Check a login. Returns {"name", "folder"} on success, otherwise None."""
    data = _load()
    user = data["users"].get(_key(name or ""))

    if user is None:
        _hash(password or "", b"0" * 16)  # take the same time as a real check
        return None

    if not _password_matches(user, password):
        return None

    user["last_login"] = _now()

    try:
        _save(data)
    except OSError:
        pass  # a failed "last used" stamp must not block the login

    return {"name": user["name"], "folder": os.path.join(profiles_dir(), user["folder"])}


def change_password(name, old_password, new_password):
    data = _load()
    user = data["users"].get(_key(name or ""))

    if user is None or not _password_matches(user, old_password):
        raise ProfileError("The current password is wrong.")

    problem = validate_password(new_password)

    if problem:
        raise ProfileError(problem)

    salt = secrets.token_bytes(16)
    user["salt"] = salt.hex()
    user["hash"] = _hash(new_password, salt).hex()

    try:
        _save(data)
    except OSError as error:
        raise ProfileError(f"Could not save the new password: {error.strerror or error}")
