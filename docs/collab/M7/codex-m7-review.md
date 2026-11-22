# Codex M7 review — CHANGES REQUESTED

2026-11-22; uncommitted working tree based on `c45c2ef5`. Reviewed M7 kickoff rulings 1–11, A/B/C/D contracts and A Amendment 1, implementation and existing QA summary. **Eight findings: two P1, six P2.** Excluded the in-flight M6 apply_due/overcommit work and the named seed-specific holiday-enabling issue. No production files edited.

## Shared reproduction setup

Run snippets from the repository root with `PYTHONPATH=.`. These use actual GameService commands, persisted/reloaded envelopes and distinct request IDs. Fixture edits establish deterministic age/cash; succession uses the real command boundary.

```python
import tempfile
from src.game.service import GameService
from src.game.context import RuleContext
from src.menus import rule_actions as rules
from src.game.content import places as content
from src.game.features.places import projection
from src.game.features.assets import state as assets, phase as finance

def fresh(age=25, cash=100000):
    svc = GameService(tempfile.mkdtemp(dir='/tmp'))
    st = svc.new_game(dict(first_name='Ada', last_name='Lee',
        gender='female', country='Australia', seed=7), 'create')
    env = svc._load(st['game_id'])
    p = env['player']
    p.age, p.smarts, p.money = age, 80, cash
    env['balances'][p.person_id] = cash
    env['turn']['turn_id'] = 't_probe'
    svc._save(env)
    return svc, env, p

request_num = 0
def command(svc, env, action, payload):
    global request_num
    request_num += 1
    env = svc._load(env['game_id'])
    svc.command(env['game_id'], env['revision'],
        'probe-' + str(request_num), action, payload)
    return svc._load(env['game_id'])

def succeed(svc, env):
    from src.lifesim_lib.lifesim_lib import Gender
    from src.people.classes.child import Child
    from src.game.features.family_graph import graph
    parent = env['player']
    child = Child('Bo', 'Lee', Gender.Male, 50, 50)
    child.age, child.person_id = 12, 'p_heir_probe'
    parent.children.append(child)
    parent.relations.append(child)
    graph.add_parentage(env['graph'], child, parent,
        'biological', 'recorded')
    env['status'] = 'dead'
    env['dead_ids'].append(parent.person_id)
    svc._save(env)
    return command(svc, env, 'continue_as', {'target_id': child.person_id})
```

## 1. [P1] [A] Driving licences pass to an underage successor

Locations: `src/game/features/places/licences.py:40-45,77-85`; `src/game/features/places/projection.py` licence iteration; `src/game/service.py` succession seam.

Licence records have no owner, `licence_stage` ignores the supplied person, and succession leaves the same envelope in place. A twelve-year-old heir therefore receives the predecessor's full driving licence, including its issue country; the UI disables their own tests as already passed. Only pet inheritance was explicitly frozen for M7, not transferable personal qualifications.

```python
svc, env, p = fresh()
for stage in ('theory', 'practical'):
    env = command(svc, env, 'licence_test',
        dict(licence_id='driving', stage=stage))
env = succeed(svc, env)
print(env['player'].age, projection.places_views(env)['licences'])
# Actual: 12; driving/full, country_issued='Australia'.
# Expected: heir has no earned driving qualification.
```

Small fix: scope licence records, attempt counts, accessors and projection by person, or archive/reset the current-life licence envelope during succession. Cover a younger heir and an adult heir earning their own licence after reload.

## 2. [P1] [A/C] Independent moving has no adult gate

Locations: `src/menus/rule_actions.py:5260-5274`; `src/game/features/places/residence.py:66-80`.

C's frozen §5 requires moving to be 18+ (minor relocation belongs to family movement). Neither dispatch nor the engine checks age, and the spec also advertises the move. A funded eight-year-old can independently relocate abroad, triggering the normal rental/job closure effects.

```python
svc, env, p = fresh(age=8)
env = command(svc, env, 'move_city', {'city_id':'old_town'})
print(env['player'].age, env['places']['residence'])
# Actual: 8, city_id='old_town' (Poland).
# Expected: typed 409 before residence, employment, tenancy or cash changes.
```

Small fix: add the adult gate to a shared eligibility probe used by specs and dispatch, and enforce it inside A's applier. Keep any future family relocation path explicit. Test ages 17 and 18 with sufficient cash.

## 3. [P2] [A/C] Moving does not update the promised local costs

Locations: `src/menus/rule_actions.py:5311-5312,5333-5334,5380,5414-5415,5447-5448,5479-5480` and corresponding `place_specs` quotes; `src/game/features/assets/phase.py:57-90`.

Most M7 quotes use immutable creator `env['country']`, not the residence country, so after moving from Australia to Vietnam an adoption is still priced at Australia's high tier. Separately, A's frozen recurring-cost seam promises the city's `living_cost_multiplier` on rent/upkeep/care, but home/car/rent costs are unchanged; only pet care uses that multiplier. Thus the displayed residence changes while major economic inputs retain the previous behavior.

```python
svc, env, p = fresh()
env = command(svc, env, 'move_city', {'city_id':'delta_town'})
spec = next(s for s in rules.place_specs(RuleContext(env, svc))
    if s.get('id') == 'adopt_pet' and s.get('species_id') == 'rabbit')
print(spec['known_costs'], content.quote(40, 'Vietnam'))
# Actual advertised fee: 40; destination-tier quote: 9.

svc, env, p = fresh()
assets.acquire_home(env, p, label='Home', price=10000)
svc._save(env)
env = command(svc, env, 'move_city', {'city_id':'old_town'})
result = finance.run_finance_phase(env, None, svc, None)
print(content.city('old_town')['living_cost_multiplier'],
    [(e['amount'], e['description']) for e in result['money_entries']])
# Actual: multiplier 0.7; home upkeep -3600.
# Expected city-adjusted upkeep: -2520.
```

Small fix: centralize the current-residence country/multiplier inputs and use them consistently in previews, dispatch and recurring costs. Preserve the creator country separately for origin/migration semantics. Add before/after move tests on local purchases and recurring ledger legs.

## 4. [P2] [C] Enabled specs omit enforced visa, age and licence-stage gates

Locations: `src/menus/rule_actions.py:5293-5315,5515-5530,5570-5598`.

M7 specs are not a single source with dispatch. The move spec checks only current city/cost, omitting A's visa/min_cash gates. Adoption specs omit A's age/household gate. Practical-test specs omit the learner prerequisite, and theory specs omit the smarts floor. B correctly renders server flags, so the UI offers actions that immediately fail instead of displaying the actual requirements.

Executed examples:

- Funded unemployed adult, `alpine_town`: move spec enabled with no reason; `move_city` raises `GameError: you need a job offer in that city to get a visa`.
- Fresh five-year-old, `rabbit`: adopt spec enabled with no reason; command raises `GameError: you must be at least 8 to adopt a pet`.
- Fresh funded adult without a licence: practical spec enabled with no reason; command raises `GameError: you must hold a learner licence first`.

```python
svc, env, p = fresh()
specs = rules.place_specs(RuleContext(env, svc))
print(next(s for s in specs if s.get('city_id') == 'alpine_town'))
command(svc, env, 'move_city', {'city_id':'alpine_town'})  # 409
```

Small fix: expose pure eligibility probes from A and reuse them in specs and appliers, with C adding affordability through the same gate. Pin enabled/reason parity for all three examples and exhausted licence attempts.

## 5. [P2] [A/C] Re-taking theory downgrades a full licence

Locations: `src/game/features/places/licences.py:47-51,68-69`; `src/menus/rule_actions.py:5391-5419`.

Specs disable theory once already passed, but dispatch only checks age/smarts/cash. A allows a theory attempt at any current stage and writes `learner` on pass. Sending theory after practical therefore charges another fee and demotes a valid full licence; the player must pay for practical again.

```python
svc, env, p = fresh()
for stage in ('theory', 'practical', 'theory'):
    env = command(svc, env, 'licence_test',
        dict(licence_id='driving', stage=stage))
print(env['licences']['entries']['driving']['stage'])
# Actual: learner. Expected: final theory request refused with no charge/change.
```

Small fix: enforce `none -> learner -> full` transitions in A before attempts/fees, and reuse that stage gate in C. Verify the failed repeat leaves cash, stage and attempts unchanged.

## 6. [P2] [C] Licence tests never draw an outcome and cannot fail

Location: `src/menus/rule_actions.py:5418-5419,5428-5430`.

C passes the literal `True` to every `record_licence_attempt` call and always journals “passed”. The frozen licence contract calls for a stored simulation draw and a practical failure/retry path; neither exists. Attempt caps and the second-attempt journey cannot exercise real player failures.

Executed probe: call theory then practical on a fresh adult with minimum passing smarts using a sentinel `rng` whose every method raises. Both commands succeed and the licence becomes full: the supplied simulation stream is unused for test outcomes. This also follows directly from the literal success argument.

Small fix: resolve success using the command's seeded simulation RNG, store it through A, journal the actual outcome, and charge exactly once on either result. Add forced pass/fail tests, annual retry-cap coverage, and reload/replay assertions for the stored result.

## 7. [P2] [C] Holiday bookings and event cooldowns leak into the successor's life

Locations: `src/menus/rule_actions.py:5453-5457,5677-5680,5684-5712`; `src/game/events.py` `booked_holiday`; `src/game/service.py` succession reset.

`m7_trip` has no owner, and `m7_seen` stores predecessor ages in one save-wide mapping. Succession clears neither. A twelve-year-old heir receives a pending event from the deceased's booked holiday. For cooldowns, a parent's seen age 65 remains “within two years” for an heir aged 12 because `12 - 65 < 2`; an event can be suppressed for decades instead of two years.

```python
import random
svc, env, p = fresh()
env = command(svc, env, 'book_holiday', {'package_id':'beach_week'})
env = succeed(svc, env)
result = rules.m7_events_phase(RuleContext(env, svc), random.Random(1))
print(env['player'].age, result['pending_decision']['event_id'])
# Actual: 12, m7_hol_food_poisoning, from the parent's booking.
```

Small fix: scope bookings/cooldowns to the current life and clear or archive predecessor content state on succession. Validate ownership in the holiday condition and serving path. Test a younger heir, the parent's unfinished trip, and an old-parent event becoming independently eligible for the heir.

## 8. [P2] [A; D integration] M7 engine tests permanently replace the production content module

Location: `tests/test_game_m7_places.py:69-84`.

The test module assigns a partial fake to `sys.modules['src.game.content.places']` at import time and never restores it. In combined discovery, subsequent C/content tests use that fake: production species/cities disappear and accessors such as `care_labels` are missing. This prevents trustworthy combined-suite validation and keeps engine tests insulated from the landed catalogue.

**Executed repro:** discover `test_game_m7_places.py`, `test_rules_place_actions.py`, `test_rules_m7_events.py`, `test_places_content.py`, `test_event_free_exit.py`, `test_relationship_policy.py` into one `unittest.TestSuite` and run in that order. Result: **81 tests, 7 failures, 16 errors**. Examples: `unknown species: 'rabbit'`; `AttributeError: module 'src.game.content.places' has no attribute 'care_labels'`. In fresh processes, the engine suite passes 12 tests and the actions suite passes 18 tests.

Small fix: use the real catalogue for integration tests now that it exists; scope any synthetic catalogue with a restoring context/patch around only the tests that need it. Do not hide this by permanently splitting the release suite into processes. Add an import-restoration assertion or run these suites together in the normal check.

## Verification and limits

- Independently executed the real-command repros for inherited licences, minor moving, stage downgrade, server-spec mismatch and holiday succession, plus the price/upkeep and no-RNG licence probes.
- Repeated adoption, nightlife visits and pet care **charge on each distinct command** (rabbit fees 40/40, paid venue 15/15, repeated vet care 120). The existing request-ID suffix in the shared ledger boundary prevents accidental deduplication; no repeated-action money bug found.
- Under-18 nightlife dispatch refuses with the expected 18+ reason. Pets remain envelope entities, outside the people graph/binding walk; no pet-as-kin/romance defect found in inspected paths.
- Production M7 validator: **zero findings** through its read-only `validate()` function. Fixture selftest: **7/7 passed**.
- Isolated engine suite: **12 passed**. Isolated action suite: **18 passed**. Isolated content suite: **9 passed**. Isolated M7 event suite: **12 passed**. Total in isolated feature suites: **51 passing tests**. The combined-run result is recorded under finding 8, not treated as production failures.
- Places DOM: **29 checks passed**. Life DOM: **34 checks passed**. No new browser play was performed; server-value/gate problems above originate in A/C, not client recomputation.
- Temporary-directory workaround is the same exact-path `expanduser` shim used in the earlier reviews (`~/.lifesim-tmp` → `/tmp/codex-m5m6-tests`); no repository test files were modified. Probe scripts/logs: `/tmp/m7_probes.py`, `/tmp/m7_more_probes.py`, `/tmp/m7_regression_probes.py`, `/tmp/codex-m5m6-tests/m7-*.log`.
- D's supplied summary reports 14–15 PASS / 0 FAIL / 0–1 PENDING per seed. That existing evidence does not cover the per-life/stage/eligibility/cost cases above. This is not a full-suite or full-life certification.
