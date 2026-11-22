# Codex review — M5 + M6

Reviewed 2026-11-22 against working tree based on `c45c2ef5`, the frozen kickoffs/contracts and amendments. **Changes requested: four P1 findings and four P2 findings.** Production files were not edited. Excluded the three in-flight items named in the request (phase wiring, event audiences/social-invite exit, lead browser play).

## Reproduction setup

All snippets below run from the repository root with `PYTHONPATH=.`. Execute this setup before each finding's snippet. These are real GameService envelopes and production appliers/rule handlers; phase results are posted through the normal rule adapter. Direct fixture changes establish balances/ages deterministically and are not proposed gameplay paths.

```python
import copy
import tempfile
from src.game.service import GameService
from src.game.context import RuleContext
from src.game import rule_adapter
from src.game.features.assets import state as assets, phase as finance
from src.game.features.projects import consequences
from src.menus import rule_actions as rules

def fresh(cash=100000):
    svc = GameService(tempfile.mkdtemp(dir='/tmp'))
    state = svc.new_game(dict(first_name='Ada', last_name='Lee',
        gender='female', country='Australia', seed=7), 'create')
    env = svc._load(state['game_id'])
    player = env['player']
    player.age = 20
    player.money = cash
    env['balances'][player.person_id] = cash
    env['turn']['turn_id'] = 't_probe'
    return svc, env, player

def finance_year(svc, env):
    result = finance.run_finance_phase(env, None, svc, None)
    rule_adapter.post_money_entries(env, svc, env['turn']['turn_id'],
        env['player'].age, result['money_entries'])
    return result
```

## 1. [P1] [A] Financed sales deduct the secured principal twice

Location: `src/game/features/assets/state.py:356-371` (`sell_asset`).

The sale emits both a negative principal repayment and an already-netted income leg. A $100,000 sale settling $80,000 debt decreases cash by $60,000, although the handler reports $20,000 proceeds. This destroys $80,000 and makes selling a mortgaged home potentially ruinous.

```python
svc, env, p = fresh()
hid = assets.acquire_home(env, p, label='Home', price=100000,
    funding={'mortgage': dict(principal=80000, annual_rate_bp=0,
        term_years=10, payment_per_year=8000)})
before = p.money
proceeds = assets.sell_asset(env, p, hid)
print(before, p.money, p.money-before, proceeds)
# Actual: 78000 18000 -60000 20000
# Expected cash after sale: 98000 (delta +20000).
```

Small fix: retain the repayment leg and post **gross** sale value as income; return net proceeds separately. If the frozen net-leg wording must remain, explicitly amend it with Claude so the ledger represents a balanced cash transaction. Add a financed-sale assertion on cash AND net worth; delta-equals-sum alone accepts the bad pair of legs.

## 2. [P1] [A] Default/refinancing creates spendable cash without a new advance

Locations: `src/game/features/assets/loans.py:101-106`, and the analogous deficiency leg in `repossess`.

Replacing an existing debt with a collections/deficiency loan emits a positive `loan_borrow` cash leg without an offsetting settlement. On an unsecured default the same debt remains, but its full principal becomes fresh money. A later default of the deficiency repeats the process with another `l_def_...` loan.

```python
svc, env, p = fresh(0)
lid = assets.take_loan(env, p, amount=10000, kind='personal',
    term_years=10, rate_bp=0)
p.money = 0
env['balances'][p.person_id] = 0
env['assets']['loans'][lid]['missed_years'] = 2
result = finance_year(svc, env)
print(p.money, [(e['category'], e['amount'])
    for e in result['money_entries']])
# Actual: 9750 [('other', -250), ('loan_borrow', 10000)]
# Expected: default itself supplies no cash; only the late fee changes it.
```

Small fix: represent debt transfer without a cash advance, or pair the required deficiency borrow leg with an equal settlement leg. The frozen contract itself asks for the borrow leg, so agree its balancing treatment with Claude. Apply the same treatment to repossession deficiencies. D should assert no cash gain on default, including a second default of the replacement loan.

## 3. [P1] [A] Every scheduled loan spends the same opening balance

Locations: `src/game/features/assets/phase.py:38-46`; `src/game/features/assets/loans.py:37`.

Loan servicing accumulates entries for posting later, but each affordability check reads unchanged `person.money`. Two loans each due $1,000 both become paid off with only $1,000 available; cash ends at -$1,000 instead of the second loan entering arrears. Thus the normal arrears/repossession ladder is bypassed for later loans.

```python
svc, env, p = fresh(1000)
ids = [assets.take_loan(env, p, amount=1000, kind='personal',
    term_years=1, rate_bp=0) for _ in range(2)]
p.money = 1000
env['balances'][p.person_id] = 1000
finance_year(svc, env)
print(p.money, [(env['assets']['loans'][i]['status'],
    env['assets']['loans'][i]['missed_years']) for i in ids])
# Actual: -1000 [('paid_off', 0), ('paid_off', 0)]
```

Small fix: pass a running available-cash budget into servicing and reserve each emitted payment/fee before checking the next liability. Keep the single ledger posting boundary. Cover two individually affordable but jointly unaffordable loans.

## 4. [P1] [A] Pending consequences can land on a successor

Locations: `src/game/features/projects/consequences.py:67-74,92-108`; succession in `src/game/service.py:2772` onward.

Consequence records contain no owner/life identity. `apply_due` compares only age, and succession does not expire the deceased's pending records. If the heir is younger than the deceased's due age, that consequence survives until the heir reaches it and posts against the heir. This violates M6 ruling 10.

```python
svc, env, parent = fresh()
parent.age = 30
cid = consequences.record_consequence(env, parent,
    source_key='chain:parent', due_age_offset=2,
    effects={'money':500}, journal_text='Parent reward')
heir = copy.copy(parent)
heir.person_id = 'heir'
heir.age = 20
env['player'] = heir
entries, events = [], []
consequences.apply_due(env, heir, 32, entries, events)
print(env['consequences']['entries'][cid]['status'], entries)
# Actual: applied; +500 income leg addressed to account_owner_id='heir'.
# Expected: deceased's consequence expires and emits no reward.
```

This probe isolates the consumer after changing player identity; static inspection confirms the real succession seam leaves the consequence envelope intact. The existing `test_expiry_across_generations_never_applies` only ages the SAME player beyond due age, so does not exercise succession.

Small fix: store owner/life identity at record time and expire pending consequences on death/succession; reject mismatched owners when applying and projecting. Add a real `continue_as` regression with a younger heir, including reload before due age.

## 5. [P2] [A; C integration] Restarting an abandoned project discards progress

Location: `src/game/features/projects/state.py:232-242`; caller `src/menus/rule_actions.py:4873`.

Abandon retains the old row, but a subsequent start always allocates a new row at progress zero. The UI explicitly promises “progress kept”, and M6 C/D contracts require a restart to resume.

```python
svc, env, p = fresh()
ctx = RuleContext(env, svc)
payload = dict(catalogue_id='learn_violin', hours_per_week=2)
rules.cmd_start_project(ctx, p, payload, None)
old = next(iter(env['projects']['entries'].values()))
old['progress'] = 50
rules.cmd_abandon_project(ctx, p, {'project_id':old['project_id']}, None)
rules.cmd_start_project(ctx, p, payload, None)
print([(e['status'], e['progress'])
    for e in env['projects']['entries'].values()])
# Actual: [('abandoned', 50), ('active', 0)]
# Expected resumed active progress: 50.
```

Small fix: reactivate the current owner's matching abandoned record after validating budget/hours. C should ensure a restart's charging/key policy matches the resumed record; cover restart after reload and a second abandonment in a later year.

## 6. [P2] [C] Reducing project hours can require an impossible tradeoff

Locations: `src/menus/rule_actions.py:4842-4850,4901` (`_tradeoff_needed`, `cmd_add_hours`).

The command checks committed hours PLUS the entire replacement allocation, instead of its delta. At 35 committed hours, reducing a 15-hour project to 10 is rejected as 45 hours even though the result is 30. B correctly hides the toggle when the result fits the server-projected budget, so this legitimate change fails from the UI.

```python
svc, env, p = fresh()
ctx = RuleContext(env, svc)
for cid, hours in [('learn_violin',15), ('learn_guitar',10),
                   ('learn_piano',10)]:
    rules.cmd_start_project(ctx, p,
        dict(catalogue_id=cid, hours_per_week=hours), None)
first = next(iter(env['projects']['entries'].values()))
rules.cmd_add_hours(ctx, p,
    dict(project_id=first['project_id'], hours_per_week=10), None)
# Actual: RuleError: over the weekly time budget ...
# Expected: succeeds, committed hours become 30.
```

Small fix: check `hours - entry['hours_per_week']` for changes. Also replace the helper's hard-coded base 40-hour comparison with A's `free_hours(env, person)` accessor so tradeoff notices reflect Amendment 1's school/job obligations.

## 7. [P2] [C] Paid project specs advertise affordability the command rejects

Location: `src/menus/rule_actions.py:4962-4991` (`project_specs`).

The command's `_start_project_gate` checks price against cash, but specs independently implement only age/trait/duplicate gates. With $0, violin is enabled with no reason and a $220 preview; dispatch then refuses “cannot afford it”. B renders the server flag correctly, so this needs a server-side fix.

```python
svc, env, p = fresh(0)
ctx = RuleContext(env, svc)
spec = next(s for s in rules.project_specs(ctx)
    if s.get('catalogue_id') == 'learn_violin')
print(spec['enabled'], spec['reason'], spec['known_costs'])
# Actual: True None [{'label': 'Cost', 'amount': 220}]
rules.cmd_start_project(ctx, p,
    dict(catalogue_id='learn_violin', hours_per_week=2), None)
# Actual: RuleError: cannot afford it.
```

Small fix: reuse the command's gate for specs using a valid advertised hours option, then attach the per-option budget/tradeoff metadata. D should pin enabled/reason parity at $0, exact price, and one dollar short.

## 8. [P2] [A] Selling/repossessing an insured asset leaves premiums running

Locations: `src/game/features/assets/state.py:372-374`, `src/game/features/assets/loans.py:133-139`, and policy iteration in `src/game/features/assets/phase.py:89-102`.

Neither exit removes attached policies. The finance phase charges every policy owned by the player without checking whether its asset remains owned. A sold car therefore keeps generating annual insurance expenses; repossession has the same omission. This makes a supposed exit retain a recurring cost.

```python
svc, env, p = fresh()
car = assets.register_car(env, p, label='Car', price=5000)
assets.insure(env, p, car, policy={'premium_per_year':500})
assets.sell_asset(env, p, car)
result = finance.run_finance_phase(env, None, svc, None)
print([(e['occurrence_id'], e['amount'])
    for e in result['money_entries']])
# Actual: [('fin:premium:po_2:20', -500)]
# Expected: no premium on a disposed asset.
```

Small fix: cancel attached policies when ownership ends, and defensively skip policies whose asset is no longer owned by that account. Test both sale and repossession, then another year/reload.

## Validation and limits

- Focused engine/content/rule suites: **111 tests passed** (`test_game_m5*`, `test_game_m6*`, `test_rules_m5*`, `test_rules_m6*`, `test_rules_asset_actions`, `test_rules_project_actions`, `test_assets_content`, `test_projects_content`). The initial direct invocation hit read-only `~/.lifesim-tmp`; rerun used a process-local `expanduser` shim for that exact test path to `/tmp/codex-m5m6-tests`. No production/test files were changed for this workaround.
- All eight repros above were executed against the reviewed tree. Consequence repro is explicitly an isolated identity-transition probe, not an end-to-end succession journey.
- Assets DOM suite: **43 checks passed**; Projects DOM suite: **46 checks passed**. Relationship-policy suite: **29 tests passed**.
- Additional undo/relationship regression run with the same temporary-directory shim: **43 tests, 2 failures, 2 errors** (all four in the undo suite). `test_redone_year_replays_identically` errors on reused request ID/different payload; `test_undo_restores_all_surfaces` errors on an unresolved pending; `test_spend_time_undone_fully` and `test_death_undo_restores_alive_ledger_and_age` fail because `settle_clean_year` cannot settle a clean year. These were not isolated to a new M5/M6 defect and are not additional ranked findings. **[D]** Triage these harness/pending interactions before claiming the broader undo gate passes. Detailed local log: `/tmp/codex-m5m6-tests/regression.log`.
- Passing ledger-sum checks cannot prove economic conservation when erroneous legs themselves create/destroy cash (findings 1–2). Add expected transaction-level balance/net-worth assertions.
- Existing M6 QA summary describes an earlier partially landed tree with pending/skipped journeys; it does not establish coverage of the now-present features.
- No new browser play was performed. Existing migration and finance/project tests passed within the focused run; this is not a full-suite or full-life certification.
