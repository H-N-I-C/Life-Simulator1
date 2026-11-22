/* v2 Business DOM tests (Kimi B, M10 §UI). Exercises
 * web/static/features/business/business.js (mountBusinessSection +
 * mountBusiness), the status helpers, and the Home status card against a
 * minimal DOM stub with no server, using A's FROZEN projection shape
 * (02-contracts-A.md §8: businesses/portfolio/market/rentals/tax_arrears)
 * and C's advertised spec dialect (business_found {catalogue_id},
 * market_buy {instrument_id}, rental_end {asset_id}, …). The module is
 * pure presentation: projection-sourced text, advertised-action dispatch,
 * typed 409s verbatim — zero client valuation, zero P&L math, zero
 * eligibility. Kickoff rulings 1-12 honoured (one business per life,
 * accounts never mixed, no charts, Home card only on insolvency/arrears).
 * Run: node tests/web_v2_business_dom.mjs */

import assert from "node:assert/strict";
import { mountBusinessSection, mountBusiness, businessIsRelevant,
         businessHomeLine } from "../web/static/features/business/business.js";
import { mountHome } from "../web/static/v2/home.js";
import { normalizeState } from "../web/static/adapter.js";

/* ---------- minimal DOM stub ---------- */
class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attributes = {};
    this.listeners = {};
    this._text = "";
    this.disabled = false;
    this.hidden = false;
    this.title = "";
    this.value = "";
    this.checked = false;
    this.required = false;
    this.min = null;
    this.max = null;
    this._classes = new Set();
    this.style = {};
    this.dataset = {};
  }
  get className() { return [...this._classes].join(" "); }
  set className(v) {
    this._classes = new Set(String(v).split(/\s+/).filter(Boolean));
  }
  get textContent() {
    const parts = [];
    if (this._text) parts.push(this._text);
    for (const c of this.children) {
      parts.push(typeof c.textContent === "string" ? c.textContent : "");
    }
    return parts.join("");
  }
  set textContent(v) {
    this.children = [];
    this._text = String(v);
  }
  appendChild(n) {
    n.parent = this;
    if (n.tagName === "FRAGMENT") {
      for (const c of [...n.children]) {
        c.parent = this;
        this.children.push(c);
      }
      n.children = [];
      return n;
    }
    this.children.push(n);
    return n;
  }
  append(...nodes) {
    for (const n of nodes) {
      if (typeof n === "string") this.appendChild(document.createTextNode(n));
      else this.appendChild(n);
    }
  }
  remove() {
    if (this.parent) {
      const i = this.parent.children.indexOf(this);
      if (i >= 0) this.parent.children.splice(i, 1);
      this.parent = null;
    }
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  click() { for (const fn of this.listeners.click || []) fn(); }
  dispatch(type) { for (const fn of this.listeners[type] || []) fn(); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
  classList = {
    add: (...cs) => cs.forEach((c) => this._classes.add(c)),
    remove: (...cs) => cs.forEach((c) => this._classes.delete(c)),
  };
  query(pred, out = []) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (typeof c.query === "function") c.query(pred, out);
    }
    return out;
  }
}

globalThis.document = {
  createElement: (tag) => new El(tag),
  createDocumentFragment: () => new El("fragment"),
  createTextNode: (t) => {
    const n = new El("#text");
    n.textContent = String(t);
    return n;
  },
};

/* ---------- fixtures (A §8 projection + C spec dialect) ---------- */
const ACTIVE_BIZ = {
  businesses: [{ business_id: "biz_1", label: "The Corner Cafe",
                 status: "active", cash: 18250, staff_count: 2,
                 last_year: { revenue: 42000, costs: 38500, profit: 3500 } }],
  portfolio: [{ instrument_id: "sec_blue_chip", label: "Blue Chip Co",
                units: 12, avg_cost: 98, current_price: 104, value: 1248 }],
  market: [{ instrument_id: "sec_blue_chip", label: "Blue Chip Co",
             price: 104, year_change_pct: 4 },
           { instrument_id: "sec_green", label: "Green Energy",
             price: 61, year_change_pct: -3 }],
  rentals: [{ asset_id: "home_1", label: "14 Beach Road",
              status: "let", rent_per_year: 9600 }],
  tax_arrears: 0,
};
const BANKRUPT_ARREARS = {
  businesses: [{ business_id: "biz_2", label: "Sam's Smoothies",
                 status: "bankrupt", cash: 0, staff_count: 0,
                 last_year: null }],
  portfolio: [], market: [], rentals: [], tax_arrears: 1200,
};
const EMPTY_BIZ = { businesses: [], portfolio: [], market: [],
                    rentals: [], tax_arrears: 0 };

const FOUND_SPEC = { id: "start_business", label: "Found a corner cafe",
  category: "business", catalogue_id: "corner_cafe", enabled: true,
  reason: null, limits: ["one active business per life"],
  known_costs: [{ label: "Capital", amount: 20000 }],
  inputs: [{ id: "capital", type: "number", label: "Capital", required: true,
             min: 5000, max: 100000 }] };
const BUY_SPEC = { id: "invest", label: "Invest in Blue Chip Co",
  category: "business", instrument_id: "sec_blue_chip", enabled: true,
  reason: null, limits: [], known_costs: [],
  inputs: [{ id: "amount", type: "number", label: "Amount ($)",
             required: true, min: 100 }] };
const SELL_STOCK_SPEC = { id: "divest", label: "Sell all",
  category: "business", instrument_id: "sec_blue_chip", enabled: true,
  reason: null, limits: [], known_costs: [] };
const RENTAL_END_SPEC = { id: "end_rental", label: "End the tenancy",
  category: "business", asset_id: "home_1", enabled: true,
  reason: null, limits: [], known_costs: [] };
const SELL_BIZ_SPEC = { id: "close_business", label: "Sell the business",
  category: "business", close_reason: "sell", enabled: true,
  reason: null, limits: [], known_costs: [] };
const REFUSAL_SPEC = { id: "invest", label: "Invest in Green Energy",
  category: "business", instrument_id: "sec_green", enabled: false,
  reason: "you must be 18 or older to buy shares",
  limits: [], known_costs: [] };

function rawState(business, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           business, available_actions: actions };
}
function hooks(calls, state, extra = {}, rejectWith = null) {
  return {
    getState: () => state,
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return rejectWith ? Promise.reject(new Error(rejectWith))
                        : Promise.resolve({});
    },
    ...extra,
  };
}

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}
const byClass = (r, cls) => r.query((n) =>
  n.className.split(" ").indexOf(cls) >= 0);

/* ---------- 1. adapter pass-through + payload ids ---------- */
{
  const s = normalizeState(rawState(ACTIVE_BIZ,
    [BUY_SPEC, RENTAL_END_SPEC, SELL_BIZ_SPEC]));
  ok(s.business && s.business.businesses[0].business_id === "biz_1" &&
     s.business.tax_arrears === 0,
     "normalizeState wires state.business verbatim (A §8)");
  const buy = s.actions.find((a) => a.id === "invest");
  ok(buy.assetPayload && buy.assetPayload.instrument_id === "sec_blue_chip",
     "invest carries instrument_id in assetPayload");
  const end = s.actions.find((a) => a.id === "end_rental");
  ok(end.assetPayload && end.assetPayload.asset_id === "home_1",
     "end_rental carries asset_id in assetPayload");
  const sell = s.actions.find((a) => a.id === "close_business");
  ok(sell.assetPayload && sell.assetPayload.reason === "sell",
     "close_business carries close_reason as the reason payload");
}

/* ---------- 2. relevance + Home lines (ruling 6) ---------- */
{
  ok(businessIsRelevant(null) === false,
     "no projection: not relevant (pre-M10 save shows nothing)");
  ok(businessIsRelevant(EMPTY_BIZ) === false &&
     businessIsRelevant(ACTIVE_BIZ) === false,
     "healthy business or empty projection: no Home card (ruling 6)");
  ok(businessIsRelevant(BANKRUPT_ARREARS) === true,
     "insolvency or tax arrears makes business relevant (ruling 6)");
  ok(businessHomeLine(BANKRUPT_ARREARS) ===
     "Sam's Smoothies went bankrupt · tax arrears carried forward",
     "Home line renders labels + arrears verbatim, no ids");
  ok(!businessHomeLine(BANKRUPT_ARREARS).includes("biz_2"),
     "business ids never reach the player view");
}

/* ---------- 3. Home card (ruling 6) ---------- */
{
  const root = new El("div");
  const opened = [];
  const st = normalizeState(rawState(BANKRUPT_ARREARS, []));
  mountHome(root, hooks([], st, { openBusiness: () => opened.push("root") }));
  const card = byClass(root, "v2h-business")[0];
  ok(!!card && card.hidden === false &&
     card.textContent.includes("Business matters") &&
     card.textContent.includes("Sam's Smoothies went bankrupt"),
     "insolvency/arrears shows the Home card with the verbatim line");
  byClass(card, "v2h-justice-open")[0].click();
  ok(opened.length === 1, "Open Business opens the Business screen");

  const root2 = new El("div");
  mountHome(root2, hooks([], normalizeState(rawState(ACTIVE_BIZ, [])),
                         { openBusiness: () => {} }));
  ok(byClass(root2, "v2h-business")[0].hidden === true,
     "healthy business life hides the Home card (ruling 6)");
  const root3 = new El("div");
  mountHome(root3, hooks([], normalizeState(
    { game_id: "g", player_id: "p", people: [], available_actions: [] }),
    { openBusiness: () => {} }));
  ok(byClass(root3, "v2h-business")[0].hidden === true,
     "pre-M10 save (no key) hides the Home card");
}

/* ---------- 4. Assets section card (ruling 5) ---------- */
async function sectionFlow() {
  const st = normalizeState(rawState(ACTIVE_BIZ, [FOUND_SPEC]));
  const root = new El("div");
  const opened = [];
  const h = hooks([], st, { openBusiness: () => opened.push("x") });
  const handle = mountBusinessSection(root, h, st.business);

  ok(root.hidden === false &&
     root.textContent.includes("Business & investing"),
     "projection present renders the Assets section");
  const rows = byClass(root, "v2bz-section-row");
  ok(rows.length === 3,
     "three summary rows: business, stocks one-liner, rental (ruling 5)");
  const bizRow = rows.find((r) => r.dataset.businessId === "biz_1");
  ok(!!bizRow && bizRow.textContent.includes("The Corner Cafe") &&
     bizRow.textContent.includes("revenue $42,000") &&
     bizRow.textContent.includes("profit $3,500"),
     "business row shows label + last-year revenue AND profit separately");
  ok(rows[1].textContent.includes("Stocks: 1 holding") &&
     rows[1].textContent.includes("$1,248"),
     "stocks one-line 'N holdings · $value' plainly labelled (ruling 5)");
  const rentalRow = rows.find((r) => r.textContent.includes("14 Beach Road"));
  ok(!!rentalRow && rentalRow.textContent.includes("let") &&
     rentalRow.textContent.includes("$9,600/yr"),
     "rental row shows home label + status + rent verbatim");

  bizRow.click();
  ok(opened.length === 1, "tapping a row opens the Business screen");

  // Empty projection: one honest line, still an open route.
  handle.update(EMPTY_BIZ);
  ok(root.textContent.includes("No business or investments yet."),
     "empty projection renders a single honest line, no dead rows");
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the section host");

  // No projection at all: the section hides itself (defense-in-depth;
  // syncFeatureModules already keeps the host hidden).
  const root2 = new El("div");
  const handle2 = mountBusinessSection(root2, h, null);
  ok(root2.hidden === true, "null projection hides the section");
  handle2.unmount();
}
{
  // Money formatting pin (M3a dialect): commas, no NaN anywhere.
  const rich = { ...ACTIVE_BIZ,
                 businesses: [{ ...ACTIVE_BIZ.businesses[0],
                                last_year: { revenue: 42000, costs: 38500,
                                             profit: 1234567 } }] };
  const st = normalizeState(rawState(rich, []));
  const root = new El("div");
  mountBusinessSection(root, hooks([], st), st.business);
  ok(root.textContent.includes("$1,234,567") &&
     !root.textContent.includes("NaN"),
     "money formats with commas, never $NaN");
}

/* ---------- 5. Business screen: verbatim cards (ruling 10) ---------- */
{
  const st = normalizeState(rawState(ACTIVE_BIZ,
    [FOUND_SPEC, BUY_SPEC, SELL_STOCK_SPEC, RENTAL_END_SPEC, SELL_BIZ_SPEC,
     REFUSAL_SPEC]));
  const root = new El("div");
  mountBusiness(root, hooks([], st));

  const bizCard = byClass(root, "v2bz-card")
    .find((c) => c.id === "v2bz-biz-biz_1");
  ok(!!bizCard && bizCard.textContent.includes("The Corner Cafe") &&
     byClass(bizCard, "v2bz-tag-active").length === 1,
     "business card renders label + active tag verbatim");
  ok(bizCard.textContent.includes("Business account: $18,250"),
     "business cash is the labelled BUSINESS account only (ruling 10)");
  const pl = bizCard.query((n) => n.id === "v2bz-pl-biz_1")[0];
  const lines = byClass(pl, "v2bz-pl-line").map((n) => n.textContent);
  ok(lines.some((l) => l === "Revenue $42,000") &&
     lines.some((l) => l === "Costs $38,500") &&
     lines.some((l) => l === "Profit $3,500"),
     "revenue, costs and profit are three separate verbatim lines (ruling 10)");
  ok(bizCard.textContent.includes("2 employees"),
     "staff count renders verbatim");

  // Found flow hidden while an active business exists (ruling 9).
  ok(!byClass(root, "v2bz-card").some((c) => c.id === "v2bz-found"),
     "found flow hides while an active business exists (ruling 9)");

  // Portfolio + market (ruling 7: price + yearly % only, no chart).
  const mkt = byClass(root, "v2bz-card").find((c) => c.id === "v2bz-market");
  ok(!!mkt && mkt.textContent.includes("Blue Chip Co") &&
     mkt.textContent.includes("12 units") &&
     mkt.textContent.includes("avg $98") && mkt.textContent.includes("now $104"),
     "holding row renders units/avg/current price verbatim");
  ok(mkt.textContent.includes("$1,248"),
     "holding value renders verbatim");
  ok(mkt.textContent.includes("+4% this year") &&
     mkt.textContent.includes("-3% this year"),
     "year_change_pct int renders with +/- sign (ruling 7)");
  ok(!byClass(root, "canvas").length &&
     byClass(root, "v2bz-quote").length === 2,
     "no charts or sparklines anywhere (ruling 7)");

  // Rentals.
  const rent = byClass(root, "v2bz-card").find((c) => c.id === "v2bz-rentals");
  ok(!!rent && rent.textContent.includes("14 Beach Road") &&
     byClass(rent, "v2bz-tag-let").length === 1 &&
     rent.textContent.includes("$9,600/yr"),
     "rental card renders home label + status tag + rent verbatim");
  ok(byClass(rent, "v2bz-tile").some(
      (t) => t.dataset.actionId === "end_rental"),
     "advertised rental actions render against their rental");

  // Advertised disabled spec: verbatim reason, no client gate.
  const gated = byClass(root, "v2bz-tile")
    .find((t) => t.dataset.instrumentId === "sec_green");
  ok(gated && gated.disabled === true &&
     gated.textContent.includes("you must be 18 or older to buy shares"),
     "18+ gate is C's advertised reason, rendered verbatim (ruling 11)");

  // No tax card when nothing is deferred (honest absence).
  ok(!byClass(root, "v2bz-card").some((c) => c.id === "v2bz-tax"),
     "no tax card when tax_arrears is 0");
}
{
  // Arrears + bankrupt: neutral lines, no blame copy.
  const st = normalizeState(rawState(BANKRUPT_ARREARS, []));
  const root = new El("div");
  mountBusiness(root, hooks([], st));
  const tax = byClass(root, "v2bz-card").find((c) => c.id === "v2bz-tax");
  ok(!!tax && tax.textContent.includes("Tax arrears: $1,200 carried forward"),
     "tax card shows the arrears verbatim and neutrally");
  const bust = byClass(root, "v2bz-tag-bankrupt")[0];
  ok(!!bust && bust.textContent === "bankrupt",
     "bankrupt status tag renders verbatim");
  ok(root.textContent.toLowerCase().includes("you owe nothing"),
     "insolvency card states limited liability neutrally (no blame copy)");
  // last_year null: no $NaN lines.
  ok(!root.textContent.includes("NaN") && !root.textContent.includes("null"),
     "absent last_year renders no placeholder figures");
}
{
  // After the active business is gone (sold), the found flow returns.
  const sold = { ...ACTIVE_BIZ,
                 businesses: [{ ...ACTIVE_BIZ.businesses[0],
                                status: "sold" }] };
  const st = normalizeState(rawState(sold, [FOUND_SPEC]));
  const root = new El("div");
  mountBusiness(root, hooks([], st));
  ok(!!byClass(root, "v2bz-card").find((c) => c.id === "v2bz-found"),
     "found flow returns once no active business exists (ruling 9)");
  // And with NO specs advertised at all: no found card, no invented tiles.
  const st2 = normalizeState(rawState(sold, []));
  const root2 = new El("div");
  mountBusiness(root2, hooks([], st2));
  ok(!byClass(root2, "v2bz-card").some((c) => c.id === "v2bz-found") &&
     byClass(root2, "v2bz-tile").length === 0,
     "nothing advertised renders nothing invented (empty market honesty)");
}
{
  // No projection at all: honest absence + unmount.
  const st = normalizeState(rawState(null, []));
  const root = new El("div");
  const handle = mountBusiness(root, hooks([], st));
  ok(root.textContent.includes("No business data yet"),
     "no projection renders honest absence");
  handle.update();
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the screen host");
}

/* ---------- 6. confirm flows: dispatch + typed 409s ---------- */
async function buyFlow() {
  const calls = [];
  const st = normalizeState(rawState(ACTIVE_BIZ, [BUY_SPEC]));
  const root = new El("div");
  mountBusiness(root, hooks(calls, st));
  const tile = byClass(root, "v2bz-tile")
    .find((t) => t.dataset.actionId === "invest");
  tile.click();
  const panel = byClass(root, "v2bz-confirm")[0];
  ok(!!panel, "clicking buy opens the M5 confirm panel");
  const units = panel.query((n) => n.dataset.inputId === "amount")[0];
  ok(!!units && units.tagName === "INPUT" && units.type === "number",
     "advertised number inputs render in the confirm panel");
  units.value = "5";
  units.dispatch("input");
  byClass(panel, "v2bz-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "invest" &&
     calls[0].payload.instrument_id === "sec_blue_chip" &&
     calls[0].payload.amount === 5,
     "confirm dispatches invest {instrument_id, amount} (payload + inputs)");
}
{
  // Interim affordance: C's invest spec may advertise NO inputs, but the
  // server requires amount — a plainly-labelled Amount field still
  // renders (player entry only, zero client math). Remove once C
  // advertises the input.
  const noInput = { id: "invest", label: "Invest in Blue Chip Co",
    category: "business", instrument_id: "sec_blue_chip", enabled: true,
    reason: null, limits: [], known_costs: [] };
  const st = normalizeState(rawState(ACTIVE_BIZ, [noInput]));
  const root = new El("div");
  mountBusiness(root, hooks([], st));
  byClass(root, "v2bz-tile").find(
    (t) => t.dataset.actionId === "invest").click();
  const field = byClass(root, "v2bz-confirm")[0]
    .query((n) => n.dataset.inputId === "amount")[0];
  ok(!!field && field.tagName === "INPUT" && field.type === "number",
     "interim: invest spec without advertised inputs still gets an Amount field");

  const noInputDv = { id: "divest", label: "Sell Blue Chip Co",
    category: "business", instrument_id: "sec_blue_chip", enabled: true,
    reason: null, limits: [], known_costs: [] };
  const stDv = normalizeState(rawState(ACTIVE_BIZ, [noInputDv]));
  const rootDv = new El("div");
  mountBusiness(rootDv, hooks([], stDv));
  byClass(rootDv, "v2bz-tile").find(
    (t) => t.dataset.actionId === "divest").click();
  const fieldDv = byClass(rootDv, "v2bz-confirm")[0]
    .query((n) => n.dataset.inputId === "amount")[0];
  ok(!!fieldDv && fieldDv.tagName === "INPUT" && fieldDv.type === "number",
     "interim: divest spec without advertised inputs still gets an Amount field");
}
async function refusalFlow() {
  const calls = [];
  const st = normalizeState(rawState(ACTIVE_BIZ, [BUY_SPEC]));
  const root = new El("div");
  mountBusiness(root, hooks(calls, st, {},
                            "you must be 18 or older to buy shares"));
  byClass(root, "v2bz-tile").find(
    (t) => t.dataset.actionId === "invest").click();
  byClass(root, "v2bz-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  const err = byClass(root, "v2bz-error")[0];
  ok(!!err && err.textContent === "you must be 18 or older to buy shares",
     "typed refusal renders verbatim and the panel stays open");
}
async function sellBizFlow() {
  const calls = [];
  const st = normalizeState(rawState(ACTIVE_BIZ, [SELL_BIZ_SPEC]));
  const root = new El("div");
  mountBusiness(root, hooks(calls, st));
  byClass(root, "v2bz-tile")
    .find((t) => t.dataset.actionId === "close_business").click();
  byClass(root, "v2bz-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "close_business" &&
     calls[0].payload.reason === "sell",
     "close_business dispatches C's close_reason as the reason payload");
}

await sectionFlow();
await buyFlow();
await refusalFlow();
await sellBizFlow();
console.log("business DOM suite:", passed, "checks passed");
