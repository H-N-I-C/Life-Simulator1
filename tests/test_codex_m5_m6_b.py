"""Codex M5+M6 review — items #4, #5, #8 (Kimi A, 2026-11-22).

Source: docs/collab/M5/codex-m5-m6-review.md. #4 consequences carry
owner/life identity, expire on death/succession, and reject mismatched
owners when applying/projecting (real continue_as with a younger heir
+ reload). #5 restarting an abandoned project reactivates the owner's
old record, progress kept. #8 selling/repossessing drops the attached
insurance policies. Codex snippets as tests, 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_codex_m5_m6_b
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from src.game.service import GameError, GameService  # noqa: E402
from src.game.features.projects import (  # noqa: E402
    start_project, abandon_project, record_consequence, apply_due,
    ensure as projects_ensure, ensure_consequences)
from src.game.features.projects import phase as projects_phase  # noqa: E402
from src.game.features.projects import projection as projects_proj  # noqa: E402
from src.game.features.assets import (  # noqa: E402
    acquire_home, insure, sell_asset, test_hooks)
from src.game.features.assets.state import register_car  # noqa: E402
from src.game.features.assets import ensure as assets_ensure  # noqa: E402
from src.game.features.assets import phase as assets_phase  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def run_phase(svc, env, phase_mod):
    from src.game import rule_adapter
    result = phase_mod.run_projects_phase(env, None, svc, None) \
        if phase_mod is projects_phase else \
        assets_phase.run_finance_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


class ConsequenceIdentityCase(unittest.TestCase):
    def test_identity_probe_rejects_mismatched_owner(self):
        """Codex #4 snippet: a consequence recorded by a predecessor
        must not apply against a younger heir."""
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            parent = env["player"]
            parent.age = 30
            cid = record_consequence(
                env, parent, source_key="chain:parent",
                due_age_offset=2, effects={"money": 500},
                journal_text="Parent reward")
            # identity transition (Codex's probe): a younger heir
            heir = svc._load(st["game_id"])["player"]
            heir.person_id = "heir"
            heir.age = 20
            entries, events = [], []
            apply_due(env, heir, 32, entries, events)
            rec = ensure_consequences(env)["entries"][cid]
            self.assertEqual(rec["status"], "expired", seed)
            self.assertEqual(entries, [], seed)
            self.assertEqual(events, [], seed)

    def test_real_continue_as_expires_pending_with_reload(self):
        """Real succession: record at 30 (due 32), die, continue as a
        12-year-old heir; the pending consequence expires, the heir's
        projection shows nothing, and a reload before the due age does
        not resurrect it."""
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            gid = st["game_id"]
            env = svc._load(gid)
            parent = env["player"]
            parent.age = 30
            parent.money = 5000
            env["balances"][parent.person_id] = 5000
            cid = record_consequence(
                env, parent, source_key="chain:inherit_probe",
                due_age_offset=2, effects={"money": 500},
                journal_text="A promise made long ago.")
            child = Child("Bo", "Lee", Gender.Male, 50, 50)
            child.age = 12
            child.person_id = "p_heir_probe"
            parent.children.append(child)
            parent.relations.append(child)
            graph.add_parentage(env["graph"], child, parent,
                                "biological", "recorded")
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(gid, st["revision"], f"cs-{seed}",
                             "continue_as", {"target_id": "p_heir_probe"})
            self.assertEqual(st["status"], "alive", seed)
            env = svc._load(gid)
            rec = ensure_consequences(env)["entries"][cid]
            self.assertEqual(rec["status"], "expired", seed)
            self.assertEqual(rec["owner_id"], parent.person_id, seed)
            self.assertEqual(env["player"].person_id, "p_heir_probe",
                             seed)
            view = projects_proj.projects_view(env)
            self.assertEqual(view["pending_consequences"], [], seed)
            # reload BEFORE the heir could ever reach the due age: the
            # phase still applies nothing and no leg posts
            svc._save(env)
            env = svc._load(gid)
            env["player"].age = 32
            env["turn"]["turn_id"] = "t_cs_032"
            ledger_len = len(env["ledger"])
            result = run_phase(svc, env, projects_phase)
            self.assertEqual(result["money_entries"], [], seed)
            self.assertEqual(len(env["ledger"]), ledger_len, seed)
            rec = ensure_consequences(env)["entries"][cid]
            self.assertEqual(rec["status"], "expired", seed)


class RestartCase(unittest.TestCase):
    def test_restart_resumes_progress(self):
        """Codex #5 snippet: abandon keeps the row; a restart must
        reactivate THAT row at its old progress."""
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 25
            player.grades = None
            payload = dict(catalogue_id="learn_violin", hours_per_week=2)
            pid1 = start_project(env, player, catalogue_id="learn_violin",
                                 label="Violin", required=1000,
                                 hours_per_week=2)
            old = projects_ensure(env)["entries"][pid1]
            old["progress"] = 50
            abandon_project(env, player, pid1)
            pid2 = start_project(env, player, catalogue_id="learn_violin",
                                 label="Violin", required=1000,
                                 hours_per_week=2)
            # Codex repro expected [('active', 50)] — one resumed row
            entries = projects_ensure(env)["entries"]
            self.assertEqual(pid2, pid1, seed)
            self.assertEqual(len(entries), 1, seed)
            self.assertEqual(entries[pid1]["status"], "active", seed)
            self.assertEqual(entries[pid1]["progress"], 50, seed)
            # restart after RELOAD, then a second abandonment later
            svc._save(env)
            env = svc._load(st["game_id"])
            abandon_project(env, env["player"], pid1)
            env["turn"]["turn_id"] = "t_later_001"
            pid3 = start_project(env, env["player"],
                                 catalogue_id="learn_violin",
                                 label="Violin", required=1000,
                                 hours_per_week=4)
            self.assertEqual(pid3, pid1, seed)
            row = projects_ensure(env)["entries"][pid1]
            self.assertEqual(row["status"], "active", seed)
            self.assertEqual(row["progress"], 50, seed)
            self.assertEqual(row["hours_per_week"], 4, seed)


class R3Case(unittest.TestCase):
    """Codex R3: store uniqueness keys on (owner_id, source_key), so a
    successor can record the same authored chain; same-owner
    idempotence/conflict behaviour is unchanged; the proj:csn
    occurrence keys stay collision-free across lives (posting keys are
    turn- and account-namespaced)."""

    def _succeed(self, svc, env, st, parent, heir_age,
                 parentage="biological"):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        child = Child("Bo", "Lee", Gender.Male, 50, 50)
        child.age = heir_age
        child.person_id = f"p_heir_{heir_age}_{parent.person_id[:4]}"
        parent.children.append(child)
        parent.relations.append(child)
        graph.add_parentage(env["graph"], child, parent,
                            parentage, "recorded")
        env["status"] = "dead"
        env["dead_ids"].append(parent.person_id)
        svc._save(env)
        st = svc.command(env["game_id"], st["revision"], f"r3-{heir_age}",
                         "continue_as", {"target_id": child.person_id})
        return st, svc._load(env["game_id"]), child.person_id

    def test_successor_same_chain_different_age(self):
        """Codex store repro: parent at 40 (due 42) -> succeed to a
        20-year-old heir -> the same args must create the HEIR's own
        record (due 22), not raise and not return the expired row."""
        args = dict(source_key="chain:parent", due_age_offset=2,
                    effects={"money": 500}, journal_text="Parent reward")
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            parent = env["player"]
            parent.age = 40
            parent.money = 100000
            env["balances"][parent.person_id] = 100000
            cid_parent = record_consequence(env, parent, **args)
            st, env, heir_id = self._succeed(svc, env, st, parent, 20)
            cid_heir = record_consequence(env, env["player"], **args)
            self.assertNotEqual(cid_heir, cid_parent, seed)
            cs = ensure_consequences(env)["entries"]
            self.assertEqual(cs[cid_parent]["status"], "expired", seed)
            self.assertEqual(cs[cid_parent]["owner_id"],
                             parent.person_id, seed)
            self.assertEqual(cs[cid_heir]["owner_id"], heir_id, seed)
            self.assertEqual(cs[cid_heir]["due_age"], 22, seed)
            self.assertEqual(cs[cid_heir]["status"], "pending", seed)

    def test_successor_same_age_is_still_a_new_record(self):
        """The identical-data case: previously returned the
        predecessor's expired record; now an independent record for
        the heir (same due age, same data, different owner)."""
        args = dict(source_key="chain:parent", due_age_offset=2,
                    effects={"money": 500}, journal_text="Parent reward")
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            parent = env["player"]
            parent.age = 40
            cid_parent = record_consequence(env, parent, **args)
            st, env, heir_id = self._succeed(svc, env, st, parent, 40,
                                             parentage="adoptive")
            cid_heir = record_consequence(env, env["player"], **args)
            self.assertNotEqual(cid_heir, cid_parent, seed)
            cs = ensure_consequences(env)["entries"]
            self.assertEqual(cs[cid_heir]["owner_id"], heir_id, seed)
            self.assertEqual(cs[cid_heir]["due_age"], 42, seed)
            # same-owner rules are untouched: identical -> idempotent,
            # different -> typed conflict
            again = record_consequence(env, env["player"], **args)
            self.assertEqual(again, cid_heir, seed)
            with self.assertRaises(ValueError):
                record_consequence(env, env["player"],
                                   source_key="chain:parent",
                                   due_age_offset=3,
                                   effects={"money": 500},
                                   journal_text="Parent reward")

    def test_occurrence_keys_are_owner_namespaced(self):
        """Both lives record the SAME chain with the SAME due age; each
        fires in its own year as its own leg — the frozen occurrence
        id collides on paper, the posting key (turn + account) does
        not."""
        args = dict(source_key="chain:ns", due_age_offset=2,
                    effects={"money": 500}, journal_text="Namespace")
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            parent = env["player"]
            parent.age = 40
            parent.money = 1000
            env["balances"][parent.person_id] = 1000
            record_consequence(env, parent, **args)
            # parent reaches the due age and the consequence fires
            env["player"].age = 42
            env["turn"]["turn_id"] = "t_parent_42"
            result = run_phase(svc, env, projects_phase)
            self.assertEqual(len(result["money_entries"]), 1, seed)
            parent_money = env["player"].money
            # succession; heir records the same chain at the same age
            st, env, heir_id = self._succeed(svc, env, st, parent, 40)
            env["player"].money = 1000
            env["balances"][heir_id] = 1000
            record_consequence(env, env["player"], **args)
            env["player"].age = 42
            env["turn"]["turn_id"] = "t_heir_42"
            result = run_phase(svc, env, projects_phase)
            self.assertEqual(len(result["money_entries"]), 1, seed)
            # both legs exist, addressed to their own accounts
            legs = [r for r in env["ledger"]
                    if "proj:csn:chain:ns:42" in r["source_key"]]
            self.assertEqual(len(legs), 2, seed)
            self.assertEqual({r["person_id"] for r in legs},
                             {parent.person_id, heir_id}, seed)
            self.assertTrue(all(r["amount"] == 500 for r in legs), seed)
            self.assertEqual(env["balances"][heir_id], 1500, seed)
            self.assertEqual(parent_money, 1500, seed)


class PolicyDropCase(unittest.TestCase):
    def test_sale_drops_policy_and_stops_premiums(self):
        """Codex #8 snippet: a sold car must not keep charging."""
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 25
            player.grades = None
            car = register_car(env, player, label="Car", price=5000)
            policy_id = insure(env, player, car,
                               policy={"premium_per_year": 500})
            sell_asset(env, player, car)
            self.assertNotIn(policy_id, assets_ensure(env)["policies"],
                             seed)
            # another year (and a defensive pass on stale records):
            # no premium leg for the disposed asset
            result = run_phase(svc, env, assets_phase)
            premiums = [e for e in result["money_entries"]
                        if e["occurrence_id"].startswith("fin:premium:")]
            self.assertEqual(premiums, [], seed)

    def test_repossession_drops_policy(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            gid = st["game_id"]
            env = svc._load(gid)
            player = env["player"]
            player.age = 28
            player.grades = None
            player.money = 100000
            env["balances"][player.person_id] = 100000
            home_id = acquire_home(
                env, player, home_id="terrace", label="Terrace",
                tier="mid", price=40000,
                funding={"mortgage": {"principal": 38000,
                                      "annual_rate_bp": 430,
                                      "term_years": 25,
                                      "payment_per_year": 2400}})
            policy_id = insure(env, player, home_id,
                               policy={"premium_per_year": 600})
            loan_id = assets_ensure(env)["homes"][home_id]["mortgage_id"]
            svc._save(env)
            for i in range(3):
                env = svc._load(gid)
                test_hooks.force_miss_next_payments(env, env["player"],
                                                    1)
                svc._save(env)
                st = svc.command(gid, st["revision"], f"rp-{seed}-{i}",
                                 "age_up", {})
                guard = 0
                while st.get("pending_decision") and guard < 20:
                    d = st["pending_decision"]
                    resolved = False
                    for opt in [o for o in d["options"]
                                if o.get("enabled", True)]:
                        try:
                            st = svc.command(
                                gid, st["revision"],
                                f"rp-{seed}-{i}-{guard}",
                                "resolve_decision",
                                {"decision_id": d["id"],
                                 "option_id": opt["id"]})
                            resolved = True
                            break
                        except GameError as e:
                            if e.code != "not_allowed":
                                raise
                    if not resolved:
                        break
                    guard += 1
            env = svc._load(gid)
            self.assertEqual(env["assets"]["homes"][home_id]["status"],
                             "repossessed", seed)
            self.assertNotIn(policy_id, env["assets"]["policies"],
                             seed)
            env["turn"]["turn_id"] = "t_after_rp"
            result = run_phase(svc, env, assets_phase)
            premiums = [e for e in result["money_entries"]
                        if e["occurrence_id"].startswith("fin:premium:")]
            self.assertEqual(premiums, [], seed)


if __name__ == "__main__":
    unittest.main()
