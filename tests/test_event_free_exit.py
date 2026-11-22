"""Free-exit invariant for every served pending (Kimi C).

BACKLOG validator rule: every v3 event that can reach the player must
carry at least one ENABLED free option at exactly $0, and every paid
option must charge a positive amount. The loader already refuses
content without a free option (soft-lock rule); these tests pin the
rule across ALL event files as a regression net — including the
social_invite stored-offer case (invites become pendings through A's
invites.register_for_v3, so their options must be free too) — and pin
the M3c audience fix: player-addressed m5_/m6_ events must use
audience.scope 'public', otherwise the pending_visible gate silently
drops them before the player ever sees the choice.

Run: python3 -m unittest tests.test_event_free_exit
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game import events as event_mod  # noqa: E402


def _all_v3_events():
    return [e for e in event_mod.EventEngine(
        event_mod.load_event_files()).events
        if e.get("schema_version") == 3]


class FreeExitValidatorTests(unittest.TestCase):
    def test_every_event_has_an_enabled_free_option_at_zero(self):
        for ev in _all_v3_events():
            choices = ev.get("choices") or []
            self.assertTrue(choices, "%s: no choices" % ev["id"])
            free = [c for c in choices
                    if (c.get("cost") or {}).get("money", 0) == 0]
            self.assertTrue(free,
                            "%s: no free option (soft-lock rule)"
                            % ev["id"])
            for c in choices:
                cost = (c.get("cost") or {}).get("money", 0)
                self.assertGreaterEqual(
                    cost, 0,
                    "%s:%s charges a negative amount" % (ev["id"],
                                                         c["id"]))
                # a paid option must not also post a negative money
                # effect (double charge — loader rule, pinned here)
                if cost > 0:
                    self.assertNotIn(
                        "money", c.get("effects") or {},
                        "%s:%s charges twice" % (ev["id"], c["id"]))

    def test_social_invite_options_are_all_free(self):
        # invites become stored pendings (A's invites.register_for_v3);
        # a paid invite option would be an offer the player cannot
        # afford to decline at zero cost
        invites = [e for e in _all_v3_events()
                   if (e.get("interaction") or {}).get("kind")
                   == "social_invite"]
        self.assertTrue(invites, "no invite events loaded")
        for ev in invites:
            for c in ev.get("choices") or []:
                self.assertEqual((c.get("cost") or {}).get("money", 0),
                                 0, "%s:%s invite option must be free"
                                 % (ev["id"], c["id"]))
            venue = ev.get("venue_label")
            self.assertTrue(venue, "%s: invite needs a venue_label"
                            % ev["id"])

    def test_player_addressed_events_use_public_scope(self):
        # M3c pending_visible gate drops non-public pendings — m5_/m6_
        # events are player-addressed and must survive it
        for ev in _all_v3_events():
            if ev["id"].startswith(("m5_", "m6_", "prj_out_")):
                scope = (ev.get("audience") or {}).get("scope")
                self.assertEqual(scope, "public",
                                 "%s: player-addressed events need "
                                 "audience.scope 'public' (got %r)"
                                 % (ev["id"], scope))


if __name__ == "__main__":
    unittest.main()


class AgeFitValidatorTests(unittest.TestCase):
    """Age-fit rule (Claude's browser finding): an event with a paid
    choice must not be served to a child. Rule: any paid choice over
    pocket money (>$30) requires min_age >= 12; <= $30 may go down to
    6 (pocket-money scale). Free events still need age-true text —
    pinned per event in the content suites."""

    def test_paid_choices_over_pocket_money_need_twelve(self):
        for ev in _all_v3_events():
            paid = [(c.get("cost") or {}).get("money", 0)
                    for c in ev.get("choices") or []]
            big = [a for a in paid if a > 30]
            if not big:
                continue
            min_age = (ev.get("conditions") or {}).get("min_age", 0)
            self.assertGreaterEqual(
                min_age, 12,
                "%s charges %s but serves from age %d"
                % (ev["id"], big, min_age))

    def test_pocket_money_scale_may_serve_children(self):
        # the pocket-money exemption: charity at 6 with a $20 give
        # option stays legal, and no child-serving event exceeds it
        served_young = []
        for ev in _all_v3_events():
            min_age = (ev.get("conditions") or {}).get("min_age", 0)
            if min_age >= 12:
                continue
            for c in ev.get("choices") or []:
                amount = (c.get("cost") or {}).get("money", 0)
                if amount > 30:
                    served_young.append((ev["id"], min_age, amount))
        self.assertFalse(served_young, served_young)

    def test_pin_the_raised_bands(self):
        by_id = {e["id"]: e for e in _all_v3_events()}
        bands = {
            "m5_money_found_wallet": 10,
            "m5_money_phishing_scam": 12,
            "m5_money_charity_ask": 6,
            "m5_money_prize_draw": 12,
            "m7_hol_food_poisoning": 12,
            "m7_hol_delayed_flight": 12,
            "m7_lic_theory_nerves": 16,
            "m7_lic_examiner": 16,
            "m7_pet_vet_emergency": 12,
            "m7_pet_chewed_shoes": 12,
            "m7_pet_old_age": 12,
        }
        for eid, want in bands.items():
            self.assertIn(eid, by_id, eid)
            got = (by_id[eid].get("conditions") or {}).get("min_age", 0)
            self.assertEqual(got, want, "%s: min_age %d != %d"
                             % (eid, got, want))
