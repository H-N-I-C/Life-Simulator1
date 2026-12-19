# Kimi C — M11 polish (label articles + feed post text)

Scope: Claude's polish task after M11's Codex approval. No commit.
Edited only C-owned files: `src/menus/rule_actions.py`,
`src/game/content/fame/post_types.json`,
`src/game/content/fame/__init__.py`, `tests/test_rules_fame_actions.py`,
plus C's status row and this report.

## 1. Indefinite-article labels ("a" -> "an" before vowels)
- **Bug confirmed:** `join_music` spec label `"Become a %s" % role["label"]`
  produced **"Become a Open Mic Regular"** for the Open Mic Regular role.
- **Fix:** new `_indefinite_name(label)` helper in `src/menus/rule_actions.py`
  (`"an"` when the label's first letter is in `aeiou`, case-insensitive;
  `"a"` otherwise). Applied to:
  - `join_music`: `"Become %s" % _indefinite_name(role["label"])` ->
    `"Become a Bedroom Musician"` (unchanged), `"Become an Open Mic Regular"`.
  - Audited the other two `"<verb> a %s"` label templates in C's specs:
    `take_loan` (`"Take a %s"`) and `adopt_pet` (`"Adopt a %s"`). Their
    current labels (`Personal loan`, `Car loan`, and all six pet species
    labels) all start with consonants, so output is unchanged today, and
    both templates now use `_indefinite_name(...lower())` so future vowel
    labels render correctly too.
- Note on phonetic exceptions: a simple vowel-letter rule keeps
  `"Propose a union"` correct (consonant /j/ sound) — deliberately no blind
  regex rewrite of non-vowel-letter phonetics.

## 2. Post content text for A's feed `text` line (handoff to A)
- Cause: B's `02-contracts-B.md` §1 asks for "the post text (C's content,
  verbatim)" on each of the 8 own-feed lines, and `fame.js` already renders
  `p.text || p.kind || p.post_id`. A's `fame_view` `posts_out` in
  `src/game/features/fame/projection.py` (A-owned, untouched by C) projects
  `{post_id, platform_id, platform_label, kind, turn, engagement}` with no
  `text`, so the feed falls back to raw slugs like `quiet_update`.
- **C content delivered:**
  - Every row in `src/game/content/fame/post_types.json` now carries a
    `"text"` field: short, first-person, original verbatim post copy (no
    placeholders, no real brands/people/platforms, free of stat promises).
  - New accessor `content.post_feed_text(post_type_id)` in
    `src/game/content/fame/__init__.py` returns the `text` string (or `None`
    for an unknown kind).
  - C's `_validate_post_types` now enforces `_require_str(p, "text", where)`
    so a post kind can never ship without feed copy. D's validator allows
    the additive key and passes.
- **Exact change for A (Kimi A owns `projection.py`):** in `fame_view`'s
  `posts_out` comprehension add `"text"` (and import C's content module if
  not already imported in that file):
  ```python
  # top of function or module: from src.game.content import fame as fame_content
  posts_out = [{
      "post_id": p["post_id"], "platform_id": p["platform_id"],
      "platform_label": _platform_label(env, p["platform_id"]),
      "kind": p["kind"], "turn": p["turn"],
      "engagement": p["engagement"],
      "text": fame_content.post_feed_text(p["kind"]),
  } for p in reversed(fm["posts"][-8:])]
  ```
  B's `fame.js` line 363 picks up `p.text` with zero client changes, rendering
  e.g. `Still practising, still showing up. Some weeks the small steps are the whole story. — Chatterbox · 311`.

## Verification
- PASS `python3 -m unittest tests.test_rules_fame_actions tests.test_fame_content` — **34 tests OK**.
  - `test_labels_use_an_before_vowel_roles`: checks exact join labels for
    Bedroom/Open Mic, no `a <vowel>` across all role join labels, and direct
    `_indefinite_name` cases. (Fails pre-fix on `Become a Open Mic Regular`.)
  - `test_post_types_provide_feed_text_for_A`: reloads the catalogue through
    C's validator, asserts all 8 rows have non-empty placeholder-free `text`,
    `post_feed_text` round-trips and returns `None` for unknown ids.
- PASS `tests.test_rules_fame_actions` (22 tests) under `PYTHONHASHSEED` 0, 1, 42.
- PASS `tests.test_game_m11_fame` (21 tests OK).
- PASS `python3 tools/validate_m11_fame.py` — no fatal findings; only the
  known pre-existing `PENDING careers.json` note.
- PASS `git diff --check`.
- A feed projection itself: PENDING on A applying the one-line `text` wiring
  above (A's file ownership respected).

## Self-check (00-SELF-CHECK.md)
- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (join label test fails on pre-fix `Become a Open Mic Regular`; feed test fails on missing `text` key).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Pure string/content lookups; no RNG.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. (`post_feed_text` returns None for unknown kind; loader raises `FameDataError` on missing `text`.)
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (N/A — labels and text only.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (No save fields; `text` is derived at projection time from `kind`, so older stored posts work immediately.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (Labels/copy only, no gate changes.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template).
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. (`projection.py` left for A; `post_types.json` minimal 8-line diff.)
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — C content/labels; B already renders `p.text`.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
