# Codex M5 + M6 re-review — CHANGES REQUESTED

2026-11-22; working tree based on `c45c2ef5`. Reviewed M5 A Amendments 3–4, M6 A Amendment 3, C's resume/budget/affordability changes, phase registration and public event audiences. **All eight original reproduction cases now pass.** Additional real-succession probes reveal three life-scoping defects; the M6 content validation gate also fails. These prevent a PASS verdict.

## Original findings rechecked

| Original | Owner | Observed result on rerun |
| --- | --- | --- |
| #1 financed sale | A | Cash 78,000 → 98,000; returned net 20,000. Gross sale and repayment legs balance. |
| #2 default cash creation | A | Cash ends at −250 (late fee only); +10,000 borrow and −10,000 settlement cancel. |
| #3 shared opening balance | A | First loan paid off, second active with one miss; cash −250. |
| #4 inherited pending consequence | A | Original identity-transition probe now expires it and emits no entries. Real `continue_as` regression also passes. See new finding R3 for a separate cross-life deduplication gap. |
| #5 resume progress | A/C | One active row at progress 50; same ID. Added reload/free-resume/second-abandon tests pass. |
| #6 reducing hours | C | 35 → 30 hours accepted without tradeoff. Helper now reads `free_hours`. |
| #7 affordability spec | C | At $0, violin disabled with “cannot afford it” and $220 known cost. |
| #8 disposed insurance | A | Sold-car probe emits no premium. Added sale/repossession policy tests pass. |

## New findings (ranked)

### R1. [P1] [C; A succession integration] A deceased player's active project permanently blocks the heir

Location: `src/menus/rule_actions.py:4848-4851` (`_start_project_gate`).

The duplicate-active gate scans every project's catalogue ID without checking `owner_id`. Succession retains the deceased's active projects; the projection hides them and A's phase never advances them for the heir. The heir cannot start the same project and cannot abandon the hidden predecessor row. This can permanently remove project choices across generations.

**Executed repro:** start violin for the parent; perform real `continue_as` to a 20-year-old heir; inspect the heir's violin spec and dispatch `start_project`. Actual: `enabled=False`, reason “that project is already active”; command raises `GameError` with the same reason. Expected: the heir can start their own violin project.

Small fix: filter duplicate-active checks to the current owner, as A's start applier already does. Add a succession test asserting the heir sees no parent project but can start the same catalogue ID. Preserve the deceased's history if desired.

### R2. [P1] [C] Completion outcomes cross lives, while served markers suppress the heir's own outcomes

Locations: `src/game/events.py:1406-1423` (`project_done`); `src/menus/rule_actions.py` (`m6_outcomes_phase`); `src/game/service.py` succession state reset.

The completion condition accepts any completed project without checking its owner. An unserved completion from the deceased therefore qualifies for an outcome addressed to the successor. Conversely, `m6_outcomes_served` is one save-wide list retained through succession, despite C's frozen contract specifying “once per life”; an outcome served for the parent suppresses that catalogue's outcome for the heir.

**Executed repro:** start and complete violin on the parent's envelope using A's applier, leaving its outcome unserved; perform real `continue_as`; call the production `m6_outcomes_phase` for the heir. Actual: `pending_decision.event_id == 'prj_out_learn_violin'`, and the save-wide served list gains that ref, although the heir has no project. Expected: no outcome from the deceased's completion.

Small fix: filter completed records by the acting player's ID, and scope served markers by life/person (or reset the current-life list on succession with appropriate history handling). Add tests for both an unserved parent completion and an already-served parent completion followed by the heir completing that catalogue.

### R3. [P2] [A/C] Consequence deduplication still spans owners

Locations: `src/game/features/projects/consequences.py:58-67`; `src/menus/rule_actions.py:4961-4964`.

The #4 fix records and filters owners when applying/projecting, but the source-key uniqueness scan still compares all lives. Recording the same authored chain in a successor's life either returns the predecessor's expired record (same due age/data) or raises `ValueError` (different due age). C's new second-abandon guard also ignores owner and silently suppresses the heir's hook when the parent abandoned that catalogue.

**Executed real-command repro:** parent starts violin and abandons it; real `continue_as` to the adult heir; heir starts and abandons violin through `GameService.command`. Actual: the only consequence is the parent's expired row; no consequence belongs to the heir. Expected: one independent remembered consequence for each life, with repeated abandonment deduplicated within that life.

**Executed store repro:** record `chain:parent` at parent age 40 with offset 2; succeed to age 20; record the same source/effects/text for the heir. Actual: `ValueError: consequence source_key reused with different data: chain:parent`. Expected: a new record owned by the heir.

Small fix: use `(owner_id, source_key)` for store uniqueness and C's hook guard; keep same-owner conflict/idempotence behavior. Check consequence occurrence-key namespacing across owners as well. Add both different-age and same-age successor tests.

### R4. [P2] [C; D gate reconciliation] M6 catalogue fails the frozen content validator

Locations: `src/game/content/projects/projects.json`; `src/game/content/projects/__init__.py:68`; `tools/validate_m6_projects.py:120,308`.

The 15 raw catalogue entries omit `outcome_ref`, which C's frozen §1 schema supplies and D's validator requires. Runtime derives the value in an accessor, so runtime tests pass while the release content gate fails. Validation emits **30 errors**: 15 missing-key `ESCHEMA` errors and 15 unreferenced-outcome `EREF` errors.

**Repro:** `python tools/validate_m6_projects.py` (exit 1), or call `tools.validate_m6_projects.validate()` to inspect findings without writing evidence. Expected: zero fatal findings on production content.

Small fix: add the pinned `prj_out_<project_id>` field to each authored row and validate it in the loader; alternatively have Claude explicitly amend the schema to derived references and align D's validator. Do not count the earlier missing-content PENDING result as validation of today's catalogue.

## Repro harness for R1–R3

Run from the repository root with `PYTHONPATH=.`. The helper below uses the same real succession setup exercised in the newly added owner regression tests. For R2, completion is a deterministic fixture through A's real completion applier; outcome sampling and succession use production paths.

```python
import random, tempfile
from src.game.service import GameService
from src.game.context import RuleContext
from src.game.features.projects import state as projects
from src.game.features.projects import consequences
from src.game.features.family_graph import graph
from src.lifesim_lib.lifesim_lib import Gender
from src.people.classes.child import Child
from src.menus import rule_actions as rules

def fresh():
    svc = GameService(tempfile.mkdtemp(dir='/tmp'))
    st = svc.new_game(dict(first_name='Ada', last_name='Lee',
        gender='female', country='Australia', seed=7), 'create')
    env = svc._load(st['game_id'])
    p = env['player']
    p.age, p.money = 40, 100000
    env['balances'][p.person_id] = p.money
    env['turn']['turn_id'] = 't_probe'
    return svc, env, p

def succeed(svc, env, parent):
    child = Child('Bo', 'Lee', Gender.Male, 50, 50)
    child.age, child.person_id = 20, 'p_heir_probe'
    parent.children.append(child)
    parent.relations.append(child)
    graph.add_parentage(env['graph'], child, parent, 'biological', 'recorded')
    env['status'] = 'dead'
    env['dead_ids'].append(parent.person_id)
    svc._save(env)
    svc.command(env['game_id'], env['revision'], 'succession',
        'continue_as', {'target_id': child.person_id})
    return svc._load(env['game_id'])

def start(env, svc):
    return rules.cmd_start_project(RuleContext(env, svc), env['player'],
        dict(catalogue_id='learn_violin', hours_per_week=2), None)

# R1
svc, env, parent = fresh()
start(env, svc)
env = succeed(svc, env, parent)
print(next(s for s in rules.project_specs(RuleContext(env, svc))
    if s.get('catalogue_id') == 'learn_violin'))  # disabled

# R2
svc, env, parent = fresh()
start(env, svc)
row = next(iter(env['projects']['entries'].values()))
row['progress'] = row['required']
projects.complete_project(env, parent, row['project_id'], 'prj_out_learn_violin')
env = succeed(svc, env, parent)
result = rules.m6_outcomes_phase(RuleContext(env, svc), random.Random(1))
print(result['pending_decision']['event_id'])  # parent's violin outcome

# R3 store path
svc, env, parent = fresh()
args = dict(source_key='chain:parent', due_age_offset=2,
    effects={'money':500}, journal_text='Parent reward')
consequences.record_consequence(env, parent, **args)
env = succeed(svc, env, parent)
consequences.record_consequence(env, env['player'], **args)  # ValueError
```

## Verification and limits

- Original eight production repros rerun independently: all fixed.
- Focused M5/M6 engine, rule and content suites: **120 tests passed**, including financed-sale/default/running-balance regression tests and C's resume/budget/affordability regressions.
- Assets DOM: **43 checks passed**. Projects DOM: **46 checks passed**.
- Supplemental run (`test_codex_m5_m6_b`, `test_event_free_exit`, `test_relationship_policy`, `test_game_v2_undo`): **51 tests, 47 passed, 2 failures, 2 errors**. The added succession/resume/policy and free-exit regressions pass; all four outstanding results are the same broader undo failures/errors documented in the first review: reused request ID, unresolved pending, and two `settle_clean_year` exhaustion failures. No new root cause was established for these four; **D still needs to triage them before the broader undo gate can be claimed green**. Local log: `/tmp/codex-m5m6-tests/rereview-more.log`.
- Both validator fixture selftests: **7/7 passed** each. Production M5 validation: zero fatal findings, one pending-bound warning. Production M6 validation: 30 fatal findings (R4).
- Phase order contains `finance`, `m5_events`, `projects`, `m6_outcomes` before `family_events`; focused real-age-up project/outcome tests pass. Added free-exit and real-succession/policy tests were also run in the supplemental suite.
- Tests that hard-code `~/.lifesim-tmp` use the same process-local path shim as the original review, redirecting only that test directory into `/tmp/codex-m5m6-tests`; production files are unchanged.
- At evidence inspection time, M5 summary still stated 19 PASS / 2 PENDING and M6 still stated 6 PASS / 4 PENDING / 6 SKIP. They describe earlier surfaces and do not certify this tree; D's final whole-life rerun remains separate. No new independent browser play was performed.

## Round 3 — PASS

2026-11-22; re-evaluated the current working tree against the four round-two findings and M6 A Amendment 4. **R1–R4 are closed. No additional blocking findings identified in this round.** This verdict supersedes the earlier review verdict above for the reviewed fixes.

| Finding | Owner | Independently verified result |
| --- | --- | --- |
| R1: predecessor's active project blocks heir | C | After real `continue_as`, heir's violin spec is enabled and starting the heir's own violin succeeds. |
| R2: outcomes cross lives / suppress heir | C | Unserved parent completion produces no heir pending. When parent and heir each complete violin, each receives exactly one outcome; repeat serving within either life returns no pending. Conditions filter project owner and served markers are keyed by person ID. |
| R3: consequence deduplication spans lives | A/C | Parent and heir abandonment create separate owner-addressed consequences. Same authored source at heir ages 20 and 40 creates a new record; identical same-owner replay returns that owner's ID. Added tests also preserve same-owner conflict detection and verify separate ledger legs for both lives at the same due age. |
| R4: missing catalogue outcome refs | C/D | All 15 authored rows carry the pinned reference; the loader validates it. Production M6 validator now reports zero fatal findings. |

Validation performed:

- **125 focused tests passed**: M5/M6 engine, content and rule suites, including the new real-succession rule tests. **40 supplemental tests passed**: `test_codex_m5_m6_b`, `test_event_free_exit`, `test_relationship_policy`. Total: **165 passing tests**.
- **89 DOM checks passed**: Assets 43, Projects 46.
- Production validator functions called directly without rewriting D's evidence: M5 **0 fatal findings**, one existing pending-bound warning; M6 **0 fatal findings**, three nonfatal paid-family warnings. Both fixture selftests passed **7/7**.
- Reran the original eight production repros: financed sale returns +20,000 cash, default costs only the 250 fee, jointly unaffordable loans put the second into arrears, predecessor consequence expires, resume preserves progress 50, reducing hours succeeds, $0 paid-project spec is disabled, disposed insurance posts no premium.
- Reviewed the consequence posting namespace: the existing ledger key includes both turn and account owner, so unchanged authored occurrence IDs do not collide between lives.

Local repeatable probe: `/tmp/round3_succession.py`. Test logs: `/tmp/codex-m5m6-tests/round3-focused.log`, `round3-extra.log`, `round3-assets-dom.log`, `round3-projects-dom.log`. The same test-only temporary-directory shim described above was used; no production files were edited.

**Scope of PASS:** the reviewed M5/M6 findings and targeted regressions. D's final whole-life/browser rerun was still pending at the last evidence inspection: the summaries still showed M5 19 PASS / 2 PENDING and M6 6 PASS / 4 PENDING / 6 SKIP. This round does not clear the four previously documented broader undo-suite failures/errors; that suite was not rerun here. Those outstanding QA items remain explicitly separate from closure of R1–R4.
