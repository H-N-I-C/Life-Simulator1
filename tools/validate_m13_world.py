"""M13 world content validator (docs/collab/M13/02-contracts.md).

Checks, loudly and without the running game:

1. conditions.json: every percentage is an int within 80..125, and the
   steady state is exactly 100 throughout.
2. Every m13_world event (ids starting with ``m13_world_``), found in
   src/game/content/events/*.json and/or docs/collab/M13/draft-m13_world.json:
   - conditions.min_age is set (int >= 0)
   - conditions.once_per_lifetime is set (bool, deliberate)
   - at least two real options (choices)
   - at least one free option (no positive money cost and no negative
     money effect)
   - no unfilled {placeholders} in player-facing text (title, text,
     choice labels, outcome_texts)

Exit code 0 = all checks pass; 1 = at least one failure.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT_EVENTS = os.path.join(ROOT, "src", "game", "content", "events")
CONDITIONS = os.path.join(ROOT, "src", "game", "content", "world",
                          "conditions.json")
DRAFT = os.path.join(ROOT, "docs", "collab", "M13",
                     "draft-m13_world.json")

PCT_KEYS = ("salary_pct", "home_price_pct", "rent_pct",
            "business_demand_pct", "market_drift_pct")
BRACE_RE = re.compile(r"\{[^{}]+\}")

failures = []


def fail(msg):
    failures.append(msg)


def check_conditions():
    with open(CONDITIONS, encoding="utf-8") as f:
        data = json.load(f)
    states = data.get("states")
    if not isinstance(states, dict) or not states:
        return fail("conditions.json: states must be a non-empty object")
    for name, row in states.items():
        for key in PCT_KEYS:
            value = (row or {}).get(key)
            if not isinstance(value, int) or isinstance(value, bool):
                fail("conditions: %s.%s must be an int: %r"
                     % (name, key, value))
            elif not 80 <= value <= 125:
                fail("conditions: %s.%s = %s outside 80..125"
                     % (name, key, value))
        if name == "steady":
            for key in PCT_KEYS:
                if (row or {}).get(key) != 100:
                    fail("conditions: steady.%s must be 100, got %r"
                         % (key, (row or {}).get(key)))
    if "steady" not in states:
        fail("conditions.json: steady state is missing")


def iter_world_event_files():
    """Yield (path, event) for every m13_world event, wherever it lives."""
    found = []
    if os.path.isdir(CONTENT_EVENTS):
        for name in sorted(os.listdir(CONTENT_EVENTS)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(CONTENT_EVENTS, name)
            try:
                with open(path, encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, ValueError):
                continue
            events = doc.get("events") if isinstance(doc, dict) else doc
            if isinstance(events, list):
                for ev in events:
                    if isinstance(ev, dict) and \
                            str(ev.get("id", "")).startswith("m13_world"):
                        found.append((path, ev))
    if os.path.exists(DRAFT):
        with open(DRAFT, encoding="utf-8") as f:
            doc = json.load(f)
        for ev in doc.get("events", []):
            if isinstance(ev, dict) and \
                    str(ev.get("id", "")).startswith("m13_world"):
                found.append((DRAFT, ev))
    return found


def money_cost(choice):
    cost = choice.get("cost") or {}
    if isinstance(cost.get("money"), (int, float)) and not isinstance(
            cost["money"], bool) and cost["money"] > 0:
        return cost["money"]
    effects = choice.get("effects") or {}
    if isinstance(effects.get("money"), (int, float)) and not isinstance(
            effects["money"], bool) and effects["money"] < 0:
        return -effects["money"]
    return 0


def check_braces(where, text):
    if isinstance(text, str) and BRACE_RE.search(text):
        fail("%s: unfilled {placeholder} in %r" % (where, text))


def check_events():
    found = iter_world_event_files()
    if not found:
        fail("no m13_world events found in content events or draft")
        return
    for path, ev in found:
        eid = ev.get("id", "?")
        where = "%s (%s)" % (eid, os.path.relpath(path, ROOT))

        conds = ev.get("conditions") or {}
        min_age = conds.get("min_age")
        if not isinstance(min_age, int) or isinstance(min_age, bool) \
                or min_age < 0:
            fail("%s: conditions.min_age must be set (int >= 0), got %r"
                 % (where, min_age))
        if not isinstance(conds.get("once_per_lifetime"), bool):
            fail("%s: conditions.once_per_lifetime must be set to a bool"
                 % (where))

        choices = ev.get("choices")
        if not isinstance(choices, list) or len(choices) < 2:
            fail("%s: needs at least two options, got %r"
                 % (where, len(choices) if isinstance(choices, list)
                    else choices))
        else:
            if not any(money_cost(c) == 0 for c in choices
                       if isinstance(c, dict)):
                fail("%s: no free option (every choice charges money)"
                     % where)

        check_braces(where, ev.get("title"))
        check_braces(where, ev.get("text"))
        for choice in choices or []:
            if not isinstance(choice, dict):
                continue
            check_braces("%s choice %r" % (where, choice.get("id")),
                         choice.get("label"))
            check_braces("%s choice %r" % (where, choice.get("id")),
                         choice.get("outcome_text"))


def main():
    check_conditions()
    check_events()
    if failures:
        print("M13 world validation FAILED (%d problem%s):"
              % (len(failures), "s" if len(failures) != 1 else ""))
        for msg in failures:
            print("  - %s" % msg)
        return 1
    print("M13 world validation passed: conditions in 80..125 "
          "(steady = 100), all m13_world events well-formed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
