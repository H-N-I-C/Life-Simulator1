# Codex M9 re-review — CHANGES REQUESTED

2026-11-22; reviewed the eight original findings, A Amendments 3–5 and the corresponding C integrations. **Both original P1 repros now pass. Six findings are closed; #5 and #7 retain the two P2 gaps below.** No production files edited.

## Original findings rechecked

| Original | Result |
| --- | --- |
| #1 fine charged repeatedly | Closed. A real $500 payment reduces owed to zero and advances `fines_paid`; a distinct second request refuses without another debit. |
| #2 prison wages | Closed. Legacy employment is suspended and real prison `age_up` produces no work-income legs. Named/legacy suspension and release tests pass. |
| #3 custody action surface | Closed. The serving fixture's complete `available_actions` surface contains no enabled action outside the custody allowlist. Added serving/parole surface tests pass. |
| #4 paid lawyer | Closed. Pre-hearing hire persists representation; fixed verdict draw 0.6 now produces acquittal using the paid mitigation, with no additional hearing fee. Replacement/phase-gate tests pass. |
| #5 prison event gates | Serving events now become eligible and the reported-case release error is corrected. Fine-only cases still qualify for prison release: R2 below. |
| #6 fake activity gains | Closed. Library changes saved smarts/happiness 40/40 → 42/41 and records owner-keyed rehabilitation progress. Actual/clamped journal-delta tests pass. |
| #7 record/job consequences | Conviction IDs are owner-scoped and the common gate now consults a policy helper. The helper reads a field absent from the real catalogue, so the original job-offer repro still succeeds: R1 below. |
| #8 juvenile narrative-only case | Closed. Production school-shop `own_up` now creates a real `juvenile=True`, `reported` case; the revised text accurately describes an open case rather than an already imposed order. Juvenile-prison rejection tests pass. |

## R1. [P2] [A/C] Career restrictions read the wrong crime-catalogue field

Location: `src/game/features/careers/core.py:152-162` (`_crime_bars_paths`); `src/game/content/justice/crimes.json` and its loader.

The new gate reads `crime.get('bars_paths')`, but production crime rows and the content loader still define/validate `employer_reject`. `content.crime` returns those rows unchanged. Every real policy lookup therefore returns an empty list, and the original conviction/job-offer defect remains.

**Executed real-command repro** using the shared setup from `codex-m9-review.md`:

```python
from src.game.content import justice as content
from src.game.features.careers import core as careers
from src.game.features.skills import state as skill_state

svc, env, p = fresh()
court_case(env, crime_id='shoplifting',
    sentence={'type':'fine', 'amount':100})
skill_state.values(env, p.person_id)['communication'] = 20
p.grades = None
row = content.crime('shoplifting')
print(row.get('employer_reject'), row.get('bars_paths'))  # ['office'], None
roles, employers = careers.data()
print(justice.has_record(env, p),
    careers.check_requirements(env, p, roles['office_assistant'])[1:])
# Actual: True, (True, None). Expected: record-specific refusal for office work.
employer = next(eid for eid, e in employers.items()
    if 'office_assistant' in e['role_ids'])
svc._save(env)
env = command(svc, env, 'careers_apply',
    {'opening':'office_assistant@' + employer})
print(env['pending']['kind'])  # Actual career_offer.
```

The new `test_record_reaches_career_eligibility` replaces `_crime_bars_paths` with a lambda, so it verifies the gate while bypassing the broken catalogue integration.

Small fix: align the helper and authored schema on one field (or explicitly translate the existing field), and test the real `shoplifting` row against an otherwise-qualified office applicant without mocking the policy. Keep unaffected paths and juvenile exemptions covered.

## R2. [P2] [A/C] A fine-only sentence qualifies for “Release Morning”

Location: `src/game/features/justice/record.py:58-77` (`justice_custody`); `src/game/content/events/m9_pri.json` (`m9_pri_release_morning`).

The new `released` probe accepts any sentence whose status is `released`. Noncustodial fines receive that status immediately from `store_court_outcome`, so a person who has never been imprisoned qualifies for a scene describing their belongings returned and a prison gate opening. The original #5 release-state semantics remain only partially reconciled.

**Executed repro:**

```python
from src.game.events import EventEngine, GameContext, load_event_files
from src.game.events import evaluate_v3_conditions

svc, env, p = fresh()
court_case(env, sentence={'type':'fine', 'amount':500})
ev = next(e for e in EventEngine(load_event_files()).events
    if e['id'] == 'm9_pri_release_morning')
print(justice.custody_state(env, p))  # free; no prison term ever imposed
print(evaluate_v3_conditions(ev['conditions'], GameContext(env, svc), {},
    actor_id=p.person_id))  # Actual True; expected False.
```

Small fix: gate prison release on an actually completed custodial term, not merely the generic nonactive sentence status. Also avoid a prior completed term qualifying the event while a newer sentence is active. Test never-imprisoned fined/community-service cases, serving/paroled cases and a genuine prison release.

## Other verification

- Court-record crash fix independently reproduced: advanced a case to `court` without `schedule_court`, saved/reloaded with `court=None`, stored a guilty fine outcome, then saved/reloaded again. The court record is created and its $500 amount persists.
- Real succession while serving still ends the predecessor's sentence and gives the heir no custody/criminal record. Prison-year undo restores the justice envelope; replay reproduces it exactly. Script: `/tmp/m9_lifecycle_probe.py`.
- Focused combined M9 engine/rule/content/free-exit suite: **56 tests passed**. Log: `/tmp/codex-m5m6-tests/m9-rereview-focused.log`.
- Justice DOM suite: **32 checks passed**. Log: `/tmp/codex-m5m6-tests/m9-rereview-dom.log`.
- Production validator: **zero fatal findings, one PENDING warning** via read-only validation; fixture selftest **8/8 passed**.
- Independent re-review probes: `/tmp/m9_rereview_probes.py`. The job-offer and fine-only release counterexamples use the real current catalogue and production eligibility/condition paths.
- Same exact-path temporary-directory shim as earlier reviews; no production/test files edited. No new independent browser journey or full-suite run. The existing journey summary remains an older stage report and is not used to certify these residual cases.

## Round 3 — PASS

2026-11-22; re-evaluated R1/R2 on the current tree. **Both residual findings are closed. No additional blocking findings identified in this round.** This verdict supersedes the earlier verdict above for the reviewed M9 changes.

| Finding | Independently verified result |
| --- | --- |
| R1: wrong career-policy field | The helper now reads the real catalogue's `employer_reject`. An otherwise-qualified office applicant is eligible before conviction; after the real `shoplifting` conviction the common eligibility check fails and actual `careers_apply` returns typed **409** with the criminal-record reason. No policy mocks were used. Added real-row tests also cover unaffected career paths and juvenile exemption. |
| R2: fine-only prison release | The production `m9_pri_release_morning` condition delegates to `completed_custodial_term`. Fine and community-service fixtures return **False**; serving and parole return **False**; an actually served prison term returns **True**, surviving reload; a newer active sentence makes it **False** again. Release-content inspection found no remaining generic released-state gate on a prison-release event. |

Validation:

- Combined M9 engine/rule/content/free-exit suite: **59 tests passed**. Log: `/tmp/codex-m5m6-tests/m9-round3-focused.log`.
- Justice DOM suite: **32 checks passed**. Log: `/tmp/codex-m5m6-tests/m9-round3-dom.log`.
- Production validator: **zero fatal findings, one PENDING warning**; fixture selftest **8/8 passed**.
- Independent probes: `/tmp/m9_round3_probes.py`. Repeated `/tmp/m9_lifecycle_probe.py`: serving succession preserves per-life isolation; prison-year undo restores the justice envelope and replay reproduces it exactly.

Scope: closure of the M9 review findings and targeted regression verification. No production/test files edited; the same exact-path test temporary-directory shim was used. No new independent browser journey or full-suite run was performed. The older journey summary is not used as evidence for this verdict; updating that artifact remains separate QA housekeeping.
