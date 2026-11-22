/* v2 Places module (Kimi B, M7 §UI). Mounted by the shell on the Assets
 * screen below the assets module (frozen 02-contracts-B.md §1 + kickoff
 * rulings 1-9). Follows the §Shell mount API:
 *
 *   const handle = mountPlaces(root, hooks, data); // data=state.places
 *   handle.update(data); handle.unmount();
 *
 * Renders A's projection verbatim (residence line, frozen §9) and C's
 * advertised move_city / licence_test specs (M5/M6 dialect) as tiles with
 * a confirm panel: known_costs verbatim, typed 409s verbatim, zero client
 * eligibility (every gate is the server's enabled/reason), one abstract
 * currency (ruling 1 — no conversion UI anywhere).
 */

import { formatMoney } from "../../common.js";

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function costsSummary(action) {
  return (action.knownCosts || []).map((c) => {
    if (c && Number.isFinite(c.amount)) {
      const fig = c.amount > 0 ? formatMoney(-c.amount) : "Free";
      return c.label ? c.label + " " + fig : fig;
    }
    return c && c.label ? c.label : String(c);
  }).join(" · ");
}

const STAGE_LABELS = {
  none: "Not started",
  learner: "Learner",
  full: "Full licence",
};

export function mountPlaces(root, hooks, data) {
  if (!root) throw new TypeError("mountPlaces(root, hooks, data)");
  root.classList.add("v2pl-scope");

  let current = data || null;
  let pendingConfirm = null;   // {action}
  let confirmError = "";
  let busy = false;

  function stateActions() {
    const state = typeof hooks.getState === "function"
      ? hooks.getState() : null;
    return ((state && state.actions) || []);
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const places = current;
    // Honest absence: no projection, or an unresolved residence (A §8
    // guarantees non-null for a living player) — the shell also keeps
    // the host hidden while the key is absent.
    if (!places || !places.residence) {
      root.appendChild(el("p", "v2pl-empty", "No place data yet."));
      return;
    }
    const frag = document.createDocumentFragment();

    // Residence card — verbatim projection, tier tag from A's data.
    const res = places.residence;
    const resCard = el("section", "v2pl-card");
    resCard.appendChild(el("h2", "v2pl-title", "Where you live"));
    const line = el("div", "v2pl-residence");
    line.appendChild(el("span", "v2pl-residence-label",
                        res.label + (res.country ? ", " + res.country : "")));
    if (res.tier) {
      line.appendChild(el("span", "v2pl-tag v2pl-tier-" + res.tier,
                          res.tier));
    }
    resCard.appendChild(line);
    frag.appendChild(resCard);

    // Move card — every city C advertises, enabled/reason verbatim.
    const moves = stateActions().filter((a) => a.id === "move_city");
    if (moves.length) {
      const card = el("section", "v2pl-card");
      card.appendChild(el("h2", "v2pl-title", "Move to a new place"));
      const grid = el("div", "v2pl-tiles");
      for (const a of moves) grid.appendChild(tile(a));
      card.appendChild(grid);
      frag.appendChild(card);
    } else if (pendingConfirm) {
      pendingConfirm = null;
    }

    // Licences card — one section per licence, from the UNION of A's
    // rows and C's advertised test specs (A only projects an entry once
    // a licence exists, so a never-attempted licence still renders via
    // its specs — the row title falls back to the licence label inside
    // C's spec text, never an invented string).
    const state = typeof hooks.getState === "function"
      ? hooks.getState() : null;
    const licences = (state && state.licences) || [];
    const tests = stateActions().filter((a) => a.id === "licence_test");
    if (licences.length || tests.length) {
      const card = el("section", "v2pl-card");
      card.appendChild(el("h2", "v2pl-title", "Licences"));
      const groups = [];
      const byId = {};
      for (const l of licences) {
        const g = { row: l, specs: [] };
        groups.push(g);
        byId[l.licence_id] = g;
      }
      for (const a of tests) {
        const lid = a.assetPayload ? a.assetPayload.licence_id : null;
        if (!byId[lid]) {
          byId[lid] = { row: null, specs: [], specLabel: a.label || "" };
          groups.push(byId[lid]);
        }
        byId[lid].specs.push(a);
      }
      for (const g of groups) {
        const row = el("div", "v2pl-licence");
        const head = el("div", "v2pl-licence-head");
        let title = g.row ? g.row.label : null;
        if (!title) {
          const m = /\(([^()]+)\)\s*$/.exec(g.specLabel || "");
          title = m ? m[1] : (g.specs[0].assetPayload.licence_id || "");
        }
        head.appendChild(el("span", "v2pl-label", title));
        const stage = g.row ? g.row.stage : "none";
        head.appendChild(el("span",
          "v2pl-tag v2pl-tag-" + (stage || "none"),
          STAGE_LABELS[stage] || stage || "Not started"));
        row.appendChild(head);
        if (g.row) {
          const meta = [];
          if (g.row.country_issued) meta.push("Issued in " + g.row.country_issued);
          const att = g.row.attempts_used_this_year || {};
          if (att.theory) meta.push("Theory: " + att.theory + " used this year");
          if (att.practical) {
            meta.push("Practical: " + att.practical + " used this year");
          }
          if (meta.length) row.appendChild(el("div", "v2pl-meta", meta.join(" · ")));
        }
        if (g.specs.length) {
          const minis = el("div", "v2pl-minis");
          for (const a of g.specs) minis.appendChild(mini(a));
          row.appendChild(minis);
        }
        card.appendChild(row);
      }
      frag.appendChild(card);
    }

    // The confirm panel lives in its own card so move tiles AND licence
    // test minis can open it (one pending confirm at a time).
    if (pendingConfirm) {
      const card = el("section", "v2pl-card");
      card.appendChild(confirmPanel(pendingConfirm));
      frag.appendChild(card);
    }

    root.appendChild(frag);
  }

  function tile(a) {
    const t = el("button", "v2pl-tile", "");
    t.type = "button";
    t.dataset.actionId = a.id;
    if (a.assetPayload && a.assetPayload.city_id) {
      t.dataset.cityId = a.assetPayload.city_id;
    }
    t.appendChild(el("span", "v2pl-tile-label", a.label));
    const costs = costsSummary(a);
    if (costs) t.appendChild(el("span", "v2pl-tile-cost", costs));
    const confirming = pendingConfirm && pendingConfirm.action === a;
    if (!a.enabled) {
      t.disabled = true;
      t.setAttribute("aria-disabled", "true");
      if (a.reason) {
        t.title = a.reason;
        t.appendChild(el("span", "v2pl-reason", a.reason));
      }
    } else if (confirming) {
      t.classList.add("v2pl-tile-on");
    }
    if (a.enabled) {
      t.addEventListener("click", () => {
        if (busy) return;
        pendingConfirm = { action: a };
        confirmError = "";
        render();
      });
    }
    return t;
  }

  function mini(a) {
    const t = el("button", "v2pl-mini", a.label || a.id);
    t.type = "button";
    t.dataset.actionId = a.id;
    t.setAttribute("aria-label", a.label || a.id);
    if (!a.enabled) {
      t.disabled = true;
      t.title = a.reason || "";
      if (a.reason) t.appendChild(el("span", "v2pl-reason", a.reason));
    } else {
      t.addEventListener("click", () => {
        if (busy) return;
        pendingConfirm = { action: a };
        confirmError = "";
        render();
      });
    }
    return t;
  }

  function confirmPanel(confirm) {
    const { action } = confirm;
    const panel = el("div", "v2pl-confirm");
    panel.appendChild(el("div", "v2pl-confirm-title", action.label || action.id));

    for (const c of action.knownCosts || []) {
      if (!c) continue;
      const fig = Number.isFinite(c.amount)
        ? (c.amount > 0 ? formatMoney(-c.amount) : "Free")
        : "";
      panel.appendChild(el("div", "v2pl-cost-line",
        c.label ? c.label + (fig ? " " + fig : "") : fig));
    }
    for (const lim of action.limits || []) {
      panel.appendChild(el("div", "v2pl-note", lim));
    }

    if (confirmError) {
      panel.appendChild(el("div", "v2pl-error", confirmError));
    }
    const row = el("div", "v2pl-confirm-btns");
    const ok = el("button", "v2pl-confirm-go", "Confirm");
    ok.type = "button";
    const cancel = el("button", "v2pl-cancel", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      if (busy) return;
      pendingConfirm = null;
      confirmError = "";
      render();
    });
    ok.addEventListener("click", () => {
      if (busy) return;
      busy = true;
      confirmError = "";
      render();
      hooks.sendAction(action.id, Object.assign({}, action.assetPayload || {}),
                       action.targetId)
        .then(() => {
          busy = false;
          pendingConfirm = null;
          render();
        })
        .catch((err) => {
          busy = false;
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
    update(places) {
      current = places || null;
      if (!current) pendingConfirm = null;
      render();
    },
    unmount() {
      current = null;
      pendingConfirm = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2pl-scope");
    },
  };
}
