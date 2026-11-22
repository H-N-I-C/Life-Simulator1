"""Work-view job label (Kimi A, 2026-11-22).

BACKLOG: after a real careers_apply, state['work'].job_label showed
the legacy 'Generic job'. It must come from the M3 named career —
role label x employer name from the active assignment (the header
renders this verbatim). 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_work_label
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from src.game.service import GameService  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_adult_game(svc, seed):
    st = svc.new_game({"first_name": "Ada", "last_name": "Lee",
                       "gender": "female", "country": "Australia",
                       "seed": seed}, f"wl-{seed}")
    env = svc._load(st["game_id"])
    env["player"].age = 25
    env["player"].grades = None
    env["player"].smarts = 80
    svc._save(env)
    return svc.get_state(st["game_id"])


def grant_skills(svc, gid):
    env = svc._load(gid)
    from src.game.features.skills import state as skills_state
    values = skills_state.values(env, env["player"].person_id)
    values.update({"communication": 60, "practical": 60, "care": 30})
    svc._save(env)


class WorkLabelCase(unittest.TestCase):
    def test_job_label_from_named_career(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_adult_game(svc, seed)
            gid = st["game_id"]
            grant_skills(svc, gid)
            st = svc.get_state(gid)
            st = svc.command(gid, st["revision"], f"wl-a{seed}",
                             "careers_apply",
                             {"role_id": "office_assistant",
                              "employer_id": "meridian"})
            d = st["pending_decision"]
            self.assertIsNotNone(d, seed)
            st = svc.command(gid, st["revision"], f"wl-r{seed}",
                             "resolve_decision",
                             {"decision_id": d["id"],
                              "option_id": "accept"})
            self.assertTrue(st["work"]["employed"], seed)
            # BACKLOG: 'Office assistant · Meridian' — the employer's
            # full content name is 'Meridian Office Group', rendered
            # verbatim (content is the single source)
            self.assertEqual(st["work"]["job_label"],
                             "Office assistant · Meridian Office Group",
                             seed)

    def test_unemployed_and_legacy_fallback(self):
        svc = make_service()
        st = new_adult_game(svc, SEEDS[0])
        # no job: null label
        self.assertIsNone(st["work"]["job_label"])
        self.assertFalse(st["work"]["employed"])
        # employed without careers data (legacy parallel employment):
        # the no-data fallback stays the legacy string
        env = svc._load(st["game_id"])
        env["player"].has_job = True
        env["player"].salary = 30000
        from src.game.features.careers import core as careers_core
        # ensure no assignment exists for the fallback branch
        careers_core.ensure(env)["assignments"].pop(
            env["player"].person_id, None)
        svc._save(env)
        st = svc.get_state(st["game_id"])
        self.assertEqual(st["work"]["job_label"], "Generic job")
        self.assertTrue(st["work"]["employed"])


if __name__ == "__main__":
    unittest.main()
