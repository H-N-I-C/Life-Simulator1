# Codex M7 re-review — CHANGES REQUESTED

2026-11-22; reviewed the current working tree against the eight original findings and M7 A Amendments 2–3. **Six findings closed; #1 and #3 retain the two P2 gaps below.** New owner-scoped licences and the recurring-cost changes work on newly created records. No production files edited.

## Original findings rechecked

| Original | Owner | Result |
| --- | --- | --- |
| #1 inherited licences | A | New per-person records do not project to the child successor. Earlier owner-less M7 records still do: R1 below. |
| #2 minor moving | A/C | Eight-year-old's spec is disabled; dispatch refuses with the 18+ reason, without changing saved residence. |
| #3 local costs | A/C | Home upkeep in Old Town is now −2520 at multiplier 0.7. M7 previews/charges follow the city multiplier, but omit the frozen economy-tier calculation: R2 below. |
| #4 eligibility parity | C | Visa, adoption-age and practical-stage repros now advertise disabled with the same reason dispatch returns. |
| #5 full-to-learner downgrade | A/C | Repeat theory after full is refused; saved licence envelope and cash remain unchanged. |
| #6 automatic licence passes | C | Forced RNG 0.0 passes and 0.99 fails; one draw and one fee entry in each case. Failure does not award learner stage. |
| #7 content crossing lives | C | Parent booking is archived/cleared when serving the heir's phase, no parent holiday event is offered, and cooldowns use separate person-ID buckets. |
| #8 test catalogue contamination | A/D | Import-time fake module replacement removed; tests use the real catalogue. Combined suite rerun recorded below. |

## R1. [P2] [A] Owner-less licence migration still permits inheritance

Locations: `src/game/features/places/licences.py:52-55,97-102`; `src/game/features/places/state.py:49-55`; licence projection and succession seams.

Amendment 2 explicitly says owner-less legacy records backfill to the current player. That backfill happens only when `record_licence_attempt` is invoked. Loading/projecting an earlier M7 save leaves the owner absent, and accessors/projection treat it as a wildcard. If that player dies without another licence attempt, the same full licence projects to their twelve-year-old heir. Thus the original #1 bug remains for the previous M7 save shape covered by the amendment. This is a dev-save migration defect; newly created per-person records passed the succession repro.

**Executed repro:** use `fresh` and `succeed` from the shared setup in `codex-m7-review.md`:

```python
svc, env, p = fresh()
env['licences'] = {'schema_version':1, 'entries':{
    'driving': {'licence_id':'driving', 'stage':'full',
        'country_issued':'Australia', 'since_turn':'old', 'attempts':{}}
}}
svc._save(env)
env = svc._load(env['game_id'])
print(env['licences']['entries']['driving'].get('owner_id'))  # None
env = succeed(svc, env)
print(env['player'].age, projection.places_views(env)['licences'])
# Actual: 12; driving/full, issued in Australia.
# Expected: no licence earned by the heir.
```

Small fix: normalize legacy records at load/validation while the original player identity is known: assign the owner and re-key to `owner:licence`, preserving stage/counters. Do not let a missing owner remain a wildcard across succession. Test load → reload → succession without any intermediate licence attempt. Re-keying is also necessary to avoid a later attempt creating a second record alongside the legacy key.

## R2. [P2] [C; Claude contract reconciliation] Local pricing bypasses the frozen economy-tier rule

Location: `src/menus/rule_actions.py:5186-5203` (`_local_quote`), reused by M7 purchase/move/test/nightlife previews and charges.

The original finding required the current residence instead of the immutable creator country. The new helper instead replaces the M5 tier quote with `round(base * living_cost_multiplier)`. Its normal engine-present branch never reads the residence country/tier or calls the published tier quote at all. M7 kickoff ruling 1 and C's currency contract still require economy-tier pricing; A Amendment 3 adds the shared residence multiplier but does not explicitly strike that rule.

**Executed repro:**

```python
svc, env, p = fresh()
env = command(svc, env, 'move_city', {'city_id':'delta_town'})
spec = next(s for s in rules.place_specs(RuleContext(env, svc))
    if s.get('id') == 'adopt_pet' and s.get('species_id') == 'rabbit')
print(spec['known_costs'][0]['amount'])                  # 20
print(content.quote(40, 'Vietnam'))                    # 9, published tier quote
print(content.city('delta_town')['living_cost_multiplier'])  # 0.5
```

The new spec and dispatch agree with each other but no longer use the frozen tier model. The new regression test pins 20, so passing that test cannot establish contract compliance. If both the published tier quote and Amendment 3's local adjustment apply to these purchases, the rounded result is 4; if only the frozen tier quote applies, it is 9. Neither rule produces 20. The same omission affects move fees and other paid M7 actions.

Small fix: keep one residence-aware pricing authority that explicitly composes the ratified tier and city rules, and reuse it for specs/dispatch. If replacing tiers with city multipliers is intentional, have Claude explicitly amend the currency ruling and align the published content accessor, contracts and tests; the current two authorities disagree. Preserve the origin country for birthplace/migration semantics.

## Verification and limits

- Independent probe script: `/tmp/m7_rereview_probes.py`. Reproduced both remaining findings after real save/load; R1 uses real `continue_as` and a child heir.
- Rechecked the fixed cases with actual commands or production appliers/rule handlers: new-record licence ownership, minor-move refusal, visa/adoption/practical spec parity, unchanged state on repeated theory, forced pass/fail with a counted RNG, holiday/cooldown ownership, and home upkeep after moving.
- **Combined suite: 101 tests passed** in one process (`test_game_m7_places`, `test_rules_place_actions`, `test_rules_m7_events`, `test_places_content`, `test_event_free_exit`, `test_relationship_policy`). This closes the original global-catalogue contamination finding. Log: `/tmp/codex-m5m6-tests/m7-rereview-combined.log`.
- M7 production validator: **zero findings** via read-only `validate()`. Fixture selftest: **7/7 passed**.
- Places DOM: **29 checks passed**; Life DOM: **34 checks passed**. No new independent browser play.
- Same exact-path temporary-directory shim as earlier reviews (`~/.lifesim-tmp` → `/tmp/codex-m5m6-tests`); no production/test files edited for execution.
- At inspection time, D's checked-in `summary.md` and `journeys.json` still showed seed 7101 at 14 PASS / 1 FAIL (`practical_full`), while the user reports a newer all-green rerun. That snapshot may precede the current fixes; it is not ranked as a new defect here. Final current-tree journey evidence should replace it before declaring the whole-life gate green.

## Round 3 — CHANGES REQUESTED

2026-11-22; rechecked R1/R2 against kickoff Amendment 1. **R1 is closed. R2's normal catalogue arithmetic is corrected, but its required single-authority wiring remains broken by one P2 defect.**

R1 verification: loaded the previous owner-less `driving/full` record, verified it was assigned to the original player and re-keyed to `owner:driving` while preserving attempts, saved/reloaded it, then performed real `continue_as` to the twelve-year-old child without another licence attempt. The child's licence projection is empty. This closes the exact migration/succession repro.

R2 arithmetic verification: after moving from Australia to Delta Town, the rabbit adoption preview is **4**, matching `local_price(env, player, 40)` and the newly frozen `round(tier_quote × city_multiplier)` composition. The origin country remains Australia.

### R3. [P2] [C] `_local_quote` never calls the pricing authority

Location: `src/menus/rule_actions.py:5186-5201`.

The helper's signature is `_local_quote(env, p, base)`, but it calls `fn(env, person, base)`. `person` is undefined. Every nonzero quote hits `NameError` before entering A's accessor, swallows it in `except Exception`, and recomputes the price through duplicated fallback math. This contradicts kickoff Amendment 1's requirement that specs/dispatch call only A's `local_price` authority. Ordinary catalogue numbers happen to match, masking the wiring failure.

**Executed repro** (use the shared setup from the original review):

```python
from unittest.mock import patch
from src.game.features.places import local_price

svc, env, p = fresh()
env = command(svc, env, 'move_city', {'city_id':'delta_town'})
p = env['player']
with patch('src.game.features.places.local_price', return_value=123) as authority:
    print(rules._local_quote(env, p, 40), authority.call_count)
# Actual: 4, 0. Expected: 123, 1.

print(local_price(env, p, 1), rules._local_quote(env, p, 1))
# Actual: 0, 1 — fallback's max(1, ...) already differs from the authority.
```

The same patched-authority probe through `place_specs` and a real `adopt_pet` command advertises **4**, charges **4**, and records **zero** accessor calls; the defect reaches both player-facing paths.

Small fix: pass `p` in the call to `fn`. Once A's accessor is available, propagate its errors rather than silently substituting another pricing calculation. Add a delegation test that asserts the accessor is called with the current person, plus zero/rounding parity. No production change was made during this review.

Round-three validation: independent probes are in `/tmp/m7_round3_probes.py`. Production M7 validator still reports **zero findings**; fixture selftest **7/7 passed**. The base-1 check is an accessor-boundary regression probe, not a claim that today's catalogue contains a base-1 purchase. No new browser play was performed.

The combined engine/rule/content/free-exit/relationship-policy suite completed with **103 tests passed** in one process. Log: `/tmp/codex-m5m6-tests/m7-round3-combined.log`. Those tests do not assert C's delegation to A; the independent probe above does.

## Round 4 — PASS

2026-11-22; re-evaluated the current pricing-delegation and full-licence refusal fixes. **R3 is closed. No additional blocking findings identified; this verdict supersedes the earlier verdicts above for the reviewed M7 changes.** R1's legacy normalization and R2's amended pricing composition remain closed.

Independent checks (`/tmp/m7_round4_probes.py`):

- Patched A's exported `local_price` to return 123. `_local_quote` returns 123 and calls it exactly once with the supplied envelope, current person and base price.
- The same patched authority is used by `place_specs` and a real paid `adopt_pet` command: preview **123**, charged **123**, with the expected current-person arguments. This directly reverses round 3's zero-call repro.
- Authority errors propagate instead of triggering duplicate fallback math. At Delta Town, the normal rabbit price remains **4**, and base-1 rounding matches the authority exactly (**0**).
- A holder of a full driving licence receives a disabled practical spec and a typed refusal saying **“you already hold a full licence”**. A repeated practical command leaves the saved licence envelope (including attempts) and cash unchanged. Both A's stage applier and C's shared gate now distinguish full from missing learner state.

Production M7 validator: **zero findings**; fixture selftest: **7/7 passed**. No production/test files were edited for verification.

The first combined run completed 107 tests with two errors caused by **`OSError: [Errno 122] Disk quota exceeded`** during test-save writes. This was an execution-environment limit, not a ranked product finding. Only disposable subdirectories of this review's `/tmp/codex-m5m6-tests` workspace were removed; all review log files were retained before retrying. Initial log: `/tmp/codex-m5m6-tests/m7-round4-combined.log`.

**Clean retry: 107 tests passed** in one process across M7 engine/rule/content suites, free-exit tests and relationship-policy tests, including the added delegation and full-stage refusal regressions. Log: `/tmp/codex-m5m6-tests/m7-round4-combined-retry.log`. The same exact-path temporary-directory shim described in earlier rounds was used.

Scope: code review and targeted/in-process regression verification. No new independent browser journey was run. The lead reports all three journey seeds at 15/15; the artifact inspected here records seed **7207, 15 PASS**, while `summary.md` still contains the earlier 7101 failure description. Updating that summary is evidence housekeeping; the corrected full-stage behavior was independently verified above.
