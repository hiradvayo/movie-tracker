import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import movie_adapter  # noqa: E402
import poster  # noqa: E402
import store  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "tracker")


class TempTracker:
    """A throwaway copy of the fixture folder, so tests never touch real data."""

    def __enter__(self):
        self.folder = tempfile.mkdtemp()
        for name in ("storage.py", "movies.json"):
            shutil.copy(os.path.join(FIXTURE, name), self.folder)
        shutil.copytree(os.path.join(FIXTURE, "posters"), os.path.join(self.folder, "posters"))
        return self.folder

    def __exit__(self, *exc):
        shutil.rmtree(self.folder, ignore_errors=True)


def not_running():
    return False


def running():
    return True


def new_movie(title="Heat"):
    return {
        "Title": title, "Movie_type": "movie", "IMDB": "8.3", "Rotten Tomatoes": "",
        "Personal Rating": "0.0", "Genre": "Crime, Drama", "Year": "1995",
        "status": "Later", "Runtime": "170 min", "Director": "Michael Mann",
        "Favorite": False, "Poster": "", "season": "", "episode": "",
    }


class StoreTests(unittest.TestCase):
    def test_blocked_while_desktop_running_and_file_unchanged(self):
        with TempTracker() as folder:
            before = open(os.path.join(folder, "movies.json"), encoding="utf-8").read()
            with self.assertRaises(store.WriteBlocked):
                store.mutate_collection(folder, store.add_movie(new_movie()), is_desktop_running=running)
            after = open(os.path.join(folder, "movies.json"), encoding="utf-8").read()
            self.assertEqual(before, after)
            self.assertFalse(os.path.exists(os.path.join(folder, "backups")))

    def test_add_creates_backup_and_saves(self):
        with TempTracker() as folder:
            count = len(movie_adapter.load_collection(folder))
            _title, backup = store.mutate_collection(
                folder, store.add_movie(new_movie()), is_desktop_running=not_running
            )
            self.assertTrue(os.path.isfile(backup))
            movies = movie_adapter.load_collection(folder)
            self.assertEqual(len(movies), count + 1)
            with open(backup, encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), count)

    def test_duplicate_title_is_refused_and_nothing_saved(self):
        with TempTracker() as folder:
            count = len(movie_adapter.load_collection(folder))
            with self.assertRaises(store.DuplicateTitle):
                store.mutate_collection(
                    folder, store.add_movie(new_movie("  pulp fiction ")), is_desktop_running=not_running
                )
            self.assertEqual(len(movie_adapter.load_collection(folder)), count)
            self.assertFalse(os.path.exists(os.path.join(folder, "backups")))

    def test_update_changes_only_the_target(self):
        with TempTracker() as folder:
            target = movie_adapter.load_collection(folder)[0]
            key = movie_adapter.movie_key(target)
            store.mutate_collection(
                folder, store.update_movie(key, {"Favorite": True}), is_desktop_running=not_running
            )
            updated = movie_adapter.find_by_key(movie_adapter.load_collection(folder), key)
            self.assertIs(updated["Favorite"], True)
            self.assertEqual(updated["Title"], target["Title"])

    def test_update_unknown_key_raises_and_saves_nothing(self):
        with TempTracker() as folder:
            with self.assertRaises(ValueError):
                store.mutate_collection(
                    folder, store.update_movie("000000000000", {"Favorite": True}),
                    is_desktop_running=not_running,
                )
            self.assertFalse(os.path.exists(os.path.join(folder, "backups")))

    def test_desktop_check_returns_bool(self):
        self.assertIsInstance(store.desktop_app_running(), bool)


class RecommendTests(unittest.TestCase):
    def test_only_later_titles_and_limit(self):
        movies = [
            {"Title": "A", "status": "Saw", "Genre": "Drama", "IMDB": "9"},
            {"Title": "B", "status": "Later", "Genre": "Drama", "IMDB": "7"},
            {"Title": "C", "status": "Later", "Genre": "Comedy", "IMDB": "8"},
            {"Title": "D", "status": "Later", "Genre": "Drama", "IMDB": "6"},
        ]
        picks = movie_adapter.recommend(movies, limit=2)
        self.assertEqual(len(picks), 2)
        self.assertTrue(all(p["status"] == "Later" for p in picks))

    def test_favorite_genres_win(self):
        movies = [
            {"Title": "Fav", "status": "Saw", "Genre": "Horror", "Favorite": True, "IMDB": "5"},
            {"Title": "Horror pick", "status": "Later", "Genre": "Horror", "IMDB": "5"},
            {"Title": "Comedy pick", "status": "Later", "Genre": "Comedy", "IMDB": "9"},
        ]
        self.assertEqual(movie_adapter.recommend(movies, limit=1)[0]["Title"], "Horror pick")

    def test_no_later_titles_returns_empty(self):
        self.assertEqual(movie_adapter.recommend([{"status": "Saw"}]), [])


class PosterTests(unittest.TestCase):
    class FakeResponse:
        content = b"jpegbytes"

        def raise_for_status(self):
            return None

    def test_downloads_and_returns_windows_style_path(self):
        with tempfile.TemporaryDirectory() as folder:
            stored = poster.cache_poster(
                folder, "Heat", "http://x/y.jpg", fetch=lambda *a, **k: self.FakeResponse()
            )
            self.assertEqual(stored, "posters\\Heat.jpg")
            self.assertTrue(os.path.isfile(os.path.join(folder, "posters", "Heat.jpg")))

    def test_failure_returns_empty_string(self):
        import requests

        def broken(*a, **k):
            raise requests.exceptions.Timeout()

        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(poster.cache_poster(folder, "Heat", "http://x", fetch=broken), "")

    def test_no_url_returns_empty(self):
        self.assertEqual(poster.cache_poster(".", "Heat", "N/A"), "")


if __name__ == "__main__":
    unittest.main()
