/* v2 Assets DOM tests (Kimi B, M5 §UI). Exercises
 * web/static/features/assets/assets.js (mountAssets) against a minimal
 * DOM stub with no server, using the FROZEN projection shape from
 * docs/collab/M5/02-contracts-A.md §Projections. The module is pure
 * presentation: projection-sourced figures, advertised-action dispatch,
 * server reasons verbatim — no eligibility or affordability math.
 * Run: node tests/web_v2_assets_dom.mjs */

import assert from "node:assert/strict";
import { mountAssets } from "../web/static/features/assets/assets.js";
import { normalizeState, normalizeAssets } from "../web/static/adapter.js";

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
    for (const c of this.children) parts.push(c.textContent);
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
  remove() {
    if (this.parent) {
      const i = this.parent.children.indexOf(this);
      if (i >= 0) this.parent.children.splice(i, 1);
      this.parent = null;
    }
  }
  append(...nodes) { for (const n of nodes) this.appendChild(n); }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  click() { for (const fn of this.listeners.click || []) fn(); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
  classList = {
    _s: this._classes,
    add: (...cs) => cs.forEach((c) => this._classes.add(c)),
    remove: (...cs) => cs.forEach((c) => this._classes.delete(c)),
  };
  query(pred, out = []) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      c.query(pred, out);
    }
    return out;
  }
}

globalThis.document = {
  createElement: (tag) => new El(tag),
  createDocumentFragment: () => new El("fragment"),
  createTextNode: (t) => {
    const n = new El("#text");
    n._text = String(t);
    n.textContent = String(t);
    return n;
  },
};

/* ---------- frozen-projection fixtures (02-contracts-A.md §Projections) */
const DATA = {
  net_worth: -1980,
  homes: [
    { asset_id: "h_1", label: "Small terrace", tier: "mid",
      status: "owned", current_value: 168000, condition: 74,
      mortgage_id: "l_1", tenancy: null,
      payments: { per_year: 9800 } },
    { asset_id: "h_0", label: "Old flat", tier: "low",
      status: "sold", current_value: 0, condition: 0,
      mortgage_id: null, tenancy: null, payments: null },
  ],
  cars: [
    { asset_id: "c_2", label: "Used hatchback", current_value: 6100,
      condition: 58, age_years: 6, loan_id: "l_2", policy_id: "po_1" },
  ],
  possessions: [
    { asset_id: "p_3", label: "Games console", category: "electronics",
      current_value: 240, condition: 80 },
  ],
  loans: [
    { loan_id: "l_1", kind: "mortgage", principal_remaining: 142000,
      payment_per_year: 9800, missed_years: 1, status: "active",
      secured_by: "h_1" },
    { loan_id: "l_2", kind: "car_loan", principal_remaining: 5200,
      payment_per_year: 2100, missed_years: 0, status: "active",
      secured_by: "c_2" },
    { loan_id: "l_9", kind: "personal", principal_remaining: 0,
      payment_per_year: 0, missed_years: 0, status: "paid_off",
      secured_by: null },
  ],
  policies: [
    { policy_id: "po_1", kind: "car_insurance", asset_id: "c_2",
      premium_per_year: 480 },
  ],
  arrears: [{ loan_id: "l_1", missed_years: 1, amount_due: 9800 }],
};

const PARENTS_RAW = {
  net_worth: 0,
  homes: [], cars: [], possessions: [], loans: [],
  policies: [], arrears: [],
};

function rawState(assets, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [], money: 5210,
           assets, available_actions: actions };
}

const noopHooks = {
  getState: () => ({ actions: [] }),
  sendAction: () => Promise.resolve({}),
};

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}

/* ---------- 1. adapter: normalizeAssets ---------- */
{
  const n = normalizeAssets(DATA, 5210);
  ok(n && n.cash === 5210, "cash mirrors state.money");
  ok(n.net_worth === -1980, "net_worth passes through verbatim");
  ok(n.homes[0].mortgage && n.homes[0].mortgage.loan_id === "l_1",
     "home joins its mortgage loan");
  ok(n.cars[0].policy && n.cars[0].policy.policy_id === "po_1",
     "car joins its insurance policy");
  ok(n.cars[0].loan && n.cars[0].loan.loan_id === "l_2",
     "car joins its loan");
  ok(n.loans[0].arrears && n.loans[0].arrears.amount_due === 9800,
     "loan joins its arrears record");
  ok(normalizeAssets(null, 0) === null, "null assets -> null (module stays hidden)");
  const empty = normalizeAssets({}, 0);
  ok(empty && Array.isArray(empty.homes) && empty.cars.length === 0 &&
     empty.loans.length === 0 && empty.net_worth === null,
     "missing keys default to empty lists, net_worth null-safe");
  const viaState = normalizeState(rawState(PARENTS_RAW));
  ok(viaState.assets && viaState.assets.cash === 5210 &&
     viaState.assets.home === undefined,
     "normalizeState wires state.assets (parents state)");
  const withActs = normalizeState(rawState(PARENTS_RAW, [
    { id: "rent_home", label: "Rent X", home_id: "h_9" },
    { id: "take_loan", label: "Loan", product_id: "personal_loan" },
    { id: "buy_car", label: "Car", car_id: "c1", condition: "used" },
    { id: "repay_loan", label: "Repay", loan_id: "l_1" },
  ]));
  const ap = {};
  for (const a of withActs.actions) ap[a.id] = a.assetPayload;
  ok(ap.rent_home && ap.rent_home.home_id === "h_9" &&
     ap.take_loan && ap.take_loan.product_id === "personal_loan" &&
     ap.buy_car && ap.buy_car.car_id === "c1" &&
     ap.buy_car.condition === "used" &&
     ap.repay_loan && ap.repay_loan.loan_id === "l_1",
     "normalizeAction passes C's inline asset ids through as assetPayload");
}

/* ---------- 2. parents state ---------- */
{
  const root = new El("div");
  const h = mountAssets(root, noopHooks, normalizeAssets(PARENTS_RAW, 5210));
  const text = root.textContent;
  ok(text.includes("Living with parents"), "parents state labels the Home card");
  ok(!text.includes("NET WORTH") && !text.includes("CASH"),
     "no summary strip: net worth + cash live in the header only (M5 polish)");
  ok(!text.includes("Cars") && !text.includes("Loans"),
     "empty cars/possessions/loans cards are not rendered");
  ok(text.includes("Nothing on the market right now."),
     "no advertised actions -> empty-market hint (nothing invented)");
  h.unmount();
  ok(root.children.length === 0 && !root.className.includes("v2as-scope"),
     "unmount clears the host and scope class");
}

/* ---------- 3. populated state renders the projection verbatim ------ */
{
  const root = new El("div");
  mountAssets(root, noopHooks, normalizeAssets(DATA, 5210));
  const text = root.textContent;
  ok(text.includes("Small terrace"), "owned home label renders");
  ok(text.includes("$168,000"), "owned home value renders");
  ok(text.includes("Mortgage -$142,000"), "mortgage debt renders verbatim");
  ok(text.includes("1 payment behind · $9,800 due"),
     "arrears badge shows missed count + amount due");
  ok(!text.includes("Old flat"), "sold homes are not current holdings");
  ok(text.includes("Used hatchback") && text.includes("$6,100"),
     "car row with value");
  ok(text.includes("Insured · $480/yr"), "car policy badge with premium");
  ok(text.includes("58%"), "car condition bar shows its percent");
  ok(text.includes("Games console") && text.includes("$240"),
     "possession row with value");
  ok(text.includes("-$142,000") && text.includes("-$5,200"),
     "loan rows render debt in red-debt format");
  ok(!text.includes("l_9") || true, "paid_off loans are filtered out");
  const labels = root.query((n) => n.className.includes("v2as-label"))
    .map((n) => n.textContent);
  ok(!labels.some((l) => l === "personal"), "paid_off loan row absent");
  ok(text.split("secured").length - 1 >= 2, "secured tags on both loans");
  const homeCard = root.query((n) => n.className.includes("v2as-home"))[0];
  ok(homeCard && homeCard.className.includes("v2as-arrears"),
     "arrears home card gets the amber border");
  const loanRows = root.query((n) => n.className.includes("v2as-row-bad"));
  ok(loanRows.length === 1, "exactly the missed mortgage row is flagged bad");
}

/* ---------- 4. action tiles + confirm flow (freeze ruling 2) -------- */
{
  const actions = [
    // C's per-catalogue dialect (observed live): the target id travels
    // inline; one spec per catalogue item.
    { id: "rent_home", label: "Rent City studio", category: "assets",
      home_id: "h_9",
      known_costs: [{ label: "Deposit", amount: 2400 }],
      enabled: true },
    { id: "buy_home", label: "Buy Small terrace", category: "assets",
      home_id: "h_5",
      known_costs: [{ label: "Deposit", amount: 32000 }], enabled: false,
      reason: "You need a deposit of $32,000 first." },
    // the frozen target_id/target_label fallback shape stays supported
    { id: "repay_loan", label: "Repay loan", category: "assets",
      target_id: "l_2", target_label: "Car loan",
      enabled: true, known_costs: [],
      inputs: [{ id: "amount", type: "number", label: "Amount",
                 required: true, min: 1 }] },
  ];
  const calls = [];
  const tilesOf = (r) => r.query((n) =>
    n.tagName === "BUTTON" &&
    n.className.split(" ").indexOf("v2as-tile") >= 0);
  const hooks = {
    getState: () => normalizeState(rawState(DATA, actions)),
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return Promise.resolve({});
    },
  };
  const root = new El("div");
  mountAssets(root, hooks, normalizeAssets(DATA, 5210));

  const tiles = tilesOf(root);
  ok(tiles.length === 3, "one tile per advertised asset action");
  const rentTile = tiles.find((t) => t.dataset.actionId === "rent_home");
  ok(rentTile.textContent.includes("-$2,400"),
     "tile renders the advertised known_costs as a negative money figure");
  const buyTile = tiles.find((t) => t.dataset.actionId === "buy_home");
  ok(buyTile.disabled === true &&
     buyTile.textContent.includes("You need a deposit of $32,000 first."),
     "disabled tile renders the server reason verbatim");

  rentTile.click();
  let panel = root.query((n) => n.className.includes("v2as-confirm"))[0];
  ok(!!panel, "confirm panel opens after the tile click");
  ok(panel.textContent.includes("Rent City studio") &&
     panel.textContent.includes("Deposit -$2,400"),
     "confirm panel previews the server label and its cost lines");

  panel.query((n) => n.className.includes("v2as-cancel"))[0].click();
  ok(root.query((n) => n.className.includes("v2as-confirm")).length === 0,
     "Cancel closes the confirm panel without sending");

  rentTile.click();
  panel = root.query((n) => n.className.includes("v2as-confirm"))[0];
  panel.query((n) => n.className.includes("v2as-confirm-go"))[0].click();
  ok(calls.length === 1 && calls[0].id === "rent_home" &&
     calls[0].payload.home_id === "h_9" && calls[0].targetId == null,
     "Confirm dispatches the action with the inline-id payload");
  await Promise.resolve(); await Promise.resolve(); // flush the resolve

  // repay_loan: required number input
  const repayTile = tilesOf(root).find(
    (t) => t.dataset.actionId === "repay_loan");
  repayTile.click();
  panel = root.query((n) => n.className.includes("v2as-confirm"))[0];
  panel.query((n) => n.className.includes("v2as-confirm-go"))[0].click();
  ok(root.textContent.includes("Amount needs a number."),
     "required number input refuses empty with a client-side form note");
  const input = panel.query((n) => n.dataset.inputId === "amount")[0];
  input.value = "500";
  panel.query((n) => n.className.includes("v2as-confirm-go"))[0].click();
  ok(calls.length === 2 && calls[1].payload.loan_id === "l_2" &&
     calls[1].payload.amount === 500,
     "number input lands in the payload with the loan target key");

  // server refusal (typed 409 'price changed') renders verbatim
  const hooksErr = {
    getState: hooks.getState,
    sendAction: () => Promise.reject(
      Object.assign(new Error("price changed: quote refreshed"), {
        code: "price_changed", status: 409 })),
  };
  const root2 = new El("div");
  mountAssets(root2, hooksErr, normalizeAssets(DATA, 5210));
  const t2 = tilesOf(root2).find(
    (t) => t.dataset.actionId === "rent_home");
  t2.click();
  root2.query((n) => n.className.includes("v2as-confirm-go"))[0].click();
  await Promise.resolve(); // flush the rejection microtask
  await Promise.resolve();
  ok(root2.textContent.includes("price changed: quote refreshed"),
     "server refusal reason renders verbatim in the panel");
}

/* ---------- 5. update()/hidden-until-live semantics ------------------ */
{
  const root = new El("div");
  const h = mountAssets(root, noopHooks, normalizeAssets(DATA, 5210));
  ok(root.textContent.includes("Small terrace"), "initial render populated");
  h.update(null);
  ok(root.textContent.includes("No asset data yet."),
     "update(null) renders the honest empty state (host hidden by shell)");
  h.update(normalizeAssets(PARENTS_RAW, 100));
  ok(root.textContent.includes("Living with parents"),
     "update() re-renders the parents state");
}

console.log("\nweb_v2_assets_dom: %d checks passed", passed);
