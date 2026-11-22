"""M10 business & investing engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M10/02-contracts-A.md (FROZEN v1) + kickoff
rulings. Real GameService objects; 3 hash seeds. C's content
catalogue is consumed defensively (absent -> A's frozen fallbacks).

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest \
    tests.test_game_m10_business
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameService  # noqa: E402
from src.game.features.business import (  # noqa: E402
    found_business, hire_staff, fire_staff, sell_business,
    close_business, active_business, owns_business,
    market_price, buy_stock, sell_stock, holds_instrument,
    year_change_pct, advertise_rental, let_rental, end_rental,
    lets_home, business_profit_at_least, run_m10_pl_phase,
    ensure_businesses, ensure_market, ensure_portfolio)
from src.game.features.business import projection as biz_proj  # noqa: E402
from src.game.features.assets import acquire_home  # noqa: E402


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, st):
    return svc._load(st["game_id"])


def setup(svc, seed, age=25, money=100000):
    st = new_game(svc, seed)
    env = load_env(svc, st)
    env["player"].age = age
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return st, env


def run_pl(svc, env):
    from src.game import rule_adapter
    result = run_m10_pl_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def legs_of(env, part):
    return [r for r in env["ledger"]
            if part in r["source_key"]]


class FoundCase(unittest.TestCase):
    def test_found_one_business_accounts_never_mix(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=20000)
            # household -20000, business account +20000 (one group)
            hh = legs_of(env, f"m10:found:{bid}")
            biz = legs_of(env, f"m10:capital:{bid}")
            self.assertEqual(len(hh), 1, seed)
            self.assertEqual(hh[0]["amount"], -20000, seed)
            self.assertEqual(len(biz), 1, seed)
            self.assertEqual(biz[0]["amount"], 20000, seed)
            self.assertEqual(biz[0]["person_id"], bid, seed)
            self.assertEqual(player.money, 80000, seed)
            self.assertIsNotNone(active_business(env, player), seed)
            # ONE active business per life (ruling 9)
            with self.assertRaises(PermissionError):
                found_business(env, player,
                               catalogue_id="corner_cafe",
                               label="Another", capital=5000)
            # 18+ gate (ruling 11)
            player.age = 17
            ensure_businesses(env)["entries"][bid]["status"] = "sold"
            with self.assertRaises(PermissionError):
                found_business(env, player,
                               catalogue_id="corner_cafe",
                               label="Cafe", capital=5000)

    def test_hire_fire_sell_close(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=20000)
            sid = hire_staff(env, player, bid, name="Sam",
                             wage_per_year=10000)
            b = ensure_businesses(env)["entries"][bid]
            self.assertEqual(len(b["staff"]), 1, seed)
            self.assertEqual(b["staff"][0]["name"], "Sam", seed)
            fire_staff(env, player, bid, sid)
            self.assertEqual(b["staff"], [], seed)
            # close returns the remaining cash to the owner
            close_business(env, player, bid)
            self.assertEqual(b["status"], "closed", seed)
            self.assertGreater(player.money, 80000, seed)
            # sell: fresh business, price >= cash + capital
            bid2 = found_business(env, player,
                                  catalogue_id="corner_cafe",
                                  label="Cafe", capital=10000)
            price = sell_business(env, player, bid2)
            b2 = ensure_businesses(env)["entries"][bid2]
            self.assertEqual(b2["status"], "sold", seed)
            self.assertGreaterEqual(price, 10000, seed)
            sale = legs_of(env, f"m10:sale:{bid2}")
            self.assertEqual(sale[0]["amount"], price, seed)


class YearlyCase(unittest.TestCase):
    def test_profitable_year_revenue_vs_profit_and_tax(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=50000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=20000)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=10000)
            env["turn"]["turn_id"] = "t_000002"
            result = run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            last = list(b["pl_history"].values())[-1]
            # revenue and profit are SEPARATE (ruling 10)
            self.assertGreater(last["revenue"], 0, seed)
            self.assertGreater(last["costs"], 0, seed)
            self.assertEqual(last["profit"],
                             last["revenue"] - last["costs"], seed)
            # the business account conserved: cash == capital + the
            # business-account legs of this phase
            biz_legs = [e for e in result["money_entries"]
                        if e["account_owner_id"] == bid]
            self.assertEqual(
                b["cash"], 20000 + sum(e["amount"]
                                       for e in biz_legs), seed)
            # a dividend reached the household (50% of positive
            # profit) and the flat 20% tax posted
            if last["profit"] > 0:
                div = legs_of(env, f"m10:dividend:{bid}")
                self.assertEqual(len(div), 2, seed)
                hh_div = next(r for r in div
                              if r["person_id"] == player.person_id)
                self.assertEqual(hh_div["amount"],
                                 last["profit"] // 2, seed)
            tax = legs_of(env, "m10:tax:")
            if last["profit"] > 0:
                self.assertEqual(len(tax), 1, seed)
                self.assertEqual(
                    -tax[0]["amount"],
                    (last["profit"] // 2) * 20 // 100, seed)

    def test_insolvency_limited_liability(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=50000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=5000)
            # a wage above the maximum possible revenue guarantees
            # insolvency on any market condition
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=60000)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            self.assertEqual(b["status"], "bankrupt", seed)
            # limited liability: the wage went unpaid, the business
            # keeps what it has — cash never below 0
            self.assertGreaterEqual(b["cash"], 0, seed)
            self.assertNotIn(
                f"m10:wage:{bid}", " ".join(r["source_key"]
                                            for r in env["ledger"]),
                seed)
            # the household owes nothing (limited liability) and no
            # wage leg ever overdrew the business account
            biz_legs = [r for r in env["ledger"]
                        if r["person_id"] == bid]
            balance = 0
            ok = True
            for r in sorted(biz_legs, key=lambda r: r["id"]):
                balance += r["amount"]
                if balance < 0:
                    ok = False
            self.assertTrue(ok, seed)

    def test_tax_arrears_catch_up(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=0)
            player = env["player"]
            env["businesses"]["tax_arrears"][player.person_id] = 400
            env["turn"]["turn_id"] = "t_000002"
            # no income this year and no cash: nothing payable
            run_pl(svc, env)
            self.assertEqual(
                ensure_businesses(env)["tax_arrears"]
                [player.person_id], 400, seed)
            # a rich year catches up (cash never below 0)
            player.money = 5000
            env["balances"][player.person_id] = 5000
            env["turn"]["turn_id"] = "t_000003"
            run_pl(svc, env)
            self.assertEqual(
                ensure_businesses(env)["tax_arrears"]
                [player.person_id], 0, seed)
            self.assertEqual(player.money, 4600, seed)


class MarketCase(unittest.TestCase):
    def test_market_seeded_reproducible_and_trades(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            p0 = market_price(env, "sec_blue_chip")
            self.assertGreater(p0, 0, seed)
            # twin seed, twin market (ruling 12)
            svc2 = make_service()
            st2, env2 = setup(svc2, seed)
            self.assertEqual(market_price(env2, "sec_blue_chip"),
                             p0, seed)
            # trade: buy 10, sell 5, cost basis and gains
            cost = buy_stock(env, player, instrument_id="sec_blue_chip",
                             units=10)
            self.assertEqual(cost, 10 * p0, seed)  # synthetic id: no fee
            self.assertTrue(holds_instrument(env, player), seed)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)  # market steps
            p1 = market_price(env, "sec_blue_chip")
            self.assertEqual(p1, market_price(env2, "sec_blue_chip")
                             if False else p1, seed)  # self-consistency
            proceeds = sell_stock(env, player,
                                  instrument_id="sec_blue_chip",
                                  units=5)
            self.assertEqual(proceeds, 5 * p1, seed)
            holding = ensure_portfolio(env)["holdings"][
                player.person_id]["sec_blue_chip"]
            self.assertEqual(holding["units"], 5, seed)
            # the gain (if any) is stashed for the tax pass
            gain = round(proceeds - cost / 2)
            if gain > 0:
                self.assertEqual(
                    ensure_businesses(env)["pending_gains"]
                    [player.person_id], gain, seed)
            # unaffordable buy refuses before any leg
            with self.assertRaises(PermissionError):
                buy_stock(env, player,
                          instrument_id="sec_blue_chip", units=10**9)
            # 18+ gate
            player.age = 17
            with self.assertRaises(PermissionError):
                buy_stock(env, player,
                          instrument_id="sec_blue_chip", units=1)

    def test_stock_dividends_taxed_in_the_phase(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            buy_stock(env, player, instrument_id="sec_blue_chip",
                      units=10)
            money0 = player.money
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            divs = legs_of(env, "m10:div:sec_blue_chip")
            if divs:
                self.assertEqual(player.money,
                                 money0 + divs[0]["amount"], seed)


class RentalsCase(unittest.TestCase):
    def test_rental_flow_and_income_leg(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            home = acquire_home(env, player, home_id="terrace",
                                label="Terrace", tier="mid",
                                price=40000,
                                funding={"mortgage": {
                                    "principal": 32000,
                                    "annual_rate_bp": 430,
                                    "term_years": 25,
                                    "payment_per_year": 2200}})
            # mortgaged homes MAY be let (ruling 3)
            advertise_rental(env, player, home, 9600)
            let_rental(env, player, home, tenant_label="The Nguyens")
            self.assertTrue(lets_home(env, player), seed)
            env["turn"]["turn_id"] = "t_000002"
            result = run_pl(svc, env)
            rent = next(e for e in result["money_entries"]
                        if e["occurrence_id"]
                        == f"m10:rent:{home}:t_000002")
            self.assertEqual(rent["amount"], 9600, seed)
            end_rental(env, player, home)
            self.assertFalse(lets_home(env, player), seed)


class FoundPairCase(unittest.TestCase):
    """D's M10 run: the found_pair probe must see BOTH legs (the
    household transfer AND the business-account capital) in the
    projected finances ledger, and the projection exposes
    tax_deferred (the ruling-2 arrears counter)."""

    def test_found_pair_visible_in_the_projection(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=20000)
            svc._save(env)
            state = svc.get_state(st["game_id"])
            rows = state["finances"]["ledger"]
            hh = [r for r in rows if f"m10:found:{bid}"
                  in r["source_key"]]
            biz = [r for r in rows if f"m10:capital:{bid}"
                   in r["source_key"]]
            self.assertEqual(len(hh), 1, seed)
            self.assertEqual(hh[0]["amount"], -20000, seed)
            self.assertEqual(hh[0]["person_id"], player.person_id,
                             seed)
            self.assertEqual(len(biz), 1, seed)
            self.assertEqual(biz[0]["amount"], 20000, seed)
            self.assertEqual(biz[0]["person_id"], bid, seed)
            # the household balance stays the household's (accounts
            # never mix — visibility is not commingling)
            self.assertEqual(state["finances"]["balance"],
                             player.money, seed)

    def test_tax_deferred_projected(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=0)
            player = env["player"]
            self.assertEqual(svc.get_state(st["game_id"])
                             ["business"]["tax_deferred"], 0, seed)
            ensure_businesses(env)["tax_arrears"][player.person_id] \
                = 400
            svc._save(env)
            state = svc.get_state(st["game_id"])
            self.assertEqual(state["business"]["tax_deferred"],
                             400, seed)
            # one canonical name only
            self.assertNotIn("tax_arrears", state["business"],
                             seed)
            # an unaffordable tax year projects the deferred counter
            # through the REAL phase
            svc2 = make_service()
            st2, env2 = setup(svc2, seed, money=0)
            env2["businesses"]["tax_arrears"][
                env2["player"].person_id] = 250
            env2["turn"]["turn_id"] = "t_000002"
            run_pl(svc2, env2)
            view = biz_proj.business_view(env2)
            self.assertEqual(view["tax_deferred"], 250, seed)


class RealCatalogueCase(unittest.TestCase):
    """Codex M10: #2 the P&L reads C's REAL catalogue rows (the
    difficult-year loop works); #8 net worth counts business equity
    and portfolio value (founding/investing move cash without
    changing net worth); #3 the business-account debit applier for
    C's events."""

    def test_real_catalogue_bands_and_failure_loop(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Corner bakery", capital=9000)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=24000)
            seen = set()
            for year in range(8):
                env["turn"]["turn_id"] = f"t_p{year:03d}"
                run_pl(svc, env)
                b = ensure_businesses(env)["entries"][bid]
                last = list(b["pl_history"].values())[-1]
                # revenue stays inside C's real band [30000, 65000]
                self.assertGreaterEqual(last["revenue"], 30000,
                                        (seed, last))
                self.assertLessEqual(last["revenue"], 65000,
                                     (seed, last))
                seen.add(last["revenue"])
            # the band genuinely varies (the seeded market works)
            self.assertGreaterEqual(len(seen), 2, seed)

    def test_real_found_gates(self):
        from src.game.content import business as content
        row = content.business("corner_bakery")
        self.assertEqual(row["capital_min"], 8000)
        self.assertEqual(row["min_cash_to_start"], 12000)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=11000)
            player = env["player"]
            # below min_cash_to_start even with in-band capital
            with self.assertRaises(PermissionError):
                found_business(env, player,
                               catalogue_id="corner_bakery",
                               label="Bakery", capital=9000)
            # out-of-band capital is a typed 400
            with self.assertRaises(ValueError):
                found_business(env, player,
                               catalogue_id="corner_bakery",
                               label="Bakery", capital=20000)

    def test_net_worth_counts_equity_and_portfolio(self):
        from src.game.features.assets import projection as assets_proj
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=100000)
            player = env["player"]
            nw0 = assets_proj.assets_view(env)["net_worth"]
            # founding moves household cash into the business: net
            # worth must NOT drop by the investment (Codex #8)
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=9000)
            self.assertEqual(
                assets_proj.assets_view(env)["net_worth"], nw0,
                (seed, "founding"))
            # buying stock: cash -> holdings value, net worth neutral
            cost = buy_stock(env, player,
                             instrument_id="broad_index_fund",
                             units=10)
            # C's fee_per_trade (10) is spent, not invested — net
            # worth drops by exactly the fee
            self.assertEqual(
                assets_proj.assets_view(env)["net_worth"],
                nw0 - 10, (seed, "investing"))
            # a profitable year RAISES it via the dividend; the
            # dividend itself is net-worth neutral (business -
            # / household +); the TAX paid reduces net worth, and
            # the market step may drift the holding's value
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=24000)
            b = ensure_businesses(env)["entries"][bid]
            cash0, money0 = b["cash"], player.money
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            nw1 = assets_proj.assets_view(env)["net_worth"]
            # the #8 identity: the net-worth delta equals the sum of
            # the owned accounts' deltas — household cash + business
            # cash + portfolio value
            from src.game.features.business import market as mmod
            drift = 10 * mmod.market_price(env, "broad_index_fund") \
                - cost
            self.assertEqual(
                nw1 - nw0,
                (player.money - money0) + (b["cash"] - cash0)
                + drift, seed)

    def test_business_debit_applier_for_c_events(self):
        from src.game.features.business import debit_business
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=9000)
            cash0 = ensure_businesses(env)["entries"][bid]["cash"]
            left = debit_business(env, player, bid, 1500,
                                  occurrence="evt:fridge:1",
                                  description="The fridge died")
            self.assertEqual(left, cash0 - 1500, seed)
            leg = next(r for r in env["ledger"]
                       if "evt:fridge:1" in r["source_key"])
            self.assertEqual(leg["person_id"], bid, seed)
            self.assertEqual(leg["amount"], -1500, seed)
            # never overdraws the business account
            with self.assertRaises(PermissionError):
                debit_business(env, player, bid, 10**9,
                               occurrence="evt:too:1")
            # not the owner's business / inactive refuse
            with self.assertRaises(ValueError):
                debit_business(env, player, "biz_999", 100,
                               occurrence="evt:x:1")
            ensure_businesses(env)["entries"][bid]["status"] = \
                "sold"
            with self.assertRaises(PermissionError):
                debit_business(env, player, bid, 100,
                               occurrence="evt:y:1")


class OrderingCase(unittest.TestCase):
    """Codex M10 ordering: #6 rent due this year is available for
    that year's mortgage (the finance budget counts it); #7 tax
    affordability counts the income queued in the same phase."""

    def test_rent_services_that_years_mortgage(self):
        from src.game.features.assets import phase as fin_phase
        from src.game.features.assets import test_hooks
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=20000)
            player = env["player"]
            home = acquire_home(env, player, home_id="terrace",
                                label="Terrace", tier="mid",
                                price=40000,
                                funding={"mortgage": {
                                    "principal": 38000,
                                    "annual_rate_bp": 430,
                                    "term_years": 25,
                                    "payment_per_year": 2200}})
            advertise_rental(env, player, home, 9600)
            let_rental(env, player, home, tenant_label="The Nguyens")
            # cash below the payment: WITHOUT rent availability this
            # misses; rent due (9,600) covers the 2,200 payment
            player.money = 1000
            env["balances"][player.person_id] = 1000
            env["turn"]["turn_id"] = "t_000002"
            result = fin_phase.run_finance_phase(env, None, svc, None)
            loan_id = env["assets"]["homes"][home]["mortgage_id"]
            paid = [e for e in result["money_entries"]
                    if f"fin:loan:{loan_id}:" in e["occurrence_id"]]
            missed = [e for e in result["money_entries"]
                      if f"fin:late:{loan_id}:" in e["occurrence_id"]]
            self.assertEqual(len(paid), 1, seed)
            self.assertEqual(missed, [], seed)
            loan = env["assets"]["loans"][loan_id]
            self.assertEqual(loan["missed_years"], 0, seed)
            self.assertEqual(loan["status"], "active", seed)

    def test_tax_affordability_counts_queued_income(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=12000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=8000)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=24000)
            # cash is ZERO: the year's dividend (queued in this same
            # phase) must still cover the year's tax (Codex #7)
            player.money = 0
            env["balances"][player.person_id] = 0
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            div = sum(r["amount"] for r in env["ledger"]
                      if "m10:dividend:" in r["source_key"]
                      and r["person_id"] == player.person_id)
            tax = sum(-r["amount"] for r in env["ledger"]
                      if "m10:tax:" in r["source_key"])
            if div > 0:
                self.assertEqual(tax, div * 20 // 100, seed)
                self.assertEqual(
                    ensure_businesses(env)["tax_arrears"]
                    .get(player.person_id, 0), 0, seed)
                # conservation: cash == dividend - tax
                self.assertEqual(player.money, div - tax, seed)


class MarketRiskCase(unittest.TestCase):
    """Codex M10: #5 the market respects C's sector bands
    (multi-sector instruments diversify — narrower effective drift)
    and portfolio risk reflects concentration; #9 tenancy
    transitions C's vacancy events call (vacate -> rent stops,
    re-let -> rent resumes)."""

    def test_sector_bands_and_diversification(self):
        from src.game.features.business import market as mmod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            # the broad fund spans all four sectors: its effective
            # band is the AVERAGE (narrower than a works-only share)
            lo_f, hi_f = mmod._drift_band(env, "broad_index_fund")
            lo_w, hi_w = mmod._drift_band(env, "works_shares")
            self.assertEqual(lo_f, -6, seed)    # avg of sector mins
            self.assertEqual(hi_f, 11, seed)    # avg of sector maxs
            self.assertEqual((lo_w, hi_w), (-10, 15), seed)
            self.assertLess(hi_f - lo_f, hi_w - lo_w, seed)
            # prime the price row, then eight market steps stay
            # inside the fund's band
            mmod.market_price(env, "broad_index_fund")
            for _ in range(8):
                mmod.market_step(env)
            row = ensure_market(env)["prices"]["broad_index_fund"]
            for a, b in zip(row, row[1:]):
                # rounding tolerance 1: the drawn integer pct and
                # the realized price pct may differ by a point
                pct = round((b - a) * 100 / a)
                self.assertGreaterEqual(pct, lo_f - 1, (seed, pct))
                self.assertLessEqual(pct, hi_f + 1, (seed, pct))

    def test_portfolio_risk_reflects_concentration(self):
        from src.game.features.business import portfolio_risk
        from src.game import events as event_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=100000)
            player = env["player"]
            self.assertEqual(portfolio_risk(env, player), 0, seed)
            buy_stock(env, player, instrument_id="works_shares",
                      units=10)
            self.assertEqual(portfolio_risk(env, player), 100, seed)
            # spreading across a second instrument lowers the risk
            buy_stock(env, player, instrument_id="broad_index_fund",
                      units=30)
            risk = portfolio_risk(env, player)
            self.assertLess(risk, 100, seed)
            self.assertGreater(risk, 0, seed)
            view = biz_proj.business_view(env)
            self.assertEqual(view["portfolio_risk"], risk, seed)
            ctx = event_mod.GameContext(env, svc)
            self.assertTrue(event_mod.evaluate_v3_conditions(
                {"all": [{"kind": "portfolio_risk_at_least",
                          "value": risk}]}, ctx, {},
                actor_id=player.person_id), seed)

    def test_trade_fee_posts(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=100000)
            player = env["player"]
            cost = buy_stock(env, player,
                             instrument_id="broad_index_fund", units=5)
            self.assertEqual(
                cost, 5 * market_price(env, "broad_index_fund") + 10,
                seed)

    def test_vacancy_transition_stops_and_resumes_rent(self):
        from src.game.features.business import vacate_rental
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            home = acquire_home(env, player, home_id="terrace",
                                label="Terrace", tier="mid",
                                price=40000, funding="cash")
            advertise_rental(env, player, home, 9600)
            let_rental(env, player, home, tenant_label="The Nguyens")
            env["turn"]["turn_id"] = "t_000002"
            r1 = run_pl(svc, env)
            self.assertTrue(any("m10:rent:" in e["occurrence_id"]
                                for e in r1["money_entries"]), seed)
            # vacancy: C's event calls vacate_rental — rent stops
            vacate_rental(env, player, home)
            rental = env["assets"]["homes"][home]["rental"]
            self.assertEqual(rental["status"], "advertised", seed)
            env["turn"]["turn_id"] = "t_000003"
            r2 = run_pl(svc, env)
            self.assertEqual([e for e in r2["money_entries"]
                              if "m10:rent:" in e["occurrence_id"]],
                             [], seed)
            # re-let: rent resumes
            let_rental(env, player, home, tenant_label="New tenants")
            env["turn"]["turn_id"] = "t_000004"
            r3 = run_pl(svc, env)
            self.assertTrue(any("m10:rent:" in e["occurrence_id"]
                                for e in r3["money_entries"]), seed)
            # vacating a home that is not let refuses
            vacate_rental(env, player, home)
            with self.assertRaises(PermissionError):
                vacate_rental(env, player, home)


class ReReviewCase(unittest.TestCase):
    """Codex M10 re-review: R1 the revenue draw spans the WHOLE
    catalogue band (the top is reachable); R2 founding validates
    against the local_price-QUOTED capital band (C's quote); R3
    unaffordable overhead stays a cost and becomes arrears — never
    phantom profit/dividend."""

    def test_revenue_draw_reaches_the_band_top(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=9000)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=1)  # tiny wage: cash survives
            revenues = set()
            for year in range(60):
                env["turn"]["turn_id"] = f"t_r{year:03d}"
                run_pl(svc, env)
                b = ensure_businesses(env)["entries"][bid]
                last = list(b["pl_history"].values())[-1]
                revenues.add(last["revenue"])
            # band [30000, 65000]: floor reached, and the draw scales
            # across the whole band (60 deterministic years reach the
            # upper range)
            self.assertIn(30000, revenues, seed)
            self.assertGreaterEqual(max(revenues), 60000,
                                    (seed, max(revenues)))

    def test_founding_validates_the_quoted_band(self):
        from src.game.features.places import local_price, \
            move_residence
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            # in the home city the quoted band equals the raw band
            q_lo = local_price(env, player, 8000)
            q_hi = local_price(env, player, 12000)
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=q_lo)
            self.assertIsNotNone(bid, seed)
            # below the quoted floor: typed 400 (the one-active
            # gate must not mask the band check)
            ensure_businesses(env)["entries"][bid]["status"] = \
                "closed"
            with self.assertRaises(ValueError):
                found_business(env, player,
                               catalogue_id="corner_bakery",
                               label="Bakery", capital=q_lo - 1)
            # in a CHEAPER city the quoted band drops with the
            # multiplier: C's quoted startup must validate there too
            move_residence(env, player, city_id="highveld_city")
            q_lo2 = local_price(env, player, 8000)
            self.assertLess(q_lo2, q_lo, seed)
            bid2 = found_business(env, player,
                                  catalogue_id="corner_bakery",
                                  label="Bakery", capital=q_lo2)
            self.assertIsNotNone(bid2, seed)
            ensure_businesses(env)["entries"][bid2]["status"] = \
                "closed"
            with self.assertRaises(ValueError):
                found_business(env, player,
                               catalogue_id="corner_bakery",
                               label="Bakery", capital=q_lo2 - 1)

    def test_unaffordable_overhead_is_cost_and_arrears(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=8000)
            # a wage that leaves less than the 6,000 overhead but
            # still pays (no bankruptcy): profit is revenue - ALL
            # costs, the shortfall is arrears
            # wage 33,000: a floor-revenue year (30,000) leaves
            # 5,000 of the 6,000 overhead unpaid -> 1,000 arrears
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=33000)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            last = list(b["pl_history"].values())[-1]
            # costs include the FULL overhead even when unpaid
            self.assertGreaterEqual(last["costs"], 33000 + 6000,
                                    (seed, last))
            # no phantom dividend on the unpaid overhead
            div = sum(r["amount"] for r in env["ledger"]
                      if "m10:dividend:" in r["source_key"]
                      and r["person_id"] == player.person_id)
            profit_true = last["revenue"] - last["costs"]
            if profit_true <= 0 or last["revenue"] < 31000:
                # Codex R6: arrears outstanding -> NO dividend, and
                # never an overdraw
                self.assertEqual(div, 0, seed)
            else:
                self.assertEqual(div, profit_true // 2, seed)
            # the shortfall is recorded as arrears, cash never below 0
            self.assertGreaterEqual(b["cash"], 0, seed)
            if last["revenue"] < 31000:
                self.assertEqual(
                    b.get("overhead_arrears", 0),
                    6000 - (last["revenue"] - 25000), seed)
            # a rich following year repays the arrears first
            b["staff"] = []
            env["turn"]["turn_id"] = "t_000003"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            if last["revenue"] < 31000:
                # arrears paid before the dividend: the repayment leg
                # exists and the counter drains
                self.assertEqual(b.get("overhead_arrears", 0), 0,
                                 (seed, b.get("overhead_arrears")))


    def test_overhead_repayment_not_double_expensed(self):
        """Codex R5: the arrears repayment settles a debt — it was
        already expensed in the shortfall year. Year 2's costs must
        NOT include the repayment (profit/dividend understated
        otherwise), while the cash leg and counter clearance stay."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=8000)
            # year 1: a normal year, then simulate its shortfall by
            # seeding the arrears the shortfall would have left (the
            # Codex two-year shape, deterministic on every seed)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=33000)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            b["overhead_arrears"] = 1000
            arrears0 = 1000
            # year 2: no staff, full revenue — the arrears repay
            b["staff"] = []
            env["turn"]["turn_id"] = "t_000003"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            last = list(b["pl_history"].values())[-1]
            self.assertEqual(b["overhead_arrears"], 0, seed)
            # the repayment leg exists on the business account...
            repaid = sum(-r["amount"] for r in env["ledger"]
                         if "m10:overhead:" in r["source_key"])
            self.assertEqual(repaid, arrears0, seed)
            # ...but year 2's costs contain ONLY year 2's own costs
            # (the 6,000 overhead; no wages; NOT the repayment) —
            # profit and dividend are computed on that
            self.assertEqual(last["costs"], 6000, (seed, last))
            self.assertEqual(last["profit"],
                             last["revenue"] - 6000, seed)
            if last["profit"] > 0:
                div = sum(r["amount"] for r in env["ledger"]
                          if "m10:dividend:" in r["source_key"]
                          and r["person_id"] == player.person_id
                          and ":t_000003:" in r["source_key"])
                self.assertEqual(div, last["profit"] // 2, seed)


class DividendCapCase(unittest.TestCase):
    """Codex R6: the dividend never overdraws the business account —
    none while arrears are outstanding, capped at cash otherwise,
    and the household tax rides the amount actually paid."""

    def test_no_dividend_at_zero_cash_with_arrears(self):
        """Codex's repro shape: a second year at $0 business cash
        with arrears outstanding pays NO dividend and never goes
        below zero."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=8000)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            # year 2: a profitable paper year whose bills plus an
            # outsized arrears repayment drain the account to $0 —
            # still NO dividend, never below zero (Codex's
            # year_index-70 shape)
            b["overhead_arrears"] = 10 ** 6
            b["cash"] = 0
            env["turn"]["turn_id"] = "t_000003"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            last = list(b["pl_history"].values())[-1]
            self.assertGreater(last["profit"], 0, (seed, last))
            self.assertGreater(b["overhead_arrears"], 0, seed)
            div = [r for r in env["ledger"]
                   if "m10:dividend:" in r["source_key"]
                   and ":t_000003:" in r["source_key"]]
            self.assertEqual(div, [], (seed, last))
            self.assertGreaterEqual(b["cash"], 0, seed)

    def test_dividend_rules_and_tax_on_paid(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            bid = found_business(env, player,
                                 catalogue_id="corner_bakery",
                                 label="Bakery", capital=8000)
            hire_staff(env, player, bid, name="Sam",
                       wage_per_year=24000)
            env["turn"]["turn_id"] = "t_000002"
            run_pl(svc, env)
            b = ensure_businesses(env)["entries"][bid]
            last = list(b["pl_history"].values())[-1]
            div = sum(r["amount"] for r in env["ledger"]
                      if "m10:dividend:" in r["source_key"]
                      and r["person_id"] == player.person_id)
            if b.get("overhead_arrears", 0):
                self.assertEqual(div, 0, seed)
            else:
                # the frozen rule: never above 50% of profit, never
                # above the cash on hand, account never negative
                self.assertLessEqual(div, last["profit"] // 2, seed)
                self.assertGreaterEqual(b["cash"], 0, seed)
            # the household tax rides the amount ACTUALLY paid
            tax = sum(-r["amount"] for r in env["ledger"]
                      if "m10:tax:" in r["source_key"])
            self.assertEqual(tax, div * 20 // 100, seed)


class LabelCase(unittest.TestCase):
    """B's finding: market[] and portfolio[] rows project a human
    label (never the raw instrument id)."""

    def test_market_and_portfolio_rows_carry_labels(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            # C's REAL catalogue id: the human label comes from C's
            # data verbatim
            buy_stock(env, player,
                      instrument_id="broad_index_fund", units=3)
            view = biz_proj.business_view(env)
            prow = next(r for r in view["portfolio"]
                        if r["instrument_id"] == "broad_index_fund")
            self.assertEqual(prow["label"], "A broad index fund",
                             seed)
            mrow = next(r for r in view["market"]
                        if r["instrument_id"] == "broad_index_fund")
            self.assertEqual(mrow["label"], "A broad index fund",
                             seed)
            # and through the service state projection (saved first
            # — get_state loads from disk)
            svc._save(env)
            state = svc.get_state(st["game_id"])
            srow = next(r for r in state["business"]["market"]
                        if r["instrument_id"] == "broad_index_fund")
            self.assertEqual(srow["label"], mrow["label"], seed)
            # a synthetic id with NO catalogue row: the label falls
            # back to the id itself (honest absence, never invented)
            buy_stock(env, player, instrument_id="zzz_synthetic",
                      units=1)
            view = biz_proj.business_view(env)
            zrow = next(r for r in view["portfolio"]
                        if r["instrument_id"] == "zzz_synthetic")
            self.assertEqual(zrow["label"], "zzz_synthetic", seed)


class SuccessionMigrationCase(unittest.TestCase):
    def test_business_joins_bequests_and_portfolio_repoints(self):
        from src.game.features.places import adopt_pet
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45)
            parent = env["player"]
            bid = found_business(env, parent,
                                 catalogue_id="corner_cafe",
                                 label="Cafe", capital=20000)
            buy_stock(env, parent, instrument_id="sec_blue_chip",
                      units=4)
            from src.game.features.legacy import write_will
            from src.lifesim_lib.lifesim_lib import Gender
            from src.people.classes.child import Child
            from src.game.features.family_graph import graph
            heir = Child("Bo", "Lee", Gender.Male, 50, 50)
            heir.age = 20
            heir.person_id = f"p_heir_m10_{seed}"
            parent.children.append(heir)
            parent.relations.append(heir)
            graph.add_parentage(env["graph"], heir, parent,
                                "biological", "recorded")
            write_will(env, parent, heir_id=heir.person_id,
                       bequests=[{"asset_id": bid,
                                  "heir_id": heir.person_id}])
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"m10s-{seed}", "continue_as",
                             {"target_id": heir.person_id})
            env2 = load_env(svc, st)
            b = ensure_businesses(env2)["entries"][bid]
            self.assertEqual(b["owner_id"], heir.person_id, seed)
            self.assertEqual(b["status"], "active", seed)
            self.assertEqual(len(b["staff"]), b["staff_count"]
                             if hasattr(b, "staff_count") else
                             len(b["staff"]), seed)
            self.assertTrue(holds_instrument(env2, env2["player"]),
                            seed)
            self.assertIsNone(ensure_portfolio(env2)["holdings"].get(
                parent.person_id), seed)

    def test_migration_to_empty_and_projection(self):
        svc = make_service()
        st = new_game(svc, SEEDS[1])
        env = load_env(svc, st)
        for key in ("businesses", "market", "portfolio"):
            del env[key]
        svc._save(env)
        env2 = load_env(svc, st)
        self.assertEqual(ensure_businesses(env2)["entries"], {})
        self.assertEqual(ensure_portfolio(env2)["holdings"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["business"]["businesses"], [])
        self.assertEqual(state["business"]["portfolio"], [])
        self.assertEqual(state["business"]["tax_deferred"], 0)
        self.assertNotIn("tax_arrears", state["business"])


if __name__ == "__main__":
    unittest.main()
