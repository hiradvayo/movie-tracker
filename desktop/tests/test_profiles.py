import contextlib
import glob
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import profiles  # noqa: E402


@contextlib.contextmanager
def throwaway_data_folder():
    """Point profiles at an empty temporary data folder for one test."""
    previous = os.environ.get("MOVIE_TRACKER_DATA")
    with tempfile.TemporaryDirectory() as folder:
        os.environ["MOVIE_TRACKER_DATA"] = folder
        try:
            yield folder
        finally:
            if previous is None:
                os.environ.pop("MOVIE_TRACKER_DATA", None)
            else:
                os.environ["MOVIE_TRACKER_DATA"] = previous


def make_legacy_app_folder(parent, count=3):
    app = os.path.join(parent, "app")
    os.makedirs(os.path.join(app, "posters"))
    with open(os.path.join(app, "movies.json"), "w", encoding="utf-8") as f:
        json.dump([{"Title": f"Movie {i}"} for i in range(count)], f)
    with open(os.path.join(app, "posters", "Movie 0.jpg"), "wb") as f:
        f.write(b"jpeg")
    return app


class CreateAndLoginTests(unittest.TestCase):
    def test_create_then_login_gives_the_profiles_own_folder(self):
        with throwaway_data_folder() as root:
            folder = profiles.create_profile("Alice", "secret1")
            self.assertTrue(os.path.isdir(os.path.join(folder, "posters")))
            self.assertTrue(folder.startswith(os.path.join(root, "profiles")))
            result = profiles.authenticate("Alice", "secret1")
            self.assertEqual(result["name"], "Alice")
            self.assertEqual(result["folder"], folder)

    def test_wrong_password_and_unknown_user_are_refused(self):
        with throwaway_data_folder():
            profiles.create_profile("Alice", "secret1")
            self.assertIsNone(profiles.authenticate("Alice", "wrong"))
            self.assertIsNone(profiles.authenticate("Alice", ""))
            self.assertIsNone(profiles.authenticate("Nobody", "secret1"))

    def test_name_is_not_case_sensitive_and_duplicates_are_refused(self):
        with throwaway_data_folder():
            profiles.create_profile("Alice", "secret1")
            self.assertIsNotNone(profiles.authenticate("aLiCe", "secret1"))
            with self.assertRaises(profiles.ProfileError):
                profiles.create_profile("ALICE", "another1")

    def test_password_is_never_stored_in_plain_text(self):
        with throwaway_data_folder() as root:
            profiles.create_profile("Alice", "my-secret-pw")
            with open(os.path.join(root, "users.json"), encoding="utf-8") as f:
                raw = f.read()
            self.assertNotIn("my-secret-pw", raw)
            self.assertIn("salt", raw)

    def test_two_profiles_with_the_same_password_have_different_hashes(self):
        with throwaway_data_folder() as root:
            profiles.create_profile("Alice", "samepass")
            profiles.create_profile("Bob", "samepass")
            with open(os.path.join(root, "users.json"), encoding="utf-8") as f:
                users = json.load(f)["users"]
            self.assertNotEqual(users["alice"]["hash"], users["bob"]["hash"])

    def test_each_profile_gets_its_own_folder(self):
        with throwaway_data_folder():
            a = profiles.create_profile("Alice", "secret1")
            b = profiles.create_profile("Bob", "secret2")
            self.assertNotEqual(a, b)
            self.assertEqual(profiles.profile_folder("alice"), a)
            self.assertIsNone(profiles.profile_folder("nobody"))

    def test_names_that_collapse_to_the_same_folder_still_get_separate_ones(self):
        with throwaway_data_folder():
            a = profiles.create_profile("Ann Lee", "secret1")
            b = profiles.create_profile("Ann_Lee", "secret2")
            self.assertNotEqual(a, b)

    def test_persian_names_work(self):
        with throwaway_data_folder():
            profiles.create_profile("آرتین", "secret1")
            self.assertEqual(profiles.authenticate("آرتین", "secret1")["name"], "آرتین")

    def test_reserved_windows_names_get_a_safe_folder(self):
        with throwaway_data_folder():
            folder = profiles.create_profile("con", "secret1")
            self.assertNotEqual(os.path.basename(folder).upper(), "CON")


class ValidationTests(unittest.TestCase):
    def test_name_rules(self):
        for bad in ("", " ", "a", "x" * 25, "bad/name", "-start", "semi;colon"):
            self.assertNotEqual(profiles.validate_name(bad), "", bad)
        for good in ("Al", "Mary Jane", "a_b-c", "User 2"):
            self.assertEqual(profiles.validate_name(good), "", good)

    def test_password_rules(self):
        self.assertNotEqual(profiles.validate_password("abc"), "")
        self.assertNotEqual(profiles.validate_password(""), "")
        self.assertEqual(profiles.validate_password("abcd"), "")

    def test_create_refuses_bad_input_without_creating_anything(self):
        with throwaway_data_folder() as root:
            with self.assertRaises(profiles.ProfileError):
                profiles.create_profile("x", "secret1")
            with self.assertRaises(profiles.ProfileError):
                profiles.create_profile("Alice", "abc")
            self.assertEqual(profiles.list_profiles(), [])
            self.assertFalse(os.path.exists(os.path.join(root, "profiles")))


class ListingTests(unittest.TestCase):
    def test_listing_has_no_secrets_and_orders_by_last_use(self):
        with throwaway_data_folder():
            profiles.create_profile("Alice", "secret1")
            profiles.create_profile("Bob", "secret2")
            profiles.authenticate("Alice", "secret1")
            names = [p["name"] for p in profiles.list_profiles()]
            self.assertEqual(names[0], "Alice")
            for person in profiles.list_profiles():
                self.assertEqual(set(person), {"name", "folder", "last_login"})

    def test_empty_when_nothing_exists(self):
        with throwaway_data_folder():
            self.assertEqual(profiles.list_profiles(), [])


class ChangePasswordTests(unittest.TestCase):
    def test_change_password(self):
        with throwaway_data_folder():
            profiles.create_profile("Alice", "secret1")
            profiles.change_password("Alice", "secret1", "newpass9")
            self.assertIsNone(profiles.authenticate("Alice", "secret1"))
            self.assertIsNotNone(profiles.authenticate("Alice", "newpass9"))

    def test_wrong_current_password_or_weak_new_password_is_refused(self):
        with throwaway_data_folder():
            profiles.create_profile("Alice", "secret1")
            with self.assertRaises(profiles.ProfileError):
                profiles.change_password("Alice", "nope", "newpass9")
            with self.assertRaises(profiles.ProfileError):
                profiles.change_password("Alice", "secret1", "abc")
            self.assertIsNotNone(profiles.authenticate("Alice", "secret1"))


class LegacyImportTests(unittest.TestCase):
    def test_import_copies_movies_and_posters_and_leaves_the_originals(self):
        with throwaway_data_folder() as root:
            app = make_legacy_app_folder(root, count=3)
            self.assertEqual(profiles.legacy_movie_count(app), 3)
            folder = profiles.create_profile("Alice", "secret1", import_legacy_from=app)
            with open(os.path.join(folder, "movies.json"), encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), 3)
            self.assertTrue(os.path.isfile(os.path.join(folder, "posters", "Movie 0.jpg")))
            self.assertTrue(os.path.isfile(os.path.join(app, "movies.json")))

    def test_legacy_import_is_offered_only_once(self):
        with throwaway_data_folder() as root:
            app = make_legacy_app_folder(root)
            profiles.create_profile("Alice", "secret1", import_legacy_from=app)
            self.assertIsNone(profiles.legacy_movie_count(app))

    def test_declining_the_import_keeps_it_available(self):
        with throwaway_data_folder() as root:
            app = make_legacy_app_folder(root)
            folder = profiles.create_profile("Alice", "secret1")
            self.assertFalse(os.path.exists(os.path.join(folder, "movies.json")))
            self.assertEqual(profiles.legacy_movie_count(app), 3)

    def test_no_legacy_file_means_nothing_to_offer(self):
        with throwaway_data_folder() as root:
            self.assertIsNone(profiles.legacy_movie_count(root))

    def test_failed_import_leaves_no_half_made_profile(self):
        with throwaway_data_folder() as root:
            missing = os.path.join(root, "no-such-app-folder")
            with self.assertRaises(profiles.ProfileError):
                profiles.create_profile("Alice", "secret1", import_legacy_from=missing)
            self.assertEqual(profiles.list_profiles(), [])
            self.assertEqual(os.listdir(os.path.join(root, "profiles")), [])


class DamagedFileTests(unittest.TestCase):
    def test_a_damaged_users_file_is_kept_and_replaced(self):
        with throwaway_data_folder() as root:
            with open(os.path.join(root, "users.json"), "w", encoding="utf-8") as f:
                f.write("{ not json")
            self.assertEqual(profiles.list_profiles(), [])
            self.assertEqual(len(glob.glob(os.path.join(root, "users.damaged-*.json"))), 1)
            profiles.create_profile("Alice", "secret1")
            self.assertIsNotNone(profiles.authenticate("Alice", "secret1"))


class DataFolderTests(unittest.TestCase):
    def test_default_location_is_outside_the_app_folder(self):
        previous = os.environ.pop("MOVIE_TRACKER_DATA", None)
        try:
            self.assertFalse(profiles.data_root().startswith(ROOT))
            self.assertTrue(profiles.data_root().endswith("MovieTracker"))
        finally:
            if previous is not None:
                os.environ["MOVIE_TRACKER_DATA"] = previous


if __name__ == "__main__":
    unittest.main()
