# Codex M8 re-review — CHANGES REQUESTED

2026-11-22; reviewed the current fixes against the original seven findings and A Amendments 2–4. **All four original P1 repros now pass. Three P2 gaps remain:** tree generation propagation, legacy travel ownership, and presentation of the newly supplied heirloom provenance. No production files edited.

## Original findings rechecked

| Original | Result |
| --- | --- |
| #1 double charging | Closed. Effect-only novel-print choice at exactly $40 posts one debit and leaves $0. Explicit costs remain separate from affordability gating. Added cost-only/effect-only/retry/undo tests pass. |
| #2 will selection | Closed under Amendment 2. A conflicting requested successor receives typed 409; selecting the valid willed child succeeds. Pre-transfer routing and invalid-will fallback regressions pass. |
| #3 death records | Closed. Real surrender resolution stamps the record before succession, with original cash, net worth and home ownership. Succession adds the successor link without altering death-time figures. |
| #4 achievements | Closed. Owning a home unlocks `homeowner` via the real catalogue/evaluator. Added reload/succession one-shot tests pass. |
| #5 heirloom acquisition | Flag/provenance storage and projection fixed. Purchased toolbox is flagged and carries origin life/name/generation; two-succession preservation tests pass. UI still omits the provenance: R3. |
| #6 travel ownership | New owner-stamped history is isolated correctly; the heir does not count it. Existing owner-less M7 histories still leak across lives: R2. |
| #7 family tree | Archived ancestors retained, and immediate child generations corrected. Propagation still stops beyond the recorded anchor's immediate neighbors: R1. |

## R1. [P2] [A] Tree generation propagation stops after one edge

Location: `src/game/features/legacy/family_tree.py:106-139`.

The new fixpoint loop propagates only when a parent or child belongs to `recorded`. Nodes assigned a generation during propagation never enter that set. Their own descendants/ancestors therefore cannot receive a generation through them; remaining nodes fall back to the current player's generation. A living grandchild without a completed-life record is placed in generation 1 alongside their generation-1 grandparent instead of generation 3.

**Executed repro** using `fresh`/`child` from the original review's setup:

```python
from src.people.classes.child import Child
from src.lifesim_lib.lifesim_lib import Gender
from src.game.features.family_graph import graph

svc, env, p = fresh(age=60)
a = child(env, 'a', age=30)
b = Child('Grandchild', 'Lee', Gender.Female, 50, 50)
b.age, b.person_id = 5, 'p_grandchild'
a.relations = [b]
graph.add_parentage(env['graph'], b, a, 'biological', 'recorded')
svc._save(env)
tree = svc.get_state(env['game_id'])['family_tree']
print([(n['person_id'],n['generation']) for n in tree['nodes']
    if n['person_id'] in (p.person_id,a.person_id,b.person_id)])
# Actual: parent 1, child 2, grandchild 1.
# Expected: 1, 2, 3.
```

This was reproduced after save/load through the service projection. Existing new tree tests give all played generations recorded anchors; they do not cover unplayed living descendants or more distant unrecorded ancestors.

Small fix: allow already-derived known generations to propagate while protecting recorded anchors from overwrite. Add a three-generation living chain without intermediate life records, including reversed edge order and an adoptive edge.

## R2. [P2] [A] Owner-less travel history remains a wildcard across succession

Location: `src/game/features/legacy/accessors.py:24-46`; places migration/succession integration.

The per-life probe skips another owner's history but accepts every owner-less row. Nothing normalizes these earlier M7 rows to the owning life before succession. After load → succession, those same rows are accepted for the heir, recreating the original #6 bug on existing saves. Amendment 3's compatibility rule that legacy history counts for the current life needs one-time ownership assignment, rather than an eternal wildcard for every future life.

**Executed repro** (same original setup):

```python
svc, env, p = fresh(age=50)
for city in ('old_town','delta_town'):
    env = command(svc, env, 'move_city', {'city_id':city})
# Restore the actual earlier-M7 history shape before loading it.
for row in env['places']['move_history']:
    row.pop('owner_id', None)
a = child(env, 'a')
svc._save(env)
env = svc._load(env['game_id'])
env = die_fixture(svc, env)
env = command(svc, env, 'continue_as', {'target_id':a.person_id})
print(legacy.countries_lived_at_least(env, env['player'], 2))
# Actual True, although the heir has never moved. Expected False.
```

The identical probe retaining new owner stamps correctly returns False. This isolates the remaining defect to migration/ownership rather than the new move-writing path.

Small fix: owner-stamp legacy history at load while the original player is known, or explicitly normalize it before the succession identity switch. Retain the separate save-wide aggregation. Test legacy load/reload → succession without another move, then the heir's own first move.

## R3. [P2] [B] Heirloom origin metadata never appears on the Legacy card

Location: `web/static/features/legacy/legacy.js:182-198` (`heirloomsCard`).

A now provides `origin_name` and `origin_generation`, but the card creates only a label span for each item and ignores both fields. B's frozen heirloom surface requires the origin and generation tag. The user cannot see the provenance that the engine now preserves across heirs.

**Executed DOM repro:** reused the existing `tests/web_v2_legacy_dom.mjs` DOM stub and production `mountLegacy`/`normalizeState`, adding this server-shaped item:

```javascript
{ asset_id: 'as_9', label: "Grandmother's watch",
  catalogue_id: 'grandmothers_watch',
  origin_name: 'Ancestor Provenance Probe', origin_generation: 3 }
```

The `.v2lg-heirloom` row's complete text is only `Grandmother's watch`; checks for the supplied ancestor name and generation both return false. Standalone probe: `/tmp/m8_provenance_dom.mjs`.

Small fix: render the supplied origin name and generation beside the label, omitting absent legacy values honestly. Align the field spelling with A Amendment 4 (`origin_generation`), and add DOM assertions for provenance before and after a holder change.

## Validation and scope

- Focused combined engine/rule/content/free-exit suite, including new Codex regression tests: **64 tests, 63 passed, 1 skipped** (engine-absent branch). Log: `/tmp/codex-m5m6-tests/m8-rereview-focused.log`.
- Production M8 validator: **zero findings** via read-only `validate()`. Fixture selftest: **8/8 passed**.
- Existing Legacy DOM suite: **38 checks passed**; the independent provenance test exposes its missing assertion.
- Independent production probes: `/tmp/m8_rereview_probes.py`; persisted tree probe: `/tmp/m8_tree_realprobe.py`. Checked real terminal surrender and succession, exact-cash event resolution, achievement evaluation and authored heirloom purchase.
- Same exact-path test temporary-directory shim as previous reviews; no production/test files edited. No independent browser journey or full-suite rerun. The earlier unrelated drama-dispatch test failure was not re-evaluated in this round.
- Existing QA summary still records 12 PASS / 0 FAIL / 1 SKIP and skips the third-generation journey. Those counts do not establish the three residual cases above.

## Round 3 — PASS

2026-11-22; re-evaluated the current R1–R3 fixes and reran the original M8 counterexamples. **All three residual findings are closed. No additional blocking findings identified in this round.** This verdict supersedes the earlier review verdict above for the reviewed M8 changes.

| Finding | Independently verified result |
| --- | --- |
| R1: multi-edge tree propagation | The persisted service projection now returns parent **1**, child **2**, grandchild **3**. Added tests pass for reversed parentage order, adoptive edges and protected recorded anchors. Archived-ancestor/two-succession coverage also remains green. |
| R2: legacy travel ownership | The same owner-less-history save is normalized to its original player at load. After real succession the heir's two-country probe returns **False**, matching the new-record path. Added load/reload/succession/first-heir-move tests pass. |
| R3: heirloom provenance display | The exact prior DOM repro now renders **“from Ancestor Provenance Probe · Generation 3”** beside the item label. Added DOM tests verify stable provenance after a holder change and honest omission when fields are absent. |

Other original fixes were rechecked independently: the exact-cash effect-only paid option leaves $0; the valid will controls succession under the ratified typed-409 policy; terminal surrender stamps correct pre-transfer cash/net worth/home ownership; the real catalogue unlocks `homeowner`; purchased heirlooms preserve their flag and provenance.

Validation:

- Combined M8 engine/rule/content/free-exit run, including Codex regressions: **67 tests, 66 passed, 1 skipped** (engine-absent branch). Log: `/tmp/codex-m5m6-tests/m8-round3-focused.log`.
- Legacy DOM suite: **43 checks passed**. Log: `/tmp/codex-m5m6-tests/m8-round3-dom.log`.
- Production M8 validator: **zero findings**. Fixture selftest: **8/8 passed**.
- Repeated independent probes: `/tmp/m8_rereview_probes.py`, `/tmp/m8_tree_realprobe.py`, `/tmp/m8_provenance_dom.mjs`.

Scope: closure of the M8 review findings and targeted regression verification. No production/test files edited; the same exact-path temporary-directory shim was used. No new independent browser journey or full-suite run was performed. The earlier unrelated drama-dispatch failure was not rerun or cleared by this verdict.
