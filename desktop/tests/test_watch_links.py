import os
import sys
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import gui  # noqa: E402


class WatchLinkTests(unittest.TestCase):
    def test_addresses_for_a_simple_title(self):
        links = dict(gui.watch_links("Inception"))
        self.assertEqual(links["Namava"], "https://www.namava.ir/search?query=Inception")
        self.assertEqual(links["Filimo"], "https://www.filimo.com/search/Inception")

    def test_only_namava_and_filimo_for_now(self):
        # Netflix is paused; this test reminds whoever brings it back to update it.
        names = [service for service, _url in gui.watch_links("Inception")]
        self.assertEqual(names, ["Namava", "Filimo"])

    def test_spaces_are_percent_20_never_plus(self):
        title = "Harry Potter and the Deathly Hallows: Part 2"
        for service, url in gui.watch_links(title):
            self.assertNotIn("+", url, service)
            self.assertIn("Harry%20Potter%20and%20the%20Deathly%20Hallows%3A%20Part%202", url, service)

    def test_special_characters_cannot_break_the_address(self):
        for service, url in gui.watch_links("Tom & Jerry #1?"):
            self.assertIn("Tom%20%26%20Jerry%20%231%3F", url, service)
            self.assertNotIn("#", url)
            self.assertLessEqual(url.count("?"), 1, service)

    def test_persian_titles_are_encoded(self):
        encoded = urllib.parse.quote("آرتین", safe="")
        for service, url in gui.watch_links("  آرتین  "):
            self.assertTrue(url.endswith(encoded), service)

    def test_filimo_uses_a_path_not_a_query_string(self):
        url = dict(gui.watch_links("Heat"))["Filimo"]
        self.assertTrue(url.endswith("/search/Heat"))
        self.assertNotIn("?", url)


if __name__ == "__main__":
    unittest.main()
