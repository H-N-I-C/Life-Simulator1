"""General phase post-hook resume regression (Kimi A, M11 polish).

Reproduces D's M11 finding (docs/collab/M11/kimi-d-r1.md): when an
earlier post-phase hook in m7_events interrupts the year with a
pending, the remaining hooks (including the M11 fame growth/scandal
seam) must resume and run ONCE in the SAME year after the resolve —
never skipped for the year and never re-running the phase body.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_phase_resume
"""

import os
import random
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameService  # noqa: E402
from src.game import coordinator, events as event_mod  # noqa: E402
from src.game.features.fame import (  # noqa: E402
    open_account, start_scandal, ensure_fame)

SEEDS = [7, 4242, 90210]


def _busking_walk_past_pending(env, svc):
    ev = next(e for e in event_mod.EventEngine(
        event_mod.load_event_files()).events
        if e["id"] == "m11_mus_busking_day")
    pending = event_mod.EventEngine.instantiate3(
        ev, env["next_decision_num"], random.Random(1),
        event_mod.GameContext(env, svc))
    pending["id"] = f"d_{env['next_decision_num']}"
    env["next_decision_num"] += 1
    return pending


class PhaseHookResumeCase(unittest.TestCase):
    def test_interrupted_m7_hook_resumes_remaining_hooks_same_year(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                svc = GameService(tempfile.mkdtemp(
                    dir=os.path.expanduser("~/.lifesim-tmp")))
                st = svc.new_game({
                    "first_name": "Ada", "last_name": "Lee",
                    "gender": "female", "country": "Australia",
                    "seed": seed}, f"c-{seed}")
                gid = st["game_id"]
                env = svc._load(gid)
                player = env["player"]
                player.age = 25
                player.money = 5000
                env["balances"][player.person_id] = 5000
                open_account(env, player, platform_id="chatterbox",
                             handle="@ada.lee")
                sid = start_scandal(env, player, kind="rumour",
                                    label="The rumour", severity=1)
                # 25 - 22 >= SCANDAL_FADE_YEARS: this year's real fame
                # hook MUST fade the scandal if it is not skipped
                ensure_fame(env)["scandals"][-1]["age_at_start"] = 22
                svc._save(env)

                from src.game.features.justice import sentence as \
                    justice_sentence
                from src.game.features.fame import growth as fame_growth
                hook_calls = []
                body_calls = []
                real_justice = justice_sentence.annual_hook
                real_fame = fame_growth.annual_hook

                def pass_through_body(env, ctx, service, rng):
                    # Isolate the post-hook chain from C's random event
                    # sampler so the justice hook is deterministically
                    # the interrupter; the real legacy/justice/fame
                    # hooks all still execute through the coordinator.
                    body_calls.append(env["turn"]["turn_id"])
                    return {
                        "events": [], "money_entries": [],
                        "pending_decision": None,
                        "continuation": {"phase_id": "family_events",
                                         "item_cursor": 0},
                        "finished_turn": False}

                def interrupting_justice(env, service, rng=None):
                    hook_calls.append("justice")
                    events, money = real_justice(env, service, rng)
                    if not env.get("pending"):
                        env["pending"] = _busking_walk_past_pending(
                            env, service)
                    return events, money

                def spying_fame(env, service, rng=None):
                    hook_calls.append("fame")
                    return real_fame(env, service, rng)

                with mock.patch.dict(
                        coordinator._DEFAULT_IMPLS,
                        {"m7_events": pass_through_body}), \
                        mock.patch.object(
                            justice_sentence, "annual_hook",
                            interrupting_justice), \
                        mock.patch.object(
                            fame_growth, "annual_hook", spying_fame):
                    st = svc.command(gid, st["revision"], f"age-{seed}",
                                     "age_up", {})
                    # organic earlier-phase pendings (e.g. m5_events)
                    # may pause the year first; drain them to m7_events
                    pre = 0
                    while st.get("pending_decision") and st[
                            "pending_decision"].get("event_id") \
                            != "m11_mus_busking_day" and pre < 10:
                        self.assertEqual(hook_calls, [], seed)
                        d = st["pending_decision"]
                        opt = [o for o in d["options"]
                               if o.get("enabled", True)][-1]
                        st = svc.command(
                            gid, st["revision"], f"pre-{seed}-{pre}",
                            "resolve_decision",
                            {"decision_id": d["id"],
                             "option_id": opt["id"]})
                        pre += 1
                    # the justice hook interrupted the year BEFORE the
                    # fame hook ran
                    self.assertIsNotNone(st["pending_decision"], seed)
                    self.assertEqual(st["pending_decision"]["event_id"],
                                     "m11_mus_busking_day", seed)
                    self.assertEqual(hook_calls, ["justice"], seed)
                    self.assertEqual(len(body_calls), 1, seed)
                    turn_id = body_calls[0]
                    env = svc._load(gid)
                    self.assertEqual(
                        env["turn"]["cursor"]["phase_id"], "m7_events",
                        seed)
                    self.assertNotIn("m7_events", env["turn"]["done"],
                                     seed)
                    phase_state = env["turn"]["phase_hooks"]["m7_events"]
                    self.assertTrue(phase_state["body"], seed)
                    self.assertEqual(phase_state["done"],
                                     ["legacy", "justice"], seed)
                    sc = next(s for s in env["fame"]["scandals"]
                              if s["scandal_id"] == sid)
                    self.assertEqual(sc["status"], "active", seed)

                    # resolve from a FRESH service instance on the same
                    # save_dir: the stored hook cursor must survive reload
                    resumed_svc = GameService(svc.save_dir)
                    st = resumed_svc.get_state(gid)
                    d = st["pending_decision"]
                    opt = next(o for o in d["options"]
                               if o["id"].endswith("_walk_past"))
                    st = resumed_svc.command(
                        gid, st["revision"], f"walk-{seed}",
                        "resolve_decision",
                        {"decision_id": d["id"], "option_id": opt["id"]})
                    guard = 0
                    while st.get("pending_decision") and guard < 20:
                        d = st["pending_decision"]
                        opt = [o for o in d["options"]
                               if o.get("enabled", True)][-1]
                        st = resumed_svc.command(
                            gid, st["revision"],
                            f"drain-{seed}-{guard}", "resolve_decision",
                            {"decision_id": d["id"],
                             "option_id": opt["id"]})
                        guard += 1

                # the fame hook ran EXACTLY ONCE after the resolve, in
                # the SAME year (the 25->26 advance year_start just
                # made), and the m7_events body never re-ran
                self.assertEqual(hook_calls, ["justice", "fame"], seed)
                self.assertEqual(body_calls, [turn_id], seed)
                env = resumed_svc._load(gid)
                self.assertEqual(env["player"].age, 26, seed)
                sc = next(s for s in env["fame"]["scandals"]
                          if s["scandal_id"] == sid)
                self.assertEqual(sc["status"], "faded", seed)
                self.assertNotIn("phase_hooks", env["turn"], seed)
                self.assertEqual(env["turn"]["cursor"]["phase_id"],
                                 "year_start", seed)


if __name__ == "__main__":
    unittest.main()
