import io
import json
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import accounts
import certificate
import main
from test_api import photo

MARK = {"x": .5, "y": .5, "radius": .06, "mark": "Left cheek", "date": "2026-12-01"}
ADA = {"name": "Ada", "password": "correct horse"}


class TestAccounts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for p in (mock.patch.object(accounts, "FOLDER", self.folder), mock.patch.object(accounts, "COST", 16),      # quick passwords, for tests only
                  mock.patch.dict(accounts.wrong, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.ada = self.join(ADA)

    def join(self, who):
        c = TestClient(main.app)
        self.assertEqual(c.post("/api/account/join", json=who).status_code, 200)
        return c

    def add(self, client, shot=None, **change):
        return client.post("/api/entries", files={"photo": shot or photo()}, data={**MARK, **change})

    def files(self):
        return list(self.folder.glob("photos/*"))

    def test_sign_in_and_out(self):
        self.assertEqual(self.ada.get("/api/account").json(), {"name": "Ada"})
        self.ada.post("/api/account/logout")
        self.assertEqual(self.ada.get("/api/account").json(), {"name": None})
        self.assertEqual(self.ada.get("/api/entries").status_code, 401)
        self.assertEqual(self.ada.post("/api/account/login", json={**ADA, "password": "wrong horse"}).status_code, 401)
        self.assertEqual(self.ada.post("/api/account/login", json={**ADA, "name": "ada"}).json(), {"name": "Ada"})

    def test_logout_ends_the_session_itself(self):
        old = self.ada.cookies["dawn"]
        self.ada.post("/api/account/logout")
        self.assertEqual(TestClient(main.app, cookies={"dawn": old}).get("/api/entries").status_code, 401)

    def test_expired_session(self):
        with mock.patch.object(accounts.time, "time", return_value=accounts.time.time() + (accounts.DAYS + 1) * 86400):
            self.assertEqual(self.ada.get("/api/entries").status_code, 401)

    def test_name_taken_and_weak_password(self):
        c = TestClient(main.app)
        self.assertEqual(c.post("/api/account/join", json={**ADA, "name": "ADA"}).status_code, 409)
        self.assertEqual(c.post("/api/account/join", json={"name": "Bo", "password": "short"}).status_code, 422)

    def test_password_is_not_stored(self):
        self.assertNotIn(ADA["password"].encode(), (self.folder / "dawn.db").read_bytes())
        self.assertNotIn(self.ada.cookies["dawn"].encode(), (self.folder / "dawn.db").read_bytes())

    def test_guessing_is_slowed(self):
        c, bad = TestClient(main.app), {**ADA, "password": "wrong horse"}
        with mock.patch.object(accounts, "TRIES", 3):
            self.assertEqual([c.post("/api/account/login", json=b).status_code for b in (bad, bad, bad, ADA)], [401, 401, 401, 429])

    def test_cookie(self):
        for proto, secure in (("https", True), ("http", False)):
            with self.subTest(proto=proto):
                r = TestClient(main.app).post("/api/account/login", json=ADA, headers={"x-forwarded-proto": proto})
                cookie = r.headers["set-cookie"].lower()
                self.assertIn("httponly", cookie)
                self.assertIn("samesite=strict", cookie)
                self.assertEqual("secure" in cookie, secure)

    def test_save_see_and_delete_a_photo(self):
        exif = Image.Exif()
        exif[271] = "phone"
        big = Image.open(io.BytesIO(photo()[1])).convert("RGB").resize((2000, 2000))
        saved = self.add(self.ada, photo(big, "JPEG", exif=exif)).json()
        self.assertTrue(0.1 < saved["contrast"] < 1 and saved["photo"])
        self.assertEqual(self.ada.get("/api/entries").json(), [saved])
        r = self.ada.get(f"/api/entries/{saved['id']}/photo")
        kept = Image.open(io.BytesIO(r.content))
        self.assertEqual((max(kept.size), len(kept.getexif())), (1600, 0))
        self.assertIn("no-store", r.headers["cache-control"])
        self.assertEqual(self.ada.delete(f"/api/entries/{saved['id']}").status_code, 200)
        self.assertEqual((self.ada.get("/api/entries").json(), self.files()), ([], []))

    def test_people_cannot_reach_each_other(self):
        entry = self.add(self.ada).json()["id"]
        bo = self.join({"name": "Bo", "password": "battery staple"})
        for c, code in ((bo, 404), (TestClient(main.app), 401)):
            self.assertEqual(c.get(f"/api/entries/{entry}/photo").status_code, code)
            self.assertEqual(c.delete(f"/api/entries/{entry}").status_code, code)
        self.assertEqual(bo.get("/api/entries").json(), [])
        self.assertEqual(self.ada.get(f"/api/entries/{entry}/photo").status_code, 200)

    def test_rejected_entries_leave_nothing_behind(self):
        for change in ({"x": 2}, {"mark": "  "}, {"date": (date.today() + timedelta(days=3)).isoformat()},
                       {"x": .2, "y": .2, "radius": .03}):
            with self.subTest(change=change):
                self.assertEqual(self.add(self.ada, **change).status_code, 422)
        with mock.patch.object(accounts, "MAX_ENTRIES", 0):
            self.assertEqual(self.add(self.ada).status_code, 409)
        self.assertEqual((self.ada.get("/api/entries").json(), self.files()), ([], []))

    def test_scores_can_be_moved_in_once(self):
        scores = [{"mark": "Chin", "date": "2026-11-01", "contrast": .4}, {"mark": "Chin", "date": "2026-11-08", "contrast": .35}]
        self.assertEqual([self.ada.post("/api/entries/scores", json=scores).json()["added"] for _ in range(2)], [2, 0])
        self.assertEqual([e["photo"] for e in self.ada.get("/api/entries").json()], [False, False])

    def test_download_can_be_restored(self):
        self.add(self.ada)
        z = zipfile.ZipFile(io.BytesIO(self.ada.get("/api/account/download").content))
        scores = json.loads(z.read("dawn-scores.json"))["scores"]
        self.assertIn(scores[0]["photo"], z.namelist())
        bo = self.join({"name": "Bo", "password": "battery staple"})
        self.assertEqual(bo.post("/api/entries/scores", json=scores).json(), {"added": 1})

    def test_deleting_an_account_removes_everything(self):
        self.add(self.ada)
        self.assertEqual(self.ada.post("/api/account/delete", json={"password": "wrong horse"}).status_code, 403)
        self.assertEqual(len(self.files()), 1)
        self.assertEqual(self.ada.post("/api/account/delete", json={"password": ADA["password"]}).status_code, 200)
        self.assertEqual(self.files(), [])
        self.assertEqual(self.ada.get("/api/entries").status_code, 401)
        self.join(ADA)      # the name is free again

    def test_certificate_is_kept_until_the_address_changes(self):
        one = certificate.make("192.168.1.5", self.folder).read_bytes()
        self.assertEqual(certificate.make("192.168.1.5", self.folder).read_bytes(), one)
        self.assertNotEqual(certificate.make("192.168.1.6", self.folder).read_bytes(), one)


if __name__ == "__main__":
    unittest.main()
