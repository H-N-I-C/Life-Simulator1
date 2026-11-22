"""M6 life-scoping: projects and outcomes belong to one life (Kimi C).

Codex re-review R1/R2 pinned via REAL succession:
- R1: a deceased parent's ACTIVE project must not block the heir from
  starting the same catalogue id (the duplicate-active gate filters by
  owner).
- R2: completion outcomes only count the ACTING player's completed
  records, and m6_outcomes_served is per person_id — an unserved
  parent completion never addresses the heir, and a parent-served
  outcome never suppresses the heir's own completion.

Run: python3 -m unittest tests.test_rules_m6_succession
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

from src.game.service import GameService  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.game.features.projects import state as projects_state  # noqa: E402
from src.game.features.family_graph import graph  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.child import Child  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}


def _fresh(svc_tag):
    svc = GameService(tempfile.mkdtemp(
        prefix="lifesim-m6-succ-", dir=os.environ["TMPDIR"]))
    st = svc.new_game(dict(PROFILE), svc_tag)
    env = svc._load(st["game_id"])
    p = env["player"]
    p.age, p.money = 40, 100000
    env["balances"][p.person_id] = p.money
    env["turn"]["turn_id"] = "t_probe"
    return svc, env, p


def _succeed(svc, env, parent):
    child = Child("Bo", "Lee", Gender.Male, 50, 50)
    child.age, child.person_id = 20, "p_heir_probe"
    parent.children.append(child)
    parent.relations.append(child)
    graph.add_parentage(env["graph"], child, parent, "biological",
                        "recorded")
    env["status"] = "dead"
    env["dead_ids"].append(parent.person_id)
    svc._save(env)
    svc.command(env["game_id"], env["revision"], "succession",
                "continue_as", {"target_id": child.person_id})
    return svc._load(env["game_id"])


class SuccessionScopeTests(unittest.TestCase):
    def test_r1_heir_can_start_parents_active_project(self):
        svc, env, parent = _fresh(self.id())
        ra.cmd_start_project(RuleContext(env, svc), parent,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        svc._save(env)
        env = _succeed(svc, env, parent)
        heir = env["player"]
        self.assertEqual(heir.person_id, "p_heir_probe")
        # the spec is enabled for the heir
        spec = next(s for s in ra.project_specs(RuleContext(env, svc))
                    if s.get("catalogue_id") == "learn_violin")
        self.assertTrue(spec["enabled"], spec["reason"])
        # and dispatch succeeds — the heir owns a NEW record
        ra.cmd_start_project(RuleContext(env, svc), heir,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        svc._save(env)
        env = svc._load(env["game_id"])
        active = [e for e in
                  (env.get("projects") or {}).get("entries", {}).values()
                  if e.get("status") == "active"]
        owners = {e.get("owner_id") for e in active}
        self.assertIn("p_heir_probe", owners)

    def test_r2_parent_completion_never_addresses_heir(self):
        svc, env, parent = _fresh(self.id())
        ra.cmd_start_project(RuleContext(env, svc), parent,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        pid = next(e["project_id"] for e in
                   env["projects"]["entries"].values()
                   if e.get("status") == "active")
        # complete via A's real applier, OUTCOME LEFT UNSERVED
        projects_state.progress(env, parent, pid, 9999)
        projects_state.complete_project(env, parent, pid,
                                        "prj_out_learn_violin")
        svc._save(env)
        env = _succeed(svc, env, parent)
        result = ra.m6_outcomes_phase(RuleContext(env, svc),
                                      random.Random(1))
        self.assertIsNone(result.get("pending_decision"),
                          "the deceased's unserved completion must not "
                          "serve an outcome to the heir")
        served = env.get("m6_outcomes_served") or {}
        if isinstance(served, dict):
            self.assertNotIn("prj_out_learn_violin",
                             served.get("p_heir_probe") or [])

    def test_r2_heir_own_completion_outcome_not_suppressed(self):
        svc, env, parent = _fresh(self.id())
        ra.cmd_start_project(RuleContext(env, svc), parent,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        pid = next(e["project_id"] for e in
                   env["projects"]["entries"].values()
                   if e.get("status") == "active")
        projects_state.progress(env, parent, pid, 9999)
        projects_state.complete_project(env, parent, pid,
                                        "prj_out_learn_violin")
        # parent serves their own outcome
        ra.m6_outcomes_phase(RuleContext(env, svc), random.Random(1))
        svc._save(env)
        env = _succeed(svc, env, parent)
        heir = env["player"]
        # the heir completes their own violin project
        ra.cmd_start_project(RuleContext(env, svc), heir,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        pid2 = next(e["project_id"] for e in
                    env["projects"]["entries"].values()
                    if e.get("status") == "active"
                    and e.get("owner_id") == "p_heir_probe")
        projects_state.progress(env, heir, pid2, 9999)
        projects_state.complete_project(env, heir, pid2,
                                        "prj_out_learn_violin")
        svc._save(env)
        env = svc._load(env["game_id"])
        result = ra.m6_outcomes_phase(RuleContext(env, svc),
                                      random.Random(1))
        pending = result.get("pending_decision")
        self.assertIsNotNone(pending)
        self.assertEqual(pending["event_id"], "prj_out_learn_violin",
                         "the heir's own completion must serve its "
                         "outcome even though the parent served theirs")
        svc._save(env)
        # and it fires once for the heir
        env2 = svc._load(env["game_id"])
        result2 = ra.m6_outcomes_phase(RuleContext(env2, svc),
                                       random.Random(1))
        self.assertIsNone(result2.get("pending_decision"))


if __name__ == "__main__":
    unittest.main()


class R3OwnerKeyedHookTests(unittest.TestCase):
    """R3 C side: the second-abandon hook guard is keyed by
    (owner_id, source_key) — the parent's abandonment never
    suppresses the heir's own remembered consequence."""

    def test_heir_abandonment_records_own_consequence(self):
        svc, env, parent = _fresh(self.id())
        ra.cmd_start_project(RuleContext(env, svc), parent,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        pid = next(e["project_id"] for e in
                   env["projects"]["entries"].values()
                   if e.get("status") == "active")
        ra.cmd_abandon_project(RuleContext(env, svc), parent,
                               {"project_id": pid}, None)
        svc._save(env)
        env = _succeed(svc, env, parent)
        heir = env["player"]
        ra.cmd_start_project(RuleContext(env, svc), heir,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)
        pid2 = next(e["project_id"] for e in
                    env["projects"]["entries"].values()
                    if e.get("status") == "active"
                    and e.get("owner_id") == "p_heir_probe")
        ra.cmd_abandon_project(RuleContext(env, svc), heir,
                               {"project_id": pid2}, None)
        svc._save(env)
        env = svc._load(env["game_id"])
        csn = (env.get("consequences") or {}).get("entries") or {}
        hits = [c for c in csn.values()
                if c.get("source_key")
                == "chain:prj:learn_violin:abandoned"]
        owners = {c.get("owner_id") for c in hits}
        self.assertEqual(len(hits), 2, "one consequence per life: %s"
                         % hits)
        self.assertIn(parent.person_id if hasattr(parent, "person_id")
                      else None, owners)
        self.assertIn("p_heir_probe", owners)
