import contextlib
import glob
import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import api  # noqa: E402
import requests  # noqa: E402
import storage  # noqa: E402


@contextlib.contextmanager
def in_temp_folder():
    previous = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            yield folder
        finally:
            os.chdir(previous)


MOVIE = {"Title": "Heat", "Movie_type": "movie", "Favorite": False}


class StorageTests(unittest.TestCase):
    def test_missing_file_gives_empty_list(self):
        with in_temp_folder():
            self.assertEqual(storage.load_movies(), [])

    def test_save_then_load_round_trip_keeps_unicode(self):
        movies = [dict(MOVIE, Title="فیلم من")]
        with in_temp_folder():
            storage.save_movies(movies)
            self.assertEqual(storage.load_movies(), movies)

    def test_save_leaves_no_temp_file_and_keeps_previous_version(self):
        with in_temp_folder() as folder:
            storage.save_movies([MOVIE])
            storage.save_movies([MOVIE, dict(MOVIE, Title="Jaws")])
            self.assertFalse(os.path.exists("movies.json.tmp"))
            with open("movies.json.bak", encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), 1)
            with open("movies.json", encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), 2)

    def test_damaged_file_is_set_aside_not_overwritten(self):
        with in_temp_folder():
            with open("movies.json", "w", encoding="utf-8") as f:
                f.write("[{ this is not json")
            self.assertEqual(storage.load_movies(), [])
            kept = glob.glob("movies.damaged-*.json")
            self.assertEqual(len(kept), 1)
            with open(kept[0], encoding="utf-8") as f:
                self.assertIn("this is not json", f.read())
            # A save after that creates a fresh file and the copy survives.
            storage.save_movies([MOVIE])
            self.assertTrue(os.path.exists(kept[0]))

    def test_file_that_is_not_a_list_is_treated_as_damaged(self):
        with in_temp_folder():
            with open("movies.json", "w", encoding="utf-8") as f:
                f.write('{"a": 1}')
            self.assertEqual(storage.load_movies(), [])
            self.assertEqual(len(glob.glob("movies.damaged-*.json")), 1)


class ApiTests(unittest.TestCase):
    def fake_response(self, payload):
        response = mock.Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = payload
        return response

    def test_title_is_sent_as_a_parameter_so_special_characters_are_safe(self):
        with mock.patch("api.requests.get", return_value=self.fake_response({"Response": "True", "Title": "X"})) as get:
            api.fetch_movie_data("Tom & Jerry #1?")
            kwargs = get.call_args.kwargs
            self.assertEqual(kwargs["params"]["t"], "Tom & Jerry #1?")
            self.assertNotIn("Tom", get.call_args.args[0])

    def test_not_found_returns_none(self):
        with mock.patch("api.requests.get", return_value=self.fake_response({"Response": "False"})):
            self.assertIsNone(api.fetch_movie_data("zzzz"))

    def test_blank_title_returns_none_without_a_request(self):
        with mock.patch("api.requests.get") as get:
            self.assertIsNone(api.fetch_movie_data("   "))
            get.assert_not_called()

    def test_error_cases_return_the_same_strings_as_before(self):
        cases = [
            (requests.exceptions.ConnectionError(), "NO_INTERNET"),
            (requests.exceptions.Timeout(), "TIMEOUT"),
            (requests.exceptions.HTTPError(), "ERROR"),
        ]
        for error, expected in cases:
            with mock.patch("api.requests.get", side_effect=error):
                self.assertEqual(api.fetch_movie_data("Heat"), expected)

    def test_bad_json_returns_error_instead_of_crashing(self):
        response = mock.Mock()
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("not json")
        with mock.patch("api.requests.get", return_value=response):
            self.assertEqual(api.fetch_movie_data("Heat"), "ERROR")

    def test_response_missing_the_response_key_does_not_crash(self):
        with mock.patch("api.requests.get", return_value=self.fake_response({"Title": "X"})):
            self.assertEqual(api.fetch_movie_data("Heat"), {"Title": "X"})


if __name__ == "__main__":
    unittest.main()
