"""M12 Batch 2 — Kimi C duty/rest adapters, finance/estate lines, scrutiny.

All command tests run through real GameService.command and event tests
through real EventEngine.instantiate3 + GameService resolve_decision
against A's live royalty/fame appliers. No stubs. Disclosed initial-state
fixtures only set player age/stress or point sovereign_id at the player
to exercise office allowances; they never stub A's appliers or C's specs.

Run: python3 -m unittest tests.test_rules_royalty_b2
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
from src.game.context import RuleContext  # noqa: E402
from src.game.content import royalty as rc  # noqa: E402
from src.game.features import royalty as eng  # noqa: E402
from src.game.features.assets import projection as assets_proj  # noqa: E402
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7,
           "royal_origin": {"kingdom_id": "aldenreach"}}


class RoyaltyB2Base(unittest.TestCase):
    KINGDOM = "aldenreach"

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-b2-")
        self.svc = GameService(self.dir)
        import hashlib
        short = hashlib.sha1(self.id().encode()).hexdigest()[:10]
        st = self.svc.new_game(dict(PROFILE), "create-" + short)
        self.gid = st["game_id"]
        self._n = 0
        # Disclosed initial-state fixture: adult birth member with known stress.
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].stress = 50
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def req(self, tag):
        self._n += 1
        return "b2-%d-%s" % (self._n, tag)

    def cmd(self, action, payload, tag=None):
        env = self.env()
        return self.svc.command(self.gid, env["revision"],
                                self.req(tag or action), action, payload)

    def cmd_error(self, action, payload, tag=None):
        with self.assertRaises(GameError) as cm:
            self.cmd(action, payload, tag)
        return cm.exception

    def royal_specs(self):
        return [a for a in (self.svc.get_state(self.gid)
                            .get("available_actions") or [])
                if a.get("category") == "royalty"]

    def _ledger_count(self, env):
        return len(Ledger(env).entries_for(owner_id=env["player"].person_id))

    def _event_doc(self, eid, effect, label="Take part",
                   decline_eff=None):
        ev = {
            "schema_version": 3,
            "id": eid,
            "title": "A question from the press",
            "text": "Reporters ask how the household will respond.",
            "conditions": {"min_age": 18, "once_per_lifetime": True},
            "choices": [
                {"id": "act", "label": label,
                 "effects": {"royalty": effect},
                 "outcome_text": "I handled the moment."},
                {"id": "walk", "label": "Step away for now",
                 "effects": {"royalty": decline_eff or {"op": "decline_duty"}},
                 "outcome_text": "I stepped away quietly."},
            ],
        }
        event_mod.validate_event3(ev)
        return ev

    def _instantiate(self, ev, store=False):
        env = self.env()
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(11),
            event_mod.GameContext(env, self.svc))
        if store:
            env["pending"] = pending
            self.svc._save(env)
        return pending

    def _resolve(self, pending, index, tag):
        opt = pending["options"][index]
        self.svc.command(
            self.gid, self.env()["revision"], self.req(tag),
            "resolve_decision",
            {"decision_id": pending["id"], "option_id": opt["id"]})


class DutyAndEstateCatalogueTests(unittest.TestCase):
    def test_duty_schema_bounds_and_a_duty_row_adapter(self):
        from src.game.content import royalty as rc
        from src.game.features.royalty import catalogue as ac
        rows = rc.duties()
        self.assertGreaterEqual(len(rows), 6)
        ids = {r["duty_id"] for r in rows}
        self.assertEqual(len(ids), len(rows))
        youth = 0
        for r in rows:
            self.assertEqual(ac.duty_row(r["duty_id"]), r)
            self.assertEqual(r["money_cost"], 0)
            self.assertTrue(2 <= r["approval_delta"] <= 8)
            self.assertTrue(2 <= r["stress_delta"] <= 10)
            if r["min_age"] < 18:
                youth += 1
                self.assertTrue(r["supervised"])
            self.assertTrue(r["label"].strip() and r["description"].strip())
            # Warm single flavour sentence only — no mechanical copy.
            self.assertEqual(r["description"].count("."), 1)
            self.assertTrue(r["description"].endswith("."))
            self.assertNotIn("Counts as", r["description"])
            self.assertNotIn("money", r["description"].lower())
        self.assertGreaterEqual(youth, 2)
        self.assertIsNone(rc.duty("not_a_duty"))

    def test_royal_birth_journal_line_clean_single_house_and_kingdom(self):
        from src.game.content import royalty as rc
        self.assertEqual(
            rc.royal_birth_journal_line("aldenreach"),
            "I was born into House Vaelen, the royal family of Aldenreach.")
        self.assertEqual(
            rc.royal_birth_journal_line("norvale"),
            "I was born into House Orveth, the royal family of Norvale.")
        self.assertEqual(
            rc.royal_birth_journal_line("caelmere"),
            "I was born into House Sorelle, the royal family of Caelmere.")
        for kid in ("aldenreach", "norvale", "caelmere"):
            line = rc.royal_birth_journal_line(kid)
            self.assertNotIn("House House", line)
            self.assertNotIn("of Kingdom of", line)
            self.assertNotIn("Australia", line)
        with self.assertRaises(ValueError):
            rc.royal_birth_journal_line("not_a_kingdom")

    def test_estate_templates_reference_real_m5_homes(self):
        from src.game.content import assets as ac
        from src.game.content import royalty as rc
        for kid in ("aldenreach", "norvale", "caelmere"):
            tpls = [e for e in rc.estates() if e["kingdom_id"] == kid]
            self.assertEqual(len(tpls), 2)
            refs = {t["asset_ref"] for t in tpls}
            self.assertEqual(len(refs), 2)  # A dedupes by asset_ref
            for t in tpls:
                home = ac.home(t["asset_ref"])
                self.assertIsNotNone(home)
                self.assertIsInstance(home.get("base_price"), int)
                self.assertTrue(t["office_use_only"])
                self.assertNotIn("owner_id", t)


class RoyaltyDutyRestCommandTests(RoyaltyB2Base):
    def test_specs_members_only_and_nonmember_commands_refused(self):
        specs = self.royal_specs()
        duties = [a for a in specs if a["id"] == "royal_duty"]
        rests = [a for a in specs if a["id"] == "royal_rest"]
        adult_ids = {d["duty_id"] for d in rc.duties() if d["min_age"] >= 18}
        youth_ids = {d["duty_id"] for d in rc.duties() if d["min_age"] < 18}
        self.assertEqual(len(duties), len(adult_ids))  # 5 adult rows
        self.assertEqual({a["duty_id"] for a in duties}, adult_ids)
        self.assertFalse({a["duty_id"] for a in duties} & youth_ids)
        self.assertEqual(len(rests), 1)
        for a in duties:
            row = rc.duty(a["duty_id"])
            self.assertTrue(a["enabled"] and a["inputs"] == []
                            and a["category"] == "royalty")
            self.assertEqual(a["description"], row["description"])
            self.assertIs(type(a["approval_delta"]), int)
            self.assertIs(type(a["stress_delta"]), int)
            self.assertEqual(a["approval_delta"], row["approval_delta"])
            self.assertEqual(a["stress_delta"], row["stress_delta"])
            self.assertEqual(a["effects"], [
                "%+d approval" % row["approval_delta"],
                "%+d stress" % row["stress_delta"]])
        self.assertTrue(rests[0]["enabled"])
        self.assertEqual(rests[0]["approval_delta"], 0)
        self.assertEqual(rests[0]["stress_delta"], -eng.REST_STRESS_RELIEF)
        self.assertEqual(rests[0]["effects"], ["-8 stress"])
        self.assertFalse(any(a["id"] in ("royal_allowance", "royal_estate")
                             for a in specs))

        ordinary = self.svc.new_game(
            {k: v for k, v in PROFILE.items() if k != "royal_origin"},
            self.id() + "-ordinary")["game_id"]
        ost = self.svc.get_state(ordinary)
        oroy = [a for a in ost["available_actions"]
                if a.get("category") == "royalty"]
        self.assertTrue(any(a["id"] == "royal_household_visit" for a in oroy))
        self.assertFalse(any(a["id"] in ("royal_duty", "royal_rest")
                             for a in oroy))
        env = self.svc._load(ordinary)
        for act, pl in (("royal_duty", {"duty_id": "open_community_kitchen"}),
                        ("royal_rest", {})):
            with self.assertRaises(GameError) as cm:
                self.svc.command(ordinary, env["revision"],
                                 self.req("ord"), act, pl)
            self.assertEqual(cm.exception.status, 409)
            self.assertEqual(cm.exception.code, "not_allowed")

    def test_strict_payload_400_codes(self):
        good = "open_community_kitchen"
        for bad in ({}, {"duty_id": good, "occurrence": "x"},
                    {"duty_id": good, "confirmed": True},
                    {"duty_id": 123}, {"duty_id": ""},
                    {"duty_id": "not_a_real_duty"}, {"duty_id": None}):
            e = self.cmd_error("royal_duty", bad)
            self.assertEqual(e.status, 400, (bad, e.message))
            self.assertEqual(e.code, "invalid_input")
        for bad in ({"confirmed": True}, {"duty_id": good}):
            e = self.cmd_error("royal_rest", bad)
            self.assertEqual(e.status, 400, (bad, e.message))
        self.assertEqual(eng.duty_used_this_year(self.env(), self.env()["player"]), 0)

    def test_perform_applies_A_deltas_once_and_no_extra_money_legs(self):
        before_env = self.env()
        money0 = before_env["player"].money
        ledger0 = self._ledger_count(before_env)
        self.cmd("royal_duty", {"duty_id": "open_community_kitchen"})
        after = self.env()
        row = rc.duty("open_community_kitchen")
        self.assertEqual(after["player"].stress - before_env["player"].stress,
                         row["stress_delta"])
        view = eng.royalty_view(after)
        self.assertEqual(view["approval"]["value"], 50 + row["approval_delta"])
        self.assertEqual(view["duties"]["remaining"],
                         eng.DUTY_BUDGET_ADULT - 1)
        self.assertEqual(view["duties"]["budget"], eng.DUTY_BUDGET_ADULT)
        self.assertEqual(after["player"].money, money0)
        self.assertEqual(self._ledger_count(after), ledger0)

    def test_budget_exhaustion_disables_specs_and_refuses_409(self):
        from src.game.features.royalty.eligibility import DUTY_EXHAUSTED_REASON
        for did in ("open_community_kitchen", "host_civic_reception",
                    "visit_harbour_hospital"):
            self.cmd("royal_duty", {"duty_id": did})
        env = self.env()
        self.assertEqual(
            eng.duty_used_this_year(env, env["player"]), eng.DUTY_BUDGET_ADULT)
        specs = [a for a in self.royal_specs() if a["id"] == "royal_duty"]
        self.assertTrue(specs)
        for s in specs:
            self.assertFalse(s["enabled"])
            self.assertEqual(s["reason"], DUTY_EXHAUSTED_REASON)
        e = self.cmd_error("royal_duty",
                           {"duty_id": "attend_veterans_concert"})
        self.assertEqual(e.status, 409)
        self.assertEqual(e.code, "not_allowed")
        self.assertEqual(e.message, DUTY_EXHAUSTED_REASON)
        env2 = self.env()
        self.assertEqual(
            eng.duty_used_this_year(env2, env2["player"]), eng.DUTY_BUDGET_ADULT)

    def test_youth_budget_two_and_supervised_age_gates(self):
        env = self.env()
        env["player"].age = 12
        self.svc._save(env)
        by_id = {a["duty_id"]: a for a in self.royal_specs()
                 if a["id"] == "royal_duty"}
        youth_ids = {d["duty_id"] for d in rc.duties() if d["min_age"] < 18}
        self.assertEqual(set(by_id), youth_ids)  # only youth duties advertised
        self.assertNotIn("open_community_kitchen", by_id)
        self.assertTrue(by_id["cheer_school_sports_day"]["enabled"])
        self.assertTrue(by_id["greenhouse_charity_cuttings"]["enabled"])
        env["player"].age = 7
        self.svc._save(env)
        by_id7 = {a["duty_id"]: a for a in self.royal_specs()
                  if a["id"] == "royal_duty"}
        self.assertFalse(by_id7["greenhouse_charity_cuttings"]["enabled"])
        self.assertEqual(by_id7["greenhouse_charity_cuttings"]["reason"],
                         rc.duty("greenhouse_charity_cuttings")["age_reason"])
        env["player"].age = 12
        self.svc._save(env)
        e = self.cmd_error("royal_duty",
                           {"duty_id": "open_community_kitchen"})
        self.assertEqual(e.status, 409)
        self.cmd("royal_duty", {"duty_id": "cheer_school_sports_day"})
        self.cmd("royal_duty", {"duty_id": "read_to_library_children"})
        from src.game.features.royalty.eligibility import DUTY_EXHAUSTED_REASON
        youth_specs = [a for a in self.royal_specs()
                       if a["id"] == "royal_duty"
                       and a["duty_id"] in ("cheer_school_sports_day",
                                            "read_to_library_children")]
        self.assertTrue(all(not a["enabled"]
                            and a["reason"] == DUTY_EXHAUSTED_REASON
                            for a in youth_specs))
        self.assertEqual(eng.royalty_view(self.env())["duties"]["budget"], 2)

    def test_rest_calls_A_rest_once_year_and_disables_with_reason(self):
        from src.game.features.royalty.eligibility import REST_EXHAUSTED_REASON
        ledger0 = self._ledger_count(self.env())
        self.cmd("royal_rest", {})
        env = self.env()
        self.assertEqual(env["player"].stress, 42)
        view = eng.royalty_view(env)
        self.assertEqual(view["duties"]["remaining"], eng.DUTY_BUDGET_ADULT)
        self.assertEqual(view["approval"]["value"], 50)
        self.assertEqual(self._ledger_count(env), ledger0)
        rest_spec = [a for a in self.royal_specs()
                     if a["id"] == "royal_rest"][0]
        self.assertFalse(rest_spec["enabled"])
        self.assertEqual(rest_spec["reason"], REST_EXHAUSTED_REASON)
        e = self.cmd_error("royal_rest", {})
        self.assertEqual(e.status, 409)
        self.assertEqual(e.message, REST_EXHAUSTED_REASON)
        # Next age year resets rest (never revision/turn parsing).
        env["player"].age = 26
        self.svc._save(env)
        rest_spec2 = [a for a in self.royal_specs()
                      if a["id"] == "royal_rest"][0]
        self.assertTrue(rest_spec2["enabled"])


class RoyaltyFinanceEstateTests(RoyaltyB2Base):
    def test_crown_estates_isolated_and_finance_lines_verbatim(self):
        env = self.env()
        nw0 = assets_proj.assets_view(env)["net_worth"]
        homes0 = list(assets_proj.assets_view(env)["homes"])
        # A's own catalogue sync seam (also called by A's annual_hook).
        eng.sync_catalogue_estates(env, self.KINGDOM)
        self.svc._save(env)
        env = self.env()
        view = eng.royalty_view(env)
        rows = view["estates"]["rows"]
        self.assertEqual({r["label"] for r in rows},
                         {"Vaelen Hall", "Pinewatch Lodge"})
        av = assets_proj.assets_view(env)
        self.assertEqual(av["homes"], homes0)
        self.assertEqual(av["net_worth"], nw0)
        for r in rows:
            self.assertFalse(any(h["asset_id"] == r["asset_id"]
                                for h in av["homes"]))

        fin = ra.royalty_finance_lines(view)
        self.assertIn(view["allowance"]["line"], fin["allowance_lines"])
        # Exactly ONE card-level explanatory line — no repeated row
        # use/upkeep notes or duplicate service label.
        self.assertEqual(fin["estate_lines"],
                         [view["estates"]["private_note_line"]])
        self.assertNotIn(view["estates"]["service_label"],
                         fin["estate_lines"])
        allowed_strings = {
            view["allowance"].get(k) for k in
            ("line", "last_payment_line", "next_year_line")
        } | {view["estates"].get("service_label"),
             view["estates"].get("private_note_line")}
        for r in rows:
            allowed_strings.add(r.get("use_line"))
            allowed_strings.add(r.get("residence_line"))
        for line in fin["lines"]:
            self.assertIn(line, allowed_strings)
        self.assertEqual(ra.royalty_finance_lines(None),
                         {"lines": [], "allowance_lines": [],
                          "estate_lines": []})

        # No estate sell/allowance action tiles from C target office estates.
        state = self.svc.get_state(self.gid)
        for a in state.get("available_actions") or []:
            self.assertNotIn(a["id"], ("royal_allowance", "royal_estate"))
            if a.get("home_id"):
                self.assertNotIn(a["home_id"],
                                 [r["asset_id"] for r in rows])

    def test_codex_seed7_crown_estates_never_block_or_pollute_private_homes(self):
        # Exact public repro shape from codex-b2-review.md #1 (seed 7):
        # royal-born adult age 25, school cleared, $1,000,000, no private
        # home; advance ONE real year + drain decisions so A's real
        # annual hook creates the two Aldenreach crown estates.
        env = self.env()
        self.assertEqual(env["player"].age, 25)
        env["player"].grades = None
        env["player"].money = 1_000_000
        self.svc._save(env)
        self.svc.command(self.gid, env["revision"], self.req("yr-ageup"),
                         "age_up", {})
        st = self.svc.get_state(self.gid)
        guard = 0
        while st.get("pending_decision") and guard < 25:
            pend = st["pending_decision"]
            opt = next(o for o in pend["options"] if o.get("enabled", True))
            st = self.svc.command(self.gid, st["revision"],
                                  self.req("yr-drain"), "resolve_decision",
                                  {"decision_id": pend["id"],
                                   "option_id": opt["id"]})
            guard += 1
        self.assertIsNone(st.get("pending_decision"))

        env = self.env()
        crown_rows = eng.crown_estate_rows(env, self.KINGDOM)
        self.assertEqual(len(crown_rows), 2)
        crown_ids = {r["asset_id"] for r in crown_rows}
        for aid in crown_ids:
            rec = env["assets"]["homes"][aid]
            self.assertTrue(rec["office_held"])
            self.assertIsNone(rec["owner_id"])
            self.assertEqual(rec["status"], "owned")
        # No private property exists yet.
        self.assertIsNone(ra._owned_home(env["assets"], env["player"]))

        acts = st["available_actions"]
        cottage_buy = next(a for a in acts if a["id"] == "buy_home"
                           and a.get("home_id") == "rural_cottage")
        self.assertTrue(cottage_buy["enabled"], cottage_buy["reason"])
        self.assertIsNone(cottage_buy["reason"])
        self.assertEqual([a for a in acts if a["id"] == "sell_home"], [])
        self.assertEqual([a for a in acts if a["id"] == "rent_out_home"],
                         [])

        # Direct rental dispatch on a crown record refuses typed before
        # A's engine is touched and leaves the record untouched.
        e = self.cmd_error("rent_out_home", {"asset_id": crown_rows[0]["asset_id"]},
                           tag="rent-crown")
        self.assertEqual(e.status, 409)
        self.assertEqual(e.code, "not_allowed")
        env = self.env()
        self.assertNotIn("rental", env["assets"]["homes"][crown_rows[0]["asset_id"]])
        self.assertEqual(eng.crown_estate_rows(env, self.KINGDOM),
                         crown_rows)

        # Public buy_home now works despite two crown records existing.
        self.cmd("buy_home", {"home_id": "rural_cottage"}, tag="buy-priv")
        env = self.env()
        priv_owned = [h for h in assets_proj.assets_view(env)["homes"]
                      if h["status"] == "owned"]
        self.assertEqual(len(priv_owned), 1)
        priv_id = priv_owned[0]["asset_id"]
        self.assertNotIn(priv_id, crown_ids)
        # Crown rows were inserted FIRST in homes dict order: the
        # singleton _owned_home helper must still pick the private one.
        self.assertEqual(ra._owned_home(env["assets"], env["player"])["asset_id"],
                         priv_id)
        self.assertEqual(len(eng.crown_estate_rows(env, self.KINGDOM)), 2)

        acts2 = self.svc.get_state(self.gid)["available_actions"]
        sells2 = [a for a in acts2 if a["id"] == "sell_home"]
        rents2 = [a for a in acts2 if a["id"] == "rent_out_home"]
        self.assertEqual(len(sells2), 1)
        self.assertTrue(sells2[0]["enabled"])
        self.assertNotIn("Vaelen", sells2[0]["label"])
        self.assertNotIn("Pinewatch", sells2[0]["label"])
        self.assertEqual([r["asset_id"] for r in rents2], [priv_id])
        self.assertTrue(all(r["enabled"] for r in rents2))

        # Public sell_home sells ONLY the private home; crown estates stay.
        self.cmd("sell_home", {}, tag="sell-priv")
        env = self.env()
        still_private_owned = [
            h for h in assets_proj.assets_view(env)["homes"]
            if h["status"] == "owned" and not h.get("office_held")]
        self.assertEqual(still_private_owned, [])
        after_crowns = eng.crown_estate_rows(env, self.KINGDOM)
        self.assertEqual({r["asset_id"] for r in after_crowns}, crown_ids)
        self.assertEqual({r["label"] for r in after_crowns},
                         {"Vaelen Hall", "Pinewatch Lodge"})
        for aid in crown_ids:
            rec = env["assets"]["homes"][aid]
            self.assertEqual(rec["status"], "owned")
            self.assertTrue(rec["office_held"])

    def test_sovereign_allowance_lines_track_A_amount_and_once_only_hook(self):
        # Disclosed fixture: seat this birth member on the sovereign office
        # to exercise A's sovereign office amount and A's annual_hook.
        env = self.env()
        st = eng.ensure_royalty(env)
        st["kingdoms"][self.KINGDOM]["sovereign_id"] = env["player"].person_id
        self.svc._save(env)
        view = eng.royalty_view(self.env())
        amount = eng.ALLOWANCE_BY_OFFICE["sovereign"]
        self.assertEqual(view["allowance"]["amount"], amount)
        self.assertTrue(view["allowance"]["entitled"])
        self.assertIn(f"${amount:,}", view["allowance"]["line"])

        env = self.env()
        _evs, money1 = eng.annual_hook(env, self.svc)
        _evs2, money2 = eng.annual_hook(env, self.svc)
        self.assertEqual(len(money1), 1)
        self.assertEqual(money1[0]["amount"], amount)
        self.assertEqual(money2, [])  # same age occurrence id deduped by A
        eng.sync_catalogue_estates(env, self.KINGDOM)
        self.assertEqual(len(eng.crown_estate_rows(env, self.KINGDOM)), 2)
        view2 = eng.royalty_view(env)
        self.assertIsNotNone(view2["allowance"]["last_payment_line"])
        fin = ra.royalty_finance_lines(view2)
        self.assertIn(view2["allowance"]["last_payment_line"],
                      fin["allowance_lines"])


class RoyaltyDomainEventTests(RoyaltyB2Base):
    def test_event_duty_production_serve_and_resolve_no_double_stress(self):
        did = "open_community_kitchen"
        ev = self._event_doc("m12_b2_test_duty",
                             {"op": "duty", "duty_id": did},
                             label="Attend the community kitchen")
        pending = self._instantiate(ev, store=True)
        self.assertTrue(pending["options"][0]["enabled"])
        self.assertTrue(pending["options"][1]["enabled"])
        row = rc.duty(did)
        self._resolve(pending, 0, "resolve-duty")
        env = self.env()
        self.assertIsNone(env["pending"])
        self.assertEqual(env["player"].stress, 50 + row["stress_delta"])
        self.assertEqual(eng.royalty_view(env)["approval"]["value"],
                         50 + row["approval_delta"])
        self.assertEqual(eng.duty_used_this_year(env, env["player"]), 1)

    def test_stale_duty_option_refused_at_resolve_then_free_decline_works(self):
        from src.game.features.royalty.eligibility import DUTY_EXHAUSTED_REASON
        ev = self._event_doc("m12_b2_test_stale_duty",
                             {"op": "duty", "duty_id": "open_community_kitchen"},
                             label="Try the duty anyway")
        pending = self._instantiate(ev, store=True)
        self.assertTrue(pending["options"][0]["enabled"])
        # External budget consumption after offer (stale stored enabled=True).
        env = self.env()
        p = env["player"]
        for did in ("open_community_kitchen", "host_civic_reception",
                    "visit_harbour_hospital"):
            eng.perform_duty(env, p, duty_id=did)
        used_after_3 = eng.duty_used_this_year(env, p)
        appr_after_3 = eng.royalty_view(env)["approval"]["value"]
        self.svc._save(env)
        stored_opt = pending["options"][0]
        self.assertTrue(stored_opt["enabled"])  # stale snapshot from serve

        err = None
        try:
            self.svc.command(self.gid, self.env()["revision"],
                             self.req("stale-resolve"), "resolve_decision",
                             {"decision_id": pending["id"],
                              "option_id": stored_opt["id"]})
        except GameError as e:
            err = e
        self.assertIsNotNone(err)
        self.assertEqual(err.status, 409)
        self.assertEqual(err.code, "not_allowed")
        self.assertEqual(err.message, DUTY_EXHAUSTED_REASON)
        env = self.env()
        self.assertEqual(eng.duty_used_this_year(env, env["player"]),
                         used_after_3)
        self.assertEqual(eng.royalty_view(env)["approval"]["value"],
                         appr_after_3)
        self.assertIsNotNone(env["pending"])  # refusal kept decision open

        # Free decline option on that same pending still works at $0 / 0 deltas.
        stress_before = env["player"].stress
        self.svc.command(
            self.gid, env["revision"], self.req("free-decline"),
            "resolve_decision",
            {"decision_id": pending["id"],
             "option_id": pending["options"][1]["id"]})
        env = self.env()
        self.assertIsNone(env["pending"])
        self.assertEqual(env["player"].stress, stress_before)
        self.assertEqual(eng.royalty_view(env)["approval"]["value"],
                         appr_after_3)
        self.assertEqual(eng.duty_used_this_year(env, env["player"]),
                         used_after_3)

    def test_event_duty_serve_disabled_when_budget_exhausted(self):
        env = self.env()
        p = env["player"]
        for did in ("open_community_kitchen", "host_civic_reception",
                    "visit_harbour_hospital"):
            eng.perform_duty(env, p, duty_id=did)
        self.svc._save(env)
        ev = self._event_doc("m12_b2_test_exhausted_serve",
                             {"op": "duty", "duty_id": "open_community_kitchen"})
        pending = self._instantiate(ev, store=False)
        self.assertFalse(pending["options"][0]["enabled"])
        self.assertIn("royal duties for this year",
                      pending["options"][0]["reason"])
        self.assertTrue(pending["options"][1]["enabled"])  # free walk-away

    def test_royalty_domain_validation_rejects_bad_shapes(self):
        bad_values = [
            {"op": "explode"},
            {"op": "duty", "duty_id": "no_such_duty"},
            {"op": "duty", "duty_id": "open_community_kitchen", "confirmed": True},
            {"op": "duty", "duty_id": "open_community_kitchen",
             "occurrence": "client-key"},
            {"op": "rest", "duty_id": "open_community_kitchen"},
            {"op": "decline_duty", "duty_id": "no_such_duty"},
            {"op": "scrutiny_start", "kind": "k", "label": "story", "severity": 0},
            {"op": "scrutiny_start", "kind": "k", "label": "story", "severity": 4},
            {"op": "scrutiny_start", "kind": "k", "label": "story", "severity": True},
        ]
        for i, val in enumerate(bad_values):
            ev = {
                "schema_version": 3, "id": "m12_bad_%d" % i,
                "title": "Bad", "text": "Bad effect.",
                "choices": [
                    {"id": "a", "label": "A", "effects": {"royalty": val},
                     "outcome_text": "x"},
                    {"id": "b", "label": "B", "effects": {},
                     "outcome_text": "y"},
                ],
            }
            with self.assertRaises(event_mod.EventValidationError, msg=val):
                event_mod.validate_event3(ev)

    def test_scrutiny_start_bridge_dedupe_and_same_scandal_recovery(self):
        start_val = {"op": "scrutiny_start", "kind": "duty_report",
                     "label": "a misreported account of the kitchen opening",
                     "severity": 2}
        ev = self._event_doc("m12_b2_test_scrutiny", start_val,
                             label="Give an honest statement")
        pending = self._instantiate(ev, store=True)
        self.assertTrue(pending["options"][0]["enabled"])
        money0 = self.env()["player"].money
        self._resolve(pending, 0, "scrutiny-start")
        env = self.env()
        scandals = env["fame"]["scandals"]
        self.assertEqual(len(scandals), 1)
        sid = scandals[0]["scandal_id"]
        self.assertEqual(scandals[0]["status"], "active")
        self.assertEqual(env.get("fame", {}).get("accounts") or {}, {})
        occ = pending["id"] + ":royalty"
        self.assertEqual(eng.royal_scrutiny_scandal_id(env, occ), sid)
        self.assertEqual(env["player"].money, money0)

        # Re-delivering the SAME server occurrence through C's domain adapter
        # must NOT create a second scandal or apply another stress penalty.
        stress_after_first = env["player"].stress
        ra._royalty_domain(RuleContext(env, self.svc), env["player"], {},
                           start_val,
                           random.Random(3), occurrence_id=occ)
        self.assertEqual(len(env["fame"]["scandals"]), 1)
        self.assertEqual(env["player"].stress, stress_after_first)
        self.svc._save(env)

        # Linked free recovery targets the exact bridged scandal_id.
        rec_val = {"op": "scrutiny_recover", "occurrence_key": occ}
        rec_ev = self._event_doc("m12_b2_test_recovery", rec_val,
                                 label="Publish an open correction")
        rp = self._instantiate(rec_ev, store=True)
        self.assertTrue(rp["options"][0]["enabled"])
        self._resolve(rp, 0, "scrutiny-recover")
        env = self.env()
        self.assertEqual(len(env["fame"]["scandals"]), 1)
        self.assertEqual(env["fame"]["scandals"][0]["scandal_id"], sid)
        self.assertEqual(env["fame"]["scandals"][0]["status"], "faded")
        self.assertEqual(env["player"].money, money0)

        # With no active scandal left, recovery options disable at serve
        # while the free decline choice remains enabled.
        rp2 = self._instantiate(rec_ev, store=False)
        self.assertFalse(rp2["options"][0]["enabled"])
        self.assertTrue(rp2["options"][1]["enabled"])


class RoyaltyCrossOwnerHandoffTests(RoyaltyB2Base):
    def test_write_will_c_pre_gate_excludes_office_held_crown_estates(self):
        env = self.env()
        eng.sync_catalogue_estates(env, self.KINGDOM)
        self.svc._save(env)
        env = self.env()
        rows = eng.crown_estate_rows(env, self.KINGDOM)
        self.assertEqual(len(rows), 2)
        owned = ra._owned_asset_ids(env, env["player"])
        for r in rows:
            self.assertNotIn(r["asset_id"], owned)
        e = self.cmd_error("write_will", {
            "heir_id": None,
            "bequests": [{"asset_id": rows[0]["asset_id"],
                          "heir_id": None}]})
        self.assertEqual(e.status, 400)
        self.assertEqual(e.code, "invalid_input")
        self.assertEqual(e.message, "bequests can only name assets you own")

    def test_stale_apology_option_noops_after_real_m11_age_fade(self):
        from src.game.features import fame as fame_mod
        from src.game.features.fame import growth as fame_growth
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == "m11_sca_apology_tour")
        event_mod.validate_event3(ev)
        env = self.env()
        sid = fame_mod.start_scandal(
            env, env["player"], kind="duty_report",
            label="A photographed courtyard test scandal", severity=1)
        self.svc._save(env)
        env = self.env()
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(5),
            event_mod.GameContext(env, self.svc))
        opt = next(o for o in pending["options"]
                   if o.get("_fame_op", {}).get("op") == "resolve_scandal")
        self.assertTrue(opt["enabled"])
        env["pending"] = pending
        # Disclosed clock fixture: advance 3 age years and run A's REAL
        # M11 growth/fade annual hook, which fades by age_at_start.
        env["player"].age += fame_mod.SCANDAL_FADE_YEARS
        fame_growth.annual_hook(env, self.svc)
        self.assertEqual(next(
            s for s in env["fame"]["scandals"]
            if s["scandal_id"] == sid)["status"], "faded")
        self.svc._save(env)

        # Public resolve of the already-served apology option succeeds
        # cleanly (stale free recovery no-op, no 409 soft-lock).
        self.svc.command(
            self.gid, self.env()["revision"], self.req("stale-apology"),
            "resolve_decision",
            {"decision_id": pending["id"], "option_id": opt["id"]})
        env = self.env()
        self.assertIsNone(env["pending"])
        self.assertEqual(env["fame"]["scandals"][0]["status"], "faded")


class RoyaltyFixRound2IntegrationTests(RoyaltyB2Base):
    def test_former_consort_event_serve_and_public_free_decline_resolve(self):
        from src.game.features.royalty.eligibility import INACTIVE_DUTY_REASON
        from src.game.features.royalty import is_active_household_member
        # Public visit -> disclosed mutual-engagement fixture -> public
        # wedding -> public divorce (same public flow as A's fix tests).
        st0 = self.svc.new_game(
            {"first_name": "Nora", "last_name": "Bell", "gender": "female",
             "country": "Australia", "seed": 7}, "fc-create")
        gid = st0["game_id"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        env["player"].age = 25
        env["player"].money = 150000
        env["balances"][pid] = 150000
        self.svc._save(env)
        self.svc.command(gid, env["revision"], "fc-visit",
                         "royal_household_visit",
                         {"kingdom_id": "aldenreach"})
        env = self.svc._load(gid)
        npc_id = env["royalty"]["lives"][pid]["introduced_npc_ids"][-1]
        npc = next(p for p in env["social_people"] if p.person_id == npc_id)
        # Disclosed engagement fixture only (never royalty membership).
        npc.status = 1
        npc.relationship = 92
        env["player"].partner = npc
        env["player"].relations.append(npc)
        self.svc._save(env)
        plan = self.svc.command(gid, env["revision"], "fc-plan",
                                "plan_wedding", {})
        pend = plan["pending_decision"]
        opt = next(o for o in pend["options"]
                   if o["id"].startswith("venue:") and o["enabled"])
        self.svc.command(gid, plan["revision"], "fc-wed",
                         "resolve_decision",
                         {"decision_id": pend["id"], "option_id": opt["id"]})
        env = self.svc._load(gid)
        self.assertTrue(is_active_household_member(env, pid))
        div = self.svc.command(gid, env["revision"], "fc-div", "divorce", {})
        self.assertIsNone(div.get("_error"))

        # Fresh-service reload: only historical marriage-only membership.
        fresh = GameService(self.svc.save_dir)
        env = fresh._load(gid)
        mem = eng.membership(env, pid)
        self.assertIsNotNone(mem)
        self.assertIsNone(mem["office"])
        self.assertTrue(mem["courtesy_style"])
        self.assertFalse(mem["birthright"])
        self.assertFalse(is_active_household_member(env, pid))

        scrutiny_reason = ("only active royal household members face "
                           "official royal scrutiny")
        for val, want in (
                ({"op": "decline_duty"}, (True, None)),
                ({"op": "scrutiny_start", "kind": "k", "label": "story",
                  "severity": 1}, (False, scrutiny_reason)),
                ({"op": "duty", "duty_id": "open_community_kitchen"},
                 (False, INACTIVE_DUTY_REASON))):
            self.assertEqual(ra.royalty_op_eligibility(env, env["player"], val),
                             want)

        # Disclosed inline v3 template: official duty, official scrutiny,
        # and the free decline/let-it-pass option.
        ev = {
            "schema_version": 3, "id": "m12_b2_fc_gate_ev",
            "title": "A question about court life", "text": "Court asks.",
            "conditions": {"min_age": 18, "once_per_lifetime": True},
            "choices": [
                {"id": "duty", "label": "Take an official duty",
                 "effects": {"royalty": {"op": "duty",
                                         "duty_id": "open_community_kitchen"}},
                 "outcome_text": "Duty done."},
                {"id": "press", "label": "Court official scrutiny",
                 "effects": {"royalty": {"op": "scrutiny_start",
                                         "kind": "former_consort",
                                         "label": "an old palace story",
                                         "severity": 1}},
                 "outcome_text": "In the news."},
                {"id": "pass", "label": "Let it pass",
                 "effects": {"royalty": {"op": "decline_duty"}},
                 "outcome_text": "I let the matter pass."},
            ],
        }
        event_mod.validate_event3(ev)
        served = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(7),
            event_mod.GameContext(env, fresh))
        self.assertEqual(
            [(o["enabled"], o["reason"]) for o in served["options"]],
            [(False, INACTIVE_DUTY_REASON), (False, scrutiny_reason),
             (True, None)])

        env["pending"] = served
        fresh._save(env)
        # Public resolve of the free exit through a fresh service: must
        # succeed, clear pending and apply zero deltas/scandal changes.
        svc_pub = GameService(self.svc.save_dir)
        money0 = svc_pub._load(gid)["player"].money
        stress0 = svc_pub._load(gid)["player"].stress
        appr0 = eng.royalty_view(svc_pub._load(gid))["approval"]["value"]
        svc_pub.command(
            gid, svc_pub.get_state(gid)["revision"], "fc-public-pass",
            "resolve_decision",
            {"decision_id": served["id"],
             "option_id": served["options"][2]["id"]})
        after = svc_pub._load(gid)
        self.assertIsNone(after["pending"])
        self.assertEqual(after["player"].money, money0)
        self.assertEqual(after["player"].stress, stress0)
        self.assertEqual(eng.royalty_view(after)["approval"]["value"], appr0)
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 0)
        self.assertFalse((after.get("fame") or {}).get("scandals"))

    def test_domain_duty_replay_after_budget_exhaustion_and_reload(self):
        from src.game.features.royalty.eligibility import DUTY_EXHAUSTED_REASON
        value = {"op": "duty", "duty_id": "open_community_kitchen"}
        env = self.env()
        evs, mon = ra._royalty_domain(
            RuleContext(env, self.svc), env["player"], {}, value,
            random.Random(1), occurrence_id="srv-duty-occ-1")
        self.assertTrue(evs and mon == [])
        self.assertEqual(env["player"].stress, 54)
        self.svc._save(env)
        for i, tag in enumerate(("srv-duty-occ-2", "srv-duty-occ-3")):
            env = self.svc._load(self.gid)
            ra._royalty_domain(
                RuleContext(env, self.svc), env["player"], {}, value,
                random.Random(1), occurrence_id=tag)
            self.svc._save(env)
        # Exhausted + fresh-service reload.
        svc_fresh = GameService(self.svc.save_dir)
        env2 = svc_fresh._load(self.gid)
        pid = env2["player"].person_id
        self.assertEqual(eng.duty_used_this_year(env2, env2["player"]), 3)
        self.assertEqual(ra.royalty_op_eligibility(env2, env2["player"], value),
                         (False, DUTY_EXHAUSTED_REASON))
        # Trusted server occurrence enables the replay BEFORE budget gate.
        self.assertEqual(
            ra.royalty_op_eligibility(env2, env2["player"], value,
                                      occurrence="srv-duty-occ-1"),
            (True, None))

        stress_b = env2["player"].stress
        appr_b = eng.royalty_view(env2)["approval"]["value"]
        money_b = env2["player"].money
        occ_count = len(eng.ensure_royalty(env2)["occurrences"])
        evs2, mon2 = ra._royalty_domain(
            RuleContext(env2, svc_fresh), env2["player"], {}, value,
            random.Random(1), occurrence_id="srv-duty-occ-1")
        self.assertTrue(evs2 and mon2 == [])
        self.assertEqual(eng.duty_used_this_year(env2, env2["player"]), 3)
        self.assertEqual(env2["player"].stress, stress_b)
        self.assertEqual(eng.royalty_view(env2)["approval"]["value"], appr_b)
        self.assertEqual(env2["player"].money, money_b)
        self.assertEqual(len(eng.ensure_royalty(env2)["occurrences"]),
                         occ_count)
        svc_fresh._save(env2)

        # Persisted reload confirms nothing changed; conflicting reuse
        # of the completed occurrence is refused before mutation.
        svc_fresh2 = GameService(self.svc.save_dir)
        env3 = svc_fresh2._load(self.gid)
        self.assertEqual(eng.duty_used_this_year(env3, env3["player"]), 3)
        self.assertEqual(env3["player"].stress, stress_b)
        with self.assertRaises(ra.RuleError) as cm:
            ra._royalty_domain(
                RuleContext(env3, svc_fresh2), env3["player"], {},
                {"op": "duty", "duty_id": "host_civic_reception"},
                random.Random(1), occurrence_id="srv-duty-occ-1")
        self.assertEqual(cm.exception.code, "not_allowed")
        self.assertIn("already used for a different action", cm.exception.message)
        self.assertEqual(eng.duty_used_this_year(env3, env3["player"]), 3)
        self.assertEqual(env3["player"].stress, stress_b)


if __name__ == "__main__":
    unittest.main()
