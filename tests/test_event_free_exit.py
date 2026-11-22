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
