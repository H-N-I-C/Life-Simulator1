"""M11 fame engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M11/02-contracts-A.md (FROZEN v1) + kickoff
rulings. Real GameService objects; 3 hash seeds. C's content
catalogue is consumed defensively.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m11_fame
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameService  # noqa: E402
from src.game.features.fame import (  # noqa: E402
    open_account, post, has_account, annual_hook, reputation,
    start_scandal, good_press, resolve_scandal, has_active_scandal,
    sign_deal, gig_payout, busk, deals_signed,
    fame_level_at_least, followers_at_least, reputation_at_least,
    ensure_fame, fame_band, total_followers,
    POSTS_PER_PLATFORM_PER_YEAR, BUSK_PER_YEAR_CAP)
from src.game.features.fame import projection as fame_proj  # noqa: E402


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, st):
    return svc._load(st["game_id"])


def setup(svc, seed, age=20, money=5000):
    st = new_game(svc, seed)
    env = load_env(svc, st)
    env["player"].age = age
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return st, env


def run_hook(svc, env, tag):
    from src.game import rule_adapter
    events, money = annual_hook(env, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age, money)
    rule_adapter.journal_events(env, events)
    return events


class AccountCase(unittest.TestCase):
    def test_open_post_cadence_and_growth(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            self.assertTrue(has_account(env, player), seed)
            with self.assertRaises(PermissionError):
                open_account(env, player, platform_id="chatterbox",
                             handle="@again")
            # cadence: exactly POSTS_PER_PLATFORM_PER_YEAR, then 409
            for i in range(POSTS_PER_PLATFORM_PER_YEAR):
                post(env, player, platform_id="chatterbox",
                     post_kind="quiet_update")
            with self.assertRaises(PermissionError):
                post(env, player, platform_id="chatterbox",
                     post_kind="quiet_update")
            # posting without an account refuses
            with self.assertRaises(PermissionError):
                post(env, player, platform_id="other_place",
                     post_kind="quiet_update")
            # growth: a year with posts grows the audience; twin
            # seeds grow identically
            followers0 = total_followers(env)
            env["turn"]["turn_id"] = "t_000002"
            run_hook(svc, env, "g")
            followers1 = total_followers(env)
            self.assertGreater(followers1, followers0, seed)
            svc2 = make_service()
            st2, env2 = setup(svc2, seed)
            p2 = env2["player"]
            open_account(env2, p2, platform_id="chatterbox",
                         handle="@ada.lee")
            for i in range(POSTS_PER_PLATFORM_PER_YEAR):
                post(env2, p2, platform_id="chatterbox",
                     post_kind="quiet_update")
            env2["turn"]["turn_id"] = "t_000002"
            run_hook(svc2, env2, "g2")
            self.assertEqual(total_followers(env2), followers1,
                             seed)

    def test_inactivity_decays_and_bands(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            post(env, player, platform_id="chatterbox",
                 post_kind="quiet_update")
            env["turn"]["turn_id"] = "t_000002"
            run_hook(svc, env, "y1")
            grown = total_followers(env)
            # a silent year decays the audience
            env["turn"]["turn_id"] = "t_000003"
            run_hook(svc, env, "y2")
            self.assertLess(total_followers(env), grown, seed)
            # bands: seed enough followers, the band name follows
            ensure_fame(env)["accounts"]["chatterbox"][
                "followers"] = 120000
            self.assertEqual(fame_band(env), "recognisable", seed)
            self.assertTrue(fame_level_at_least(env, player,
                                                "known"), seed)
            self.assertFalse(fame_level_at_least(env, player,
                                                 "famous"), seed)


class ScandalCase(unittest.TestCase):
    def test_scandal_costs_and_recovery(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            post(env, player, platform_id="chatterbox",
                 post_kind="quiet_update")
            env["turn"]["turn_id"] = "t_000002"
            run_hook(svc, env, "y1")
            followers0 = total_followers(env)
            rep0 = reputation(env, player)
            sid = start_scandal(env, player, kind="fabricated_feud",
                                label="The feud that wasn't",
                                severity=2)
            self.assertTrue(has_active_scandal(env, player), seed)
            self.assertEqual(reputation(env, player),
                             max(0, rep0 - 24), seed)
            self.assertLess(total_followers(env), followers0, seed)
            # the scandal pressures growth and blocks recovery...
            env["turn"]["turn_id"] = "t_000003"
            post(env, player, platform_id="chatterbox",
                 post_kind="quiet_update")
            run_hook(svc, env, "y2")
            self.assertTrue(has_active_scandal(env, player), seed)
            # ...until C's free recovery path resolves it
            resolve_scandal(env, player, sid)
            self.assertFalse(has_active_scandal(env, player), seed)
            rep_low = reputation(env, player)
            good_press(env, player, label="The quiet charity gala")
            self.assertGreater(reputation(env, player), rep_low,
                               seed)

    def test_minor_gates_and_busking(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=15)
            kid = env["player"]
            open_account(env, kid, platform_id="chatterbox",
                         handle="@kid.lee")
            account = ensure_fame(env)["accounts"]["chatterbox"]
            self.assertTrue(account["parental_safety"], seed)
            # minors post (parental framing) but never sign
            post(env, kid, platform_id="chatterbox",
                 post_kind="quiet_update")
            # a platform whose min_age the minor meets opens too
            open_account(env, kid, platform_id="longform_ledger",
                         handle="@kid.ledger")
            self.assertTrue(ensure_fame(env)["accounts"]
                            ["longform_ledger"]["parental_safety"],
                            seed)
            with self.assertRaises(PermissionError):
                sign_deal(env, kid, payout=500,
                          sponsor_label="A brand")
            with self.assertRaises(PermissionError):
                gig_payout(env, kid, amount=200,
                           gig_label="A club set")
            # busking: small sums, capped per year, no contract
            busk(env, kid, amount=120)
            with self.assertRaises(PermissionError):
                busk(env, kid, amount=BUSK_PER_YEAR_CAP)
            legs = [r for r in env["ledger"]
                    if "m11:busk:" in r["source_key"]]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], 120, seed)


class DealsAndCareerCase(unittest.TestCase):
    def test_deal_gig_leaves_and_counter(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            n = sign_deal(env, player, payout=2000,
                          sponsor_label="Original Brand")
            self.assertEqual(n, 1, seed)
            self.assertEqual(deals_signed(env, player), 1, seed)
            gig_payout(env, player, amount=800,
                       gig_label="A festival set")
            sponsors = [r for r in env["ledger"]
                        if "m11:sponsor:1:" in r["source_key"]]
            gigs = [r for r in env["ledger"]
                    if "m11:gig:" in r["source_key"]]
            self.assertEqual(sponsors[0]["amount"], 2000, seed)
            self.assertEqual(gigs[0]["amount"], 800, seed)
            self.assertEqual(player.money, 5000 + 2000 + 800, seed)

    def test_music_track_gate_in_the_careers_authority(self):
        """Ruling 8/1: the MUSIC track lives in Occupation via the
        common careers authority — a role with C's
        fame_requirement consults env['fame']."""
        from src.game.features.careers import core as careers_core
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            roles, _ = careers_core.data()
            role = next(r for r in roles.values()
                        if r.get("path"))
            role = dict(role)
            role["fame_requirement"] = {"followers": 50000}
            _, _, reason = careers_core.check_requirements(
                env, player, role)
            self.assertIn("bigger audience", reason, seed)
            # grow the audience: the gate opens (followers probe)
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            ensure_fame(env)["accounts"]["chatterbox"][
                "followers"] = 60000
            _, eligible, reason = careers_core.check_requirements(
                env, player, role)
            self.assertNotIn("bigger audience", reason or "", seed)

    def test_gig_keys_use_a_dedicated_counter(self):
        """C's bug: two paid gigs with no deal between them collided
        on m11:gig:{deals_signed+1}. The key now rides a dedicated
        per-life gig counter (undo-safe via the envelope)."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25, money=5000)
            player = env["player"]
            # gig, gig, deal, gig — the old key scheme would collide
            # on the third leg (deals_signed still 0 -> both ':1')
            gig_payout(env, player, amount=100, gig_label="First")
            gig_payout(env, player, amount=120, gig_label="Second")
            sign_deal(env, player, payout=2000,
                      sponsor_label="Original Brand")
            gig_payout(env, player, amount=140, gig_label="Third")
            keys = [r["source_key"] for r in env["ledger"]
                    if "m11:gig:" in r["source_key"]]
            self.assertEqual(len(keys), 3, seed)
            self.assertEqual(len(set(keys)), 3, seed)
            amounts = sorted(r["amount"] for r in env["ledger"]
                             if "m11:gig:" in r["source_key"])
            self.assertEqual(amounts, [100, 120, 140], seed)
            # and the envelope counter is what it says
            self.assertEqual(ensure_fame(env)["gig_count"], 3,
                             seed)

    def test_leaves_for_c_events(self):
        from src.game import events as event_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            ensure_fame(env)["accounts"]["chatterbox"][
                "followers"] = 3000
            ctx = event_mod.GameContext(env, svc)
            for tree, want in (
                    ({"kind": "has_account",
                      "platform_id": "chatterbox"}, True),
                    ({"kind": "followers_at_least", "value": 2000},
                     True),
                    ({"kind": "followers_at_least", "value": 4000},
                     False),
                    ({"kind": "fame_level_at_least", "value": "local"},
                     True),
                    ({"kind": "has_active_scandal"}, False)):
                got = event_mod.evaluate_v3_conditions(
                    {"all": [tree]}, ctx, {},
                    actor_id=player.person_id)
                self.assertEqual(got, want, (seed, tree))


class MusicTrackCase(unittest.TestCase):
    """C's wiring request: the music specialist track rides the M3
    careers machinery (real assignments, wage bands, break-driven
    promotion), plus the quit_music and manager appliers."""

    def _grant_skill(self, env, person, value):
        from src.game.features.careers import core as careers_core
        values = careers_core.skill_values(env, person.person_id)
        values["instrument"] = value
        svc_env = env  # skill_values persists into the envelope
        return values

    def test_join_gig_advance_quit_through_real_careers(self):
        from src.game.features.fame import music as music_mod
        from src.game.features.careers import core as careers_core
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=16, money=5000)
            player = env["player"]
            self._grant_skill(env, player, 30)
            # audition path: gigs build the prerequisite counter
            amount, played = music_mod.play_gig(
                env, player, gig_id="busk_corner")
            self.assertIn(amount, range(15, 61), seed)
            self.assertEqual(played, 1, seed)
            for _ in range(2):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            # join at the level whose REAL prerequisites are met
            out = music_mod.join_track(env, player,
                                       role_id="open_mic_regular")
            self.assertEqual(out["role_id"], "open_mic_regular",
                             seed)
            self.assertTrue(player.has_job, seed)
            self.assertTrue(200 <= player.salary <= 2400, seed)
            assignment = careers_core.active_assignment(
                env, player.person_id)
            self.assertEqual(assignment["role_id"],
                             "open_mic_regular", seed)
            # the BREAK promotes: unmet next-step refuses typed 409
            with self.assertRaises(PermissionError):
                music_mod.advance_track(env, player)
            self._grant_skill(env, player, 50)
            # next year's small-sums budget (Claude R2 ruling: once
            # $500 is busked in a year, further under-18 gigs refuse)
            env["turn"]["turn_id"] = f"t_adv_{seed}"
            for _ in range(7):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            # session_musician requires age 18: still gated at 16
            with self.assertRaises(PermissionError):
                music_mod.advance_track(env, player)
            player.age = 18
            out = music_mod.advance_track(env, player)
            self.assertEqual(out["role_id"], "session_musician",
                             seed)
            self.assertTrue(8000 <= player.salary <= 18000, seed)
            past = env["careers"]["past_assignments"][
                player.person_id]
            self.assertEqual(past[-1]["status"], "promoted", seed)
            # quit is always legal and clears the assignment
            music_mod.quit_track(env, player)
            self.assertFalse(player.has_job, seed)
            self.assertIsNone(music_mod.track_state(
                env, player)["role_id"], seed)
            self.assertEqual(music_mod.track_state(
                env, player)["gigs_played"], 10, seed)

    def test_gig_gates_min_age_skill_and_fame(self):
        from src.game.features.fame import music as music_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=17, money=5000)
            player = env["player"]
            self._grant_skill(env, player, 70)
            # the festival stage needs 18 AND 1,000 followers
            with self.assertRaises(PermissionError):
                music_mod.play_gig(env, player,
                                   gig_id="festival_stage")
            player.age = 18
            with self.assertRaises(PermissionError):
                music_mod.play_gig(env, player,
                                   gig_id="festival_stage")
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            ensure_fame(env)["accounts"]["chatterbox"][
                "followers"] = 2000
            amount, _ = music_mod.play_gig(env, player,
                                           gig_id="festival_stage")
            self.assertIn(amount, range(800, 2501), seed)

    def test_manager_gates_pay_boost_and_fire(self):
        from src.game.features.fame import music as music_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=15, money=5000)
            player = env["player"]
            self._grant_skill(env, player, 30)
            music_mod.join_track(env, player,
                                 role_id="bedroom_musician")
            # management is 18+ FLAT
            with self.assertRaises(PermissionError):
                music_mod.hire_manager(env, player)
            player.age = 18
            music_mod.hire_manager(env, player)
            self.assertTrue(music_mod.track_state(
                env, player)["manager"], seed)
            with self.assertRaises(PermissionError):
                music_mod.hire_manager(env, player)
            base = music_mod._band_draw(env, player, [100, 100],
                                        "probe")
            music_mod.fire_manager(env, player)
            self.assertFalse(music_mod.track_state(
                env, player)["manager"], seed)
            with self.assertRaises(PermissionError):
                music_mod.fire_manager(env, player)
            # the manager multiplies gig pay by 5/4
            music_mod.hire_manager(env, player)
            amount, _ = music_mod.play_gig(env, player,
                                           gig_id="busk_corner")
            raw = None
            # recompute the raw draw for this person/gig
            raw = music_mod._band_draw(env, player, [15, 60],
                                       "busk_corner")
            self.assertEqual(amount, raw * 5 // 4, seed)

    def test_minor_gig_leg_and_parental_path(self):
        from src.game.features.fame import music as music_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=14, money=5000)
            kid = env["player"]
            self._grant_skill(env, kid, 10)
            amount, _ = music_mod.play_gig(env, kid,
                                           gig_id="busk_corner")
            legs = [r for r in env["ledger"]
                    if "m11:minor_gig:" in r["source_key"]]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], amount, seed)
            # the track summary projects for the Fame screen
            svc._save(env)
            state = svc.get_state(st["game_id"])
            self.assertIn("music", state["fame"], seed)
            self.assertEqual(state["fame"]["music"]
                             ["gigs_played"], 1, seed)


    def test_feed_and_music_summary_projection(self):
        """B's BACKLOG items: the feed projects the player's OWN
        posts (newest first, capped), the music summary shows
        role/level/next step, and the baseline band is 'unknown'."""
        from src.game.features.fame import music as music_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=20, money=5000)
            player = env["player"]
            # the baseline fame band name (B's chip logic)
            self.assertEqual(fame_band(env), "unknown", seed)
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            for i in range(4):
                post(env, player, platform_id="chatterbox",
                     post_kind=f"quiet_update_{i}")
            env["turn"]["turn_id"] = "t_000002"
            for i in range(4, 6):
                post(env, player, platform_id="chatterbox",
                     post_kind=f"quiet_update_{i}")
            svc._save(env)
            state = svc.get_state(st["game_id"])
            fame = state["fame"]
            feed = fame["feed"]
            self.assertEqual(len(feed), 6, seed)
            # newest first
            kinds = [p["kind"] for p in feed]
            self.assertEqual(kinds,
                             [f"quiet_update_{i}"
                              for i in range(5, -1, -1)], seed)
            for row in feed:
                self.assertIn("platform_label", row, seed)
                self.assertIn("turn", row, seed)
                self.assertIn("engagement", row, seed)
                # unknown/legacy kinds fall back to the stored kind
                self.assertEqual(row["text"], row["kind"], seed)
                self.assertIn("engagement_label", row, seed)
                self.assertTrue(row["line"].startswith(
                    f"{row['kind']} — Chatterbox · "), seed)
            # more posts than the cap: the feed stays bounded at
            # the newest 8 of the 20-stored history (cadence resets
            # with a new turn)
            env["turn"]["turn_id"] = "t_000003"
            for i in range(6, 10):
                post(env, player, platform_id="chatterbox",
                     post_kind=f"quiet_update_{i}")
            env["turn"]["turn_id"] = "t_000004"
            for i in range(10, 14):
                post(env, player, platform_id="chatterbox",
                     post_kind=f"quiet_update_{i}")
            svc._save(env)
            feed = svc.get_state(st["game_id"])["fame"]["feed"]
            self.assertEqual(len(feed), 8, seed)
            self.assertEqual(feed[0]["kind"], "quiet_update_13",
                             seed)
            # the music summary: not on track yet
            music = svc.get_state(st["game_id"])["fame"]["music"]
            self.assertFalse(music["on_track"], seed)
            self.assertEqual(music["level"], 0, seed)
            # join and check role/level/next-step shape
            values = self._grant_skill(env, player, 30)
            for _ in range(3):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            music_mod.join_track(env, player,
                                 role_id="open_mic_regular")
            player.age = 18
            svc._save(env)
            music = svc.get_state(st["game_id"])["fame"]["music"]
            self.assertTrue(music["on_track"], seed)
            self.assertEqual(music["role_label"], "Open Mic Regular",
                             seed)
            self.assertEqual((music["level"], music["levels"]),
                             (2, 5), seed)
            self.assertEqual(music["next_step"]["role_id"],
                             "session_musician", seed)
            self.assertFalse(music["next_step"]["ready"], seed)
            self.assertTrue(music["next_step"]["missing"], seed)
            # meet everything: the next step reads ready
            self._grant_skill(env, player, 50)
            for _ in range(10):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            svc._save(env)
            music = svc.get_state(st["game_id"])["fame"]["music"]
            self.assertTrue(music["next_step"]["ready"], seed)
            self.assertEqual(music["gigs_played"], 13, seed)

    def test_feed_projects_authored_captions_and_labelled_engagement(self):
        """M11 polish (02-contracts-B §1): feed rows carry C's verbatim
        post_feed_text caption plus deterministic likes/comments and a
        ready-to-render line — never the raw kind slug or an unlabelled
        number. Reloading a fresh service projects the identical feed."""
        from src.game.content import fame as content
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=20, money=5000)
            svc._save(env)
            gid = st["game_id"]
            for i, (platform_id, post_type_id) in enumerate((
                    ("chatterbox", "quiet_update"),
                    ("chatterbox", "hot_take"),
                    ("lenswall", "song_clip"))):
                if i in (0, 2):
                    st = svc.command(gid, st["revision"], f"open-{seed}-{i}",
                                     "open_account",
                                     {"platform_id": platform_id,
                                      "handle": f"@{platform_id[:6]}"})
                st = svc.command(gid, st["revision"], f"post-{seed}-{i}",
                                 "post", {"platform_id": platform_id,
                                          "post_type_id": post_type_id})
            feed = st["fame"]["feed"]
            self.assertEqual([r["kind"] for r in feed],
                             ["song_clip", "hot_take", "quiet_update"],
                             seed)
            for row in feed:
                expected_text = content.post_feed_text(row["kind"])
                self.assertTrue(expected_text, seed)
                self.assertEqual(row["text"], expected_text, seed)
                self.assertNotIn("_", row["text"], seed)
                likes, comments = row["likes"], row["comments"]
                self.assertEqual(likes, row["engagement"], seed)
                self.assertEqual(comments, likes // 12, seed)
                expected_eng = (f"{likes:,} likes · {comments:,} comments")
                self.assertEqual(row["engagement_label"], expected_eng,
                                 seed)
                self.assertEqual(
                    row["line"],
                    f"{expected_text} — {row['platform_label']} · "
                    f"{expected_eng}", seed)
                self.assertNotIn("t_000", row["line"], seed)
            # a fresh GameService instance on the same save_dir sees the
            # exact same deterministic feed projection
            reloaded = GameService(svc.save_dir).get_state(gid)
            self.assertEqual(reloaded["fame"]["feed"], feed, seed)
            # singular/plural labels come from the stored engagement int
            env = load_env(svc, st)
            env["fame"]["posts"][0]["engagement"] = 1
            env["fame"]["posts"][1]["engagement"] = 12
            svc._save(env)
            feed2 = svc.get_state(gid)["fame"]["feed"]
            by_id = {r["post_id"]: r for r in feed2}
            self.assertEqual(by_id["p_1"]["engagement_label"],
                             "1 like · 0 comments", seed)
            self.assertEqual(by_id["p_2"]["engagement_label"],
                             "12 likes · 1 comment", seed)


class CodexM11Case(unittest.TestCase):
    """Codex M11: #1 music roles join the common careers authority
    (labels, promotions, the PUBLIC resign path); #3 the small-sums
    cap is the single authority for every under-18 street-money
    route; #4 scandal duration is YEARS (by age); #2 A side, the
    promotion-readiness seam for C's showcase resolver."""

    def _grant_skill(self, env, person, value):
        from src.game.features.careers import core as careers_core
        values = careers_core.skill_values(env, person.person_id)
        values["instrument"] = value
        return values

    def test_music_roles_in_the_common_careers_authority(self):
        """Codex #1 repro: join_music -> real careers_view labels and
        promotion path (no specialist leakage into careers_apply), and
        the PUBLIC careers_resign command neither crashes nor leaves a
        stale track role behind."""
        from src.game.features.careers import core as careers_core
        from src.game.service import GameError
        from src.game.features import fame as fame_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=18, money=5000)
            player = env["player"]
            self._grant_skill(env, player, 10)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"join-{seed}", "join_music",
                             {"role_id": "bedroom_musician"})
            # the work + careers projections carry REAL labels and the
            # next step instead of None / 'no promotion path'
            self.assertEqual(st["work"]["job_label"],
                             "Bedroom Musician · The music circuit",
                             seed)
            assignment = st["careers"]["assignment"]
            self.assertEqual(assignment["role_label"],
                             "Bedroom Musician", seed)
            self.assertEqual(assignment["employer_name"],
                             "The music circuit", seed)
            self.assertEqual(assignment["promotions_to"],
                             ["open_mic_regular"], seed)
            self.assertEqual(assignment["promotion_reason"],
                             careers_core.MUSIC_PROMOTE_REASON, seed)
            # len()/iteration stay the 12 authored roles / 6 employers;
            # indexing resolves the music rows on demand
            roles, employers = careers_core.data()
            self.assertEqual((len(roles), len(employers)), (12, 6),
                             seed)
            self.assertEqual(roles["bedroom_musician"]["label"],
                             "Bedroom Musician", seed)
            self.assertEqual(employers["music_track"]["name"],
                             "The music circuit", seed)
            self.assertEqual(
                roles["open_mic_regular"]["promotions_to"],
                ["session_musician"], seed)
            # specialist roles never enter the ordinary apply flow,
            # even after the music employer row has been projected
            apply_spec = next(a for a in st["available_actions"]
                              if a["id"] == "careers_apply")
            choices = apply_spec["inputs"][0]["choices"]
            self.assertEqual(len(choices), 18, seed)
            self.assertFalse(any("@music_track" in c for c in choices),
                             seed)
            # the ordinary promote command cannot bypass skill/gig gates
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], st["revision"],
                            f"promo-{seed}", "careers_promote",
                            {"role_id": "open_mic_regular"})
            self.assertEqual(ctx.exception.code, "not_allowed", seed)
            self.assertIsNone(load_env(svc, st)["pending"], seed)
            # the PUBLIC resign path no longer crashes, journals the
            # real label, and syncs the track state
            st = svc.command(st["game_id"], st["revision"],
                             f"cr-{seed}", "careers_resign", {})
            self.assertFalse(st["work"]["employed"], seed)
            self.assertIsNone(st["careers"]["assignment"], seed)
            self.assertEqual(st["careers"]["history"][-1]["role_label"],
                             "Bedroom Musician", seed)
            self.assertFalse(st["fame"]["music"]["on_track"], seed)
            self.assertTrue(any(
                "I left my job as Bedroom Musician." in e.get("text", "")
                for e in st["journal"]), seed)
            # rejoining is legal after the public resign
            st = svc.command(st["game_id"], st["revision"],
                             f"rejoin-{seed}", "join_music",
                             {"role_id": "bedroom_musician"})
            self.assertTrue(st["fame"]["music"]["on_track"], seed)
            self.assertEqual(fame_mod.small_sums_remaining(
                load_env(svc, st)), 500, seed)

    def test_music_assignment_dismissed_by_quit_job_syncs_track(self):
        """Codex #1 parity: the legacy quit_job path (reconciled to a
        dismissed music assignment) also clears fame.music.role_id."""
        from src.game.features.careers import core as careers_core
        from src.game.features import fame as fame_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=18, money=5000)
            self._grant_skill(env, env["player"], 30)
            for _ in range(3):
                fame_mod.play_gig(env, env["player"], gig_id="busk_corner")
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"j-{seed}", "join_music",
                             {"role_id": "open_mic_regular"})
            st = svc.command(st["game_id"], st["revision"],
                             f"quit-{seed}", "quit_job", {})
            self.assertFalse(st["work"]["employed"], seed)
            self.assertIsNone(st["careers"]["assignment"], seed)
            self.assertFalse(st["fame"]["music"]["on_track"], seed)
            env = load_env(svc, st)
            self.assertEqual(env["careers"]["past_assignments"]
                             [env["player"].person_id][-1]["status"],
                             "dismissed", seed)
            # rejoining the track works after the reconciled exit
            st = svc.command(st["game_id"], st["revision"],
                             f"rejoin-{seed}", "join_music",
                             {"role_id": "open_mic_regular"})
            self.assertTrue(st["fame"]["music"]["on_track"], seed)

    def test_minor_gig_money_shares_the_busking_cap(self):
        """Codex #3 R2: 50 REAL play_gig busk_corner commands at age 13.
        Earnings stop at exactly $500; once the budget is exhausted,
        every further command refuses typed not_allowed with the exact
        gig_eligibility reason (Claude ruling: no unpaid practice)."""
        from src.game.service import GameError
        from src.game.features import fame as fame_mod
        from src.game.features.fame.deals import (
            SMALL_SUMS_EXHAUSTED_REASON)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=13, money=1000)
            kid = env["player"]
            self._grant_skill(env, kid, 10)
            svc._save(env)
            ok, reason = fame_mod.gig_eligibility(
                load_env(svc, st), kid, "busk_corner")
            self.assertTrue(ok, (seed, reason))
            self.assertIsNone(reason, seed)
            exhausted_at = None
            for i in range(50):
                if exhausted_at is None:
                    before = load_env(svc, st)["player"].money
                    st = svc.command(st["game_id"], st["revision"],
                                     f"gig-{seed}-{i}", "play_gig",
                                     {"gig_id": "busk_corner"})
                    gained = load_env(svc, st)["player"].money - before
                    self.assertGreater(gained, 0, seed)
                    self.assertLessEqual(gained, 60, seed)
                    if fame_mod.small_sums_remaining(
                            load_env(svc, st)) == 0:
                        exhausted_at = i + 1
                else:
                    rev = st["revision"]
                    with self.assertRaises(GameError) as ctx:
                        svc.command(st["game_id"], rev,
                                    f"gig-{seed}-{i}", "play_gig",
                                    {"gig_id": "busk_corner"})
                    self.assertEqual(ctx.exception.code, "not_allowed",
                                     seed)
                    self.assertEqual(ctx.exception.status, 409, seed)
                    self.assertEqual(ctx.exception.message,
                                     SMALL_SUMS_EXHAUSTED_REASON, seed)
                    self.assertEqual(load_env(svc, st)["revision"], rev,
                                     seed)
            self.assertIsNotNone(exhausted_at, seed)
            self.assertLess(exhausted_at, 50, seed)
            env = load_env(svc, st)
            self.assertEqual(env["player"].money, 1500, seed)
            self.assertEqual(env["player"].age, 13, seed)
            self.assertEqual(st["fame"]["music"]["gigs_played"],
                             exhausted_at, seed)
            legs = [r for r in env["ledger"]
                    if "m11:minor_gig:" in r["source_key"]]
            self.assertEqual(len(legs), exhausted_at, seed)
            self.assertEqual(sum(r["amount"] for r in legs), 500, seed)
            self.assertEqual(len({r["source_key"] for r in legs}),
                             len(legs), seed)
            self.assertTrue(all(r["amount"] > 0 for r in legs), seed)
            # query and dispatch agree verbatim once the cap is spent
            self.assertEqual(fame_mod.small_sums_remaining(env), 0, seed)
            ok, reason = fame_mod.gig_eligibility(env, kid, "busk_corner")
            self.assertFalse(ok, seed)
            self.assertEqual(reason, SMALL_SUMS_EXHAUSTED_REASON, seed)
            with self.assertRaises(PermissionError) as bctx:
                busk(env, kid, amount=50)
            self.assertEqual(str(bctx.exception),
                             SMALL_SUMS_EXHAUSTED_REASON, seed)
            # next year's turn resets the budget and re-opens the gate
            env["turn"]["turn_id"] = f"t_next_{seed}"
            self.assertEqual(fame_mod.small_sums_remaining(env), 500,
                             seed)
            self.assertTrue(fame_mod.gig_eligibility(
                env, kid, "busk_corner")[0], seed)

    def test_event_busking_clamps_to_remaining_cap_and_keeps_walk_away(self):
        """Codex #3 R2 event route: m11_mus_busking_day pays only the
        $10 remainder; once exhausted, the event busk op refuses with
        the same not_allowed reason while walk_past stays free."""
        import random as _random
        from src.game import events as event_mod, rule_adapter
        from src.game.context import RuleContext
        from src.game.features import fame as fame_mod
        from src.game.features.fame.deals import (
            SMALL_SUMS_EXHAUSTED_REASON)
        from src.menus import rule_actions
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=13, money=1000)
            kid = env["player"]
            self._grant_skill(env, kid, 10)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"first-{seed}", "play_gig",
                             {"gig_id": "busk_corner"})
            env = load_env(svc, st)
            # leave exactly $10 (below the $15 min draw) of the budget
            busk(env, kid, amount=fame_mod.small_sums_remaining(env) - 10)
            self.assertEqual(fame_mod.small_sums_remaining(env), 10, seed)
            ev = next(e for e in event_mod.EventEngine(
                event_mod.load_event_files()).events
                if e["id"] == "m11_mus_busking_day")
            pending = event_mod.EventEngine.instantiate3(
                ev, env["next_decision_num"], _random.Random(1),
                event_mod.GameContext(env, svc))
            play_opt = next(o for o in pending["options"]
                            if o["id"].endswith("_play"))
            walk_opt = next(o for o in pending["options"]
                            if o["id"].endswith("_walk_past"))
            self.assertTrue(play_opt["enabled"], seed)
            self.assertTrue(walk_opt["enabled"], seed)
            self.assertFalse(walk_opt.get("_cost"), seed)
            before = env["player"].money
            result = rule_actions.resolve_choice(
                RuleContext(env, svc), pending, play_opt["id"], {},
                _random.Random(1))
            rule_adapter.post_money_entries(
                env, svc, env["turn"]["turn_id"], kid.age,
                result.get("money_entries"))
            # the min $15 draw is clamped to the $10 remainder
            self.assertEqual(env["player"].money - before, 10, seed)
            self.assertEqual(fame_mod.small_sums_remaining(env), 0,
                             seed)
            self.assertEqual(env["fame"]["music"]["gigs_played"], 2,
                             seed)
            # a fresh busking event once the cap is spent: play refuses
            # with the exact query reason; walk_past stays free
            exhausted_ev = event_mod.EventEngine.instantiate3(
                ev, env["next_decision_num"] + 1, _random.Random(1),
                event_mod.GameContext(env, svc))
            play_again = next(o for o in exhausted_ev["options"]
                              if o["id"].endswith("_play"))
            walk_again = next(o for o in exhausted_ev["options"]
                              if o["id"].endswith("_walk_past"))
            self.assertTrue(walk_again["enabled"], seed)
            with self.assertRaises(rule_actions.RuleError) as ectx:
                rule_actions.resolve_choice(
                    RuleContext(env, svc), exhausted_ev, play_again["id"],
                    {}, _random.Random(1))
            self.assertEqual(ectx.exception.code, "not_allowed", seed)
            self.assertEqual(ectx.exception.message,
                             SMALL_SUMS_EXHAUSTED_REASON, seed)
            self.assertEqual(env["fame"]["music"]["gigs_played"], 2,
                             seed)
            cash_before_walk = env["player"].money
            walk_result = rule_actions.resolve_choice(
                RuleContext(env, svc), exhausted_ev, walk_again["id"],
                {}, _random.Random(1))
            rule_adapter.post_money_entries(
                env, svc, env["turn"]["turn_id"], kid.age,
                walk_result.get("money_entries"))
            self.assertEqual(env["player"].money, cash_before_walk, seed)

    def test_scandal_duration_is_years_not_commands(self):
        """Codex #4 repro: numeric service-minted turn ids, 4 posts +
        pending resolves each year; the scandal stays active at age
        26 and 27 (2 yearly advances) and only fades at 28."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25, money=5000)
            player = env["player"]
            open_account(env, player, platform_id="chatterbox",
                         handle="@ada.lee")
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"acct-{seed}", "open_account",
                             {"platform_id": "lenswall", "handle": "@ada.lens"})
            env = load_env(svc, st)
            start_turn = env["turn"]["turn_id"]
            self.assertTrue(start_turn.replace("t_", "").isdigit(),
                            start_turn)
            sid = start_scandal(env, player, kind="rumour",
                                label="The rumour", severity=1)
            self.assertEqual(ensure_fame(env)["scandals"][-1][
                "age_at_start"], 25, seed)
            svc._save(env)
            # four posts + a pending resolve per year across three
            # years of REAL age_ups; turn ids stay service-minted
            for year in range(3):
                env = load_env(svc, st)
                for p in range(4):
                    st = svc.command(
                        st["game_id"], st["revision"],
                        f"post-{seed}-{year}-{p}", "post",
                        {"platform_id": "chatterbox",
                         "post_type_id": "quiet_update"})
                st = svc.command(st["game_id"], st["revision"],
                                 f"sc-{seed}-{year}", "age_up", {})
                guard = 0
                while st.get("pending_decision") and guard < 20:
                    d = st["pending_decision"]
                    # the last option is C's free alternative (avoids
                    # the skill-gated gig option tracked in Codex #6)
                    opt = [o for o in d["options"]
                           if o.get("enabled", True)][-1]
                    st = svc.command(st["game_id"], st["revision"],
                                     f"sc-{seed}-{year}-{guard}",
                                     "resolve_decision",
                                     {"decision_id": d["id"],
                                      "option_id": opt["id"]})
                    guard += 1
                env = load_env(svc, st)
                scandal = next(s for s in ensure_fame(env)["scandals"]
                               if s["scandal_id"] == sid)
                # turn ids jumped by >3 per year from commands, yet
                # the scandal only fades after the THIRD birthday
                turn_num = int(env["turn"]["turn_id"].split("_")[-1])
                start_num = int(start_turn.split("_")[-1])
                if year < 2:
                    self.assertEqual(scandal["status"], "active",
                                     (seed, year, turn_num - start_num))
                    self.assertTrue(has_active_scandal(env, player),
                                    seed)
                else:
                    self.assertEqual(scandal["status"], "faded", seed)
                    self.assertGreater(turn_num - start_num, 3, seed)

    def test_next_step_ready_seam(self):
        """Codex #2 (A side): the readiness probe C's showcase
        resolver gates on, as an accessor and a v3 leaf."""
        from src.game.features.fame import music as music_mod
        from src.game import events as event_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=16, money=5000)
            player = env["player"]
            self.assertFalse(music_mod.next_step_ready(env, player),
                             seed)
            self._grant_skill(env, player, 30)
            for _ in range(3):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            music_mod.join_track(env, player,
                                 role_id="open_mic_regular")
            self.assertFalse(music_mod.next_step_ready(env, player),
                             (seed, "session needs 18"))
            player.age = 18
            self.assertFalse(music_mod.next_step_ready(env, player),
                             (seed, "session needs skill 45"))
            self._grant_skill(env, player, 50)
            self.assertFalse(music_mod.next_step_ready(env, player),
                             (seed, "session needs 10 gigs"))
            for _ in range(7):
                music_mod.play_gig(env, player, gig_id="busk_corner")
            self.assertTrue(music_mod.next_step_ready(env, player),
                            seed)
            ctx = event_mod.GameContext(env, svc)
            self.assertTrue(event_mod.evaluate_v3_conditions(
                {"all": [{"kind": "music_next_step_ready"}]},
                ctx, {}, actor_id=player.person_id), seed)
            out = music_mod.advance_track(env, player)
            self.assertEqual(out["role_id"], "session_musician",
                             seed)


class SuccessionMigrationCase(unittest.TestCase):
    def test_fame_does_not_pass_and_migration_is_empty(self):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45)
            parent = env["player"]
            open_account(env, parent, platform_id="chatterbox",
                         handle="@ada.lee")
            post(env, parent, platform_id="chatterbox",
                 post_kind="quiet_update")
            env["turn"]["turn_id"] = "t_000002"
            run_hook(svc, env, "y1")
            followers = total_followers(env)
            self.assertGreater(followers, 0, seed)
            child = Child("Bo", "Lee", Gender.Male, 50, 50)
            child.age = 20
            child.person_id = f"p_heir_m11_{seed}"
            parent.children.append(child)
            parent.relations.append(child)
            graph.add_parentage(env["graph"], child, parent,
                                "biological", "recorded")
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"m11s-{seed}", "continue_as",
                             {"target_id": child.person_id})
            env2 = load_env(svc, st)
            # the heir starts fresh (ruling 5)
            self.assertEqual(total_followers(env2), 0, seed)
            self.assertFalse(has_account(env2, env2["player"]), seed)
            self.assertEqual(reputation(env2, env2["player"]), 50,
                             seed)
            # the life record kept the audience count
            record = env2["life_records"]["entries"][parent.person_id]
            self.assertEqual(record["followers_at_death"],
                             followers, seed)
            # and through the projection
            state = svc.get_state(st["game_id"])
            self.assertEqual(state["fame"]["total_followers"], 0,
                             seed)
            self.assertEqual(state["fame"]["fame_level"], "unknown",
                             seed)

    def test_pre_m11_save_validates_to_empty(self):
        svc = make_service()
        st = new_game(svc, SEEDS[1])
        env = load_env(svc, st)
        del env["fame"]
        svc._save(env)
        env2 = load_env(svc, st)
        self.assertEqual(ensure_fame(env2)["accounts"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["fame"]["accounts"], [])
        self.assertEqual(state["fame"]["fame_level"], "unknown")
        self.assertEqual(state["fame"]["reputation"], 50)


if __name__ == "__main__":
    unittest.main()
