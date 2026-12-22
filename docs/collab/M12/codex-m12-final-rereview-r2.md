# M12 final re-review — fix round 2

**M12 NOT APPROVED: #3 and #4 CLOSED; #5 remains PARTIAL (QA tooling and final evidence).** #1/#2 remain closed. No additional gameplay finding in this review.

Reviewed the completion note's Fix round 2 section, the changed conditions/renderer/regressions, current journey artifacts and harness corrections, and B's real-browser evidence. Independently repeated the previous public-command repros.

## #3 — CLOSED: marriage preserves commoner-partner scenes

The conditions now distinguish `royal_birthright` from current membership through A's authority. Repeated the same repro: a disclosed commoner engagement fixture, public resolution of the privacy agreement, then public `plan_wedding` and wedding `resolve_decision`. The spouse becomes an active consort with `birthright=False`; the same-partner quiet invitation remains eligible, alongside the commoner-career and divorce-pressure scenes. Previously the wedding closed the privacy arc.

The added real-wedding regression passes. Existing single/divorced/replacement-partner checks also pass; the partner-keyed agreement remains intact.

## #4 — CLOSED: public choice labels render the bound heir

`instantiate3` now uses the existing bound-person renderer for option labels without selecting a new target. The original public-state repro now returns:

```
Name Nerys Vaelen as your designated heir
Change your designated heir to Kid0 Lee
Talk it through with Kid0 Lee first
```

The names match the stored role bindings, with no `{person:` tokens. The public-label regression and existing confirmation, stale-target, free-exit and private-will checks pass.

## #5 — PARTIAL: behavioral evidence improved; the frozen QA deliverable is unfinished

**Remaining P2; owner D / Claude.** `tools/validate_m12_royalty.py` and `docs/collab/evidence/M12/`.

Accepted improvements:

- J6 now queries derived sovereign status through `membership()`; J7's minor fixture resets `regency_cleared_generation` coherently.
- The current `journeys.json`/`journeys.md` contains **22 PASS, zero FAIL/PENDING, seed 8309**, including two transitions, fallback, regency, vacancy and both exit journeys. The old failures are absent from this current run. This is inspected agent evidence, not a fresh independent full-manifest run.
- B's existing real-Chromium B1–B3 evidence supplies actual UI commands, confirmation/focus checks, modal hit-testing over live/history-restored panels, both phone widths and error/overflow checks. Together with the previously inspected B4 screenshots, it addresses the browser portion separately from D's HTTP-only journeys. D need not duplicate those browser checks merely to rename its harness.

Remaining release-verification gaps:

1. **The validator is explicitly unfinished.** Independently reran it with output isolated in `/tmp/m12-final-r2-validator`: exit **1**, **17 PASS / 1 PENDING / 51 ERROR**. It still expects a separate `titles.json` and explicit public-audience declarations. All 51 definitions pass production structural validation, and the four production catalogue loaders succeed; these are obsolete validator expectations, not 51 demonstrated content defects. Nevertheless, the validator is a specified D1 QA deliverable, and its unshipped status does not complete that frozen requirement. Reconcile its checks with the actual title/audience representation and regenerate its evidence.
2. **Per-seed evidence has not been refreshed.** The completion note reports full runs for 8101/8203, but `journeys.seed8101.json` and `.seed8203.json` each still contain only **9 PASS**; `.seed8309.json` still contains **4 PASS / 1 PENDING**, including the obsolete claim that scrutiny content is absent. Publish the complete current per-seed results and matching Markdown so final evidence consistently supports the reported runs.

This narrows #5 to QA completion and record consistency. The frozen contract still requires completed verification/evidence; the completion note expressly leaves the validator work undone. Finish these two items before final milestone approval.

## Independent verification

- **45 tests passed:** relationship content, designation/event labels/exile replay, phase resume and public undo (`tests.test_rules_royalty_content_2`, `tests.test_rules_royalty_content_7`, `tests.test_game_phase_resume`, `tests.test_game_v2_undo`).
- Royalty DOM suite: **80 checks passed**.
- Original real-wedding/public-label probe: `/tmp/m12_final_r1_probe.py`, passed with the corrected eligibility and labels.
- Production validation: **51** royal events; family counts **6/8/10/8/8/11**; kingdom/house/duty/estate loaders all succeed.
- `git diff --check`: passed. Only this review report was added; no implementation edits or commits.
