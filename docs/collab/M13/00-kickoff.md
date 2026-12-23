# M13 (lean): World calendar and economic cycles. Kickoff DRAFT v1 (Claude, 2026-12-22)

**Scope.** The user asked to start the new milestone after Claude recommended a lean M13 so that M14 (independent NPC lives) can follow quickly. In scope: **M13a calendar + M13b economy** from [01-spec.md](01-spec.md). Deferred, not dropped: technology transitions, institution openings/closings, and matched-cohort comparison (M13c).

**User-testable result.** Pick a starting year, see the year beside your age, live through a boom and a downturn that really change job offers, home prices and business demand, look back at the world's history, and continue as your child in the same world year.

## Rulings
1. **One clock.** `env["world"]["year"]` is the only calendar. It moves +1 exactly once per completed `age_up`, at `year_start`. Commands, reloads, pending resolutions, resumed years and views never move it. Undo restores it. Succession keeps it.
2. **Birth year is derived**: `year - age`, for every person. Never stored twice.
3. **Starting year** is an optional creator choice from a short list (default: a present-day-like year). Fictional framing: no real recessions, companies, politicians or disasters by name.
4. **Economy state** is one of `boom`, `steady`, `downturn`, `recovery`, held for whole years. Transitions are drawn deterministically from the save's own basis (the `det_hash` pattern in `business/market.py`), never from the shared gameplay RNG. Ordinary lives keep their existing event draws.
5. **One condition snapshot per year.** Every consumer reads the same saved snapshot. No module computes its own multiplier.
6. **New offers only.** Conditions change *new* job salaries, *new* home/rent quotes, *new* loans and yearly business demand/market drift. Existing salaries, leases, mortgages and loans keep their terms. `places.local_price` also bills existing rent and upkeep, so it must **not** change; new quotes go through a separate function.
7. **Bounded.** No condition may make essentials unreachable: a legal free or affordable home, education and job route remains in every state. Multipliers stay within 0.80–1.25. Cash never goes below zero.
8. **Jobs.** A downturn may add a layoff *event* with real choices and a free path. Never a silent job loss.
9. **Old saves** get a calendar once, by migration: default start year plus current age, state `steady`, empty history. Never invent past events for them.
10. **Honest UI.** When a condition changes a price or salary, the player can see why ("Downturn: new salaries 10% lower").
11. **World events** follow the v3 schema: at least two real options, a free one, age-true text, `min_age` set on every event, `once_per_lifetime` set deliberately.

## Stages (each playable in the browser)
- **M13a:** clock, creator start year, year in the header, World panel with history, succession and undo.
- **M13b:** cycle, snapshot, salary/home/business effects with reasons, events.

## Process
Stage 1 (now): each owner checks their contract section against the real code and reports. **No code in Stage 1.** Claude reconciles and freezes. Stage 2 (code) starts when M12 is committed and Claude sends the release. Codex does one consolidated review at the end. Max one active task per agent.
Tests: focused only for the Kimis, see the test rule in [00-TEAM.md](../00-TEAM.md). The full suite belongs to the milestone review.
