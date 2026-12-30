"""Cloud accounts for the PC app (optional, uses Supabase).

Signing in with an account puts the same movies on the PC, the phone web app and the
Android app. It never touches the profiles that live only on this computer.

How it works
  * The movies are still saved in the profile's own movies.json first, so the app stays
    fast and works with a flaky connection.
  * Every save is compared with the last copy that reached the cloud. The differences
    (new or changed movies, deleted movies) wait in a small queue and are sent in the
    background. If the computer is offline the queue is kept in cloud_state.json and sent
    the next time the account is used.
  * Signing in sends anything still waiting, then downloads the cloud copy.
  * Poster pictures travel inside the movie as a small JPEG (a "data:" address), the same
    way the phone app stores them; downloaded posters are saved into posters/.

Settings come from the environment (MOVIE_TRACKER_SUPABASE_URL / MOVIE_TRACKER_SUPABASE_KEY)
or from a cloud_config.json next to the app: {"url": "...", "anonKey": "..."}.
Both values are public by design; the database rules (supabase/schema.sql) keep each
person's movies private. Never put the service_role key here.
"""

import base64
import io
import json
import os
import re
import threading

import requests

TIMEOUT_SECONDS = 12
MIN_PASSWORD_LENGTH = 6
POSTER_MAX_SIDE = 420
POSTER_QUALITY = 82
STATE_FILE = "cloud_state.json"
POSTERS_FOLDER = "posters"

SCHEMA_KEYS = [
    "Title", "Movie_type", "IMDB", "Rotten Tomatoes", "Personal Rating", "Genre",
    "Year", "status", "Runtime", "Director", "Favorite", "Poster", "season", "episode",
    "Watched", "Tags",
]


class CloudError(Exception):
    """A problem whose message is safe to show to the person using the app."""

    def __init__(self, message, offline=False, status=0):
        super().__init__(message)
        self.offline = offline
        self.status = status


# ---------------------------------------------------------------- configuration

def load_config(app_folder=None):
    """{"url", "anonKey"}, or None when cloud accounts are not set up."""
    url = os.environ.get("MOVIE_TRACKER_SUPABASE_URL", "").strip()
    key = os.environ.get("MOVIE_TRACKER_SUPABASE_KEY", "").strip()

    if not (url and key) and app_folder:
        try:
            with open(os.path.join(app_folder, "cloud_config.json"), encoding="utf-8") as file:
                data = json.load(file)
            url = url or str(data.get("url", "")).strip()
            key = key or str(data.get("anonKey", "")).strip()
        except (OSError, ValueError, AttributeError):
            pass

    return {"url": url.rstrip("/"), "anonKey": key} if url and key else None


def title_key(title):
    return str(title or "").strip().lower()


def safe_name(title):
    return "".join(c for c in str(title) if c.isalnum() or c in (" ", "_", "-")).strip()


# ------------------------------------------------------------------ the server

def _friendly(status, body):
    raw = ""
    if isinstance(body, dict):
        raw = str(body.get("error_description") or body.get("msg") or body.get("message") or body.get("error") or "")
    text = raw.lower()

    if "invalid login credentials" in text:
        return "Wrong email or password."
    if "already registered" in text or "already been registered" in text:
        return "An account with this email already exists. Try signing in."
    if "email not confirmed" in text:
        return "Please confirm your email first (check your inbox), then sign in."
    if "password should be at least" in text or "weak password" in text:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    if "valid email" in text or "unable to validate email" in text:
        return "That email address does not look right."
    if "rate limit" in text or "too many" in text or status == 429:
        return "Too many attempts. Please wait a minute and try again."
    if "signup" in text and "disabled" in text:
        return "New accounts are turned off for this app."
    if status in (401, 403):
        return "Your session expired. Please sign in again."
    return raw or "Something went wrong. Please try again."


class Cloud:
    """Plain REST calls to Supabase: accounts and the movies table."""

    def __init__(self, url, anon_key, http=requests):
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self.http = http
        self.user = None          # {"id", "email"}
        self._token = ""

    # ----------------------------------------------------------------- plumbing

    def _request(self, method, path, body=None, token=None, headers=None):
        merged = {"apikey": self.anon_key, "Content-Type": "application/json"}
        bearer = token if token is not None else (self.anon_key if self.anon_key.startswith("eyJ") else "")
        if bearer:
            merged["Authorization"] = f"Bearer {bearer}"
        merged.update(headers or {})

        try:
            response = self.http.request(
                method, self.url + path, headers=merged, timeout=TIMEOUT_SECONDS,
                data=json.dumps(body) if body is not None else None,
            )
        except requests.exceptions.RequestException:
            raise CloudError("Could not reach the server. Check your internet connection.", offline=True)

        try:
            data = response.json() if response.content else None
        except ValueError:
            data = None

        if not response.ok:
            raise CloudError(_friendly(response.status_code, data), status=response.status_code)

        return data

    def _authed(self, method, path, body=None, headers=None):
        if not self._token:
            raise CloudError("Please sign in.", status=401)
        return self._request(method, path, body, token=self._token, headers=headers)

    def _remember(self, data):
        self._token = data["access_token"]
        user = data.get("user") or {}
        self.user = {"id": user.get("id", ""), "email": user.get("email", "")}
        return self.user

    # ----------------------------------------------------------------- accounts

    @staticmethod
    def check_credentials(email, password):
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", str(email or "").strip()):
            return "That email address does not look right."
        if len(str(password or "")) < MIN_PASSWORD_LENGTH:
            return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        if len(str(password)) > 72:
            return "Password can be at most 72 characters."
        return ""

    def sign_up(self, email, password):
        """Returns the user when signed in, or None when the email must be confirmed first."""
        problem = self.check_credentials(email, password)
        if problem:
            raise CloudError(problem)

        data = self._request(
            "POST", "/auth/v1/signup", {"email": email.strip().lower(), "password": password}
        )
        if data and data.get("access_token"):
            return self._remember(data)
        return None

    def sign_in(self, email, password):
        if not str(email or "").strip() or not password:
            raise CloudError("Enter your email and password.")

        data = self._request(
            "POST", "/auth/v1/token?grant_type=password",
            {"email": email.strip().lower(), "password": password},
        )
        return self._remember(data)

    # ------------------------------------------------------------------- movies

    def fetch_movies(self):
        """Every movie in the account: [(key, movie dict)]."""
        rows, page = [], 500
        offset = 0

        while True:
            batch = self._authed(
                "GET", f"/rest/v1/movies?select=title_key,movie&order=title_key.asc&limit={page}&offset={offset}"
            ) or []
            rows.extend((row["title_key"], row["movie"]) for row in batch)
            if len(batch) < page:
                return rows
            offset += page

    def put_movie(self, key, movie):
        self._authed(
            "POST", "/rest/v1/movies?on_conflict=user_id,title_key",
            {"user_id": self.user["id"], "title_key": key, "movie": movie},
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    def delete_movie(self, key):
        self._authed(
            "DELETE", "/rest/v1/movies?title_key=eq." + requests.utils.quote(key, safe=""),
            headers={"Prefer": "return=minimal"},
        )


# --------------------------------------------------------------------- posters

def poster_to_data_url(folder, value):
    """A poster as the phone stores it: a small JPEG data: address, a web address, or ""."""
    value = str(value or "").strip()
    if not value:
        return ""
    if value.lower().startswith(("http://", "https://", "data:")):
        return value

    path = os.path.normpath(os.path.join(folder, value.replace("\\", "/")))
    if not os.path.isfile(path):
        return ""

    try:
        from PIL import Image

        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((POSTER_MAX_SIDE, POSTER_MAX_SIDE))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=POSTER_QUALITY)
    except Exception:
        return ""

    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def poster_to_file(folder, title, value, http=requests):
    """Save a downloaded poster into posters/ and return the path stored in movies.json."""
    value = str(value or "").strip()
    if not value:
        return ""

    name = safe_name(title) or "poster"
    file_name = f"{name}.jpg"
    path = os.path.join(folder, POSTERS_FOLDER, file_name)
    stored = f"{POSTERS_FOLDER}\\{file_name}"

    if os.path.isfile(path):
        return stored

    try:
        if value.lower().startswith("data:"):
            content = base64.b64decode(value.split(",", 1)[1])
        elif value.lower().startswith(("http://", "https://")):
            response = http.get(value, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            content = response.content
        else:
            return value                                  # already a local path

        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as file:
            file.write(content)
        return stored
    except Exception:
        return ""


def normalize(movie):
    result = {key: "" for key in SCHEMA_KEYS}
    result.update({"Movie_type": "movie", "Personal Rating": "0.0", "status": "Later", "Favorite": False})
    result.update({k: v for k, v in dict(movie).items() if k in SCHEMA_KEYS})
    result["Favorite"] = result["Favorite"] is True
    return result


# ------------------------------------------------------------------- the sync

class Sync:
    """Keeps one profile folder and one account in step."""

    def __init__(self, cloud, folder, http=requests):
        self.cloud = cloud
        self.folder = folder
        self.http = http
        self.lock = threading.RLock()
        self.error = ""
        self._worker = None
        self.state = self._load_state()

    # ---------------------------------------------------------------- state file

    def _state_path(self):
        return os.path.join(self.folder, STATE_FILE)

    def _load_state(self):
        try:
            with open(self._state_path(), encoding="utf-8") as file:
                state = json.load(file)
            if isinstance(state, dict):
                state.setdefault("snapshot", {})
                state.setdefault("queue", [])
                return state
        except (OSError, ValueError):
            pass
        return {"snapshot": {}, "queue": []}

    def _save_state(self):
        os.makedirs(self.folder, exist_ok=True)
        temporary = self._state_path() + ".tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(self.state, file, ensure_ascii=False)
        os.replace(temporary, self._state_path())

    def pending(self):
        with self.lock:
            return len(self.state["queue"])

    # -------------------------------------------------------------------- pushing

    def record(self, movies, allow_wipe=True):
        """Compare the movies with the last copy that was sent, and queue the differences.

        allow_wipe=False is used at start-up: an empty list then (for example a missing or
        damaged movies.json) is not taken to mean "delete everything from the account".
        """
        with self.lock:
            snapshot = self.state["snapshot"]
            current = {}

            for movie in movies:
                movie = normalize(movie)
                key = title_key(movie["Title"])
                if key:
                    current[key] = movie

            if not allow_wipe and snapshot and not current:
                return

            for key in snapshot:
                if key not in current:
                    self._enqueue({"op": "del", "key": key})

            for key, movie in current.items():
                # the saved copy may come from before a field was added: compare like with like
                if key not in snapshot or normalize(snapshot[key]) != movie:
                    cloud_movie = dict(movie)
                    cloud_movie["Poster"] = poster_to_data_url(self.folder, movie["Poster"])
                    self._enqueue({"op": "put", "key": key, "movie": cloud_movie})

            self.state["snapshot"] = current
            self._save_state()

    def _enqueue(self, op):
        queue = self.state["queue"]
        queue[:] = [entry for entry in queue if entry["key"] != op["key"]]   # newest change wins
        queue.append(op)

    def flush(self):
        """Send everything waiting. True when nothing is left."""
        with self.lock:
            while self.state["queue"]:
                op = self.state["queue"][0]

                try:
                    if op["op"] == "put":
                        self.cloud.put_movie(op["key"], op["movie"])
                    else:
                        self.cloud.delete_movie(op["key"])
                except CloudError as problem:
                    self.error = str(problem)
                    if problem.offline or problem.status in (401, 403):
                        return False                        # try again later
                    # a change the server refuses would block the queue forever: drop it

                self.state["queue"].pop(0)
                self._save_state()

            self.error = ""
            return True

    def flush_in_background(self):
        """Send the queue without making the window wait."""
        if self._worker and self._worker.is_alive():
            return                                           # it will pick up the new items too

        self._worker = threading.Thread(target=self.flush, daemon=True)
        self._worker.start()

    def after_save(self, movies):
        self.record(movies)
        self.flush_in_background()

    def finish(self, wait_seconds=6):
        """Call when the app closes: send what is left (briefly)."""
        if self._worker and self._worker.is_alive():
            self._worker.join(wait_seconds)
        self.flush()

    # -------------------------------------------------------------------- pulling

    def pull(self):
        """Send waiting changes, then replace movies.json with the account's copy.

        Returns True when the folder now matches the cloud. Returns False (leaving
        the local files alone) when changes are still waiting, so nothing typed
        offline is ever overwritten.
        """
        with self.lock:
            if not self.flush():
                return False

            rows = self.cloud.fetch_movies()
            movies, snapshot = [], {}

            for key, cloud_movie in rows:
                movie = normalize(cloud_movie)
                movie["Poster"] = poster_to_file(self.folder, movie["Title"], movie["Poster"], self.http)
                movies.append(movie)
                snapshot[title_key(movie["Title"])] = movie

            os.makedirs(self.folder, exist_ok=True)
            path = os.path.join(self.folder, "movies.json")
            temporary = path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as file:
                json.dump(movies, file, indent=4, ensure_ascii=False)
            os.replace(temporary, path)

            self.state["snapshot"] = snapshot
            self._save_state()
            return True


# ------------------------------------------------------------ profile folders

def profile_folder(profiles_dir, user_id):
    """Each account gets its own folder next to the local profiles."""
    clean = re.sub(r"[^0-9a-zA-Z-]", "", str(user_id))[:36] or "account"
    return os.path.join(profiles_dir, "cloud-" + clean)

