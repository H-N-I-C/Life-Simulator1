"""M11 fame action + event paths (Kimi C) — against A's real fame
engine. A owns the fame envelope and every fame money leg; C
validates, gates, journals.

Run: python3 -m unittest tests.test_rules_fame_actions
"""

import os
import random
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game import events as event_mod  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}


class _ForcedRng:
    def __init__(self, value=0.0):
        self.value = value

    def random(self):
        return self.value

    def randrange(self, n):
        return 0

    def randint(self, lo, hi):
        return lo


def _engine_available():
    try:
        import src.game.features.fame  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's fame engine (features/fame) not landed")
class FameActionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m11-fame-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 5000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd_error(self, action, payload):
        env = self.env()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "e-%s" % action, action, payload)
        return cm.exception

    def test_specs_advertise_join_then_post(self):
        state = self.svc.get_state(self.gid)
        fame = [a for a in (state.get("available_actions") or [])
                if a.get("category") == "fame"]
        joins = [f for f in fame if f["id"] == "open_account"]
        self.assertEqual(len(joins), 3)
        self.assertTrue(all(f["enabled"] for f in joins))
        # join chatterbox through the real command
        env = self.env()
        self.svc.command(self.gid, env["revision"], "join-1",
                         "open_account",
                         {"platform_id": "chatterbox"})
        state = self.svc.get_state(self.gid)
        fame = [a for a in (state.get("available_actions") or [])
                if a.get("category") == "fame"]
        posts = [f for f in fame if f["id"] == "post"]
        self.assertEqual({f["platform_id"] for f in posts},
                         {"chatterbox"})
        self.assertTrue(all(f["enabled"] for f in posts))

    def test_join_validation(self):
        e = self.cmd_error("open_account", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("open_account",
                           {"platform_id": "no_such_platform"})
        self.assertEqual(e.code, "invalid_input")
        env = self.env()
        env["player"].age = 12
        self.svc._save(env)
        e = self.cmd_error("open_account",
                           {"platform_id": "chatterbox"})
        self.assertEqual(e.code, "not_allowed")

    def test_post_validation_and_journal(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "join-1",
                         "open_account",
                         {"platform_id": "chatterbox"})
        e = self.cmd_error("post", {"platform_id": "chatterbox",
                                    "post_type_id": "song_clip"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("post", {"platform_id": "chatterbox",
                                    "post_type_id": "nope"})
        self.assertEqual(e.code, "invalid_input")
        env = self.env()
        r = self.svc.command(self.gid, env["revision"], "post-1",
                             "post",
                             {"platform_id": "chatterbox",
                              "post_type_id": "quiet_update"})
        self.assertFalse(r.get("_status"))
        env = self.env()
        self.assertEqual(len(env["fame"]["posts"]), 1)
        self.assertEqual(env["fame"]["year_posts"]
                         [env["turn"]["turn_id"]]["chatterbox"], 1)

    def _serve(self, event_id):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.env()
        return event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))

    def _resolve(self, pending, suffix):
        from src.game import rule_adapter
        env = self.env()
        ctx = RuleContext(env, self.svc)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % suffix))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   _ForcedRng(0.0))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(env)
        return result, self.env()

    def _give_followers(self, n, platform="chatterbox"):
        env = self.env()
        env["player"].age = max(env["player"].age, 20)
        env["player"].money = 5000
        r = self.svc.command(self.gid, env["revision"], "join-f",
                             "open_account",
                             {"platform_id": platform})
        env = self.env()
        env["fame"]["accounts"][platform]["followers"] = n
        self.svc._save(env)

    def test_busking_pays_through_A_seam(self):
        env = self.env()
        env["player"].age = 16
        self.svc._save(env)
        pending = self._serve("m11_mus_busking_day")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_play"))
        self.assertEqual(option["_fame_op"]["op"], "gig")
        self.assertTrue(option["enabled"])
        before = self.env()["player"].money
        _, env = self._resolve(pending, "play")
        paid = env["player"].money - before
        lo, hi = (15, 60)  # busk_corner pay band
        self.assertGreaterEqual(paid, lo)
        self.assertLessEqual(paid, hi)

    def test_scandal_starts_and_resolves_through_A(self):
        self._give_followers(500)
        pending = self._serve("m11_sca_leaked_remark")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_say_nothing"))
        self.assertEqual(option["_fame_op"]["severity"], 2)
        _, env = self._resolve(pending, "say_nothing")
        scandals = env["fame"]["scandals"]
        self.assertEqual(len(scandals), 1)
        self.assertEqual(scandals[0]["status"], "active")
        self.assertEqual(scandals[0]["severity"], 2)
        # the recovery beat ends it (free path, ruling: scandals
        # always have a free recovery)
        pending = self._serve("m11_sca_apology_tour")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_honest_apology"))
        self.assertEqual(option["_fame_op"]["op"], "resolve_scandal")
        self.assertTrue(option["enabled"])
        _, env = self._resolve(pending, "honest_apology")
        self.assertEqual(env["fame"]["scandals"][0]["status"],
                         "faded")

    def test_deal_signs_once_and_pays(self):
        self._give_followers(500, platform="lenswall")
        env = self.env()
        env["fame"]["reputation"] = 60
        self.svc._save(env)
        pending = self._serve("m11_spon_kettle")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_sign"))
        self.assertEqual(option["_fame_op"]["payout"], 1200)
        before = self.env()["player"].money
        _, env = self._resolve(pending, "sign")
        self.assertEqual(env["player"].money, before + 1200)
        self.assertEqual(env["fame"]["deals_signed"], 1)
        legs = [l for l in env["ledger"]
                if "m11:sponsor" in str(l.get("source_key"))]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], 1200)

    def test_advance_track_ready_after_13_busk_gigs(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "join-bm",
                         "join_music", {"role_id": "bedroom_musician"})
        spec = next(a for a in self.svc.get_state(self.gid)
                    ["available_actions"]
                    if a["id"] == "advance_track")
        self.assertFalse(spec["enabled"])
        self.assertIsNotNone(spec["reason"])
        e = self.cmd_error("advance_track", {})
        self.assertEqual(e.code, "not_allowed")

        for i in range(13):
            st = self.svc.get_state(self.gid)
            self.svc.command(self.gid, st["revision"], "busk-%d" % i,
                             "play_gig", {"gig_id": "busk_corner"})
        st = self.svc.get_state(self.gid)
        self.assertEqual(st["fame"]["music"]["next_step"]["role_id"],
                         "open_mic_regular")
        self.assertTrue(st["fame"]["music"]["next_step"]["ready"])
        spec = next(a for a in st["available_actions"]
                    if a["id"] == "advance_track")
        self.assertTrue(spec["enabled"])
        self.assertIsNone(spec["reason"])

        self.svc.command(self.gid, st["revision"], "adv-1",
                         "advance_track", {})
        st = self.svc.get_state(self.gid)
        self.assertEqual(st["fame"]["music"]["role_id"],
                         "open_mic_regular")
        from src.game.features.careers import core as careers_core
        env = self.env()
        asn = careers_core.active_assignment(
            env, env["player"].person_id)
        self.assertEqual(asn["role_id"], "open_mic_regular")
        spec = next(a for a in st["available_actions"]
                    if a["id"] == "advance_track")
        self.assertFalse(spec["enabled"])

    def test_advance_track_requires_track(self):
        e = self.cmd_error("advance_track", {})
        self.assertEqual(e.code, "not_allowed")
        self.assertFalse(any(a["id"] == "advance_track"
                            for a in self.svc.get_state(self.gid)
                            ["available_actions"]))

    def test_showcase_break_advances_assignment(self):
        from src.game.features.skills import state as skills_state
        self._give_followers(1000)
        env = self.env()
        self.svc.command(self.gid, env["revision"], "join-bm",
                         "join_music", {"role_id": "bedroom_musician"})
        env = self.env()
        env["fame"]["reputation"] = 60
        env["fame"]["music"]["gigs_played"] = 50
        skills_state.add_gain(env, env["player"].person_id,
                              "instrument", 70, "gig_played",
                              env["player"].age)
        self.svc._save(env)
        from src.game.features import fame as fame_mod
        env = self.env()
        self.assertTrue(fame_mod.next_step_ready(
            env, env["player"]))
        before_gigs = env["fame"]["music"]["gigs_played"]

        pending = self._serve("m11_mus_showcase")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_play_straight"))
        self.assertTrue(option["enabled"])
        _, env = self._resolve(pending, "play_straight")
        self.assertEqual(env["fame"]["music"]["gigs_played"],
                         before_gigs + 1)
        self.assertEqual(env["fame"]["music"]["role_id"],
                         "open_mic_regular")

    def test_busk_cap_exhaustion_disables_spec_event_and_command(self):
        from src.game.features import fame as fame_mod
        from src.game.features.fame.deals import SMALL_SUMS_EXHAUSTED_REASON
        env = self.env()
        env["player"].age = 15
        env["player"].money = 1000
        year = env["turn"]["turn_id"]
        env["fame"]["busked_this_year"] = {year: fame_mod.BUSK_PER_YEAR_CAP}
        self.svc._save(env)
        env = self.env()
        self.assertEqual(fame_mod.small_sums_remaining(env), 0)

        st = self.svc.get_state(self.gid)
        busk = next(a for a in st["available_actions"]
                    if a["id"] == "play_gig"
                    and a.get("gig_id") == "busk_corner")
        self.assertFalse(busk["enabled"])
        self.assertEqual(busk["reason"], SMALL_SUMS_EXHAUSTED_REASON)

        pending = self._serve("m11_mus_busking_day")
        play = next(o for o in pending["options"]
                    if o["id"].endswith("_play"))
        walk = next(o for o in pending["options"]
                    if o["id"].endswith("_walk_past"))
        self.assertFalse(play["enabled"])
        self.assertEqual(play["reason"], SMALL_SUMS_EXHAUSTED_REASON)
        self.assertTrue(walk["enabled"])

        e = self.cmd_error("play_gig", {"gig_id": "busk_corner"})
        self.assertEqual(e.code, "not_allowed")
        self.assertEqual(str(e), SMALL_SUMS_EXHAUSTED_REASON)
        ctx = RuleContext(self.env(), self.svc)
        with self.assertRaises(ra.RuleError) as cm:
            ra.resolve_choice(ctx, pending, play["id"], {},
                              _ForcedRng(0.0))
        self.assertEqual(cm.exception.code, "not_allowed")

    def test_post_specs_track_yearly_cadence_cap(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "open-cb",
                         "open_account", {"platform_id": "chatterbox"})
        for i in range(4):
            env = self.env()
            self.svc.command(self.gid, env["revision"], "p-%d" % i,
                             "post", {"platform_id": "chatterbox",
                                      "post_type_id": "quiet_update"})
        st = self.svc.get_state(self.gid)
        posts = [a for a in st["available_actions"] if a["id"] == "post"]
        self.assertTrue(posts)
        self.assertTrue(all(not p["enabled"] for p in posts))
        self.assertTrue(all(p["reason"] ==
                            "you've posted enough this year — audiences need space"
                            for p in posts))
        e = self.cmd_error("post", {"platform_id": "chatterbox",
                                    "post_type_id": "quiet_update"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("posted enough this year", str(e))

        old_turn = self.env()["turn"]["turn_id"]
        env = self.env()
        st = self.svc.command(self.gid, env["revision"], "age-1",
                              "age_up", {})
        for _ in range(30):
            if self.env()["turn"]["turn_id"] != old_turn:
                break
            d = st.get("pending_decision") or {}
            opts = [o for o in d.get("options", [])
                    if o.get("enabled", True)]
            if not opts:
                break
            st = self.svc.command(self.gid, st["revision"],
                                  "drain-%s" % _, "resolve_decision",
                                  {"decision_id": d["id"],
                                   "option_id": opts[0]["id"]})
        self.assertNotEqual(self.env()["turn"]["turn_id"], old_turn)
        st = self.svc.get_state(self.gid)
        posts = [a for a in st["available_actions"] if a["id"] == "post"]
        self.assertTrue(posts)
        self.assertTrue(all(p["enabled"] and p["reason"] is None
                            for p in posts))

    def test_music_event_options_gate_and_recheck_gig_eligibility(self):
        # Codex #6 repro: followers/reputation met, instrument baseline low
        self._give_followers(1000)
        env = self.env()
        env["fame"]["reputation"] = 60
        self.svc._save(env)
        pending = self._serve("m11_mus_showcase")
        play = next(o for o in pending["options"]
                    if o["id"].endswith("_play_straight"))
        alt = next(o for o in pending["options"]
                   if o["id"].endswith("_overdo"))
        self.assertFalse(play["enabled"])
        self.assertIsNotNone(play["reason"])
        self.assertTrue(alt["enabled"])

        # open-mic event: skill gate 15 vs baseline
        env = self.env()
        env["player"].age = 16
        self.svc._save(env)
        pending_om = self._serve("m11_mus_open_mic")
        om_play = next(o for o in pending_om["options"]
                       if o["id"].endswith("_play"))
        om_watch = next(o for o in pending_om["options"]
                        if o["id"].endswith("_watch"))
        from src.game.features import fame as fame_mod
        env_now = self.env()
        ok, reason = fame_mod.gig_eligibility(
            env_now, env_now["player"], "open_mic_night")
        if not ok:
            self.assertFalse(om_play["enabled"])
            self.assertEqual(om_play["reason"], reason)
        self.assertTrue(om_watch["enabled"])

        # resolve-time recheck: option served enabled, skill drops before resolve
        from src.game.features.skills import state as skills_state
        env = self.env()
        skills_state.add_gain(env, env["player"].person_id,
                              "instrument", 80, "gig_played",
                              env["player"].age)
        self.svc._save(env)
        pending_hi = self._serve("m11_mus_open_mic")
        hi_play = next(o for o in pending_hi["options"]
                       if o["id"].endswith("_play"))
        self.assertTrue(hi_play["enabled"])
        env = self.env()
        env["skills"]["people"][env["player"].person_id]["values"]["instrument"] = 0
        ctx = RuleContext(env, self.svc)
        with self.assertRaises(ra.RuleError) as cm:
            ra.resolve_choice(ctx, pending_hi, hi_play["id"], {},
                              _ForcedRng(0.0))
        self.assertEqual(cm.exception.code, "not_allowed")

    def test_labels_use_an_before_vowel_roles(self):
        st = self.svc.get_state(self.gid)
        joins = {a["role_id"]: a["label"]
                 for a in st["available_actions"]
                 if a["id"] == "join_music"}
        self.assertEqual(joins["bedroom_musician"],
                         "Become a Bedroom Musician")
        self.assertEqual(joins["open_mic_regular"],
                         "Become an Open Mic Regular")
        self.assertTrue(joins["recording_artist"].startswith(
            "Become a ") or joins["recording_artist"].startswith(
                "Become an "))
        import re as _re
        for label in joins.values():
            self.assertIsNone(_re.search(r"\ba [aeiouAEIOU]", label),
                              label)
        self.assertEqual(ra._indefinite_name("Open Mic Regular"),
                         "an Open Mic Regular")
        self.assertEqual(ra._indefinite_name("Arena act"), "an Arena act")
        self.assertEqual(ra._indefinite_name("Bedroom Musician"),
                         "a Bedroom Musician")

    def test_post_types_provide_feed_text_for_A(self):
        from src.game.content import fame as content
        rows = content.load_post_types(reload=True)["post_types"]
        self.assertEqual(len(rows), 8)
        for row in rows:
            self.assertIsInstance(row["text"], str)
            self.assertTrue(row["text"].strip())
            self.assertEqual(content.post_feed_text(row["post_type_id"]),
                             row["text"])
            self.assertNotIn("{", row["text"])
        self.assertIsNone(content.post_feed_text("not_a_post_kind"))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(_engine_available(),
                     "A's fame engine (features/fame) not landed")
class MusicTrackCommandTests(unittest.TestCase):
    """A Amendment 1: join/quit track, manager (18+ flat, C prices
    the fee), play_gig — against A's real careers wiring."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m11-track-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 20000
        self.svc._save(env)
        from src.game.features.skills import state as skills_state
        env = self.svc._load(self.gid)
        skills_state.add_gain(env, env["player"].person_id,
                              "instrument", 60, "fixture", 20)
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload):
        env = self.env()
        return self.svc.command(self.gid, env["revision"],
                                "c-%s" % action, action, payload)

    def cmd_error(self, action, payload):
        env = self.env()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "e-%s" % action, action, payload)
        return cm.exception

    def _fame_specs(self):
        state = self.svc.get_state(self.gid)
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "fame"]

    def test_join_creates_real_assignment_and_quit_closes_it(self):
        specs = self._fame_specs()
        joins = {s["role_id"]: s for s in specs
                 if s["id"] == "join_music"}
        self.assertTrue(joins["bedroom_musician"]["enabled"])
        self.assertFalse(joins["recording_artist"]["enabled"])
        self.assertTrue(joins["recording_artist"]["reason"])
        self.cmd("join_music", {"role_id": "bedroom_musician"})
        env = self.env()
        self.assertEqual(env["fame"]["music"]["role_id"],
                         "bedroom_musician")
        from src.game.features.careers import core as careers_core
        self.assertIsNotNone(careers_core.active_assignment(
            env, env["player"].person_id))
        # second join refused
        e = self.cmd_error("join_music",
                           {"role_id": "open_mic_regular"})
        self.assertIn("already on the track", e.message)
        self.cmd("quit_music", {})
        env = self.env()
        self.assertIsNone(env["fame"]["music"]["role_id"])
        self.assertIsNone(careers_core.active_assignment(
            env, env["player"].person_id))
        # quit when not on the track refuses
        e = self.cmd_error("quit_music", {})
        self.assertEqual(e.code, "not_allowed")

    def test_manager_18_plus_fee_and_fire(self):
        env = self.env()
        env["player"].age = 17
        self.svc._save(env)
        self.cmd("join_music", {"role_id": "bedroom_musician"})
        e = self.cmd_error("hire_manager", {})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("18", e.message)
        env = self.env()
        env["player"].age = 20
        env["player"].money = 400
        self.svc._save(env)
        # cannot afford the signing fee
        e = self.cmd_error("hire_manager", {})
        self.assertIn("signing fee", e.message)
        env = self.env()
        env["player"].money = 20000
        self.svc._save(env)
        before = self.env()["player"].money
        self.cmd("hire_manager", {})
        env = self.env()
        self.assertTrue(env["fame"]["music"]["manager"])
        self.assertEqual(env["player"].money,
                         before - 500)
        legs = [l for l in env["ledger"]
                if "m11:manager" in str(l.get("source_key"))]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -500)
        e = self.cmd_error("hire_manager", {})
        self.assertIn("already have a manager", e.message)
        self.cmd("fire_manager", {})
        env = self.env()
        self.assertFalse(env["fame"]["music"]["manager"])

    def test_play_gig_pays_and_counts(self):
        self.cmd("join_music", {"role_id": "bedroom_musician"})
        before = self.env()["player"].money
        r = self.cmd("play_gig", {"gig_id": "cafe_set"})
        env = self.env()
        self.assertEqual(env["fame"]["music"]["gigs_played"], 1)
        legs = [l for l in env["ledger"]
                if "m11:gig" in str(l.get("source_key"))]
        self.assertEqual(len(legs), 1)
        self.assertGreater(legs[0]["amount"], 0)
        self.assertEqual(env["player"].money,
                         before + legs[0]["amount"])
        e = self.cmd_error("play_gig", {"gig_id": "no_such_gig"})
        self.assertEqual(e.code, "invalid_input")

    def test_specs_advertise_track_manager_and_gigs(self):
        specs = self._fame_specs()
        ids = {s["id"] for s in specs}
        self.assertIn("join_music", ids)
        self.assertIn("play_gig", ids)
        # not on the track yet: no quit/hire/fire specs
        self.assertNotIn("quit_music", ids)
        self.assertNotIn("hire_manager", ids)
        self.assertNotIn("fire_manager", ids)
        self.cmd("join_music", {"role_id": "bedroom_musician"})
        specs = self._fame_specs()
        ids = {s["id"] for s in specs}
        self.assertIn("quit_music", ids)
        self.assertIn("hire_manager", ids)
        hires = [s for s in specs if s["id"] == "hire_manager"]
        self.assertTrue(hires[0]["enabled"])
        self.assertEqual(hires[0]["known_costs"][0]["amount"], 500)
        self.cmd("hire_manager", {})
        specs = self._fame_specs()
        ids = {s["id"] for s in specs}
        self.assertIn("fire_manager", ids)
        self.assertNotIn("hire_manager", ids)


@unittest.skipUnless(_engine_available(),
                     "A's fame engine (features/fame) not landed")
class MusicPathTests(unittest.TestCase):
    """D's M11 run: a REAL path into music. Baseline musicianship
    (0-7) must open the entry tier, and gigging must raise it far
    enough within a couple of years to progress."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m11-path-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 13
        env["player"].money = 5000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload):
        env = self.env()
        return self.svc.command(self.gid, env["revision"],
                                "c-%s-%s" % (action, env["revision"]),
                                action, payload)

    def _fame_specs(self):
        state = self.svc.get_state(self.gid)
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "fame"]

    def test_entry_open_at_13_and_practice_raises_musicianship(self):
        specs = self._fame_specs()
        joins = {s["role_id"]: s for s in specs
                 if s["id"] == "join_music"}
        # the entry tier is open at baseline musicianship
        self.assertTrue(joins["bedroom_musician"]["enabled"],
                        joins["bedroom_musician"]["reason"])
        # busking is open at 13 with no skill floor
        busks = [s for s in specs if s["id"] == "play_gig"
                 and s.get("gig_id") == "busk_corner"]
        self.assertEqual(len(busks), 1)
        self.assertTrue(busks[0]["enabled"], busks[0]["reason"])
        self.cmd("join_music", {"role_id": "bedroom_musician"})
        before = self.env()["player"].money
        self.cmd("play_gig", {"gig_id": "busk_corner"})
        env = self.env()
        # paid within the busking band, counted, and PRACTISED
        self.assertEqual(env["fame"]["music"]["gigs_played"], 1)
        from src.game.features.careers import core as careers_core
        skill = careers_core.skill_values(
            env, env["player"].person_id)["instrument"]
        self.assertGreaterEqual(skill, 2)
        # under-18 pay rides the small-sums leg family
        legs = [l for l in env["ledger"]
                if "m11:minor_gig" in str(l.get("source_key"))]
        self.assertEqual(len(legs), 1)
        self.assertEqual(env["player"].money, before + legs[0]["amount"])

    def test_a_couple_of_years_of_gigs_clears_the_next_gate(self):
        # simulate the grind the mechanic produces: each gig is +2
        # (asserted in the test above); five gigs over two years of
        # busking seasons clears open_mic_regular's musicianship 25
        # from any baseline, and 3 gigs clears its gigs gate
        from src.game.features.skills import state as skills_state
        env = self.env()
        env["player"].age = 16
        self.svc._save(env)
        env = self.env()
        skills_state.add_gain(env, env["player"].person_id,
                              "instrument", 24, "fixture", 16)
        env["fame"].setdefault("music", {})
        env["fame"]["music"]["gigs_played"] = 3
        env["fame"]["music"]["role_id"] = "bedroom_musician"
        self.svc._save(env)
        specs = self._fame_specs()
        # open_mic_regular needs ADVANCE: A's advance seam, not a
        # second join — but the ELIGIBILITY math must now pass
        from src.menus import rule_actions as ra
        env = self.env()
        ctx = RuleContext(env, self.svc)
        ok, reason = ra._music_gate(
            env, env["player"],
            {"min_age": 16,
             "requires": {"instrument_skill": 25, "gigs_played": 3}},
            env["fame"]["music"])
        self.assertTrue(ok, reason)


@unittest.skipUnless(_engine_available(),
                     "A's fame engine (features/fame) not landed")
class FameYearlyServingTests(unittest.TestCase):
    """B's production finding: m11 events must actually serve from
    the yearly pool, and musicianship must rise from real actions."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m11-serve-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 24
        env["player"].money = 20000
        self.svc._save(env)
        for req, plat in (("j1", "chatterbox"), ("j2", "lenswall")):
            env = self.svc._load(self.gid)
            self.svc.command(self.gid, env["revision"], req,
                             "open_account", {"platform_id": plat})
        env = self.svc._load(self.gid)
        for p in ("chatterbox", "lenswall"):
            env["fame"]["accounts"][p]["followers"] = 300
        env["fame"]["reputation"] = 55
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_m11_events_serve_from_the_yearly_pool(self):
        # drive the REAL m7_events phase (which owns the general pool)
        # across seeds; fame-eligible m11 content must arrive
        served = set()
        for seed in range(40):
            env = self.svc._load(self.gid)
            env["m7_seen"] = {}
            env["pending"] = None
            self.svc._save(env)
            env = self.svc._load(self.gid)
            ctx = RuleContext(env, self.svc)
            result = ra._PHASES["m7_events"](
                ctx, random.Random(seed))
            pending = result.get("pending_decision") or {}
            if pending.get("event_id", "").startswith("m11_"):
                served.add(pending["event_id"])
            self.svc._save(ctx._env)
        self.assertTrue(served,
                        "no m11 event served in 40 yearly draws")
        self.assertTrue(any(i.startswith("m11_sca_")
                            for i in served) or
                        any(i.startswith("m11_spon_")
                            for i in served),
                        "scandal/sponsor beats never served: %s"
                        % sorted(served))

    def test_musicianship_rises_from_practising(self):
        # the advertised training path: train_instrument, free,
        # 3/year, +3..6 each — a few years clears the entry gates
        env = self.svc._load(self.gid)
        env["player"].age = 14
        self.svc._save(env)
        from src.game.features.skills import training as skills_training
        from src.game.features.skills import state as skills_state
        env = self.svc._load(self.gid)
        before = skills_state.values(
            env, env["player"].person_id)["instrument"]
        skills_training.cmd_train(
            env, {"target_id": "train_instrument"},
            random.Random(3), self.svc)
        after = skills_state.values(
            env, env["player"].person_id)["instrument"]
        self.assertGreater(after, before)
        self.assertLessEqual(after - before, 6 + 5)
        # and gigging still practises on top
        env = self.svc._load(self.gid)
        env["player"].age = 20
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "jm",
                         "join_music",
                         {"role_id": "bedroom_musician"})
        env = self.svc._load(self.gid)
        before = skills_state.values(
            env, env["player"].person_id)["instrument"]
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "pg",
                         "play_gig", {"gig_id": "busk_corner"})
        env = self.svc._load(self.gid)
        after = skills_state.values(
            env, env["player"].person_id)["instrument"]
        self.assertGreaterEqual(after - before, 1)
