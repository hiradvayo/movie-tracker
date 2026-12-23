import contextlib
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bot  # noqa: E402
import movie_adapter  # noqa: E402
import profiles  # noqa: E402


@contextlib.contextmanager
def environment(**values):
    """Set (or remove, with None) environment variables for one test."""
    names = ("MOVIE_TRACKER_DATA", "MOVIE_TRACKER_DIR", "MOVIE_TRACKER_PROFILE")
    saved = {name: os.environ.get(name) for name in names}
    try:
        for name in names:
            os.environ.pop(name, None)
        for name, value in values.items():
            if value is not None:
                os.environ[name] = value
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


class ResolveMoviesDirTests(unittest.TestCase):
    def test_no_profiles_uses_the_folder_next_to_the_bot(self):
        with tempfile.TemporaryDirectory() as data, environment(MOVIE_TRACKER_DATA=data):
            folder, problem = bot.resolve_movies_dir()
            self.assertEqual(problem, "")
            self.assertEqual(folder, ROOT)

    def test_a_single_profile_is_used_automatically(self):
        with tempfile.TemporaryDirectory() as data, environment(MOVIE_TRACKER_DATA=data):
            alice = profiles.create_profile("Alice", "secret1")
            folder, problem = bot.resolve_movies_dir()
            self.assertEqual((folder, problem), (alice, ""))

    def test_several_profiles_need_a_choice(self):
        with tempfile.TemporaryDirectory() as data, environment(MOVIE_TRACKER_DATA=data):
            profiles.create_profile("Alice", "secret1")
            profiles.create_profile("Bob", "secret2")
            folder, problem = bot.resolve_movies_dir()
            self.assertIn("MOVIE_TRACKER_PROFILE", problem)
            self.assertIn("Alice", problem)
            self.assertIn("Bob", problem)

    def test_the_named_profile_is_used(self):
        with tempfile.TemporaryDirectory() as data:
            with environment(MOVIE_TRACKER_DATA=data):
                profiles.create_profile("Alice", "secret1")
                bob = profiles.create_profile("Bob", "secret2")
            with environment(MOVIE_TRACKER_DATA=data, MOVIE_TRACKER_PROFILE="bob"):
                self.assertEqual(bot.resolve_movies_dir(), (bob, ""))

    def test_an_unknown_profile_name_is_reported(self):
        with tempfile.TemporaryDirectory() as data:
            with environment(MOVIE_TRACKER_DATA=data):
                profiles.create_profile("Alice", "secret1")
            with environment(MOVIE_TRACKER_DATA=data, MOVIE_TRACKER_PROFILE="Zed"):
                folder, problem = bot.resolve_movies_dir()
                self.assertIn("no profile named 'Zed'", problem)

    def test_an_exact_folder_wins_over_everything(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as exact:
            with environment(MOVIE_TRACKER_DATA=data):
                profiles.create_profile("Alice", "secret1")
            with environment(MOVIE_TRACKER_DATA=data, MOVIE_TRACKER_DIR=exact, MOVIE_TRACKER_PROFILE="Alice"):
                self.assertEqual(bot.resolve_movies_dir(), (exact, ""))


class ProfileFolderWorksWithTheAdapterTests(unittest.TestCase):
    def test_a_profile_folder_without_storage_py_can_be_read_and_written(self):
        with tempfile.TemporaryDirectory() as data, environment(MOVIE_TRACKER_DATA=data):
            folder = profiles.create_profile("Alice", "secret1")
            self.assertFalse(os.path.exists(os.path.join(folder, "storage.py")))
            movie = {"Title": "Heat", "Movie_type": "movie"}
            movie_adapter.save_collection(folder, [movie])
            self.assertEqual(movie_adapter.load_collection(folder), [movie])


if __name__ == "__main__":
    unittest.main()
