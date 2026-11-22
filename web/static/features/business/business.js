/* v2 Business module (Kimi B, M10 §UI, FROZEN 02-contracts-B.md +
 * kickoff rulings 1-12). TWO surfaces, NO new tab (ruling 4):
 *
 *   1. Assets "Business & investing" section card (mountBusinessSection,
 *      top of the Assets tab) — summary rows only; stocks get the frozen
 *      one-line "Stocks: N holdings · $value" (ruling 5).
 *   2. The Business full screen from the header ⋯ menu (mountBusiness,
 *      M8 Legacy / M9 Justice pattern, Back support) — business cards
 *      with last_year revenue/costs/profit SEPARATED verbatim (ruling 10),
 *      the business cash always labelled "Business account" (ruling 10),
 *      the found flow (hidden while an active business exists — ruling 9)
 *      from C's advertised start_business specs, portfolio + market rows
 *      (no charts, current price + yearly % only, ruling 7) with
 *      buy_stock/sell_stock, advertise_rental/let_rental/end_rental flows,
 *      and the tax-arrears card (tax_deferred > 0).
 *
 * A's projection (FROZEN A §8) renders verbatim: businesses[] (label,
 * status, cash, staff_count, last_year), portfolio[], market[]
 * (year_change_pct int), rentals[], tax_deferred. Zero client math: no
 * P&L forecast, no valuation, no tax estimate (B §2 pins). C's
 * advertised specs drive every flow; nothing is invented for an empty
 * market, and the 18+ gates are C's, never client-side (ruling 11). */

import { formatMoney } from "../../common.js";
import { businessHomeLine, businessIsRelevant } from "./status.js";

export { businessHomeLine, businessIsRelevant };

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function stateOf(hooks) {
  return (typeof hooks.getState === "function" && hooks.getState()) || {};
}
function actionsOf(hooks) { return stateOf(hooks).actions || []; }
function bizOf(hooks) { return stateOf(hooks).business || null; }

/* ---------- advertised specs (C's M10 UI ids, FROZEN rule_actions
 * _BUSINESS_ACTION_IDS: start_business / close_business(sell+fold,
 * carried in close_reason) / hire_staff / lay_off_staff / invest /
 * divest / rent_out_home / end_rental). Tiles render ONLY advertised
 * actions — nothing is invented for an empty market. -------------- */

const FOUND_IDS = new Set(["start_business"]);
const BIZ_ACTION_IDS = new Set(
  ["close_business", "hire_staff", "lay_off_staff"]);
const BUY_IDS = new Set(["invest"]);
const SELL_STOCK_IDS = new Set(["divest"]);
const RENTAL_IDS = new Set(["rent_out_home", "end_rental"]);

/* C's invest/divest specs do not yet advertise an amount input, but the
 * server requires one (typed 400 otherwise; divest's amount is a dollar
 * figure too — the server converts it to units at the current price).
 * Interim: a single plainly-labelled Amount field for invest/divest
 * specs with no advertised inputs — player entry only, zero client
 * math. Flagged to Claude; remove once C advertises the inputs. */
function inputsFor(action) {
  if (action.inputs && action.inputs.length) return action.inputs;
  if (action.id === "invest" || action.id === "divest") {
    return [{ id: "amount", type: "number", label: "Amount ($)",
              required: true, min: 1 }];
  }
  return [];
}

function specsById(hooks, ids) {
  return actionsOf(hooks).filter((a) => ids.has(a.id));
}

function hasActiveBusiness(b) {
  return (b && b.businesses || []).some(
    (x) => x && x.status === "active");
}

/* ---------- shared tile + confirm panel (M5 dialect) -------------------- */

function actionTile(a, pendingConfirm, onOpen) {
  const t = el("button", "v2bz-tile", "");
  t.type = "button";
  t.dataset.actionId = a.id;
  const p = a.assetPayload || {};
  if (p.business_id) t.dataset.businessId = p.business_id;
  if (p.instrument_id) t.dataset.instrumentId = p.instrument_id;
  if (p.asset_id) t.dataset.assetId = p.asset_id;
  t.setAttribute("aria-label", a.label || a.id);
  t.appendChild(el("span", "v2bz-tile-label", a.label || a.id));
  if (a.description) {
    t.appendChild(el("span", "v2bz-tile-desc", a.description));
  }
  if (pendingConfirm && pendingConfirm.action === a) {
    t.classList.add("v2bz-tile-on");
  }
  if (!a.enabled) {
    t.disabled = true;
    t.setAttribute("aria-disabled", "true");
    if (a.reason) {
      t.title = a.reason;
      t.appendChild(el("span", "v2bz-reason", a.reason));
    }
  } else {
    t.addEventListener("click", () => onOpen(a));
  }
  return t;
}

/* The confirm panel also collects C's advertised inputs (number/text/
 * choice) — capital, units, rent, wages — into the command payload
 * alongside the spec's inline target ids. */
function confirmPanel(action, confirmError, values, onInput, onCancel,
                      onConfirm) {
  const panel = el("div", "v2bz-confirm");
  panel.appendChild(el("div", "v2bz-confirm-title", action.label || action.id));
  if (action.description) {
    panel.appendChild(el("div", "v2bz-note", action.description));
  }
  for (const c of action.knownCosts || []) {
    if (!c) continue;
    const fig = Number.isFinite(c.amount)
      ? (c.amount > 0 ? formatMoney(-c.amount) : "Free") : "";
    panel.appendChild(el("div", "v2bz-cost-line",
      c.label ? c.label + (fig ? " " + fig : "") : fig));
  }
  for (const lim of action.limits || []) {
    panel.appendChild(el("div", "v2bz-note", lim));
  }
  for (const inp of inputsFor(action)) {
    if (!inp) continue;
    const wrap = el("label", "v2bz-field");
    wrap.appendChild(el("span", "v2bz-field-label",
                        inp.label || inp.id || ""));
    let field;
    if (inp.type === "choice" && inp.choices && inp.choices.length) {
      field = el("select", "v2bz-field-input");
      for (const ch of inp.choices) {
        const opt = el("option", "", ch && ch.label || String(ch));
        opt.value = ch && ch.id !== undefined ? String(ch.id)
                                              : String(ch);
        field.appendChild(opt);
      }
    } else {
      field = el("input", "v2bz-field-input");
      field.type = inp.type === "number" ? "number" : "text";
      if (inp.min != null) field.min = inp.min;
      if (inp.max != null) field.max = inp.max;
    }
    field.dataset.inputId = inp.id || "";
    if (inp.required) field.required = true;
    field.addEventListener("input", () => onInput(inp, field));
    wrap.appendChild(field);
    panel.appendChild(wrap);
  }
  if (confirmError) {
    panel.appendChild(el("div", "v2bz-error", confirmError));
  }
  const row = el("div", "v2bz-confirm-btns");
  const ok = el("button", "v2bz-confirm-go", "Confirm");
  ok.type = "button";
  const cancel = el("button", "v2bz-cancel", "Cancel");
  cancel.type = "button";
  cancel.addEventListener("click", onCancel);
  ok.addEventListener("click", onConfirm);
  row.appendChild(cancel);
  row.appendChild(ok);
  panel.appendChild(row);
  return panel;
}

/* ---------- Assets section card: "Business & investing" ----------------- */

export function mountBusinessSection(root, hooks, data) {
  if (!root) throw new TypeError("mountBusinessSection(root, hooks, data)");
  root.classList.add("v2bz-section-scope");

  let current = data || null;

  function row(labelText, lineText) {
    const b = el("button", "v2bz-section-row", "");
    b.type = "button";
    const head = el("div", "v2bz-section-row-head");
    head.appendChild(el("span", "v2bz-section-label", labelText));
    b.appendChild(head);
    if (lineText) b.appendChild(el("span", "v2bz-section-line", lineText));
    b.addEventListener("click", () => {
      if (typeof hooks.openBusiness === "function") hooks.openBusiness();
    });
    return b;
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const b = current;
    if (!b) { root.hidden = true; return; }
    root.hidden = false;
    const card = el("section", "v2bz-card");
    card.id = "v2bz-section";
    card.appendChild(el("h2", "v2bz-card-title", "Business & investing"));

    const businesses = b.businesses || [];
    const portfolio = b.portfolio || [];
    const rentals = b.rentals || [];
    let any = false;

    for (const x of businesses) {
      if (!x) continue;
      any = true;
      let line = "";
      if (x.last_year) {
        const ly = x.last_year;
        const parts = [];
        if (Number.isFinite(ly.revenue)) {
          parts.push("revenue " + formatMoney(ly.revenue));
        }
        if (Number.isFinite(ly.profit)) {
          parts.push("profit " + formatMoney(ly.profit));
        }
        line = "Last year: " + parts.join(" · ");
      }
      const r = row((x.label || x.business_id) +
                    (x.status && x.status !== "active"
                      ? " (" + x.status + ")" : ""), line);
      r.dataset.businessId = x.business_id || "";
      card.appendChild(r);
    }

    if (portfolio.length) {
      any = true;
      // Ruling 5: one plainly-labelled line. The total is a plain sum of
      // A's projected per-holding values — no client valuation.
      const total = portfolio.reduce(
        (sum, h) => sum + (h && Number.isFinite(h.value) ? h.value : 0), 0);
      card.appendChild(row(
        "Stocks: " + portfolio.length +
          (portfolio.length === 1 ? " holding" : " holdings") +
          " · " + formatMoney(total), null));
    }

    for (const rnt of rentals) {
      if (!rnt) continue;
      any = true;
      card.appendChild(row(
        rnt.label || rnt.asset_id,
        (rnt.status ? rnt.status + " · " : "") +
          (Number.isFinite(rnt.rent_per_year)
            ? formatMoney(rnt.rent_per_year) + "/yr" : "")));
    }

    if (!any) {
      card.appendChild(el("p", "v2bz-note",
                          "No business or investments yet."));
    }
    const open = el("button", "v2bz-section-open", "Open Business");
    open.type = "button";
    open.addEventListener("click", () => {
      if (typeof hooks.openBusiness === "function") hooks.openBusiness();
    });
    card.appendChild(open);
    root.appendChild(card);
  }

  render();

  return {
    update(data) { current = data || null; render(); },
    unmount() {
      current = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2bz-section-scope");
    },
  };
}

/* ---------- Business full screen ----------------------------------------- */

export function mountBusiness(root, hooks) {
  if (!root) throw new TypeError("mountBusiness(root, hooks)");
  root.classList.add("v2bz-scope");

  let pendingConfirm = null;
  let confirmError = "";
  let confirmValues = {};
  let busy = false;

  function openConfirm(a) {
    if (busy) return;
    pendingConfirm = { action: a };
    confirmError = "";
    confirmValues = {};
    render();
  }
  function confirmDispatch() {
    if (busy || !pendingConfirm) return;
    busy = true;
    confirmError = "";
    render();
    const action = pendingConfirm.action;
    const payload = Object.assign({}, action.assetPayload || {},
                                  confirmValues);
    hooks.sendAction(action.id, payload, action.targetId)
      .then(() => {
        busy = false;
        pendingConfirm = null;
        confirmValues = {};
        render();
      })
      .catch((err) => {
        busy = false;
        confirmError = (err && err.message) || String(err);
        render();
      });
  }

  function statusTag(status) {
    return el("span", "v2bz-tag v2bz-tag-" + String(status || ""),
              status || "");
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const b = bizOf(hooks);
    if (!b) {
      root.appendChild(el("p", "v2bz-empty", "No business data yet."));
      return;
    }
    const frag = document.createDocumentFragment();
    frag.appendChild(el("h1", "v2bz-title", "Business"));

    // ---- Business cards (revenue and profit ALWAYS separated, ruling 10;
    // the business cash is always the labelled BUSINESS account) ----
    const businesses = b.businesses || [];
    for (const x of businesses) {
      if (!x) continue;
      const card = el("section", "v2bz-card");
      card.id = "v2bz-biz-" + x.business_id;
      const head = el("div", "v2bz-head");
      head.appendChild(el("h2", "v2bz-card-title",
                          x.label || x.business_id));
      if (x.status) head.appendChild(statusTag(x.status));
      card.appendChild(head);
      if (Number.isFinite(x.cash)) {
        card.appendChild(el("p", "v2bz-acct",
                            "Business account: " + formatMoney(x.cash)));
      }
      if (typeof x.staff_count === "number") {
        card.appendChild(el("p", "v2bz-note",
                            x.staff_count + (x.staff_count === 1
                              ? " employee" : " employees")));
      }
      if (x.last_year) {
        const ly = el("div", "v2bz-pl");
        ly.id = "v2bz-pl-" + x.business_id;
        if (Number.isFinite(lyLine(x.last_year, "revenue"))) {
          ly.appendChild(el("p", "v2bz-pl-line",
                            "Revenue " + formatMoney(x.last_year.revenue)));
        }
        if (Number.isFinite(lyLine(x.last_year, "costs"))) {
          ly.appendChild(el("p", "v2bz-pl-line",
                            "Costs " + formatMoney(x.last_year.costs)));
        }
        if (Number.isFinite(lyLine(x.last_year, "profit"))) {
          ly.appendChild(el("p", "v2bz-pl-line v2bz-pl-profit",
                            "Profit " + formatMoney(x.last_year.profit)));
        }
        card.appendChild(ly);
      }
      if (x.status === "bankrupt") {
        card.appendChild(el("p", "v2bz-note",
                            "The business closed with its debts. You owe " +
                            "nothing — the household is untouched."));
      }
      // Per-business advertised actions (sell/close/hire/fire).
      const bizActs = specsById(hooks, BIZ_ACTION_IDS)
        .filter((a) => {
          const bid = a.assetPayload && a.assetPayload.business_id;
          return !bid || bid === x.business_id;
        });
      if (bizActs.length) {
        const grid = el("div", "v2bz-tiles");
        for (const a of bizActs) grid.appendChild(
          actionTile(a, pendingConfirm, openConfirm));
        card.appendChild(grid);
      }
      frag.appendChild(card);
    }

    // ---- Found a business (ruling 9: ONE active business per life — the
    // flow hides while one is active; it returns after sell/close/bankrupt)
    const foundSpecs = specsById(hooks, FOUND_IDS);
    if (!hasActiveBusiness(b) && foundSpecs.length) {
      const card = el("section", "v2bz-card");
      card.id = "v2bz-found";
      card.appendChild(el("h2", "v2bz-card-title", "Start a business"));
      const grid = el("div", "v2bz-tiles");
      for (const a of foundSpecs) grid.appendChild(
        actionTile(a, pendingConfirm, openConfirm));
      card.appendChild(grid);
      frag.appendChild(card);
    }

    // ---- Portfolio + market (ruling 7: current price + yearly % only) ----
    const portfolio = b.portfolio || [];
    const market = b.market || [];
    if (portfolio.length || market.length) {
      const card = el("section", "v2bz-card");
      card.id = "v2bz-market";
      card.appendChild(el("h2", "v2bz-card-title", "Investing"));
      for (const h of portfolio) {
        if (!h) continue;
        const rowEl = el("div", "v2bz-holding");
        rowEl.dataset.instrumentId = h.instrument_id || "";
        const head = el("div", "v2bz-holding-head");
        head.appendChild(el("span", "v2bz-holding-label",
                            h.label || h.instrument_id));
        if (Number.isFinite(h.value)) {
          head.appendChild(el("span", "v2bz-holding-value",
                              formatMoney(h.value)));
        }
        rowEl.appendChild(head);
        const meta = el("div", "v2bz-note");
        const bits = [];
        if (Number.isFinite(h.units)) {
          bits.push(h.units + (h.units === 1 ? " unit" : " units"));
        }
        if (Number.isFinite(h.avg_cost)) {
          bits.push("avg " + formatMoney(h.avg_cost));
        }
        if (Number.isFinite(h.current_price)) {
          bits.push("now " + formatMoney(h.current_price));
        }
        meta.textContent = bits.join(" · ");
        rowEl.appendChild(meta);
        const acts = specsById(hooks, SELL_STOCK_IDS).filter((a) => {
          const iid = a.assetPayload && a.assetPayload.instrument_id;
          return !iid || iid === h.instrument_id;
        });
        if (acts.length) {
          const grid = el("div", "v2bz-tiles");
          for (const a of acts) grid.appendChild(
            actionTile(a, pendingConfirm, openConfirm));
          rowEl.appendChild(grid);
        }
        card.appendChild(rowEl);
      }
      for (const m of market) {
        if (!m) continue;
        const rowEl = el("div", "v2bz-holding v2bz-quote");
        rowEl.dataset.instrumentId = m.instrument_id || "";
        const head = el("div", "v2bz-holding-head");
        head.appendChild(el("span", "v2bz-holding-label",
                            m.label || m.instrument_id));
        const priceBits = [];
        if (Number.isFinite(m.price)) {
          priceBits.push(formatMoney(m.price));
        }
        if (Number.isFinite(m.year_change_pct)) {
          priceBits.push((m.year_change_pct > 0 ? "+" : "") +
                         m.year_change_pct + "% this year");
        }
        if (priceBits.length) {
          head.appendChild(el("span", "v2bz-holding-value",
                              priceBits.join(" · ")));
        }
        rowEl.appendChild(head);
        const acts = specsById(hooks, BUY_IDS).filter((a) => {
          const iid = a.assetPayload && a.assetPayload.instrument_id;
          return !iid || iid === m.instrument_id;
        });
        if (acts.length) {
          const grid = el("div", "v2bz-tiles");
          for (const a of acts) grid.appendChild(
            actionTile(a, pendingConfirm, openConfirm));
          rowEl.appendChild(grid);
        }
        card.appendChild(rowEl);
      }
      frag.appendChild(card);
    }

    // ---- Rentals ----
    const rentals = b.rentals || [];
    const rentalSpecs = specsById(hooks, RENTAL_IDS);
    if (rentals.length || rentalSpecs.length) {
      const card = el("section", "v2bz-card");
      card.id = "v2bz-rentals";
      card.appendChild(el("h2", "v2bz-card-title", "Rentals"));
      for (const rnt of rentals) {
        if (!rnt) continue;
        const rowEl = el("div", "v2bz-rental");
        rowEl.dataset.assetId = rnt.asset_id || "";
        const head = el("div", "v2bz-head");
        head.appendChild(el("span", "v2bz-rental-label",
                            rnt.label || rnt.asset_id));
        if (rnt.status) head.appendChild(statusTag(rnt.status));
        rowEl.appendChild(head);
        if (Number.isFinite(rnt.rent_per_year)) {
          rowEl.appendChild(el("p", "v2bz-note",
                               formatMoney(rnt.rent_per_year) + "/yr"));
        }
        const acts = rentalSpecs.filter((a) => {
          const aid = a.assetPayload && a.assetPayload.asset_id;
          return !aid || aid === rnt.asset_id;
        });
        if (acts.length) {
          const grid = el("div", "v2bz-tiles");
          for (const a of acts) grid.appendChild(
            actionTile(a, pendingConfirm, openConfirm));
          rowEl.appendChild(grid);
        }
        card.appendChild(rowEl);
      }
      // Advertised rental actions with no matching projected rental yet
      // (e.g. advertise a home you own) — grouped at the card's foot.
      const orphans = rentalSpecs.filter((a) => {
        const aid = a.assetPayload && a.assetPayload.asset_id;
        return aid && !rentals.some((r) => r && r.asset_id === aid);
      });
      if (orphans.length) {
        const grid = el("div", "v2bz-tiles");
        for (const a of orphans) grid.appendChild(
          actionTile(a, pendingConfirm, openConfirm));
        card.appendChild(grid);
      }
      frag.appendChild(card);
    }

    // ---- Tax arrears (neutral, informational — ruling 2) ----
    const arrears = (typeof b.tax_arrears === "number") ? b.tax_arrears
      : (typeof b.tax_deferred === "number") ? b.tax_deferred : 0;
    if (arrears > 0) {
      const card = el("section", "v2bz-card");
      card.id = "v2bz-tax";
      card.appendChild(el("h2", "v2bz-card-title", "Tax"));
      card.appendChild(el("p", "v2bz-note",
                          "Tax arrears: " + formatMoney(arrears) +
                          " carried forward. It is collected when you can " +
                          "afford it."));
      frag.appendChild(card);
    }

    if (pendingConfirm) {
      frag.appendChild(confirmPanel(
        pendingConfirm.action, confirmError, confirmValues,
        (inp, field) => {
          confirmValues[inp.id] = inp.type === "number"
            ? Number(field.value) : field.value;
        },
        () => {
          if (busy) return;
          pendingConfirm = null;
          confirmError = "";
          confirmValues = {};
          render();
        },
        confirmDispatch));
    }
    root.appendChild(frag);
  }

  render();

  return {
    update() { render(); },
    unmount() {
      pendingConfirm = null;
      confirmError = "";
      confirmValues = {};
      busy = false;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2bz-scope");
    },
  };
}

/* Tiny guard: last_year numeric field or undefined (frozen projection may
 * omit a member; absence is rendered honestly, never as $NaN). */
function lyLine(lastYear, key) {
  const v = lastYear && lastYear[key];
  return Number.isFinite(v) ? v : undefined;
}
