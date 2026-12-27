import base64
import io
import json
import os
import shutil
import tempfile
import unittest

from PIL import Image

import cloud_sync
from cloud_sync import Cloud, CloudError, Sync, poster_to_data_url, poster_to_file
from support_supabase import MockSupabase


def a_picture(path, color=(200, 30, 30), size=(800, 1200)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size, color).save(path, "JPEG")


class CloudTestCase(unittest.TestCase):
    def setUp(self):
        self.server = MockSupabase()
        self.addCleanup(self.server.stop)
        self.folders = []

    def folder(self):
        path = tempfile.mkdtemp()
        self.folders.append(path)
        self.addCleanup(shutil.rmtree, path, True)
        return path

    def client(self):
        return Cloud(self.server.url, "sb_publishable_test")

    def signed_in(self, email="sara@example.com", password="secret1", create=True):
        cloud = self.client()
        if create:
            cloud.sign_up(email, password)
        else:
            cloud.sign_in(email, password)
        return cloud


class AccountTests(CloudTestCase):
    def test_sign_up_signs_in_and_sign_in_works_again(self):
        user = self.client().sign_up("Sara@Example.com", "secret1")
        self.assertEqual(user["email"], "sara@example.com")
        again = self.client().sign_in("sara@example.com", "secret1")
        self.assertEqual(again["id"], user["id"])

    def test_bad_input_is_refused_before_asking_the_server(self):
        for email, password in (("nope", "secret1"), ("a@b.co", "123")):
            with self.assertRaises(CloudError):
                self.client().sign_up(email, password)
        self.assertEqual(self.server.users, [])

    def test_wrong_password_has_a_friendly_message(self):
        self.client().sign_up("sara@example.com", "secret1")
        with self.assertRaises(CloudError) as caught:
            self.client().sign_in("sara@example.com", "wrong-one")
        self.assertEqual(str(caught.exception), "Wrong email or password.")

    def test_duplicate_account_and_email_confirmation(self):
        self.client().sign_up("sara@example.com", "secret1")
        with self.assertRaises(CloudError) as caught:
            self.client().sign_up("sara@example.com", "secret1")
        self.assertIn("already exists", str(caught.exception))

        self.server.confirm_email = True
        self.assertIsNone(self.client().sign_up("kim@example.com", "secret1"))

    def test_unreachable_server_is_reported_as_offline(self):
        cloud = Cloud("http://127.0.0.1:9", "key")
        with self.assertRaises(CloudError) as caught:
            cloud.sign_in("a@b.co", "secret1")
        self.assertTrue(caught.exception.offline)

    def test_configuration_comes_from_environment_or_file(self):
        folder = self.folder()
        self.assertIsNone(cloud_sync.load_config(folder))
        with open(os.path.join(folder, "cloud_config.json"), "w") as file:
            json.dump({"url": "https://x.supabase.co/", "anonKey": "k"}, file)
        self.assertEqual(cloud_sync.load_config(folder), {"url": "https://x.supabase.co", "anonKey": "k"})


class SyncTests(CloudTestCase):
    def test_new_changed_and_deleted_movies_reach_the_account(self):
        cloud = self.signed_in()
        folder = self.folder()
        sync = Sync(cloud, folder)

        sync.record([{"Title": "Heat", "Year": "1995"}, {"Title": "Alien", "Year": "1979"}])
        self.assertTrue(sync.flush())
        self.assertEqual(self.server.titles("sara@example.com"), ["alien", "heat"])

        sync.record([{"Title": "Heat", "Year": "1995", "Favorite": True}])      # Alien deleted, Heat changed
        self.assertTrue(sync.flush())
        self.assertEqual(self.server.titles("sara@example.com"), ["heat"])
        stored = next(r for r in self.server.movies if r["title_key"] == "heat")["movie"]
        self.assertTrue(stored["Favorite"])

    def test_renaming_removes_the_old_row(self):
        cloud = self.signed_in()
        sync = Sync(cloud, self.folder())
        sync.record([{"Title": "Alien"}]); sync.flush()
        sync.record([{"Title": "Alien (1979)"}]); sync.flush()
        self.assertEqual(self.server.titles("sara@example.com"), ["alien (1979)"])

    def test_unchanged_movies_are_not_sent_again(self):
        cloud = self.signed_in()
        sync = Sync(cloud, self.folder())
        sync.record([{"Title": "Heat"}]); sync.flush()
        sent = len(self.server.calls)
        sync.record([{"Title": "Heat"}])
        self.assertEqual(sync.pending(), 0)
        self.assertEqual(len(self.server.calls), sent)

    def test_offline_changes_wait_and_survive_a_restart(self):
        cloud = self.signed_in()
        folder = self.folder()
        sync = Sync(cloud, folder)
        sync.record([{"Title": "Heat"}]); sync.flush()

        self.server.stop()                                        # the connection is gone
        sync.record([{"Title": "Heat"}, {"Title": "Offline Film"}])
        self.assertFalse(sync.flush())
        self.assertEqual(sync.pending(), 1)

        # a new run of the app reads the queue from disk
        self.server = MockSupabase()
        reopened = Sync(Cloud("http://127.0.0.1:9", "k"), folder)
        self.assertEqual(reopened.pending(), 1)

    def test_queue_is_sent_before_pulling_and_pull_is_skipped_while_pending(self):
        cloud = self.signed_in()
        folder = self.folder()
        sync = Sync(cloud, folder)
        sync.record([{"Title": "Mine"}])
        self.assertTrue(sync.pull())                              # sends first, then downloads
        self.assertEqual(self.server.titles("sara@example.com"), ["mine"])

        broken = Sync(Cloud("http://127.0.0.1:9", "k"), self.folder())
        broken.cloud._token = "x"
        broken.state["queue"] = [{"op": "del", "key": "x"}]
        self.assertFalse(broken.pull())                           # offline with changes waiting: nothing overwritten

    def test_pull_gives_a_second_device_the_same_movies(self):
        first = self.signed_in()
        sync_one = Sync(first, self.folder())
        sync_one.record([{"Title": "Heat", "Year": "1995"}, {"Title": "Alien", "Year": "1979"}])
        sync_one.flush()

        second = self.signed_in(create=False)
        folder = self.folder()
        self.assertTrue(Sync(second, folder).pull())
        saved = json.load(open(os.path.join(folder, "movies.json"), encoding="utf-8"))
        self.assertEqual(sorted(m["Title"] for m in saved), ["Alien", "Heat"])
        self.assertEqual(saved[0]["status"], "Later")             # missing fields are filled in

    def test_two_accounts_never_see_each_other(self):
        sara = self.signed_in("sara@example.com")
        omid = self.signed_in("omid@example.com")
        Sync(sara, self.folder()).record([{"Title": "Sara Only"}])
        sync_sara = Sync(sara, self.folder()); sync_sara.record([{"Title": "Sara Only"}]); sync_sara.flush()
        folder = self.folder()
        Sync(omid, folder).pull()
        self.assertEqual(json.load(open(os.path.join(folder, "movies.json"), encoding="utf-8")), [])

    def test_start_up_with_an_empty_list_does_not_wipe_the_account(self):
        cloud = self.signed_in()
        folder = self.folder()
        sync = Sync(cloud, folder)
        sync.record([{"Title": "Heat"}]); sync.flush()

        sync.record([], allow_wipe=False)                         # e.g. movies.json missing at start-up
        self.assertEqual(sync.pending(), 0)
        sync.record([])                                           # the person really deleted the last movie
        sync.flush()
        self.assertEqual(self.server.titles("sara@example.com"), [])

    def test_a_change_the_server_refuses_does_not_block_the_queue(self):
        cloud = self.signed_in()
        sync = Sync(cloud, self.folder())
        cloud.user = {"id": "someone-else", "email": "x"}          # rows for another user: refused (403)
        sync.state["queue"] = [{"op": "put", "key": "bad", "movie": {"Title": "Bad"}}]
        self.assertFalse(sync.flush())                            # 403 is treated as "sign in again"
        self.assertEqual(sync.pending(), 1)


class PosterTests(CloudTestCase):
    def test_poster_file_becomes_a_small_data_address_and_back(self):
        folder = self.folder()
        a_picture(os.path.join(folder, "posters", "Heat.jpg"))
        data = poster_to_data_url(folder, "posters\\Heat.jpg")             # Windows-style name
        self.assertTrue(data.startswith("data:image/jpeg;base64,"))
        image = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1])))
        self.assertLessEqual(max(image.size), cloud_sync.POSTER_MAX_SIDE)

        other = self.folder()
        stored = poster_to_file(other, "Heat", data)
        self.assertEqual(stored, "posters\\Heat.jpg")
        self.assertTrue(os.path.isfile(os.path.join(other, "posters", "Heat.jpg")))

    def test_web_addresses_and_missing_files(self):
        folder = self.folder()
        self.assertEqual(poster_to_data_url(folder, "https://x.test/a.jpg"), "https://x.test/a.jpg")
        self.assertEqual(poster_to_data_url(folder, "posters\\Nope.jpg"), "")
        self.assertEqual(poster_to_data_url(folder, ""), "")

    def test_posters_travel_with_the_movie_between_two_computers(self):
        cloud = self.signed_in()
        one = self.folder()
        a_picture(os.path.join(one, "posters", "Heat.jpg"))
        sync = Sync(cloud, one)
        sync.record([{"Title": "Heat", "Poster": "posters\\Heat.jpg"}]); sync.flush()

        two = self.folder()
        Sync(self.signed_in(create=False), two).pull()
        saved = json.load(open(os.path.join(two, "movies.json"), encoding="utf-8"))[0]
        self.assertEqual(saved["Poster"], "posters\\Heat.jpg")
        self.assertTrue(os.path.isfile(os.path.join(two, "posters", "Heat.jpg")))

    def test_downloading_a_web_poster_uses_the_http_helper_and_survives_failure(self):
        class Fake:
            def get(self, url, timeout=None):
                raise RuntimeError("no network")

        self.assertEqual(poster_to_file(self.folder(), "Heat", "https://x.test/a.jpg", http=Fake()), "")


if __name__ == "__main__":
    unittest.main()
