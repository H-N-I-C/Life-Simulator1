"""M6 remembered-consequence store (A-owned, FROZEN §3 + rulings 1/6/10).

`record_consequence` is A's applier (ruling 6): C's chain events call it
at resolve time through the v3 domain-effect boundary, and C's
abandon hooks record directly. A computes `due_age` at RECORD time
(player age + due_age_offset, offset 1-10); effects are stored FLAT
(money + v3 stat keys only) so resolve never re-samples and replay is
byte-identical. Duplicate source_key with different data is a typed
error (the store-level "no duplicated rewards" guarantee); identical
data returns the existing record (idempotent replay).
"""

import textwrap
from src.game.features.projects.state import (
    EFFECT_KEYS, ensure_consequences, _turn)


def _normalise_effects(effects):
    if not isinstance(effects, dict) or not effects:
        raise ValueError("consequence effects must be a non-empty dict")
    out = {}
    for key, value in effects.items():
        if key not in EFFECT_KEYS:
            raise ValueError(f"unsupported consequence effect: {key!r}")
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"consequence effect {key} must be an int")
        if value:
            out[key] = value
    if not out:
        raise ValueError("consequence effects must not be all zero")
    return out


def record_consequence(env, person, *, source_key, due_age_offset,
                       effects, journal_text, preview_label=None):
    """The ONLY writer of env["consequences"]. Returns consequence_id.

    ruling 1: `preview_label` is stored at record time from C's
    supplied text (defaulting to journal_text) and B renders it
    verbatim — A never composes descriptions.
    ruling 10: a consequence due after death EXPIRES at the phase and
    never applies to a successor.
    """
    cs = ensure_consequences(env)
    if not isinstance(source_key, str) or not source_key:
        raise ValueError("source_key must be a non-empty string")
    if not isinstance(due_age_offset, int) \
            or isinstance(due_age_offset, bool) \
            or not 1 <= due_age_offset <= 10:
        raise ValueError("due_age_offset must be an int in 1..10")
    if not isinstance(journal_text, str) or not journal_text.strip():
        raise ValueError("journal_text must be a non-empty string")
    flat = _normalise_effects(effects)
    due_age = person.age + due_age_offset
    preview = preview_label if isinstance(preview_label, str) \
        and preview_label else journal_text
    # uniqueness is per LIFE: (owner_id, source_key). Same owner +
    # identical data -> idempotent return; same owner + different data
    # -> typed error (no duplicated rewards within a life); ANOTHER
    # life (a successor re-living the same authored chain) gets its own
    # independent record (Codex R3).
    for existing in cs["entries"].values():
        if existing.get("owner_id", person.person_id) != person.person_id:
            continue
        if existing["source_key"] != source_key:
            continue
        same = (existing["due_age"] == due_age
                and existing["effects"] == flat
                and existing["journal_text"] == journal_text)
        if same:
            return existing["consequence_id"]
        raise ValueError(
            f"consequence source_key reused with different data: "
            f"{source_key}")
    consequence_id = f"csn_{cs['next_num']}"
    cs["next_num"] += 1
    cs["entries"][consequence_id] = {
        "consequence_id": consequence_id, "source_key": source_key,
        "owner_id": person.person_id,  # Codex #4: life identity
        "due_age": due_age, "effects": flat, "status": "pending",
        "recorded_turn": _turn(env), "applied_turn": None,
        "journal_text": journal_text, "preview_label": preview}
    return consequence_id


# C's contracts name the applier `consequences.record` (A §3); one
# implementation, both names.
record = record_consequence


def expire_owner_consequences(env, owner_id):
    """Succession seam (Codex #4, M6 ruling 10): the deceased's PENDING
    consequences expire — 'choices come back years later' stays within
    ONE life; M8 owns cross-generation memory. Applied/expired records
    are history and stay untouched."""
    cs = ensure_consequences(env)
    for rec in cs["entries"].values():
        if rec.get("owner_id") == owner_id \
                and rec["status"] == "pending":
            rec["status"] = "expired"


def apply_due(env, person, year_age, entries, events):
    """Internal, phase-driven (ruling 9, step 3): every PENDING entry
    owned by THIS life with due_age == year_age applies its flat effects
    exactly once — money legs return through the caller's money_entries
    (the one poster, frozen occurrence key `proj:csn:{source_key}:
    {due_age}`, category other/income by sign); stats through the
    existing stat appliers; journal_text journaled with ACTUAL deltas.
    Entries whose due_age has PASSED, and entries owned by ANOTHER life
    (a deceased predecessor — absent owner_id is a legacy wildcard),
    EXPIRE without applying (Codex #4, ruling 10)."""
    cs = ensure_consequences(env)
    pid = person.person_id
    for cid in sorted(cs["entries"]):
        rec = cs["entries"][cid]
        if rec["status"] != "pending":
            continue
        owner = rec.get("owner_id")
        if owner is not None and owner != pid:
            rec["status"] = "expired"
            continue
        if rec["due_age"] < year_age:
            rec["status"] = "expired"
            continue
        if rec["due_age"] != year_age:
            continue
        before = {k: getattr(person, k, 0)
                  for k in ("happiness", "health", "smarts", "looks",
                            "stress", "karma", "performance")}
        money = rec["effects"].get("money", 0)
        if money < 0:
            # Nobody chose to pay today: an automatic charge takes at most
            # the cash on hand (after legs already queued this phase).
            on_hand = person.money + sum(
                e.get("amount", 0) for e in entries
                if e.get("account_owner_id") == pid)
            money = -min(-money, max(0, on_hand))
        if money:
            entries.append({
                "phase": "projects",
                "occurrence_id": f"proj:csn:{rec['source_key']}:"
                                 f"{rec['due_age']}",
                "account_owner_id": pid,
                "category": "income" if money > 0 else "other",
                "amount": money,
                "description": textwrap.shorten(
                    rec["preview_label"], width=80, placeholder="…")})
        else:
            # stat-only consequence: the firing must still be a
            # FINDABLE ledger row under the frozen occurrence key
            # (D's fires_once/conservation probes key on legs; a $0
            # marker keeps money conservation exact)
            entries.append({
                "phase": "projects",
                "occurrence_id": f"proj:csn:{rec['source_key']}:"
                                 f"{rec['due_age']}",
                "account_owner_id": pid,
                "category": "other", "amount": 0,
                "description": textwrap.shorten(
                    rec["preview_label"], width=80, placeholder="…")})
        for key, value in rec["effects"].items():
            if key == "money":
                continue
            getattr(person, f"change_{key}")(value)
        changes = {}
        for key, old in before.items():
            if key in rec["effects"]:
                delta = getattr(person, key, 0) - old
                if delta:
                    changes[key] = delta
        if money:
            changes["money"] = money
        rec["status"] = "applied"
        rec["applied_turn"] = _turn(env)
        events.append({
            "kind": "event",
            "text": rec["journal_text"],
            "person_ids": [pid],
            "changes": changes})
    return entries, events


# ------------------------------------------------ v3 domain applier (C seam)

def _record_consequence_domain(context, player, bindings, value, rng,
                               **kwargs):
    """v3 domain effect `record_consequence` (C §3): applied at A's
    resolve seam; computes due_age at record time and never draws rng.
    The present-tense beat is C's normal outcome — this records only."""
    if not isinstance(value, dict):
        raise ValueError("record_consequence effect must be an object")
    record_consequence(
        context._env, player,
        source_key=value.get("source_key"),
        due_age_offset=value.get("due_age_offset"),
        effects=value.get("effects"),
        journal_text=value.get("journal_text", ""),
        preview_label=value.get("preview_label"))
    return [], []


# module-level registration, same pattern as family_graph.effects
from src.menus import rule_actions as _rule_actions  # noqa: E402
_rule_actions.register_domain_effect(
    "record_consequence", _record_consequence_domain)
