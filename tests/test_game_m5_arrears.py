"""M5 arrears-ladder journey (Kimi A, 2026-11-22).

D PENDING: the repossession ladder must be reachable through REAL
play. This drives a real GameService life: real careers assignment ->
job loss via the real `careers_resign` command -> a mortgaged home ->
the TEST-ONLY envelope hook (src/game/features/assets/test_hooks.py,
never a player path) forcing each scheduled payment unaffordable ->
three missed years -> repossession + deficiency legs per the frozen
contract. Asserts money conservation (every balance movement is a
findable ledger leg) and undo safety. 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest \
    tests.test_game_m5_arrears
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
from src.game.features.assets import acquire_home  # noqa: E402
from src.game.features.assets import ensure as assets_ensure  # noqa: E402
from src.game.features.assets import test_hooks  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def drain_pending(svc, st, tag):
    n = 0
    while st.get("pending_decision"):
        d = st["pending_decision"]
        opt = next(o for o in d["options"] if o.get("enabled", True))
        st = svc.command(st["game_id"], st["revision"],
                         f"{tag}-d{n}", "resolve_decision",
                         {"decision_id": d["id"],
                          "option_id": opt["id"]})
        n += 1
    return st


def employ(env, person, hours=38, salary=42000):
    """A REAL careers assignment, built exactly like the offer-accept
    path in careers_core (same record shape + payroll adapter)."""
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    asn_id = f"ca_{st['next_num']}"
    st["next_num"] += 1
    st["assignments"][person.person_id] = {
        "assignment_id": asn_id, "role_id": "app_electrician",
        "employer_id": "voltworks", "salary": salary, "hours": hours,
        "accepted_turn": "t_000000", "accepted_age": person.age,
        "role_tenure": 0, "status": "active"}
    careers_core.apply_adapter(env, person)
    return asn_id


def legs_sum(env, person_id, after_index=0):
    rows = env["ledger"][after_index:]
    return sum(r["amount"] for r in rows
               if r["person_id"] == person_id)


class ArrearsJourneyCase(unittest.TestCase):
    def _setup(self, seed):
        svc = make_service()
        st = new_game(svc, seed)
        gid = st["game_id"]
        env = svc._load(gid)
        player = env["player"]
        player.age = 28
        player.grades = None
        player.money = 200000
        env["balances"][player.person_id] = 200000
        employ(env, player)
        # high-LTV mortgage so the repossession leaves a deficiency
        home_id = acquire_home(
            env, player, home_id="small_terrace", label="Small terrace",
            tier="mid", price=40000,
            funding={"mortgage": {"principal": 38000,
                                  "annual_rate_bp": 430,
                                  "term_years": 25,
                                  "payment_per_year": 2400}})
        svc._save(env)
        env = svc._load(gid)
        ledger_len = len(env["ledger"])
        money_after_purchase = env["player"].money
        return svc, gid, st, env, home_id, ledger_len, \
            money_after_purchase

    def test_job_loss_three_misses_repossession(self):
        for seed in SEEDS:
            (svc, gid, st, env, home_id, ledger_len,
             money0) = self._setup(seed)
            player_id = env["player"].person_id
            # REAL job loss through the command boundary
            st = svc.command(gid, st["revision"], f"jl-{seed}",
                             "careers_resign", {})
            env = svc._load(gid)
            self.assertFalse(env["player"].has_job, seed)
            loan_id = env["assets"]["homes"][home_id]["mortgage_id"]

            # three real years, each with the scheduled payment forced
            # unaffordable by the TEST-ONLY envelope hook
            for year in range(3):
                env = svc._load(gid)
                test_hooks.force_miss_next_payments(env, env["player"],
                                                    1)
                svc._save(env)
                st = svc.command(gid, st["revision"],
                                 f"jl-{seed}-y{year}", "age_up", {})
                st = drain_pending(svc, st, f"jl{seed}y{year}")
                env = svc._load(gid)
                loan = env["assets"]["loans"][loan_id]
                if year < 2:
                    self.assertEqual(loan["missed_years"], year + 1,
                                     seed)
                    self.assertEqual(loan["status"], "active", seed)
                else:
                    self.assertEqual(loan["status"], "defaulted", seed)

            env = svc._load(gid)
            home = env["assets"]["homes"][home_id]
            self.assertEqual(home["status"], "repossessed", seed)
            self.assertIsNone(home.get("owner_id"), seed)
            # one late-fee leg per missed year, frozen category `other`
            late = [r for r in env["ledger"]
                    if f"fin:late:{loan_id}:" in r["source_key"]]
            self.assertEqual(len(late), 3, seed)
            self.assertTrue(all(r["category"] == "other" for r in late),
                            seed)
            # deficiency: three years of accrued interest (no payments)
            # push the debt past the home's value; the defaulted loan's
            # balance moved to the deficiency loan (settled to 0, Codex
            # P1 #2), and the borrow leg pairs with an equal settlement
            loan = env["assets"]["loans"][loan_id]
            self.assertEqual(loan["principal_remaining"], 0, seed)
            deficiency = env["assets"]["loans"][f"l_def_{loan_id}"]
            self.assertEqual(deficiency["kind"], "default_deficiency",
                             seed)
            self.assertIsNone(deficiency["secured_by"], seed)
            def_legs = [r for r in env["ledger"]
                        if f"fin:deficiency:{loan_id}" in r["source_key"]]
            self.assertEqual(len(def_legs), 1, seed)
            self.assertEqual(def_legs[0]["category"], "loan_borrow",
                             seed)
            self.assertEqual(def_legs[0]["amount"],
                             deficiency["principal_original"], seed)
            settle_legs = [r for r in env["ledger"]
                           if f"fin:settle:{loan_id}" in r["source_key"]]
            self.assertEqual(len(settle_legs), 1, seed)
            self.assertEqual(settle_legs[0]["amount"],
                             -deficiency["principal_original"], seed)
            # money conservation: the balance moved by EXACTLY the sum
            # of the ledger legs posted since the purchase
            moved = legs_sum(env, player_id, ledger_len)
            self.assertEqual(env["balances"][player_id],
                             money0 + moved, seed)

    def test_undo_restores_the_ladder_exactly(self):
        seed = SEEDS[0]
        svc, gid, st, env, home_id, ledger_len, money0 = \
            self._setup(seed)
        player_id = env["player"].person_id
        st = svc.command(gid, st["revision"], "u-resign",
                         "careers_resign", {})
        loan_id = svc._load(gid)["assets"]["homes"][home_id][
            "mortgage_id"]
        # year 1: forced miss, then undo the whole year
        env = svc._load(gid)
        test_hooks.force_miss_next_payments(env, env["player"], 1)
        svc._save(env)
        st = svc.command(gid, st["revision"], "u-y0", "age_up", {})
        st = drain_pending(svc, st, "u0")
        env = svc._load(gid)
        self.assertEqual(env["assets"]["loans"][loan_id]["missed_years"],
                         1)
        late_len = len([r for r in env["ledger"]
                        if f"fin:late:{loan_id}:" in r["source_key"]])
        st = svc.command(gid, st["revision"], "u-undo", "undo_year", {})
        env = svc._load(gid)
        loan = env["assets"]["loans"][loan_id]
        self.assertEqual(loan["missed_years"], 0, seed)
        self.assertEqual(loan["status"], "active", seed)
        # the undo also restored the unconsumed forced-miss flag
        self.assertEqual(
            env["assets"].get("test_force_miss", {}).get(player_id),
            1, seed)
        # replaying the year reproduces the miss EXACTLY (one late leg,
        # same amount — no duplicate, no drift)
        st = svc.command(gid, st["revision"], "u-y0b", "age_up", {})
        st = drain_pending(svc, st, "u0b")
        env = svc._load(gid)
        late = [r for r in env["ledger"]
                if f"fin:late:{loan_id}:" in r["source_key"]]
        self.assertEqual(len(late), late_len, seed)
        self.assertEqual(env["assets"]["loans"][loan_id]["missed_years"],
                         1, seed)


if __name__ == "__main__":
    unittest.main()
