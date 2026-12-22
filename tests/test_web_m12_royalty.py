"""M12 Batch 1 B-owned HTTP transport tests: GET /api/royalty-kingdoms
backed by C's creator_kingdom_options(), POST /api/games royal_origin
whitelist forwarding (and omission for ordinary lives), and static
asset delivery. Real web.server + real GameService on a temp save dir.

Run: python3 -m unittest tests.test_web_m12_royalty
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import web.server as server  # noqa: E402


class RoyaltyHttpCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.save_dir = tempfile.mkdtemp(prefix="m12-b1-web-")
        cls.httpd = server.make_server(0, save_dir=cls.save_dir)
        cls.port = cls.httpd.server_port
        cls.thread = threading.Thread(target=cls.httpd.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.save_dir, ignore_errors=True)

    def req(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data else {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return res.status, res.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    def test_kingdom_options_endpoint_returns_list_and_calls_c_source(self):
        status, body = self.req("GET", "/api/royalty-kingdoms")
        self.assertEqual(status, 200)
        self.assertIsInstance(json.loads(body), list)

        rows = [{"kingdom_id": "aldenreach", "label": "Kingdom of Aldenreach",
                 "house_label": "House Vaelen", "summary": "Mountain custom."}]
        fake = types.ModuleType("src.game.content.royalty")
        fake.creator_kingdom_options = lambda: rows
        with mock.patch.dict(sys.modules, {"src.game.content.royalty": fake}):
            st2, b2 = self.req("GET", "/api/royalty-kingdoms")
        self.assertIn(st2, (200, 201))
        self.assertEqual(json.loads(b2), rows)

    def test_new_game_whitelist_forwards_royal_origin_only_when_set(self):
        svc = self.httpd.service
        orig_new_game = svc.new_game
        captured = []

        def spy_new_game(profile, request_id):
            captured.append(dict(profile))
            return orig_new_game(profile, request_id)

        base = {"first_name": "Rowan", "last_name": "Vale",
                "gender": "female", "country": "Australia"}
        with mock.patch.object(svc, "new_game", side_effect=spy_new_game):
            st1, _ = self.req("POST", "/api/games", {
                **base, "royal_origin": {"kingdom_id": "aldenreach"},
                "request_id": "m12-b1-origin-1"})
            self.assertIn(st1, (200, 201))
            self.assertIn("royal_origin", captured[-1])
            self.assertEqual(captured[-1]["royal_origin"],
                             {"kingdom_id": "aldenreach"})

            st2, _ = self.req("POST", "/api/games", {
                **base, "request_id": "m12-b1-origin-2"})
            self.assertIn(st2, (200, 201))
            self.assertNotIn("royal_origin", captured[-1])

            st3, _ = self.req("POST", "/api/games", {
                **base, "royal_origin": None,
                "request_id": "m12-b1-origin-3"})
            self.assertIn(st3, (200, 201))
            self.assertNotIn("royal_origin", captured[-1])

    def test_static_module_css_and_game_html_link_served(self):
        st_js, body_js = self.req("GET",
                                  "/static/features/royalty/royalty.js")
        self.assertEqual(st_js, 200)
        self.assertIn("export function mountRoyalty", body_js)
        st_css, _ = self.req("GET", "/static/features/royalty/royalty.css")
        self.assertEqual(st_css, 200)
        st_game, html = self.req("GET", "/game")
        self.assertEqual(st_game, 200)
        self.assertIn("/static/features/royalty/royalty.css", html)


if __name__ == "__main__":
    unittest.main()
