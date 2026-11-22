/* v2 Life module (Kimi B, M7 §UI). Mounted by the shell on the Activities
 * screen below projects and above clubs (frozen 02-contracts-B.md §1 +
 * kickoff rulings 1-11). Follows the §Shell mount API:
 *
 *   const handle = mountLife(root, hooks, data); // data=state.pets (array)
 *   handle.update(data); handle.unmount();
 *
 * Pets render from A's projection verbatim (name/species/age/care cost/
 * frozen status vocabulary — never a lifespan countdown, ruling 10
 * grief-is-quiet); adopt/care/rehome/holiday/nightlife flows are C's
 * advertised specs (M5/M6 dialect) with a confirm panel: known_costs
 * verbatim, advertised inputs (the adopt NAME text input, rehome/care
 * choice selects), typed 409s verbatim, 18+ badge from the frozen
 * adults_only flag. Zero client eligibility, zero stat spoilers, no
 * state.trip surface (ruling 6 — holidays are tile-only).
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

const PET_STATUS = {
  newly_adopted: "New",
  getting_on: "Getting on",
};

const SHORT_LABEL = {
  rehome_pet: "Rehome…",
};

/* pet_care specs advertise one tile per care kind ("Vet visit for
 * Rusty") — the visible mini keeps the kind and drops the pet suffix the
 * card already shows (full server label stays in aria-label). */
function miniLabel(a) {
  if (a.id === "pet_care" && a.label) {
    const trimmed = a.label.replace(/\s+for\s+.+$/, "");
    if (trimmed) return trimmed;
    return "Care";
  }
  return SHORT_LABEL[a.id] || a.label || a.id;
}

export function mountLife(root, hooks, data) {
  if (!root) throw new TypeError("mountLife(root, hooks, data)");
  root.classList.add("v2li-scope");

  let current = Array.isArray(data) ? data : null;
  let pendingConfirm = null;   // {action, pet}
  let adoptOpen = false;       // the adopt catalogue collapses to a row
  let confirmError = "";
  let busy = false;

  function stateActions() {
    const state = typeof hooks.getState === "function"
      ? hooks.getState() : null;
    return ((state && state.actions) || []);
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    if (!current) {
      root.appendChild(el("p", "v2li-empty", "No life data yet."));
      return;
    }
    const frag = document.createDocumentFragment();

    // Pets card — one row per A pet entity, care/rehome minis from C's
    // per-pet advertised specs.
    if (current.length) {
      const card = el("section", "v2li-card");
      card.appendChild(el("h2", "v2li-title", "Pets"));
      for (const p of current) card.appendChild(petRow(p));
      frag.appendChild(card);
    }

    // Adopt tiles — species catalogue from C's advertised adopt_pet
    // specs, behind a compact toggle row (M7 review: the Activities tab
    // is long). The confirm panel (separate card below) still opens for
    // a picked species.
    const adopts = stateActions().filter((a) => a.id === "adopt_pet");
    if (adopts.length) {
      const card = el("section", "v2li-card");
      const toggle = el("button", "v2li-start-toggle", "");
      toggle.type = "button";
      toggle.setAttribute("aria-expanded", String(adoptOpen));
      toggle.appendChild(el("span", "v2li-start-toggle-label",
        current.length ? "Adopt another companion"
                       : "Adopt a companion"));
      toggle.appendChild(el("span", "v2li-tag",
                            adopts.length + (adopts.length === 1
                                             ? " option" : " options")));
      toggle.appendChild(el("span", "v2li-start-chev",
                            adoptOpen ? "\u25be" : "\u25b8"));
      toggle.addEventListener("click", () => {
        if (busy) return;
        adoptOpen = !adoptOpen;
        render();
      });
      card.appendChild(toggle);
      if (adoptOpen) {
        const grid = el("div", "v2li-tiles");
        for (const a of adopts) grid.appendChild(tile(a));
        card.appendChild(grid);
      }
      frag.appendChild(card);
    }

    // Holidays — package tiles, tile-only (ruling 6: no Away state).
    const holidays = stateActions().filter((a) => a.id === "book_holiday");
    if (holidays.length) {
      const card = el("section", "v2li-card");
      card.appendChild(el("h2", "v2li-title", "Holidays"));
      const grid = el("div", "v2li-tiles");
      for (const a of holidays) grid.appendChild(tile(a));
      card.appendChild(grid);
      frag.appendChild(card);
    }

    // Nightlife — venue tiles with the 18+ badge; the under-18 refusal
    // stays a VISIBLE disabled reason (the game says no, ruling 2).
    const venues = stateActions().filter((a) => a.id === "nightlife_visit");
    if (venues.length) {
      const card = el("section", "v2li-card");
      card.appendChild(el("h2", "v2li-title", "Nightlife"));
      const grid = el("div", "v2li-tiles");
      for (const a of venues) grid.appendChild(tile(a));
      card.appendChild(grid);
      frag.appendChild(card);
    }

    if (pendingConfirm) {
      const card = el("section", "v2li-card");
      card.appendChild(confirmPanel(pendingConfirm));
      frag.appendChild(card);
    }

    root.appendChild(frag);
  }

  function petRow(p) {
    const row = el("div", "v2li-pet");
    const head = el("div", "v2li-pet-head");
    head.appendChild(el("span", "v2li-label", p.name));
    if (PET_STATUS[p.status]) {
      head.appendChild(el("span", "v2li-tag v2li-tag-" + p.status,
                          PET_STATUS[p.status]));
    }
    row.appendChild(head);
    const meta = [];
    if (p.label) meta.push(p.label);
    if (Number.isFinite(p.age_years)) meta.push(p.age_years + " yrs");
    if (Number.isFinite(p.care_cost_per_year)) {
      meta.push("~" + formatMoney(p.care_cost_per_year) + "/yr care");
    }
    if (meta.length) row.appendChild(el("div", "v2li-meta", meta.join(" · ")));
    const acts = stateActions().filter((a) =>
      a.assetPayload && a.assetPayload.pet_id === p.pet_id);
    if (acts.length) {
      const minis = el("div", "v2li-minis");
      for (const a of acts) {
        const t = el("button", "v2li-mini", miniLabel(a));
        t.type = "button";
        t.dataset.actionId = a.id;
        t.setAttribute("aria-label", a.label || a.id);
        if (!a.enabled) {
          t.disabled = true;
          t.title = a.reason || "";
          if (a.reason) t.appendChild(el("span", "v2li-reason", a.reason));
        } else {
          t.addEventListener("click", () => {
            if (busy) return;
            pendingConfirm = { action: a, pet: p };
            confirmError = "";
            render();
          });
        }
        minis.appendChild(t);
      }
      row.appendChild(minis);
    }
    return row;
  }

  function tile(a) {
    const t = el("button", "v2li-tile", "");
    t.type = "button";
    t.dataset.actionId = a.id;
    const key = a.assetPayload ? (a.assetPayload.species_id ||
      a.assetPayload.package_id || a.assetPayload.venue_id) : null;
    if (key) t.dataset.targetId = key;
    const lab = el("span", "v2li-tile-label", a.label);
    t.appendChild(lab);
    if (a.adultsOnly) {
      t.appendChild(el("span", "v2li-badge", "18+"));
    }
    const costs = costsSummary(a);
    if (costs) t.appendChild(el("span", "v2li-tile-cost", costs));
    const confirming = pendingConfirm && pendingConfirm.action === a;
    if (!a.enabled) {
      t.disabled = true;
      t.setAttribute("aria-disabled", "true");
      if (a.reason) {
        t.title = a.reason;
        t.appendChild(el("span", "v2li-reason", a.reason));
      }
    } else if (confirming) {
      t.classList.add("v2li-tile-on");
    }
    if (a.enabled) {
      t.addEventListener("click", () => {
        if (busy) return;
        pendingConfirm = { action: a, pet: null };
        confirmError = "";
        render();
      });
    }
    return t;
  }

  function confirmPanel(confirm) {
    const { action, pet } = confirm;
    const panel = el("div", "v2li-confirm");
    panel.appendChild(el("div", "v2li-confirm-title",
      (action.label || action.id) + (pet ? " — " + pet.name : "")));

    for (const c of action.knownCosts || []) {
      if (!c) continue;
      const fig = Number.isFinite(c.amount)
        ? (c.amount > 0 ? formatMoney(-c.amount) : "Free")
        : "";
      panel.appendChild(el("div", "v2li-cost-line",
        c.label ? c.label + (fig ? " " + fig : "") : fig));
    }
    for (const lim of action.limits || []) {
      panel.appendChild(el("div", "v2li-note", lim));
    }

    // Advertised inputs: choice -> select, text -> input (the adopt
    // name). Values are keyed by the input id C advertised and merged
    // into the command payload verbatim.
    // FALLBACK: adopt_pet needs the pet's name in the payload (frozen B
    // §5); until C advertises the text input, the panel renders the same
    // field itself (id 'name', required) so the command is never sent
    // nameless — same guard, same payload key.
    const inputEls = [];
    const defs = (action.inputs || []).filter(Boolean);
    if (action.id === "adopt_pet" &&
        !defs.some((d) => d.type === "text")) {
      defs.unshift({ id: "name", type: "text", label: "Pet name",
                     required: true });
    }
    for (const inp of defs) {
      if (inp.type === "choice" && inp.choices && inp.choices.length) {
        const wrap = el("label", "v2li-input");
        wrap.appendChild(el("span", "v2li-input-label", inp.label || inp.id));
        const sel = document.createElement("select");
        sel.dataset.inputId = inp.id;
        for (const ch of inp.choices) {
          const val = typeof ch === "object" ? (ch.id ?? ch.value) : ch;
          const lab = typeof ch === "object" ? (ch.label ?? String(val)) : ch;
          const optEl = el("option", "", lab);
          optEl.setAttribute("value", String(val));
          sel.appendChild(optEl);
        }
        wrap.appendChild(sel);
        panel.appendChild(wrap);
        inputEls.push({ def: inp, el: sel, isSelect: true });
      } else if (inp.type === "text") {
        const wrap = el("label", "v2li-input");
        wrap.appendChild(el("span", "v2li-input-label", inp.label || inp.id));
        const input = document.createElement("input");
        input.type = "text";
        input.dataset.inputId = inp.id;
        input.setAttribute("placeholder", inp.label || inp.id);
        wrap.appendChild(input);
        panel.appendChild(wrap);
        inputEls.push({ def: inp, el: input, isSelect: false });
      }
    }

    if (confirmError) {
      panel.appendChild(el("div", "v2li-error", confirmError));
    }
    const row = el("div", "v2li-confirm-btns");
    const ok = el("button", "v2li-confirm-go",
                  action.id === "rehome_pet" ? "Rehome" : "Confirm");
    ok.type = "button";
    const cancel = el("button", "v2li-cancel", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      if (busy) return;
      pendingConfirm = null;
      confirmError = "";
      render();
    });
    ok.addEventListener("click", () => {
      if (busy) return;
      const payload = Object.assign({}, action.assetPayload || {});
      for (const ie of inputEls) {
        const v = ie.el.value;
        if (ie.def.required && !String(v).trim()) {
          confirmError = (ie.def.label || ie.def.id) + " is required.";
          render();
          return;
        }
        payload[ie.def.id] = v;
      }
      busy = true;
      confirmError = "";
      render();
      hooks.sendAction(action.id, payload, action.targetId)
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
    update(pets) {
      current = Array.isArray(pets) ? pets : null;
      if (!current) pendingConfirm = null;
      render();
    },
    unmount() {
      current = null;
      pendingConfirm = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2li-scope");
    },
  };
}
