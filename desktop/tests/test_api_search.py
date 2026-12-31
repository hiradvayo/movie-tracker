import datetime
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import api  # noqa: E402
import requests  # noqa: E402


def answer(payload):
    response = mock.Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = payload
    return response


ALIENS = {
    "Response": "True",
    "totalResults": "23",
    "Search": [
        {"Title": "Aliens", "Year": "1986", "imdbID": "tt0090605", "Type": "movie", "Poster": "http://x/aliens.jpg"},
        {"Title": "Alien: Isolation", "Year": "2014", "imdbID": "tt3102892", "Type": "game", "Poster": "N/A"},
        {"Title": "Alien", "Year": "1979", "imdbID": "tt0078748", "Type": "movie", "Poster": "http://x/alien.jpg"},
        {"Title": "Alien", "Year": "2099", "imdbID": "tt9999999", "Type": "movie", "Poster": "N/A"},
        {"Title": "Alien Nation", "Year": "1988", "imdbID": "tt0094721", "Type": "movie", "Poster": "http://x/nation.jpg"},
    ],
}


class RankTests(unittest.TestCase):
    def test_exact_titles_first_then_titles_with_posters_then_the_rest(self):
        ranked = api.rank_results("alien", ALIENS["Search"])
        self.assertEqual(
            [(r["Title"], r["Year"]) for r in ranked],
            [("Alien", "1979"), ("Alien", "2099"),             # exact, poster first
             ("Aliens", "1986"), ("Alien Nation", "1988"),     # others with posters
             ("Alien: Isolation", "2014")],                    # no poster, last
        )

    def test_order_is_kept_inside_each_group(self):
        items = [{"Title": f"X{i}", "Poster": "http://p"} for i in range(5)]
        self.assertEqual(api.rank_results("zzz", items), items)

    def test_missing_poster_values_count_as_no_poster(self):
        items = [{"Title": "A", "Poster": None}, {"Title": "B", "Poster": ""}, {"Title": "C", "Poster": "http://p"}]
        self.assertEqual(api.rank_results("q", items)[0]["Title"], "C")


class FindingNewTitlesTests(unittest.TestCase):
    """Fake OMDb: a common name, with the newest one far down the list."""

    def fake(self, url, params, timeout):
        def item(title, year, ident):
            return {"Title": title, "Year": year, "imdbID": ident, "Type": "movie", "Poster": "N/A"}
        if "y" not in params:
            if params["s"] == "The Body":
                return answer({"Response": "True", "totalResults": "516", "Search": [item("The Body", "2012", "tt1")]})
            return answer({"Response": "False", "Error": "Movie not found!"})
        if str(params["y"]) == str(datetime.date.today().year):
            return answer({"Response": "True", "totalResults": "2", "Search": [
                item("The Body", "new", "tt2"), item("How the Body Heals", "new", "tt3")]})
        return answer({"Response": "False", "Error": "Movie not found!"})

    def search(self, text):
        with mock.patch("api.requests.get", side_effect=self.fake):
            return [r["imdbID"] for r in api.search_movies(text)["results"]]

    def test_this_years_title_with_the_same_name_is_on_the_first_page(self):
        self.assertEqual(self.search("The Body"), ["tt1", "tt2"])

    def test_a_year_typed_after_the_name_narrows_the_search(self):
        self.assertEqual(self.search(f"The Body {datetime.date.today().year}"), ["tt2", "tt3"])


class SearchTests(unittest.TestCase):
    def test_sends_the_title_as_a_search_with_the_page_and_encodes_it_safely(self):
        with mock.patch("api.requests.get", return_value=answer(ALIENS)) as get:
            api.search_movies("Tom & Jerry #1?", page=2)
            params = get.call_args.kwargs["params"]
            self.assertEqual((params["s"], params["page"]), ("Tom & Jerry #1?", 2))
            self.assertNotIn("Tom", get.call_args.args[0])

    def test_returns_ranked_results_and_the_total(self):
        with mock.patch("api.requests.get", return_value=answer(ALIENS)):
            found = api.search_movies("alien")
        self.assertEqual(found["total"], 23)
        self.assertEqual(len(found["results"]), 5)
        self.assertEqual(found["results"][0]["imdbID"], "tt0078748")

    def test_nothing_found_is_none(self):
        with mock.patch("api.requests.get", return_value=answer({"Response": "False", "Error": "Movie not found!"})):
            self.assertIsNone(api.search_movies("zzzzzz"))

    def test_too_many_results_is_reported_separately(self):
        with mock.patch("api.requests.get", return_value=answer({"Response": "False", "Error": "Too many results."})):
            self.assertEqual(api.search_movies("a"), "TOO_MANY")

    def test_blank_title_makes_no_request(self):
        with mock.patch("api.requests.get") as get:
            self.assertIsNone(api.search_movies("   "))
            get.assert_not_called()

    def test_error_cases(self):
        cases = [
            (requests.exceptions.ConnectionError(), "NO_INTERNET"),
            (requests.exceptions.Timeout(), "TIMEOUT"),
            (requests.exceptions.HTTPError(), "ERROR"),
        ]
        for error, expected in cases:
            with mock.patch("api.requests.get", side_effect=error):
                self.assertEqual(api.search_movies("alien"), expected)

    def test_unexpected_answers_do_not_crash(self):
        for payload in ({"Response": "True"}, {"Response": "True", "Search": []}, ["not", "a", "dict"]):
            with mock.patch("api.requests.get", return_value=answer(payload)):
                self.assertIn(api.search_movies("alien"), (None, "ERROR"))

    def test_a_bad_total_falls_back_to_the_page_size(self):
        payload = dict(ALIENS, totalResults="many")
        with mock.patch("api.requests.get", return_value=answer(payload)):
            self.assertEqual(api.search_movies("alien")["total"], 5)


class ByIdTests(unittest.TestCase):
    def test_asks_for_the_id(self):
        with mock.patch("api.requests.get", return_value=answer({"Response": "True", "Title": "Alien"})) as get:
            data = api.fetch_movie_by_id(" tt0078748 ")
            self.assertEqual(get.call_args.kwargs["params"]["i"], "tt0078748")
            self.assertEqual(data["Title"], "Alien")

    def test_unknown_id_and_blank_id(self):
        with mock.patch("api.requests.get", return_value=answer({"Response": "False", "Error": "Incorrect IMDb ID."})):
            self.assertIsNone(api.fetch_movie_by_id("tt0"))
        with mock.patch("api.requests.get") as get:
            self.assertIsNone(api.fetch_movie_by_id(""))
            get.assert_not_called()

    def test_errors(self):
        with mock.patch("api.requests.get", side_effect=requests.exceptions.Timeout()):
            self.assertEqual(api.fetch_movie_by_id("tt1"), "TIMEOUT")


if __name__ == "__main__":
    unittest.main()
