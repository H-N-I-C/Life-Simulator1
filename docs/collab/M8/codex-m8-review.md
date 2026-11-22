# Codex M8 review — CHANGES REQUESTED

2026-11-22; reviewed the current M8 implementation, kickoff rulings 1–12, owner contracts and A Amendment 1, plus the paid-v3-option change since `de45dd92`. **Seven findings: four P1 and three P2.** No production files edited. Existing QA's 12 PASS / 0 FAIL / 1 SKIP does not cover the counterexamples below.

## Reproduction setup

Run from the repository root with `PYTHONPATH=.`. Snippets use real GameService envelopes and commands. Fixture edits establish deterministic balances/relations; pending-event installation uses production `instantiate3`, and resolution/succession use the real command boundary.

```python
import tempfile, random
from src.game.service import GameService
from src.game.context import RuleContext
from src.game.events import EventEngine, GameContext, load_event_files
from src.game.features import legacy
from src.game.features.legacy import evaluate
from src.game.features.assets import state as assets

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

n = 0
def command(svc, env, action, payload):
    global n
    n += 1
    env = svc._load(env['game_id'])
    svc.command(env['game_id'], env['revision'], 'probe-' + str(n),
        action, payload)
    return svc._load(env['game_id'])

def child(env, tag, age=20):
    from src.people.classes.child import Child
    from src.lifesim_lib.lifesim_lib import Gender
    from src.game.features.family_graph import graph
    p = env['player']
    c = Child('Bo' + tag, 'Lee', Gender.Male, 50, 50)
    c.age, c.person_id = age, 'p_child_' + tag
    p.children.append(c)
    p.relations.append(c)
    graph.add_parentage(env['graph'], c, p, 'biological', 'recorded')
    return c

def die_fixture(svc, env):
    env['status'] = 'dead'
    env['dead_ids'].append(env['player'].person_id)
    svc._save(env)
    return svc._load(env['game_id'])
```

## 1. [P1] [C] New v3 cost charging double-debits negative money effects

Locations: `src/game/events.py:1093-1118` (`instantiate3`); `src/menus/rule_actions.py:3049-3060` and the later money-effect loop in `_resolve_event_v3`.

`gate` is the maximum of an authored cost and the magnitude of a negative money effect. Storing that affordability gate as `_cost` makes the resolver post a new expense even when the authored choice has no separate cost. It then posts the original negative money effect as well. The loader's cost/effect mutual-exclusion rule cannot prevent this: the duplicate is introduced while instantiating a valid effect-only choice.

```python
svc, env, p = fresh(cash=40)
ev = next(e for e in EventEngine(load_event_files()).events
    if e['id'] == 'prj_out_write_novel')
pending = EventEngine.instantiate3(ev, 100, random.Random(1), GameContext(env, svc))
option = next(o for o in pending['options'] if o['id'].endswith('_print'))
print(option['enabled'], option['_effects'], option['_cost'])
# True; effects include money=-40; _cost=40, despite no separate authored cost.
env['pending'] = pending
svc._save(env)
env = command(svc, env, 'resolve_decision',
    dict(decision_id=pending['id'], option_id=option['id']))
print(env['player'].money, [(r['category'],r['amount']) for r in env['ledger']])
# Actual: -40; expenses -40 AND other -40.
# Expected: 0; exactly one -40 debit.
```

This affects older romance, parenting and social effect-only paid choices too, not only M8. It can overdraw a choice that the server explicitly advertises affordable.

Small fix: keep affordability gating separate from the actual declared `cost.money`. `_cost` should carry only the latter; post negative effects once through their existing path. Add service-level tests for cost-only, effect-only and exact-cash choices, including retry/undo. A ledger-delta-equals-sum check accepts the erroneous pair and is insufficient here.

## 2. [P1] [A; D coverage] A valid will never overrides successor selection

Location: `src/game/service.py:2818-2829,2925-2950`.

The service selects/constructs the payload's successor and transfers the estate before reading the will. The later will block does not change the successor. Its default heirloom routing also checks for ownership by the deceased after M5 has already moved those possessions to the chosen successor. Thus a different valid willed heir is ignored for both the life choice and the default heirloom route.

```python
svc, env, p = fresh(age=50, cash=1000)
a, b = child(env, 'a'), child(env, 'b')
svc._save(env)
env = command(svc, env, 'write_will', {'heir_id':b.person_id})
env = die_fixture(svc, env)
env = command(svc, env, 'continue_as', {'target_id':a.person_id})
print(env['player'].person_id)  # Actual p_child_a; frozen rule requires p_child_b.
```

Small fix: resolve/validate the will heir against M2 eligibility before choosing succession instructions or posting transfers, with the documented fallback to the requested eligible child. Then route bequests/default heirlooms from an authoritative pre-transfer ownership set. Test two distinct eligible children and an ineligible willed child.

D's `m8_j3` journey accepts “will executed and cleared” whenever the new life's will projection is absent, even if the successor differs from the willed heir. A per-life empty projection proves neither execution nor correct routing. Strengthen that assertion rather than treating this path as PASS.

## 3. [P1] [A] Life records are absent at death and capture post-transfer figures

Locations: `src/game/service.py:2831-2860,2891-2924`; death paths in service/coordinator; `src/game/features/legacy/records.py`.

`finalize_life` is called only inside `continue_as`, after the estate cash posting and M5 asset transfer. No record is created when the life actually ends. Lives without an eligible successor therefore never get their M8 record. For lives that continue, `money_at_death`, net worth and `owned_home_at_death` capture the depleted estate instead of the frozen death-time facts; dynasty and wealth achievements subsequently consume these incorrect values.

Executed real terminal path: `surrender` → `ask_final` → `surrender` leaves `status='dead'` and `life_records.entries == {}`. The following deterministic succession probe demonstrates the incorrect figures:

```python
svc, env, p = fresh(age=50, cash=50000)
assets.acquire_home(env, p, label='Home', price=10000)
a = child(env, 'a')
before_cash = p.money
env = die_fixture(svc, env)
print(env['life_records']['entries'])  # {}
env = command(svc, env, 'continue_as', {'target_id':a.person_id})
record = env['life_records']['entries'][p.person_id]
print(before_cash, record['money_at_death'], record['net_worth_at_death'],
    record['owned_home_at_death'])
# Actual: before_cash > 0; record money=0, net worth=0, owned_home=False.
# Expected: pre-transfer cash/net worth, owned_home=True.
```

Small fix: finalize at every terminal death seam before any estate transfer, including no-heir cases. At succession, update only the successor link on the immutable death-time record. Assert actual money/net-worth/home ownership, not merely record existence and successor ID.

## 4. [P1] [A/C] Catalogue achievements never unlock automatically

Location: `src/game/features/legacy/evaluate.py:56-60`; `src/game/content/legacy/achievements.json` and its loader.

The evaluator reads `row.get('goal_id') or row.get('catalogue_id')`, but every actual achievement row uses `achievement_id`. It immediately skips the entire catalogue. Manual unlock tests pass while ordinary gameplay unlocks no achievements.

```python
svc, env, p = fresh()
assets.acquire_home(env, p, label='Home', price=10000)
print(evaluate._check_tree_met(env, svc, p,
    {'kind':'asset_state','asset_type':'home','state':'owned'}))  # True
evaluate.annual_hook(env, svc)
print(env['achievements']['entries'])  # Actual {}.
# Expected: 'homeowner' unlocked from the real catalogue.
```

Small fix: consume the frozen `achievement_id` field. Exercise the real catalogue and evaluator together at the real yearly hook, then verify one-shot behavior across reload/succession. Preserve save-wide unlock ownership.

## 5. [P2] [A/C] Purchased heirlooms lose their flag; acquisition provenance is missing

Locations: `src/menus/rule_actions.py:4472-4502` (`cmd_buy_possession`); `src/game/features/assets/state.py:480-495`; `src/game/features/legacy/projection.py` heirloom projection.

The six authored heirloom possession rows carry `heirloom:true`, but the normal purchase command omits that argument when registering the possession, so A defaults it to false. A paid heirloom is an ordinary possession and never appears in Legacy or satisfies `owns_heirloom`. Event acquisition does pass the flag, but neither path stamps the frozen origin/generation fields, and the projection drops them entirely.

```python
svc, env, p = fresh()
env = command(svc, env, 'buy_possession', {'possession_id':'fathers_toolbox'})
print(next(iter(env['assets']['possessions'].values()))['heirloom'])  # False
print(legacy.legacy_views(env)['legacy']['heirlooms'])                # []
```

Also executed `m8_watch_kept/keep` through a real pending: the flagged item projects only `asset_id`, `label`, `catalogue_id`, without `generation_acquired` or `origin_name`.

Small fix: pass the catalogue's flag through the normal purchase seam; stamp origin life/name/generation once in A's acquisition applier, project the frozen provenance fields, and preserve them while only the holder changes. Verify both purchase and event acquisition across two real successions. D's existing “generation stays None” assertion is not the frozen requirement.

## 6. [P2] [A] Per-life travel goals count the predecessor's move history

Location: `src/game/features/legacy/accessors.py:24-42`; M7 residence history/succession integration.

`countries_lived_at_least` ignores its `person` argument and counts the save-wide `places.move_history`. After succession, an heir who has never moved can immediately complete their own `globetrotter` goal using the parent's travels, contrary to kickoff ruling 12.

```python
svc, env, p = fresh(age=50)
for city in ('old_town','delta_town'):
    env = command(svc, env, 'move_city', {'city_id':city})
a = child(env, 'a')
env = die_fixture(svc, env)
env = command(svc, env, 'continue_as', {'target_id':a.person_id})
env = command(svc, env, 'adopt_goal', {'goal_id':'globetrotter'})
evaluate.annual_hook(env, svc)
print(next(g['status'] for g in env['goals']['entries'].values()
    if g['owner_id'] == a.person_id))  # Actual completed, with no heir moves.
```

Small fix: owner-key residence history and use only the actor's lived places for life goals; retain a distinct aggregation for save-wide travel achievements. An inherited current residence can seed the heir's first country, not the parent's entire itinerary.

## 7. [P2] [A] Family tree drops archived ancestors and flattens child generations

Location: `src/game/features/legacy/family_tree.py:40-72`.

The implementation walks current `relations`/partner objects only, never the archive promised by the contract. Parentage edges are added only when both endpoints were found by that walk. After real succession the deceased player exists in `archive` but is absent from the projected family tree, so the predecessor's node and connecting edges disappear.

Separately, child nodes are first inserted at the parent's generation; `min(existing, parent+1)` can never advance them to the next generation. A generation-1 parent's child projects as generation 1, causing B's per-generation lists to place them together.

```python
svc, env, p = fresh(age=50)
a = child(env, 'a')
tree = legacy.family_tree(env)
print([(n['person_id'],n['generation']) for n in tree['nodes']
    if n['person_id'] in (p.person_id,a.person_id)])
# Actual: parent 1, child 1. Expected: parent 1, child 2.
env = die_fixture(svc, env)
env = command(svc, env, 'continue_as', {'target_id':a.person_id})
print(p.person_id in {n['person_id'] for n in legacy.family_tree(env)['nodes']})
# Actual False, although the deceased is archived. Expected True.
```

Small fix: derive node membership from the canonical graph plus current/archive identities and life records; derive generations from parentage and recorded life generations, rather than insertion order/minimum updates. Test two successions, retained dead nodes, biological/adoptive edges and correct generation placement.

## Verification and limits

- All ranked counterexamples were executed independently. Probe scripts: `/tmp/m8_probes.py`, `/tmp/m8_more_probes.py`, `/tmp/m8_final_probes.py`.
- Focused M8 engine/rule/content/free-exit run: **49 tests, 48 passed, 1 skipped**. The skipped case is the now-inapplicable engine-absent branch. Log: `/tmp/codex-m5m6-tests/m8-focused.log`.
- Broader event regression run (`test_rules_m6_events`, `test_rules_v3_dispatch`, `test_game_v2_choice`, `test_game_events`): **39 tests, 38 passed, 1 failed**. `E6SharedConditionPathTests.test_drama_engine_conditions_gate_eligibility` expects the synthetic `dra_ok` pending but receives None; it also fails in isolation. Its root cause was not attributed to M8 or the new cost change, so it is not an additional ranked finding. D should triage before claiming the broader dispatch gate green. Logs: `/tmp/codex-m5m6-tests/m8-event-regressions.log`, `/tmp/codex-m5m6-tests/m8-drama-isolated.log`.
- Production M8 validator: **zero findings** via read-only `validate()`. Fixture selftest: **8/8 passed**. Legacy DOM suite: **38 checks passed**.
- Existing QA journeys skip the second succession and tolerate absent provenance; the will journey has the false-positive route described above. Their green count is not evidence for those missing assertions.
- Used the same exact-path temporary-directory shim as previous reviews (`~/.lifesim-tmp` → `/tmp/codex-m5m6-tests`); no production/test files edited. No new browser play or full-suite certification. The server-side projection defects above are not client recomputation findings.
