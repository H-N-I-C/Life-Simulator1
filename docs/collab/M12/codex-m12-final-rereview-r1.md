# M12 final re-review — fix round 1

**CHANGES REQUESTED: #1 and #2 CLOSED; #3 and #4 PARTIAL, with the remaining findings below.** This review covers only findings #1–#4 in `codex-m12-final.md`. Finding #5 is outside scope; this is not milestone approval.

Read the completion note's Fix round section, inspected the slot/applier/predicate/condition/confirmation changes, and repeated the original repros through public commands and the disclosed event/replay fixtures.

## #1 — CLOSED: royal events reach the production yearly route

`m7_events_phase` now calls `_m12_royal_slot` before the general pool. The original two-year public `age_up`/`resolve_decision` trace now reaches the `("m12_roy_",)` sampler and naturally serves `m12_roy_scandal_guest_list_leak`. It previously reached only the M7–M11 general pool.

The slot excludes its persisted per-person `served` list permanently, rather than relying on M7's two-year cooldown. Nonmembers return before slot-state creation or any RNG draw. The added tests exercise three simulation seeds, natural age-up/resolve, ordinary lives, fresh-service reload and rollback of served ids on public undo. No remaining finding for #1.

## #2 — CLOSED: exile occurrence replay survives return and reload

The original actual `court_rift` event/public resolve repro now records an `exile` occurrence for a non-sovereign. Immediate domain replay is enabled; after a public return, the same trusted occurrence leaves `exiled=False` instead of exiling the person again.

`set_exile` recognizes matching person/kingdom occurrences before fresh-action gates, stores sovereign crown transitions under a separate child occurrence, and rejects conflicting primary occurrence reuse before mutation. The new tests cover sovereign and non-sovereign replay, public return, fresh-service reload, unchanged generation/history/residence/cooldown and conflicting operation reuse. No remaining finding for #2.

## #3 — PARTIAL: commoner spouses are excluded after a real wedding

**Remaining P2; owner C / Claude.** `src/game/content/events/m12_royalty_relationships.json:19` and equivalent conditions on the invitation/career scenes.

The original single-life repro is fixed: the three partner/marriage scenes no longer bind a person when the player has no partner. Required roles now follow real relationships/unions, and partner-keyed flags prevent a replacement partner inheriting the old agreement.

However, the new `not royal_member` condition confuses commoner origin with absence of current royal membership. Independently created a royal adult with a disclosed commoner engagement fixture, publicly resolved the privacy agreement, then used **public `plan_wedding` and `resolve_decision`** to marry that same partner. Before the wedding, `household_invitation_quiet` is eligible. Afterward, A correctly reports the spouse as `entry_route="marriage"`, `birthright=False`, `office="consort"`; the invitation and commoner-career scenes all become ineligible because the spouse is now a royal member. The continuing same-partner privacy arc is cut off by marriage.

The new married-state test misses this because `add_commoner_partner(..., married=True)` creates a union without reconciling royal membership and explicitly asserts the spouse has no membership.

**Required:** distinguish royal birthright/origin from consort membership using A's authority, so a commoner who marries in remains eligible for these scenes. Add the real wedding/reconciliation path to the regression and retain single/divorced/replacement-partner exclusions.

## #4 — PARTIAL: name/change choices expose unresolved person tokens

**Remaining P2; owner C / Claude.** `src/game/content/events/m12_royalty_succession.json:113`, `:215`, `:238`; `src/game/events.py` option-label construction.

The required name/change/revoke/fallback events are now present. Their mutation path binds the candidate once, calls A's eligibility/applier, requires a player-submitted boolean confirmation, and preserves free exits/private wills. Missing/nonboolean confirmation returns 400; explicit false and stale/ineligible candidates are refused. The production catalogue now contains 51 structurally valid royal events.

But production instantiation renders person tokens in the scene text/outcomes, while copying choice labels verbatim. Independently offered the real name event, publicly confirmed it, then offered the real change event. Public `get_state(...).pending_decision.options` contains:

```
Name {person:heir} as your designated heir
Change your designated heir to {person:heir}
Talk it through with {person:heir} first
```

The scene text correctly names the bound person, proving the binding exists; the labels themselves are unfinished schema text. This fails the frozen requirement for display-ready labels without raw tokens.

**Required:** render these labels on the server using the existing bound-person renderer, without rebinding the target, and assert the public pending labels contain the correct name and no `{person:` token. Preserve confirmation and free-exit behavior.

## Verification

- **61 tests passed:** production royal slot, relationship content, succession/exits content, designation/exile replay, dynasty consolidation, phase resume and public undo (`test_game_m12_royal_slot`, `test_rules_royalty_content_2`, `_6`, `_7`, `test_game_m12_consolidation`, `test_game_phase_resume`, `test_game_v2_undo`). The remaining findings reproduce outside those passing assertions as described above.
- Original repro: `/tmp/m12_final_probe.py`; additional real-wedding/public-label repro: `/tmp/m12_final_r1_probe.py`. Event source/age/engagement fixtures are disclosed; wedding, designation, resolution and return use real public commands. Replay deliberately re-enters the registered domain with its trusted occurrence.
- All **51** royal definitions pass production `validate_event3`; `git diff --check` passes.
- No implementation edits or commits. Only this re-review report was added; no finding #5/browser journey re-review was performed.
