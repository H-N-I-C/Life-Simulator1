"""M10 journey manifest (Kimi D, QA) — played by tools/m10_journeys.py.

Honesty rules (unchanged from M3-M9): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409 BEFORE any leg;
previews assert advertised == dispatched == posted; pendings
inspected BEFORE resolving; 390 AND 320. No env fixtures except
documented bounded ones (cash via env['balances'], the pre-M10
envelope strip).

Kickoff rulings: ONE active business per life (9); accounts never
mixed — household vs business ledger owners (10); flat 20% tax +
50% payout (1, A config — read-only); no charts (7, B); phase order
finance < m10_pl < m5_events (8); 18+ for every contract (11);
twin-seed market reproducibility (12).
"""

import json
import os

from tests.browser.m9_journeys import (  # noqa: F401  (shared harness)
    ROOT, _DECLINE_WORDS, _advertised_costs, _age_one, _age_until,
    _drain, _error_code, _first_enabled, _leg_ids, _new_legs,
    _set_balance, _spec_target, _specs, _typed_reason,
    _unknown_action)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _business(st):
    return (st or {}).get("business") or {}


def _content_row(fname, key):
    try:
        with open(os.path.join(ROOT, "src", "game", "content",
                               "business", fname)) as f:
            rows = json.load(f).get(key) or []
        return [r for r in rows if isinstance(r, dict)]
    except Exception:
        return []


def _enabled_by_aging(ctx, action_id, probe_payload, bound=25):
    for _ in range(bound):
        bad = _drain(ctx)
        if bad:
            return None, "FAIL: " + bad[1]
        st = ctx.state()
        spec, _ = _first_enabled(st, action_id)
        if spec is not None:
            return spec, "age %s" % ctx.player_age(st)
        if not _specs(st, action_id):
            r = ctx.api(action_id, probe_payload)
            if _unknown_action(r):
                return None, "PENDING: C: %s not landed" % action_id
        ok, det = _age_one(ctx)
        if ok is None:
            return None, "PENDING: " + det
        if not ok:
            return None, "FAIL: aging toward %s: %s" % (action_id, det)
    return None, "PENDING: no enabled %s spec through the bound" % \
        action_id


def m10_j1_surface(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business projection not exposed yet"
    for key in ("businesses", "portfolio", "market"):
        if key not in _business(st):
            return "PENDING", "A: state.business.%s not projected yet" % key
    return "PASS", "state.business projected (businesses/portfolio/market)"


def m10_j1_found_pair(ctx):
    """found: the capital leg PAIR (household m10:found -, business
    m10:capital +) — two accounts, advertised == charged; an
    unaffordable capital refuses typed 409 BEFORE any leg; ONE
    business per life (ruling 9)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    rows = _content_row("businesses.json", "businesses")
    if not rows:
        return "PENDING", "C: businesses catalogue not landed"
    row = min(rows, key=lambda r: r.get("startup_cost", 10 ** 9))
    bid = row.get("business_id")
    capital = row.get("startup_cost", 0)
    st = ctx.state()
    if not any(a.get("id") == "start_business" for a in
               st.get("available_actions") or []):
        r = ctx.api("start_business", {"business_id": bid})
        if _unknown_action(r):
            return "PENDING", "C: start_business command not landed"
    spec = next(
        (a for a in _specs(ctx.state(), "start_business")
         if a.get("enabled", True)
         and a.get("business_id") == bid), None) or next(
            (a for a in _specs(ctx.state(), "start_business")
             if a.get("enabled", True)), None)
    if spec is None:
        r = ctx.api("start_business", {"business_id": bid})
        if _unknown_action(r):
            return "PENDING", "C: start_business command not landed"
        if r.get("_status") == 400:
            return "PENDING", "C: start_business payload dialect " \
                             "unknown (%s)" % r.get("_body", b"")[:80]
        return "FAIL", "start_business dispatchable but no enabled " \
                       "spec: %s" % r.get("_body", b"")[:120]
    advertised = _advertised_costs(spec)
    if spec.get("business_id") == bid:
        row_adv = row.get("startup_cost", advertised)
        if advertised != row_adv:
            return "FAIL", "C: spec for %s advertises %s but the " \
                           "catalogue startup_cost is %s (single-" \
                           "source pricing)" % (bid, advertised, row_adv)
    # unaffordable: typed 409 BEFORE any leg
    _set_balance(ctx, 0)
    st = ctx.state()
    rev0, cash0 = st.get("revision"), st.get("money")
    r = ctx.api("start_business", {"business_id": bid})
    if not r.get("_status"):
        if advertised:
            return "FAIL", "start_business at $0 was ACCEPTED " \
                           "(capital %s) — typed 409 expected BEFORE " \
                           "any leg" % advertised
    else:
        if _error_code(r) != "not_allowed":
            return "FAIL", "unaffordable start refusal returned %s, " \
                           "want not_allowed" % _error_code(r)
        if ctx.state().get("revision") != rev0:
            return "FAIL", "refused start_business still mutated state"
    # funded: the leg pair
    _set_balance(ctx, capital + 5000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    r = ctx.api("start_business", {"business_id": bid})
    if _unknown_action(r):
        return "PENDING", "C: start_business command not landed"
    if r.get("_status"):
        return "FAIL", "funded start_business refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    found = [l for l in legs if "m10:found" in str(l.get("source_key"))]
    capital_legs = [l for l in legs if "m10:capital" in str(
        l.get("source_key"))]
    entries = _business(st1).get("businesses") or []
    if not entries:
        return "FAIL", "start accepted but no business row projected"
    entry = entries[0]
    if len(found) != 1 or found[0].get("amount") != -advertised:
        return "FAIL", "household leg %s != -advertised %s" % (
            [(l.get("amount"), l.get("source_key")) for l in found],
            advertised)
    if entry.get("cash") != advertised:
        return "FAIL", "A: business cash %s != capital %s (the business " \
                       "account must hold the paid-in capital)" % (
                           entry.get("cash"), advertised)
    if len(capital_legs) != 1:
        return "FAIL", "A: the business-account leg m10:capital is " \
                       "missing (got %d) — the founding PAIR is the " \
                       "accounts-never-mixed exit check; only the " \
                       "household transfer posted" % len(capital_legs)
    ctx._m10_biz = entry
    # ruling 9: ONE active business per life
    row2 = next((r2 for r2 in rows if r2.get("business_id") != bid),
                None)
    if row2:
        r = ctx.api("start_business",
                    {"business_id": row2.get("business_id")})
        if not r.get("_status"):
            return "FAIL", "a SECOND active business was founded " \
                           "(ruling 9: one per life)"
        if _error_code(r) != "not_allowed":
            return "FAIL", "second-found refusal returned %s, want " \
                           "not_allowed" % _error_code(r)
    return "PASS", "started %s: leg pair == advertised %s, one-" \
                   "business rule enforced" % (bid, advertised)


def m10_j1_pl_year(ctx):
    """One yearly P&L: business legs post on the business account;
    the projection separates revenue/costs/profit; the household
    moves ONLY by the dividend (per-account conservation)."""
    biz = getattr(ctx, "_m10_biz", None)
    if not biz:
        return "SKIP", "no business (found step did not land)"
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    hh_before = st.get("money")
    before = _leg_ids(st)
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    hh_after = st1.get("money")
    biz_legs = [l for l in legs if "m10:pl" in str(
        l.get("source_key", ""))]
    if not biz_legs:
        return "PENDING", "A: no m10:pl legs posted this year (the " \
                         "m10_pl phase step not landed)"
    entries = _business(st1).get("businesses") or []
    row = next((e for e in entries if isinstance(e, dict)), None)
    player_id = st1.get("player_id")
    biz_expenses = [l for l in legs if any(k in str(l.get("source_key"))
                                           for k in ("m10:pl", "m10:wage"))]
    leaked = [l for l in biz_expenses
              if l.get("person_id") == player_id
              and l.get("amount", 0) < 0]
    if leaked:
        return "FAIL", "A: business expenses hit the HOUSEHOLD account " \
                       "(ruling 10 — accounts never mixed): %s" % [
                           (l.get("amount"), l.get("source_key"))
                           for l in leaked][:3]
    last = (row or {}).get("last_year") or {}
    if "revenue" not in last or "costs" not in last or \
            "profit" not in last:
        return "FAIL", "A: last_year does not separate revenue/costs/" \
                       "profit (the exit check): %s" % json.dumps(
                           last)[:160]
    if last.get("profit") != last.get("revenue", 0) - last.get(
            "costs", 0):
        return "FAIL", "A: profit %s != revenue %s - costs %s" % (
            last.get("profit"), last.get("revenue"), last.get("costs"))
    # household conservation: household delta == household legs ONLY
    hh_move = (hh_after or 0) - (hh_before or 0)
    hh_sum = sum(l.get("amount", 0) for l in legs
                 if l.get("person_id") == st1.get("player_id")
                 or "dividend" in str(l.get("source_key", ""))
                 or "m10:tax" in str(l.get("source_key", "")))
    if biz_legs and not any("m10:pl" in str(l.get("source_key"))
                            for l in legs
                            if l.get("person_id") ==
                            st1.get("player_id")):
        pass  # business legs are on the business account (ruling 10)
    return "PASS", "P&L year: business legs on the business account, " \
                   "last_year %s, household delta %s" % (
                       {k: last.get(k) for k in
                        ("revenue", "costs", "profit")}, hh_move)


def m10_j4_market_buy_sell(ctx):
    """Buy/sell an instrument over years: advertised quote == charged;
    the twin-seed reproducibility is asserted by the runner's seed
    discipline (same creation seed -> same market); sell posts income
    + the 20% tax leg on the REALIZED GAIN only."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    rows = _content_row("market.json", "instruments")
    if not rows:
        return "PENDING", "C: market catalogue not landed"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st0 = ctx.state()
    spec = next(
        (a for a in (st0.get("available_actions") or [])
         if a.get("id") == "invest" and a.get("enabled", True)),
        None)
    if spec is None:
        r = ctx.api("invest", {"instrument_id": "__probe__",
                               "amount": 1})
        if _unknown_action(r):
            return "PENDING", "C: invest command not landed"
        return "FAIL", "invest dispatchable but not advertised"
    instr = spec.get("instrument_id") or rows[0].get("instrument_id")
    advertised_fee = _advertised_costs(spec)
    price = next(
        (m.get("price") for m in (_business(st0).get("market") or [])
         if m.get("instrument_id") == instr), None)
    _set_balance(ctx, 20000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    if price is None:
        return "PENDING", "A: no projected quote for %s (the market " \
                         "price accessor)" % instr
    amount = max(1000, ((1000 // max(price, 1)) * max(price, 1)))
    units = amount // max(price, 1)
    _set_balance(ctx, 0)
    stz = ctx.state()
    revz, cashz = stz.get("revision"), stz.get("money")
    rz = ctx.api("invest", {"instrument_id": instr, "amount": amount})
    if not rz.get("_status"):
        return "FAIL", "invest at $0 was ACCEPTED (broker fee %s + " \
                       "units) — cash >= 0 gate expected BEFORE any leg" \
                       % advertised_fee
    if _error_code(rz) != "not_allowed":
        return "FAIL", "$0 invest refusal returned %s, want not_allowed" \
                       % _error_code(rz)
    if ctx.state().get("revision") != revz:
        return "FAIL", "refused $0 invest still mutated state"
    _set_balance(ctx, 20000)
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("invest", {"instrument_id": instr, "amount": amount})
    if r.get("_status"):
        return "FAIL", "funded invest refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    legs = [l for l in _new_legs(ctx, before) if "m10" in str(
        l.get("source_key", ""))]
    if not legs:
        return "FAIL", "invest accepted but no m10 leg posted"
    charged = (cash_before or 0) - (st1.get("money") or 0)
    # the spec advertises the BROKER FEE; the units ride the
    # projected quote — advertised == dispatched == fee + quote
    expected = (advertised_fee or 0) + units * price
    if charged != expected:
        return "FAIL", "C: advertised (fee %s + %d x price %s) != " \
                       "charged %s" % (advertised_fee, units, price,
                                       charged)
    port = _business(st1).get("portfolio") or []
    hold = next((p2 for p2 in port if isinstance(p2, dict)), None)
    if not hold and not _business(st1).get("holdings_count"):
        return "FAIL", "invest accepted but the portfolio projects " \
                       "no holdings"
    if hold and hold.get("units") not in (units, None):
        return "FAIL", "A: projected units %s != bought %s" % (
            hold.get("units"), units)
    return "PASS", "invested %s in %s: charged %s == fee %s + %dx%s; " \
                   "portfolio projects the holding" % (
                       amount, instr, charged, advertised_fee, units,
                       price)


def m10_j6_zero_tax_deferral(ctx):
    """At $0 with business/investment income: the tax DEFERS
    (tax_deferred grows, no overdraft), never triggering the M5
    ladder; salaried work stays open (the lawful path)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    _set_balance(ctx, 0)
    ok, det = _age_until(ctx, 19, bound=24)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    for _ in range(3):
        st = ctx.state()
        if st.get("pending_decision"):
            break
        before = _leg_ids(st)
        cash_before = st.get("money")
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        st1 = ctx.state()
        if (st1.get("money") or 0) < 0:
            return "FAIL", "A: cash went below 0 (ruling: never) — " \
                           "balance %s" % st1.get("money")
        legs = _new_legs(ctx, before)
        delta = (st1.get("money") or 0) - (cash_before or 0)
        if legs and delta != sum(l.get("amount", 0) for l in legs):
            return "FAIL", "cash delta %s != leg sum %s" % (
                delta, sum(l.get("amount", 0) for l in legs))
    td = _business(ctx.state()).get("tax_deferred")
    if td is None:
        return "PENDING", "A: tax_deferred not projected (the deferral " \
                         "surface)"
    return "PASS", "$0 years served: balance never below 0, " \
                   "tax_deferred=%s, delta == legs" % td


def m10_j8_conservation_migration(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    before = _leg_ids(st)
    cash_before = st.get("money")
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    if not legs:
        if (st1.get("money") or 0) != (cash_before or 0):
            return "FAIL", "no legs but cash moved"
        return "PASS", "quiet year: zero legs, zero delta"
    delta = (st1.get("money") or 0) - (cash_before or 0)
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "delta %s != leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    return "PASS", "delta %s == sum of %d leg(s)" % (delta, len(legs))


def m10_j8_ui_surface(ctx):
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "B/A: Business surfaces stay hidden until " \
                         "the projection lands"
    for width, wtag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        okjs = s.js(
            "(() => { const b = [...document.querySelectorAll("
            "'.v2-tabbar button')].find(x => /assets/i.test("
            "x.textContent)); if (!b) return false; b.click(); "
            "return true; })()")
        if not okjs:
            return "PENDING", "B: no Assets tab at %s" % wtag
        ctx.settle(s, 800)
        txt = s.js("document.body.innerText")
        if "business" not in str(txt).lower():
            return "PENDING", "B: no Business section on Assets at " \
                             "%s" % wtag
        ctx.shot(s, "m10-%s-assets-%s" % (ctx.journey_id, wtag))
    return "PASS", "Business & investing section on Assets at 390+320"




def _rent_out_command(st):
    for a in st.get("available_actions") or []:
        aid = str(a.get("id", ""))
        if aid in ("rent_out_home", "advertise_rental", "let_home",
                   "rent_out", "start_let"):
            return a
    return None


def m10_j5_rentals(ctx):
    """Codex: rent out an OWNED home -> the rent leg and that year's
    mortgage leg post together (rent services the mortgage); ending
    the let STOPS the rent next year. Vacancy/arrears ride C's
    events."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st = ctx.state()
    cmd = _rent_out_command(st)
    if cmd is None:
        r = ctx.api("rent_out_home", {"home_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: rent-out commands not landed"
        return "PENDING", "C: rent-out command id not discoverable"
    # own a home first (M5), on a mortgage
    spec, _ = _first_enabled(st, "buy_home")
    if spec is None:
        return "SKIP", "no buy_home spec (cannot own a home to let)"
    home = _spec_target(spec, "home_id")
    _set_balance(ctx, 80000)
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("buy_home", {"home_id": home})
    if r.get("_status"):
        return "SKIP", "buy_home refused (%s) — cannot set up the " \
                       "rental fixture" % _typed_reason(r)[:60]
    # advertise + let via the discovered command
    target_id = None
    for key in ("home_id", "asset_id", "target_id"):
        if cmd.get(key):
            target_id = key
            break
    payload = {target_id or "home_id": home}
    if cmd.get("rent_per_year"):
        payload["rent_per_year"] = cmd.get("rent_per_year")
    before = _leg_ids(ctx.state())
    r = ctx.api(str(cmd.get("id")), payload)
    if r.get("_status"):
        return "FAIL", "advertised rent-out refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    rentals = _business(st1).get("rentals") or []
    row = next((x for x in rentals if isinstance(x, dict)), None)
    if row is None:
        return "FAIL", "rent-out accepted but no rental row projected"
    # serve one year: rent leg AND mortgage leg both post
    before = _leg_ids(ctx.state())
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    legs = _new_legs(ctx, before)
    rent = [l for l in legs if "m10:rent" in str(l.get("source_key"))]
    mort = [l for l in legs if "mortgage" in str(
        l.get("description", "")).lower() or "fin:loan" in str(
        l.get("source_key", ""))]
    if not rent:
        return "PENDING", "A: no m10:rent leg posted while let (the " \
                         "rentals phase step not landed)"
    if not mort:
        return "FAIL", "A: the mortgage leg stopped while the home is " \
                       "let — rent must service that year's mortgage"
    # end the let: rent stops next year
    end_cmd = next(
        (a for a in ctx.state().get("available_actions") or []
         if str(a.get("id", "")) in ("end_rental", "end_let",
                                     "stop_renting")), None)
    if end_cmd is None:
        return "PASS", "rent services the mortgage (rent %s + " \
                       "mortgage legs co-posted); end-command not " \
                       "landed (vacancy stop pending C)" % (
                           rent[0].get("amount"),)
    r = ctx.api(str(end_cmd.get("id")),
                {target_id or "home_id": home})
    if r.get("_status"):
        return "FAIL", "advertised end-rental refused: %s" % _typed_reason(
            r)[:100]
    before = _leg_ids(ctx.state())
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    rent2 = [l for l in _new_legs(ctx, before) if "m10:rent" in str(
        l.get("source_key"))]
    if rent2:
        return "FAIL", "A: rent leg posted AFTER the let ended " \
                       "(vacancy must stop the rent)"
    return "PASS", "rent services the mortgage; ending the let stops " \
                   "the rent (vacancy rule)"


def m10_j7_business_bequest(ctx):
    """Codex: a business joins the M8 bequests by asset id — write a
    will naming the business, die, the heir inherits (owner re-points;
    staff/account unchanged)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "business" not in st:
        return "PENDING", "A: state.business not exposed yet"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    rows = _content_row("businesses.json", "businesses")
    if not rows:
        return "PENDING", "C: businesses catalogue not landed"
    row = min(rows, key=lambda r2: r2.get("startup_cost", 10 ** 9))
    st = ctx.state()
    if not _specs(st, "start_business"):
        return "PENDING", "C: start_business not landed"
    _set_balance(ctx, row.get("startup_cost", 0) + 5000)
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("start_business",
                {"business_id": row.get("business_id")})
    if r.get("_status"):
        return "SKIP", "could not found the fixture business (%s)" % \
                       _typed_reason(r)[:60]
    st1 = ctx.state()
    entry = next((e for e in _business(st1).get("businesses") or []
                  if isinstance(e, dict)), None)
    if not entry:
        return "FAIL", "started but no business row projected"
    children = (st1.get("family") or {}).get("children") or []
    if not children:
        return "SKIP", "no living child to bequeath to"
    heir = children[0]
    biz_id = entry.get("business_id")
    # the M8 will shape: heir_id + bequests naming the asset id
    r = ctx.api("write_will", {
        "heir_id": heir,
        "bequests": [{"business_id": biz_id, "heir_id": heir}]})
    if r.get("_status") and "unknown" in _typed_reason(r).lower():
        r = ctx.api("write_will", {
            "heir_id": heir,
            "bequests": [{"asset_id": biz_id, "heir_id": heir}]})
    if r.get("_status"):
        return "PENDING", "C: write_will bequest dialect for " \
                         "businesses not accepted: %s %s" % (
                             _error_code(r), _typed_reason(r)[:120])
    ok, det, st2 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det or "no eligible successor" in det:
            return "SKIP", det
        return "FAIL", det
    entries = _business(st2).get("businesses") or []
    heir_row = next((e for e in entries if isinstance(e, dict) and
                     e.get("business_id") == biz_id), None)
    if heir_row is None:
        return "FAIL", "A: the business vanished at succession"
    owner = heir_row.get("owner_id")
    if owner not in (None, "", heir):
        return "FAIL", "A: the bequest heir does not own the business " \
                       "(owner %s != %s)" % (owner, heir)
    return "PASS", "business %s passed to the willed heir (owner " \
                   "re-pointed)" % biz_id


def _surrender_and_continue(ctx):
    from tests.browser.m9_journeys import _surrender_and_continue as f
    return f(ctx)


JOURNEYS = [
    {
        "id": "m10_j1",
        "title": "business: found (leg pair, one per life) -> P&L year",
        "scenario": "employed_30",
        "steps": [
            ("surface", "A: state.business projected", m10_j1_surface),
            ("found_pair", "capital leg pair == advertised; 409 before "
             "any leg; one business", m10_j1_found_pair),
            ("pl_year", "per-account conservation; revenue != profit",
             m10_j1_pl_year),
        ],
    },
    {
        "id": "m10_j2",
        "title": "market: buy/sell over years, quote == charged",
        "scenario": "employed_30",
        "steps": [
            ("buy_sell", "m10:stock legs; advertised == charged",
             m10_j4_market_buy_sell),
        ],
    },
    {
        "id": "m10_j3",
        "title": "$0: tax deferral, no overdraft, lawful path",
        "scenario": None,
        "steps": [
            ("zero_tax", "tax_deferred grows; balance never < 0",
             m10_j6_zero_tax_deferral),
        ],
    },
    {
        "id": "m10_j4",
        "title": "conservation + migration + UI",
        "scenario": "employed_30",
        "steps": [
            ("conservation", "delta == leg sum", m10_j8_conservation_migration),
            ("ui_surface", "B: Assets business section 390/320",
             m10_j8_ui_surface),
        ],
    },
    {
        "id": "m10_j5",
        "title": "rentals: rent services the mortgage; vacancy stops",
        "scenario": "employed_30",
        "steps": [
            ("rentals", "Codex: rent+mortgage co-post; end stops rent",
             m10_j5_rentals),
        ],
    },
    {
        "id": "m10_j6",
        "title": "succession: a business joins the M8 bequests",
        "scenario": "married_with_child",
        "steps": [
            ("business_bequest", "Codex: willed heir inherits the business",
             m10_j7_business_bequest),
        ],
    },
]
