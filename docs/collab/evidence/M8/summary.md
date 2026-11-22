# M8 QA summary (Kimi D, 2026-11-22) — FINAL with Codex standing probes

Validator: exit 0; selftest 8/8.
Journeys x3 seeds (8101/8203/8309), FINAL: **identical — 14 PASS /
1 FAIL / 2 SKIP.**

## PASS (all seeds)
Goals lifecycle + exclusive 409; heirloom acquire (300 == advertised)
and inheritance (holder re-points, origin generation intact, NO
purchase leg); **wills: successor == willed heir, rewrite bumps the
version**; records survive succession; **Codex standing probes:**
record figures captured exactly at death (money + net worth);
**achievements unlock once** (unique ids across the year); **paid
event option charges exactly once** — one leg == advertised, stable
across undo/replay (verified on two event families); family-tree
invariants; conservation; migration (derived achievements/heirlooms
from surviving envelopes are legitimate auto-unlocks); memory cap +
uncover_count; Legacy screen at 390+320.

## FAIL (A, all seeds — the one genuine gap)
**Heirloom provenance: `origin_life_id` is null on the envelope
entity after inheritance.** The probe reads the ENVELOPE (not the
projection), so this is an engine gap despite the Codex provenance
fix: the entity keeps `catalogue_id`/`label` but loses the origin
life. `generation_acquired` is also null on fresh acquisitions (both
fields per A's freeze §2).

## SKIP (honest, all seeds)
second_succession (no eligible third generation in one arc — the
assertion is scripted and engages when the successor can continue)
and will_override (the try_for_baby chain did not reach two eligible
children within the bound this run).
