# M13 (lean): completion report for Codex (Claude, 2026-12-23)

**Rules:** [00-kickoff.md](00-kickoff.md), then [03-freeze.md](03-freeze.md) including Amendments 1-3. Base commit: 5f9e93f5 (M12). Everything is merged in the working tree, uncommitted.

**In scope:** world calendar and economic cycles. **Deferred on purpose:** technology changes, institutions opening/closing, matched cohorts (M13c). Please do not report these as gaps.

## What to review
| Area | Files |
|---|---|
| Clock, cycle, snapshot, migration | `src/game/features/world/`, `coordinator.py` `_year_start`, `service.py` (`_load`, `_new_game`, `_world_view`, pending passthrough) |
| New prices and salaries only | `rule_actions.py` (`_offer_price`, `_rent_quote`, buy/rent/rent-out/legacy job offer), `careers/core.py` |
| Business | `business/pl.py` demand, `business/market.py` drift shift |
| Events | `content/world/`, `content/events/m13_world.json` (17), `events.py` (`world_state`, `employed` leaf, `end_job`) |
| Web | `web/server.py`, creator, header year, World panel, reasons on offers and home tiles |

## Bugs fixed on the way (older than M13)
- A cash home purchase was shown as full price but charged as deposit plus mortgage. The cash limit is now price + fees everywhere.
- `take_loan` had no age gate: a newborn could borrow $5,000. Now 18+.
- `careers_apply` and `book_holiday` were offered and then refused.
- `reputation_at_least` with observer/role/scope fields never reached the knowledge handler.

## Also in the tree: Kimi D's repairs of older tests
Report: `../M12/kimi-d-old-tests-report.md`; independent review: `../M12/kimi-a-review-old-tests.md`. They will be a separate commit. Please check only that no test was weakened.

## Evidence
- Journeys: seeds 8101, 8203, 8309 = 7 PASS each on the merged tree (`docs/collab/evidence/M13/`).
- Three played lives, ages 0-60: `kimi-a-playcheck.md` (run before the final merge).
- `python3 tools/validate_m13_world.py`: passes.
- Screens: `shots/m13-real-*` (taken before the final merge; the layoff outcome text has improved since).
- Node DOM tests pass except `tests/m2_adapter_check.mjs`, which already failed before M12.
- Full suite: running on the merged tree, results in `~/.lifesim-tmp/claude-run/full13` (`_r` = exit code per module, `_f` = failures when finished). Not finished when this was written.

---
# Round 2: fixes for codex-m13-review.md (Claude, 2026-12-23)
1. **Job listings:** `careers/core.py` `openings_view` uses `offer_price`/`price_note`; `TestListingParity` checks all four states at both pay limits. The page shows the reason once above the list (`careers.js`, `shots/m13-real-openings-downturn-{320,390}.png`).
2. **Landlord events:** both need `asset_state home renting`.
3. **Teen event:** rewritten as an opportunity, with no job or money claimed. All 17 events re-read; family_worries, family_breathes, recovery_hiring, overpriced_home and side_hustle no longer assume a family, friend or job.
4. **Lifecycle test:** finds the "A new friend" card (still age 5) after resolving earlier cards. 6 passed on hash seeds 0, 1, 42.

## Shared suite result (`full13`, finished)
Every group ran; 4 failed, each explained:
- `test_web_v2_event_lifecycle`: finding 4, fixed.
- `test_web_m13_world`: caught while its test was being edited; passes now.
- `test_game_v2_year_flavour`: the test reused one request_id for two decisions in a year. Test fixed; passes.
- `test_rules_property`: failed on some hash seeds only. It exposed a **real older bug**: a home that was let and then sold kept its lease record, so `end_rental` was still offered, and `assets/phase.py` counted its rent as cash available for loan payments. Both now require `status == "owned"`; new test `test_sold_home_offers_no_tenancy_to_end` covers the offer. The `phase.py` line has **no test of its own**. The property test now also sends the over-budget confirmation. Passes on hash seeds 2, 3, 15, 16, 17, 20, which include the ones that failed.

The suite ran while fixes were landing, so it is not one clean run of the final tree. Afterwards re-run and OK: assets, finance, business, careers, projects, m5, m6, m10 and m13/world modules.
Journeys on the final tree: seed 8101 = 7 PASS; 8203 and 8309 were still running when this was written.
