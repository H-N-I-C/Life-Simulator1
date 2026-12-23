/* v2 Assets module (Kimi B, M5 §UI). Mounted by the shell at the top of
 * the Assets screen (B applies the registration per M5 02-contracts-B.md).
 * Follows the §Shell mount API:
 *
 *   const handle = mountAssets(root, hooks, data);  // data = state.assets
 *   handle.update(data); handle.unmount();
 *
 * Renders the A-owned projection verbatim (frozen 02-contracts-A.md
 * §Projections): Home card (living-with-parents / rented / owned with
 * mortgage + arrears), Cars (condition bar, insured badge, loan arrears),
 * Possessions, Loans (debt formatting, secured tag, arrears badge), then
 * C's advertised asset actions as tiles with a server-preview confirm
 * step (freeze ruling 2: direct rule actions + UI confirm; the typed
 * 409 'price changed' renders as the server reason verbatim). Zero
 * client-side eligibility/affordability/amortisation math.
 */

import { formatMoney } from "../../common.js";

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function costText(costs) {
  if (!costs || !costs.length) return "";
  return costs.map((c) => {
    if (c && Number.isFinite(c.amount)) {
      const fig = c.amount > 0 ? formatMoney(-c.amount) : "Free";
      return c.label ? c.label + " " + fig : fig;
    }
    return c && c.label ? c.label : String(c);
  }).join(" · ");
}

function bar(value) {
  const v = Math.max(0, Math.min(100, Math.round(value) || 0));
  const track = el("div", "v2as-bar");
  const fill = el("div", "v2as-bar-fill");
  fill.style.width = v + "%";
  if (v < 35) fill.classList.add("v2as-bar-low");
  else if (v < 70) fill.classList.add("v2as-bar-mid");
  track.appendChild(fill);
  return track;
}

/* C's frozen action table (02-contracts-C.md §2). Tiles render ONLY
 * advertised actions — nothing is invented for an empty market. */
const ASSET_ACTION_IDS = [
  "rent_home", "end_tenancy", "buy_home", "sell_home",
  "take_loan", "repay_loan",
  "buy_car", "sell_car", "insure_car",
  "buy_possession", "sell_possession",
];
const TARGET_KEY = {
  rent_home: "home_id", buy_home: "home_id", buy_car: "car_id",
  take_loan: "loan_id", repay_loan: "loan_id",
  sell_car: "asset_id", insure_car: "asset_id",
  sell_possession: "asset_id",
};

export function mountAssets(root, hooks, data) {
  if (!root) throw new TypeError("mountAssets(root, hooks, data)");
  root.classList.add("v2as-scope");

  let current = data || null;
  /* The confirm panel survives re-renders while it is open: it holds the
   * advertised action (and any target) the player is mid-confirm on. */
  let pendingConfirm = null;
  let confirmError = "";
  let busy = false;

  function render() {
    for (const n of [...root.children]) n.remove();
    const assets = current;
    if (!assets) {
      root.appendChild(el("p", "v2as-empty", "No asset data yet."));
      return;
    }
    const frag = document.createDocumentFragment();

    // Money surfaces (cash + net worth) live in the shell header only
    // (M5 backlog polish: net worth once, not twice). The first card
    // here is Home.

    // ---- Home card (always first) ----
    frag.appendChild(homeCard(assets));

    // ---- Cars ----
    const cars = assets.cars || [];
    if (cars.length) {
      const card = el("section", "v2as-card");
      card.appendChild(el("h2", "v2as-title", "Cars"));
      for (const c of cars) {
        const row = el("div", "v2as-row");
        const body = el("div", "v2as-row-body");
        const head = el("div", "v2as-row-head");
        head.appendChild(el("span", "v2as-label", c.label || c.car_id));
        if (typeof c.current_value === "number") {
          head.appendChild(el("span", "v2as-value",
                              formatMoney(c.current_value)));
        }
        body.appendChild(head);
        if (typeof c.condition === "number") {
          const cond = el("div", "v2as-meter");
          cond.appendChild(bar(c.condition));
          cond.appendChild(el("span", "v2as-pct", c.condition + "%"));
          body.appendChild(cond);
        }
        const meta = el("div", "v2as-meta");
        if (c.policy) {
          meta.appendChild(el("span", "v2as-tag v2as-tag-good", "Insured" +
            (Number.isFinite(c.policy.premium_per_year)
              ? " · " + formatMoney(c.policy.premium_per_year) + "/yr" : "")));
        } else {
          meta.appendChild(el("span", "v2as-tag v2as-tag-warn", "Uninsured"));
        }
        if (c.loan) {
          const l = c.loan;
          const tag = el("span", "v2as-tag" +
            (l.missed_years > 0 ? " v2as-tag-bad" : ""),
            (l.label || l.kind || "Loan") + " · " +
            formatMoney(l.principal_remaining) + " left" +
            (l.missed_years > 0 ? " · " + l.missed_years + " behind" : ""));
          meta.appendChild(tag);
        }
        body.appendChild(meta);
        row.appendChild(body);
        card.appendChild(row);
      }
      frag.appendChild(card);
    }

    // ---- Possessions ----
    const poss = assets.possessions || [];
    if (poss.length) {
      const card = el("section", "v2as-card");
      card.appendChild(el("h2", "v2as-title", "Possessions"));
      for (const p of poss) {
        const row = el("div", "v2as-row v2as-row-slim");
        const body = el("div", "v2as-row-body");
        const head = el("div", "v2as-row-head");
        head.appendChild(el("span", "v2as-label", p.label));
        if (typeof p.current_value === "number") {
          head.appendChild(el("span", "v2as-value",
                              formatMoney(p.current_value)));
        }
        body.appendChild(head);
        if (typeof p.condition === "number") {
          body.appendChild(el("div", "v2as-meta",
                              "Condition " + p.condition + "%"));
        }
        row.appendChild(body);
        card.appendChild(row);
      }
      frag.appendChild(card);
    }

    // ---- Loans ----
    const loans = (assets.loans || []).filter((l) =>
      l.status !== "paid_off");
    if (loans.length) {
      const card = el("section", "v2as-card");
      card.appendChild(el("h2", "v2as-title", "Loans"));
      for (const l of loans) {
        const row = el("div", "v2as-row v2as-row-slim" +
          (l.missed_years > 0 ? " v2as-row-bad" : ""));
        const body = el("div", "v2as-row-body");
        const head = el("div", "v2as-row-head");
        head.appendChild(el("span", "v2as-label",
                            l.label || l.kind || "Loan"));
        if (typeof l.principal_remaining === "number") {
          head.appendChild(el("span", "v2as-debt",
                              "-" + formatMoney(l.principal_remaining)));
        }
        body.appendChild(head);
        const meta = el("div", "v2as-meta");
        if (Number.isFinite(l.payment_per_year)) {
          meta.appendChild(el("span", "v2as-tag",
                              formatMoney(l.payment_per_year) + "/yr"));
        }
        if (l.secured_by) {
          meta.appendChild(el("span", "v2as-tag v2as-tag-sec", "secured"));
        }
        if (l.missed_years > 0) {
          const a = l.arrears;
          const txt = l.missed_years + " payment" +
            (l.missed_years > 1 ? "s" : "") + " behind" +
            (a && Number.isFinite(a.amount_due)
              ? " · " + formatMoney(a.amount_due) + " due" : "");
          meta.appendChild(el("span", "v2as-tag v2as-tag-bad", txt));
        }
        body.appendChild(meta);
        row.appendChild(body);
        card.appendChild(row);
      }
      frag.appendChild(card);
    }

    // ---- Actions: C's advertised asset actions as tiles + confirm ----
    frag.appendChild(actionsCard());

    root.appendChild(frag);
  }

  function homeCard(assets) {
    const card = el("section", "v2as-card v2as-home");
    const homes = assets.homes || [];
    const live = homes.find((h) => h.status === "owned") ||
                 homes.find((h) => h.status === "rented") || null;
    if (!live) {
      card.appendChild(el("h2", "v2as-title", "Home"));
      card.appendChild(el("p", "v2as-parents", "Living with parents"));
      card.appendChild(el("p", "v2as-hint",
        "A place of your own starts with renting — see the actions below."));
      return card;
    }
    const head = el("div", "v2as-row-head");
    head.appendChild(el("span", "v2as-label", live.label || "Home"));
    if (live.status === "owned" &&
        typeof live.current_value === "number") {
      head.appendChild(el("span", "v2as-value",
                          formatMoney(live.current_value)));
    }
    const body = el("div", "v2as-row-body");
    body.appendChild(head);
    const meta = el("div", "v2as-meta");
    if (live.status === "rented") {
      const rent = (live.payments && live.payments.rent_per_year) ||
                   (live.tenancy && live.tenancy.rent_per_year);
      card.classList.add("v2as-home-rented");
      if (Number.isFinite(rent)) {
        meta.appendChild(el("span", "v2as-tag",
                            "Rent " + formatMoney(rent) + "/yr"));
      }
      meta.appendChild(el("span", "v2as-tag v2as-tag-sec", "rented"));
    } else {
      const pay = live.payments && live.payments.per_year;
      const m = live.mortgage;
      if (m) {
        if (m.missed_years > 0) card.classList.add("v2as-arrears");
        const txt = "Mortgage -" + formatMoney(m.principal_remaining) +
          " · " + formatMoney(m.payment_per_year) + "/yr" +
          (m.missed_years > 0 ? " · " + m.missed_years + " behind" : "");
        meta.appendChild(el("span", "v2as-tag" +
          (m.missed_years > 0 ? " v2as-tag-bad" : ""), txt));
      } else if (Number.isFinite(pay)) {
        meta.appendChild(el("span", "v2as-tag",
                            formatMoney(pay) + "/yr"));
      }
      meta.appendChild(el("span", "v2as-tag v2as-tag-good", "owned"));
    }
    if (typeof live.condition === "number") {
      meta.appendChild(el("span", "v2as-tag",
                          "Condition " + live.condition + "%"));
    }
    body.appendChild(meta);
    const row = el("div", "v2as-row");
    row.appendChild(body);
    card.appendChild(row);
    return card;
  }

  function actionsCard() {
    const card = el("section", "v2as-card");
    card.appendChild(el("h2", "v2as-title", "Housing, cars & loans"));
    const state = typeof hooks.getState === "function"
      ? hooks.getState() : null;
    const actions = ((state && state.actions) || []).filter((a) =>
      ASSET_ACTION_IDS.indexOf(a.id) >= 0);
    if (!actions.length) {
      card.appendChild(el("p", "v2as-hint",
        "Nothing on the market right now."));
      return card;
    }
    const grid = el("div", "v2as-tiles");
    for (const a of actions) {
      const t = el("button", "v2as-tile", "");
      t.type = "button";
      t.dataset.actionId = a.id;
      if (a.targetId) t.dataset.targetId = a.targetId;
      const lab = el("span", "v2as-tile-label",
                     a.label + (a.targetLabel ? " — " + a.targetLabel : ""));
      t.appendChild(lab);
      const cost = costText(a.knownCosts);
      if (cost) t.appendChild(el("span", "v2as-tile-cost", cost));
      /* M13: world condition note on this quote (C's condition_note), server
       * text verbatim — the player can see WHY the price moved. */
      if (a.conditionNote) {
        t.appendChild(el("span", "v2as-cond-note", a.conditionNote));
      }
      const confirming = pendingConfirm && pendingConfirm.id === a.id &&
        pendingConfirm.targetId === a.targetId;
      if (!a.enabled) {
        t.disabled = true;
        t.setAttribute("aria-disabled", "true");
        if (a.reason) {
          t.title = a.reason;
          t.appendChild(el("span", "v2as-reason", a.reason));
        }
      } else if (confirming) {
        t.classList.add("v2as-tile-on");
      }
      if (a.enabled && typeof hooks.sendAction === "function") {
        t.addEventListener("click", () => {
          if (busy) return;
          pendingConfirm = { id: a.id, targetId: a.targetId || null,
                             action: a };
          confirmError = "";
          render();
        });
      }
      grid.appendChild(t);
    }
    card.appendChild(grid);
    if (pendingConfirm) card.appendChild(confirmPanel(pendingConfirm.action));
    return card;
  }

  function confirmPanel(action) {
    const panel = el("div", "v2as-confirm");
    panel.appendChild(el("div", "v2as-confirm-title",
      (action.label || action.id) +
      (action.targetLabel ? " — " + action.targetLabel : "")));
    const cost = costText(action.knownCosts);
    if (cost) {
      panel.appendChild(el("div", "v2as-confirm-cost", cost));
    }
    // M13: world condition note (C's condition_note), verbatim.
    if (action.conditionNote) {
      panel.appendChild(el("div", "v2as-cond-note", action.conditionNote));
    }
    // Advertised inputs (e.g. repay_loan's amount) — rendered verbatim,
    // required ones must be filled before Confirm.
    const inputEls = [];
    for (const inp of action.inputs || []) {
      const wrap = el("label", "v2as-input");
      wrap.appendChild(el("span", "v2as-input-label",
                          inp.label || inp.id));
      let field;
      if (inp.type === "choice") {
        field = document.createElement("select");
        const opts = inp.choices || inp.options || [];
        for (const opt of opts) {
          const o = el("option", "", opt.label || opt.id);
          o.setAttribute("value", opt.id);
          field.appendChild(o);
        }
      } else {
        field = document.createElement("input");
        field.type = inp.type === "number" ? "number" : "text";
        if (inp.min != null) field.min = inp.min;
        if (inp.max != null) field.max = inp.max;
      }
      field.dataset.inputId = inp.id;
      wrap.appendChild(field);
      panel.appendChild(wrap);
      inputEls.push({ inp, field });
    }
    if (confirmError) {
      panel.appendChild(el("div", "v2as-error", confirmError));
    }
    const row = el("div", "v2as-confirm-btns");
    const ok = el("button", "v2as-confirm-go", "Confirm");
    ok.type = "button";
    const cancel = el("button", "v2as-cancel", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      if (busy) return;
      pendingConfirm = null;
      confirmError = "";
      render();
    });
    ok.addEventListener("click", () => {
      if (busy) return;
      /* Payload: the adapter-passed asset fields (C's per-catalogue
       * dialect) win; the generic target_id fallback stays for the
       * frozen target_id/target_label shape. Inputs fill the rest
       * (e.g. repay_loan's amount). */
      const payload = Object.assign({}, action.assetPayload || {});
      if (!Object.keys(payload).length && action.targetId) {
        payload[TARGET_KEY[action.id] || "target_id"] = action.targetId;
      }
      for (const { inp, field } of inputEls) {
        if (inp.type === "number") {
          if (String(field.value).trim() === "") {
            if (inp.required) {
              confirmError = inp.label + " needs a number.";
              render();
              return;
            }
            continue;
          }
          const v = Number(field.value);
          if (!Number.isFinite(v)) {
            if (inp.required) {
              confirmError = inp.label + " needs a number.";
              render();
              return;
            }
            continue;
          }
          payload[inp.id] = v;
        } else {
          if (field.value === "" && inp.required) {
            confirmError = inp.label + " is required.";
            render();
            return;
          }
          if (field.value !== "") payload[inp.id] = field.value;
        }
      }
      busy = true;
      confirmError = "";
      render();
      hooks.sendAction(action.id, payload, action.targetId)
        .then(() => {
          busy = false;
          pendingConfirm = null;
          /* A fresh projection arrives via the shell's refresh; close the
           * panel optimistically and let update() replace the cards. */
          render();
        })
        .catch((err) => {
          busy = false;
          /* Typed 409 'price changed' and every other refusal render as
           * the server reason — verbatim, never a client-authored one. */
          confirmError = (err && err.message) || String(err);
          render();
        });
    });
    row.appendChild(cancel);
    row.appendChild(ok);
    panel.appendChild(row);
    return panel;
  }

  render();

  return {
    update(assets) {
      current = assets || null;
      if (!current) pendingConfirm = null;
      render();
    },
    unmount() {
      current = null;
      pendingConfirm = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2as-scope");
    },
  };
}
