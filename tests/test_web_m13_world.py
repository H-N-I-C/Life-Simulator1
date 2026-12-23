"""M13 B-owned HTTP transport tests: GET /api/world-start-years backed by
C's start_year_choices()/default_start_year(), POST /api/games
world_start_year whitelist forwarding (and omission for the default), a
400 for an out-of-list value, static asset delivery, and the world DOM
suite (node) as a subprocess gate. Real web.server + real GameService on
a temp save dir.

Run: python3 -m unittest tests.test_web_m13_world
"""

import json
import os
import shutil
import subprocess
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

from src.game.content import world as world_content  # noqa: E402


class WorldHttpCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.save_dir = tempfile.mkdtemp(prefix="m13-b-web-")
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

    def test_start_years_endpoint_matches_c_loader(self):
        status, body = self.req("GET", "/api/world-start-years")
        self.assertEqual(status, 200)
        doc = json.loads(body)
        choices = world_content.start_year_choices()
        self.assertEqual(doc["years"], choices)
        self.assertEqual(doc["default"], world_content.default_start_year())
        self.assertTrue(choices, "C's start_years.json must not be empty")
        self.assertIn(doc["default"],
                      [y["year"] for y in doc["years"]])

    def test_start_years_endpoint_falls_back_empty_when_loader_breaks(self):
        fake = types.ModuleType("src.game.content.world")
        with mock.patch.dict(sys.modules,
                             {"src.game.content.world": fake}):
            status, body = self.req("GET", "/api/world-start-years")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"default": None, "years": []})

    def test_new_game_whitelist_forwards_world_start_year_only_when_set(self):
        svc = self.httpd.service
        orig_new_game = svc.new_game
        captured = []

        def spy_new_game(profile, request_id):
            captured.append(dict(profile))
            return orig_new_game(profile, request_id)

        base = {"first_name": "Rowan", "last_name": "Vale",
                "gender": "female", "country": "Australia"}
        chosen = world_content.default_start_year()
        with mock.patch.object(svc, "new_game", side_effect=spy_new_game):
            st1, _ = self.req("POST", "/api/games", {
                **base, "world_start_year": chosen,
                "request_id": "m13-b-year-1"})
            self.assertIn(st1, (200, 201))
            self.assertEqual(captured[-1].get("world_start_year"), chosen)

            st2, _ = self.req("POST", "/api/games", {
                **base, "request_id": "m13-b-year-2"})
            self.assertIn(st2, (200, 201))
            self.assertNotIn("world_start_year", captured[-1])

            st3, _ = self.req("POST", "/api/games", {
                **base, "world_start_year": None,
                "request_id": "m13-b-year-3"})
            self.assertIn(st3, (200, 201))
            self.assertNotIn("world_start_year", captured[-1])

    def test_new_game_rejects_out_of_range_world_start_year(self):
        base = {"first_name": "Rowan", "last_name": "Vale",
                "gender": "female", "country": "Australia"}
        status, body = self.req("POST", "/api/games", {
            **base, "world_start_year": 1500,
            "request_id": "m13-b-year-bad"})
        self.assertEqual(status, 400)
        self.assertIn("world_start_year", body)

    def test_static_module_assets_and_game_html_link_served(self):
        st_js, body_js = self.req("GET",
                                  "/static/features/world/world.js")
        self.assertEqual(st_js, 200)
        self.assertIn("export function mountWorld", body_js)
        st_css, _ = self.req("GET",
                             "/static/features/world/world.css")
        self.assertEqual(st_css, 200)
        st_game, html = self.req("GET", "/game")
        self.assertEqual(st_game, 200)
        self.assertIn("/static/features/world/world.css", html)
        # The overlay host rule lives in the shared theme (freeze ruling 14
        # touch points): panel sits under the sticky header like Justice.
        st_theme, css = self.req("GET", "/static/v2/theme.css")
        self.assertEqual(st_theme, 200)
        self.assertIn(".v2wo-overlay", css)

    def test_world_dom_suite_passes(self):
        dom = os.path.join(ROOT, "tests", "web_v2_world_dom.mjs")
        result = subprocess.run(["node", dom], capture_output=True,
                                text=True, timeout=120)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)
        self.assertIn("23 checks passed", result.stdout)

    def test_openings_condition_note_renders_once(self):
        """M13 (codex review): every opening row carries the same
        condition_note; the list must render it ONCE above the rows, not
        per row. Steady world (note None): no note element at all."""
        script = os.path.join(self.save_dir, "m13_openings_render.mjs")
        with open(script, "w", encoding="utf-8") as f:
            f.write("""import { mountCareers } from %s;
const NOTE = "Downturn: new salaries are 88%% of the usual rate.";
class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase(); this.children = [];
    this.attributes = {}; this.dataset = {}; this._text = "";
    this._classes = new Set(); this.style = {};
  }
  get className() { return [...this._classes].join(" "); }
  set className(v) {
    this._classes = new Set(String(v).split(/\\s+/).filter(Boolean)); }
  get textContent() {
    const p = [];
    if (this._text) p.push(this._text);
    for (const c of this.children) p.push(c.textContent);
    return p.join("");
  }
  set textContent(v) { this.children = []; this._text = String(v); }
  appendChild(n) { n.parent = this; this.children.push(n); return n; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  classList = { add: (...cs) => cs.forEach((c) => this._classes.add(c)),
                remove: (...cs) => cs.forEach((c) => this._classes.delete(c)) };
  query(pred, out = []) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (typeof c.query === "function") c.query(pred, out);
    }
    return out;
  }
}
globalThis.document = {
  createElement: (t) => new El(t),
  createDocumentFragment: () => new El("fragment"),
};
const opening = (note) => ({
  role_id: "electrician", role_label: "Electrician",
  path: "electrical", level: 2,
  employer_id: "voltworks", employer_name: "Voltworks Electrical",
  pay_min: 45760, pay_max: 56320,
  condition_note: note, base_hours: 40,
  requirements: { skills: [{ id: "practical", value: 6,
                             required: 40, met: false }],
                  min_age: 18 },
  eligible: false, reason: "Needs age 18+",
  reason_kind: "requirements",
});
const render = (note) => {
  const root = new El("div");
  mountCareers(root, { sendAction: () => {} }, {
    openings: [opening(note), opening(note), opening(note)],
  });
  const notes = root.query((n) =>
    n.className.split(" ").indexOf("v2cw-cond-note") >= 0);
  const rows = root.query((n) =>
    n.className.split(" ").indexOf("v2cw-opening") >= 0);
  return {
    count: notes.length,
    text: notes.length ? notes[0].textContent : null,
    // every row must be note-free
    rowsWithNote: rows.filter((r) => r.query((n) =>
      n.className.split(" ").indexOf("v2cw-cond-note") >= 0).length).length,
  };
};
console.log(JSON.stringify({ downturn: render(NOTE), steady: render(null) }));
""" % (json.dumps(os.path.join(
                ROOT, "web/static/features/careers/careers.js")),))
        result = subprocess.run(["node", script], capture_output=True,
                                text=True, timeout=120)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)
        out = json.loads(result.stdout.strip().splitlines()[-1])
        note = "Downturn: new salaries are 88% of the usual rate."
        self.assertEqual(out["downturn"]["count"], 1,
                         "identical note on every row renders once, above "
                         "the openings list")
        self.assertEqual(out["downturn"]["text"], note,
                         "server text verbatim, zero client math")
        self.assertEqual(out["downturn"]["rowsWithNote"], 0,
                         "no per-row repetition")
        self.assertEqual(out["steady"]["count"], 0,
                         "steady world (note None): no note element")

    def test_panel_and_header_against_real_world_view(self):
        """Drive a real game through the service: new_game with a chosen
        start year, then six completed age_ups (pending decisions drained
        with free options). The panel must render A's real world_view
        projection verbatim, and the header subtitle must lead with the
        same engine-truth year. Sample fixtures prove the wiring; this
        proves the contract against the real projection."""
        svc = self.httpd.service
        start_year = world_content.default_start_year()
        st = svc.new_game({
            "first_name": "Rowan", "last_name": "Vale",
            "gender": "female", "country": "Australia",
            "world_start_year": start_year}, "m13-b-real-1")
        gid = st["game_id"]

        completed = 0
        for i in range(6):
            st = svc.command(gid, st["revision"],
                             "m13-b-age-%d" % i, "age_up", {})
            pending = st.get("pending_decision")
            n = 0
            while pending:
                free = [o for o in pending["options"] if o.get("enabled")]
                self.assertTrue(free,
                                "pending %r has no free option" %
                                pending.get("id"))
                st = svc.command(
                    gid, st["revision"],
                    "m13-b-drain-%d-%d" % (i, n), "resolve_decision",
                    {"decision_id": pending["id"],
                     "option_id": free[-1]["id"]})
                pending = st.get("pending_decision")
                n += 1
                self.assertLess(n, 25, "decision chain did not drain")
            completed += 1

        world = st.get("world")
        self.assertIsInstance(world, dict,
                              "A must project state.world after migration")
        self.assertIsInstance(world.get("year"), int)
        self.assertEqual(world["year"], start_year + completed,
                         "the clock moves exactly +1 per completed age_up")
        self.assertIn(world.get("state"),
                      ("boom", "steady", "downturn", "recovery"))
        for row in world.get("history", []):
            self.assertIn("year", row)
            self.assertIn("title", row)

        # Render the REAL projection in the actual panel module (node).
        script = os.path.join(self.save_dir, "m13_real_render.mjs")
        with open(script, "w", encoding="utf-8") as f:
            f.write("""import { mountWorld } from %s;
import { headerSubtitle } from %s;
import { readFileSync } from "node:fs";
const world = JSON.parse(readFileSync(process.argv[2], "utf8"));
class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase(); this.children = [];
    this.attributes = {}; this.dataset = {}; this._text = "";
    this._classes = new Set(); this.style = {};
  }
  get className() { return [...this._classes].join(" "); }
  set className(v) {
    this._classes = new Set(String(v).split(/\\s+/).filter(Boolean)); }
  get textContent() {
    const p = [];
    if (this._text) p.push(this._text);
    for (const c of this.children) p.push(c.textContent);
    return p.join("");
  }
  set textContent(v) { this.children = []; this._text = String(v); }
  appendChild(n) { n.parent = this; this.children.push(n); return n; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  classList = { add: (...cs) => cs.forEach((c) => this._classes.add(c)),
                remove: (...cs) => cs.forEach((c) => this._classes.delete(c)) };
  query(pred, out = []) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (typeof c.query === "function") c.query(pred, out);
    }
    return out;
  }
}
globalThis.document = { createElement: (t) => new El(t) };
const root = new El("div");
mountWorld(root, { getState: () => ({ world }) });
const texts = (cls) => root.query((n) =>
  n.className.split(" ").indexOf(cls) >= 0).map((n) => n.textContent);
const out = {
  year: texts("v2wo-year")[0] || null,
  chip: texts("v2wo-chip")[0] || null,
  reason: texts("v2wo-reason")[0] || null,
  rowYears: texts("v2wo-row-year"),
  rowKinds: texts("v2wo-row-kind"),
  rowTitles: texts("v2wo-row-title"),
  rowLines: texts("v2wo-row-line"),
  rowEffects: texts("v2wo-row-effect"),
  header: headerSubtitle({ world, sections: { work: {}, education: {} } }),
  headerNoWorld: headerSubtitle({ sections: { work: {}, education: {} } }),
  fullText: root.textContent,
};
console.log(JSON.stringify(out));
""" % (json.dumps(os.path.join(
                ROOT, "web/static/features/world/world.js")),
                json.dumps(os.path.join(ROOT, "web/static/v2/shell.js"))))
        world_path = os.path.join(self.save_dir, "m13_world.json")
        with open(world_path, "w", encoding="utf-8") as f:
            json.dump(world, f)
        result = subprocess.run(["node", script, world_path],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)
        out = json.loads(result.stdout.strip().splitlines()[-1])

        self.assertEqual(out["year"], str(world["year"]),
                         "panel year renders the real projection")
        self.assertEqual(out["chip"], world["label"])
        self.assertEqual(out["reason"], world["reason_line"])
        hist = world.get("history", [])
        self.assertEqual(len(out["rowYears"]), len(hist))
        for i, row in enumerate(hist):
            self.assertEqual(out["rowYears"][i], str(row["year"]))
            self.assertEqual(out["rowTitles"][i], row.get("title") or "")
            if row.get("line"):
                self.assertEqual(out["rowLines"][i], row["line"])
        # Verbatim contract (freeze Amendment 1): the view sends kind as
        # the display word 'Economy' and effects as finished sentences;
        # the panel renders both verbatim, row by row, in order.
        self.assertEqual(out["rowKinds"],
                         [str(row.get("kind")) for row in hist])
        expected_fx = []
        for row in hist:
            fx = row.get("effects")
            if isinstance(fx, list):
                expected_fx.extend(str(e) for e in fx)
        self.assertEqual(out["rowEffects"], expected_fx)
        # 100 (neutral) percentages are skipped, never shown as sentences.
        self.assertFalse(any("100%" in e for e in out["rowEffects"]))
        self.assertTrue(out["header"].startswith(str(world["year"]) + " ·"),
                        "header subtitle leads with the engine-truth year")
        self.assertFalse(out["headerNoWorld"].startswith(str(world["year"])),
                         "no projection: no year prefix (pre-M13 parity)")
        self.assertNotIn("[object Object]", out["fullText"])
        self.assertNotIn("None", out["fullText"])

    def test_continue_as_keeps_world_year(self):
        """Freeze ruling 10: succession keeps the world clock. A real
        game: adult player with one adult child, forced death through the
        production age_up (death_check mocked), then continue_as — the
        projected world year must be identical and the header subtitle
        leads with it."""
        from unittest import mock
        from src.game.features.family_graph.graph import add_parentage
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.people.classes.person import Person
        from tests.test_game_m12_royalty import make_person

        svc = self.httpd.service
        start_year = world_content.default_start_year()
        st = svc.new_game({
            "first_name": "Rowan", "last_name": "Vale",
            "gender": "female", "country": "Australia",
            "world_start_year": start_year}, "m13-b-cont-1")
        gid = st["game_id"]

        env = svc._load(gid)
        player = env["player"]
        player.age = 45
        child = make_person(Child, "Kid", player.lastname, 20,
                            Gender.Female, mother=player)
        player.relations.append(child)
        player.children.append(child)
        add_parentage(env["graph"], child, player, "biological", "birth",
                      turn=0, birth_order=0)
        svc._save(env)

        revision = svc.get_state(gid)["revision"]
        orig_check = Person.death_check
        with mock.patch.object(
                Person, "death_check", autospec=True,
                side_effect=lambda self: True
                if self.person_id == player.person_id
                else orig_check(self)):
            st = svc.command(gid, revision, "m13-b-cont-age", "age_up", {})
        pending = st.get("pending_decision")
        n = 0
        while pending:
            free = [o for o in pending["options"] if o.get("enabled")]
            self.assertTrue(free)
            st = svc.command(gid, st["revision"], "m13-b-cont-d%d" % n,
                             "resolve_decision",
                             {"decision_id": pending["id"],
                              "option_id": free[-1]["id"]})
            pending = st.get("pending_decision")
            n += 1
            self.assertLess(n, 25)

        self.assertEqual(st.get("status"), "dead")
        year_before = st["world"]["year"]
        cont = svc.command(gid, st["revision"], "m13-b-cont-go",
                           "continue_as", {"target_id": child.person_id})
        self.assertEqual(cont["player_id"], child.person_id)
        self.assertIsInstance(cont.get("world"), dict)
        self.assertEqual(cont["world"]["year"], year_before,
                         "succession keeps the world year (ruling 10)")
        self.assertEqual(cont["world"]["year"],
                         start_year + 1,
                         "exactly one completed age_up moved the clock")


if __name__ == "__main__":
    unittest.main()
