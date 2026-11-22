# Codex M9 review — CHANGES REQUESTED

2026-11-22; reviewed the current implementation against M9 kickoff rulings 1–12, owner contracts and A Amendments 1–2, plus the M7 justice/moving amendment and the negative-money option gate. **Eight findings: two P1, six P2.** No production files edited. The existing journey summary is explicitly stale/in flight, so its reported failures are not independently ranked here.

## Reproduction setup

Run from the repository root with `PYTHONPATH=.`. Deterministic fixtures use A's real appliers to establish a case/sentence; player actions use the actual service boundary and reload the save. These are fictional game-state tests, not descriptions of criminal methods.

```python
import tempfile, random
from src.game.service import GameService
from src.game.context import RuleContext
from src.game.features import justice
from src.menus import rule_actions as rules

def fresh(age=25, cash=5000):
    svc = GameService(tempfile.mkdtemp(dir='/tmp'))
    st = svc.new_game(dict(first_name='Ada', last_name='Lee',
        gender='female', country='Australia', seed=7), 'create')
    env = svc._load(st['game_id'])
    p = env['player']
    p.age, p.money, p.grades = age, cash, None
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

def court_case(env, crime_id='burglary', sentence=None):
    p = env['player']
    cid = justice.open_case(env, p, crime_id=crime_id, label=crime_id)
    justice.advance_case(env, p, cid, 'charged')
    justice.schedule_court(env, p, cid)
    if sentence is not None:
        justice.store_court_outcome(env, p, cid,
            verdict='guilty', sentence=sentence)
    return cid

def imprison(env):
    return court_case(env, sentence={
        'type':'prison', 'years_total':3, 'parole_after':1})
```

## 1. [P1] [C] Paying a fine never reduces the debt and can charge indefinitely

Locations: `src/menus/rule_actions.py:6400-6424` (`cmd_pay_fine`), `_fine_amount`, fine specs; A's unused `record_fine_payment` seam.

The command posts the debit but never calls A's payment applier. `fines_paid` remains zero, `fine_owed` remains unchanged, and the same fine stays payable. Distinct requests post distinct ledger legs, so repeated clicks repeatedly withdraw the full amount. The older `m9_fines` workaround is also preferred over the authoritative unpaid balance.

```python
svc, env, p = fresh()
cid = court_case(env, sentence={'type':'fine', 'amount':500})
svc._save(env)
for _ in range(2):
    env = command(svc, env, 'pay_fine', {'case_id':cid, 'amount':500})
    print(env['player'].money,
        justice.fine_owed(env, env['player']),
        env['justice']['cases'][cid]['fines_paid'])
# Actual: (4500, 500, 0), then (4000, 500, 0).
# Expected: after first payment (4500, 0, 500); second refuses with no debit.
```

Small fix: obtain the unpaid amount from A, record payment through A in the same transaction as the ledger request, and remove/disable already-paid specs. Preserve idempotent request retries. Test real `pay_fine`, not only A's applier in isolation; include unaffordable and already-paid cases.

## 2. [P1] [A/C] Legacy employment keeps paying wages during prison

Locations: `src/game/features/justice/sentence.py:begin_sentence`; `src/menus/rule_actions.py:yearly_work_phase`.

Sentence start suspends only a named M3 assignment. A legacy/scenario job (`has_job` and salary with no assignment) remains active, and the actual wage phase has no incarceration check. Prison therefore pays ordinary wages despite the frozen “no wages” rule. The existing test covers only a named assignment and misses this supported employment path.

```python
svc, env, p = fresh()
p.has_job, p.salary, p.job_hours = True, 42000, 38
p.performance, p.stress, p.years_worked = 80, 10, 5
p.salary_years = [42000] * 5
imprison(env)
svc._save(env)
env = command(svc, env, 'age_up', {})
print([(r['category'],r['amount']) for r in env['ledger']
    if 'work_income' in r['source_key']])
# Actual includes income +39900 and its tax/expense legs, while custody is serving.
# Expected: no wage legs in a prison/parole year.
```

Small fix: enforce incarceration at the wage authority, and suspend/restore legacy employment deliberately without mistaking wages for a retirement pension. Cover legacy and named jobs, parole, release, and successor identity.

## 3. [P2] [A/C] Custody still advertises enabled commands the service refuses

Locations: `src/game/service.py` available-action projection versus its execution custody gate; general action/spec builders in `src/menus/rule_actions.py` and feature projections.

The dispatcher blocks non-allowlisted commands while serving/paroled, but the advertised surface is not filtered by the same gate. In a funded serving fixture, **125 disallowed action entries remain enabled**, including job applications, skill training and adoption. These render as usable controls and then fail at confirmation. C's justice-only set-diff tests do not examine the complete service surface.

```python
svc, env, p = fresh(cash=100000)
imprison(env)
svc._save(env)
st = svc.get_state(env['game_id'])
bad = [a for a in st['available_actions']
    if a.get('enabled') and not justice.custody_allows(a['id'])]
print(len(bad), [a['id'] for a in bad[:5]])
command(svc, env, 'adopt_pet', {'species_id':'rabbit','name':'Pet'})
# Adoption is advertised enabled, but raises GameError: you are in prison ...
```

Small fix: apply the custody authority consistently to all advertised actions (including feature-specific action lists), leaving Age/resolve/undo and registered prison activities available. Assert every enabled service-level action is legal under custody in both serving and parole states.

## 4. [P2] [C] Pre-court lawyer hiring charges money without storing representation

Locations: `src/menus/rule_actions.py:cmd_hire_lawyer`, `resolve_m9_court`.

`hire_lawyer` debits $1200 and journals the purchase, but changes no case/defence state. The hearing computes mitigation solely from the newly selected hearing option; the earlier payment is never consulted. Choosing paid representation at the hearing charges another $1200, while the earlier hire cannot supply its catalogue mitigation to a free continuation of the hearing.

Executed repro: establish a court case, call real `hire_lawyer`, reload. Cash falls by $1200 but the case is unchanged (`legal_count` remains zero and no representation field exists). Then resolve the hearing with a fixed verdict draw of **0.6** and the free self-representation option: verdict is guilty against the unmitigated 0.75 threshold. The paid catalogue mitigation is 0.25; no persisted state can connect the previous hire to the hearing.

Small fix: persist representation/mitigation through an A-owned case applier, let the hearing use that paid appointment without charging twice, and define explicit replacement/upgrade semantics. Test that the pre-hearing command affects the subsequent stored outcome and that its fee appears once.

## 5. [P2] [A/C] Prison events cannot pass their authored state gate

Locations: `src/game/features/justice/record.py:justice_state`; `src/game/events.py` justice-condition delegation; `src/game/content/events/m9_pri.json`.

`justice_state` checks only `reported|charged|court`. The prison family gates on `phase:'sentenced'`, which can never match that accessor. In a real serving fixture none of the five prison events is eligible. Conversely, `m9_pri_release_morning` uses the generic pending-case probe, so it is eligible for someone merely under investigation who has never been imprisoned.

```python
from src.game.events import evaluate_v3_conditions, GameContext
svc, env, p = fresh()
imprison(env)
print(evaluate_v3_conditions(
    {'all':[{'kind':'justice_state','phase':'sentenced'}]},
    GameContext(env, svc), {}, actor_id=p.person_id))
# Actual False while serving; the authored prison gate needs True.
```

Also executed the production `m9_pri_release_morning` condition on an unowned-home adult with a newly reported case: **True**. On a sentenced fixture the complete production prison family yields **no eligible events**.

Small fix: reconcile case-phase and custody/release semantics in the frozen accessor vocabulary, then gate each prison/release event on its actual state. Test all prison events against reported, serving, paroled and genuinely released fixtures. Avoid leaving sentenced phases eligible indefinitely after release.

## 6. [P2] [C] Prison activities report stat gains without applying them

Location: `src/menus/rule_actions.py:cmd_prison_activity`.

The command copies catalogue stat effects into an event's `changes` but never calls the player's stat appliers. The journal claims improvement while the saved stats do not change. The catalogue's `rehab_progress` is ignored too; no rehabilitation state advances.

```python
svc, env, p = fresh()
imprison(env)
p.smarts = p.happiness = 40
svc._save(env)
env = command(svc, env, 'prison_activity', {'activity_id':'prison_library'})
print(env['player'].smarts, env['player'].happiness,
    env['journal'][-1]['changes'])
# Actual: 40, 40; journal {'smarts':2,'happiness':1}.
# Expected: 42, 41; journal actual applied deltas; rehab progress also recorded.
```

Small fix: apply the effects, measure actual clamped deltas, and update rehabilitation via an authoritative case/person seam. Test effects and progress, not merely $0 affordability. Retain the free path.

## 7. [P2] [A/C] Criminal-record restrictions never reach career eligibility

Locations: `src/game/features/careers/core.py:check_requirements,cmd_apply`; `src/game/content/justice/crimes.json` `employer_reject`.

The crime catalogue supplies restricted career paths, and A exposes criminal-record probes, but the careers gate reads neither. The data is validated without being enforced, so the promised record consequences do not affect actual job offers.

Executed real-command repro: convict the adult of `shoplifting` with a fine (the authored rejection list contains `office`); set communication to 20 to satisfy the ordinary prerequisite; apply for an advertised `office_assistant@<employer>` opening. `justice.has_record` is True, `check_requirements` returns eligible, and `careers_apply` produces a **career_offer** pending. No record-specific reason is shown.

Small fix: consult owner-scoped adult conviction crime IDs and the crime/path policy in the common career eligibility authority, including promotion/offer acceptance where appropriate. Preserve the juvenile exemption and lawful recovery paths. Test an affected path, an unaffected path, and a juvenile record; a passing `has_record` leaf test alone is insufficient.

## 8. [P2] [C] Juvenile outcomes describe cases and orders that are never created

Location: `src/game/content/events/m9_juv.json`; missing juvenile case/domain-effect integration.

The juvenile family only changes happiness. For example, `m9_juv_shop_scare/own_up` says a juvenile case, community order and sealed record exist, but no case is opened and no justice record/order is stored. Adult crime commands correctly refuse minors, so these event-only paths are supposed to supply the actual juvenile mechanics; today they are unsupported narrative claims.

Executed repro: instantiate the production school-shop event for a fifteen-year-old, install its pending, and resolve `own_up` via `GameService.command`. The displayed outcome says **“the case stayed juvenile: a community order, a sealed record”**, while the saved justice envelope remains `cases:{}, record:{}, next_num:1`.

Small fix: route the juvenile event through A's case/outcome appliers with juvenile-safe community/fine semantics, and seal through the normal adult-year seam. Test positive juvenile-case creation as well as rejection of adult prison and hiding adult crime tiles. If a choice is meant to be only a warning, its authored outcome must say that honestly.

## Validation and limits

- Focused M9 engine/rule/content/free-exit suite: **39 tests passed**. Log: `/tmp/codex-m5m6-tests/m9-focused.log`. These include case progression, seeded verdicts, juvenile prison rejection and the new fine applier, but do not cover the integration gaps above.
- Justice DOM suite: **32 checks passed**. Log: `/tmp/codex-m5m6-tests/m9-dom.log`. The advertised-state problems above originate in server specs, not client eligibility calculations.
- Production validator via its read-only function: **zero fatal findings, one PENDING warning**. Fixture selftest: **8/8 passed**.
- Independent production probes: `/tmp/m9_probes.py`, `/tmp/m9_more_probes.py`. Fine double-payment, full-surface custody mismatch, fake activity deltas and lawyer-state absence use real commands. The legacy wage defect was also confirmed through real `age_up` ledger postings, not just an isolated phase.
- Positive lifecycle probe: real succession while serving releases the predecessor's sentence and gives the heir no criminal record/custody. Prison-year undo restores the justice envelope; replay reproduces it identically. Script: `/tmp/m9_lifecycle_probe.py`.
- Inspected content is consequence-led and contains no detailed criminal methods. Under-18 crime commands/tiles are gated, and the engine refuses juvenile prison sentences. Those safety gates do not establish that juvenile outcomes or prison recovery content actually update state.
- Same exact-path temporary-directory shim as previous reviews (`~/.lifesim-tmp` → `/tmp/codex-m5m6-tests`); no production/test files edited. No new independent browser journey or full-suite certification. D's current journey rerun remains separate from this review.
