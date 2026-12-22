/* M12 Royal Household module (Kimi B, FROZEN 02-contracts-B §UI).
 * Batch 1 scope: household identity/regency context + title/family/
 * succession views including the designated-heir card. Renders A's
 * state.royalty (frozen shape) and C's advertised specs verbatim — no
 * client eligibility, succession or finance math. Candidate tiles come
 * solely from C's repeated-id royal_designate_heir specs (Option A);
 * explicit-null Revoke is preserved by payload key presence.
 *
 *   const handle = mountRoyalty(root, hooks);
 *   handle.update(); handle.unmount();
 */

import { formatMoney, renderAvatar as defaultRenderAvatar }
  from "../../common.js";

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function str(v) { return typeof v === "string" && v.trim() ? v : null; }

function hasOwn(obj, key) {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function isIdKey(k) {
  return k === "id" || k === "person_id" || k.endsWith("_id") ||
         k.endsWith("Id");
}

/* A's display-ready sub-objects render their non-empty label/string
 * fields verbatim in server order, skipping id/boolean/number fields so
 * raw kingdom/house/person ids never reach product copy. */
function stringLines(obj) {
  if (!obj) return [];
  if (typeof obj === "string") return str(obj) ? [obj] : [];
  if (typeof obj !== "object") return [];
  const out = [];
  for (const [k, v] of Object.entries(obj)) {
    if (isIdKey(k)) continue;
    const s = str(v);
    if (s) out.push(s);
  }
  return out;
}

function defaultInputValues(inputs) {
  const values = {};
  for (const inp of inputs || []) {
    if (!inp || !inp.id) continue;
    if (inp.type === "choice" && inp.choices && inp.choices.length) {
      const c0 = inp.choices[0];
      values[inp.id] = c0 && c0.id !== undefined ? c0.id : String(c0);
    } else if (inp.type === "number") {
      values[inp.id] = inp.min != null ? inp.min : 0;
    } else {
      values[inp.id] = "";
    }
  }
  return values;
}

/* Effect chip labels come ONLY from server-projected effects (or
 * known_costs labels) — never limits (slot/cost boilerplate) and never
 * regex-parsed from prose description. Joined as one chip line by UI. */
export function dutyEffectChips(a) {
  const out = [];
  const push = (v) => {
    const s = (typeof v === "string") ? v
      : (v && typeof v.label === "string" ? v.label : "");
    if (s && s.trim() && !out.includes(s)) out.push(s);
  };
  if (Array.isArray(a.effects) && a.effects.length) {
    for (const e of a.effects) push(e);
    return out;
  }
  const kc = Array.isArray(a.knownCosts) ? a.knownCosts : [];
  for (const c of kc) push(c);
  return out;
}

function focusNode(node) {
  if (node && typeof node.focus === "function") {
    try { node.focus(); } catch (e) { /* focus best-effort */ }
  }
}

export function mountRoyalty(root, hooks) {
  if (!root) throw new TypeError("mountRoyalty(root, hooks)");
  root.classList.add("v2ry-scope");

  let pendingConfirm = null;   // { action, focusKey }
  let confirmValues = {};
  let confirmError = "";
  let busy = false;

  function state() {
    return (typeof hooks.getState === "function" && hooks.getState()) || {};
  }

  function actions() {
    const list = state().actions;
    return Array.isArray(list) ? list : [];
  }

  function designateSpecs() {
    return actions().filter((a) => a && a.id === "royal_designate_heir");
  }

  function specFocusKey(a) {
    const p = a && a.assetPayload;
    if (p && hasOwn(p, "person_id") && p.person_id === null) return "revoke";
    if (p && hasOwn(p, "person_id")) return "cand:" + String(p.person_id);
    if (p && p.duty_id != null) return "duty:" + String(p.duty_id);
    if (a && a.id === "royal_rest") return "royal_rest";
    if (a && a.id === "royal_abdicate") return "royal_abdicate";
    if (a && a.id === "royal_request_return") return "royal_request_return";
    return "spec:" + (a && a.label || "");
  }

  function findByFocusKey(key) {
    if (!key) return null;
    const all = walk(root, (n) => n.dataset && n.dataset.ryFocus);
    return all.find((n) => n.dataset.ryFocus === key) || null;
  }

  function findById(id) {
    if (!id) return null;
    return walk(root, (n) => (n.id || (n.attributes && n.attributes.id)) === id)[0] || null;
  }

  function walk(node, pred, out = []) {
    for (const c of Array.from(node.children || [])) {
      if (pred(c)) out.push(c);
      walk(c, pred, out);
    }
    return out;
  }

  function openConfirm(a, cardKind) {
    if (busy) return;
    pendingConfirm = { action: a, focusKey: specFocusKey(a),
                       cardKind: cardKind || "heir",
                       originCardId: cardKind === "duty" ? "v2ry-duties"
                         : cardKind === "exit" ? "v2ry-exit"
                         : cardKind === "regency" ? "v2ry-regency"
                         : "v2ry-succession" };
    confirmValues = defaultInputValues(a.inputs);
    confirmError = "";
    render();
    const panel = walk(root, (n) =>
      n.classList && n.classList.contains("v2ry-confirm"))[0];
    focusNode(panel);
  }

  function cancelConfirm() {
    if (busy) return;
    const key = pendingConfirm && pendingConfirm.focusKey;
    const cardId = pendingConfirm && pendingConfirm.originCardId;
    pendingConfirm = null;
    confirmValues = {};
    confirmError = "";
    render();
    const target = findByFocusKey(key) || findById(cardId) ||
      walk(root, (n) => n.dataset && n.dataset.ryCard)[0];
    focusNode(target);
  }

  function confirmDispatch() {
    if (busy || !pendingConfirm) return;
    busy = true;
    confirmError = "";
    render();
    const action = pendingConfirm.action;
    const key = pendingConfirm.focusKey;
    const cardId = pendingConfirm.originCardId;
    const payload = Object.assign({}, action.assetPayload || {},
                                  confirmValues);
    hooks.sendAction(action.id, payload, action.targetId)
      .then(() => {
        busy = false;
        pendingConfirm = null;
        confirmValues = {};
        render();
        const target = findByFocusKey(key) || findById(cardId) ||
          walk(root, (n) => n.dataset && n.dataset.ryCard)[0];
        focusNode(target);
      })
      .catch((err) => {
        busy = false;
        confirmError = (err && err.message) || String(err);
        render();
        const panel = walk(root, (n) =>
          n.classList && n.classList.contains("v2ry-confirm"))[0];
        focusNode(panel);
      });
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const s = state();
    const royalty = s.royalty || null;

    if (!royalty) {
      root.appendChild(el("p", "v2ry-muted",
                          "No royal household is recorded for this life."));
      return;
    }

    root.appendChild(el("h1", "v2ry-title", "Royal household"));
    root.appendChild(identityCard(royalty));
    const rc = regencyCard(s, royalty);
    if (rc) root.appendChild(rc);
    root.appendChild(dutiesCard(s, royalty));
    root.appendChild(financesCard(s, royalty));
    root.appendChild(successionCard(s, royalty));
    root.appendChild(scrutinyCard(s, royalty));
    root.appendChild(exitCard(s, royalty));
  }

  function paintAvatar(box, personId, rowMinor) {
    const s = state();
    const person = s.peopleById && s.peopleById[personId];
    const appearance = (person && person.appearance) || {};
    const age = (person && typeof person.age === "number")
      ? person.age : (rowMinor ? 12 : 30);
    const paint = typeof hooks.renderAvatar === "function"
      ? hooks.renderAvatar
      : (typeof window !== "undefined" && window.fetch
          ? defaultRenderAvatar : null);
    if (!paint) return;
    try {
      Promise.resolve(paint(box, appearance, age, 48)).catch(() => {});
    } catch (e) { /* portrait optional; name label always present */ }
  }

  function identityCard(royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-identity";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Royal identity"));
    // One headline and one context line; the rest would repeat them.
    const idn = royalty.identity || {};
    const lines = typeof idn === "string" ? [idn] : [
      [idn.title_label || idn.membership_label, idn.style_label],
      [idn.house_label, idn.kingdom_label],
      [idn.line],
    ].map((row) => row.map(str).filter(Boolean).join(" \u00b7 "))
      .filter(Boolean);
    const seen = new Set();
    for (const line of lines) {
      if (seen.has(line)) continue;
      seen.add(line);
      card.appendChild(el("p", "v2ry-line", line));
    }
    const regLines = stringLines(royalty.regency);
    if (regLines.length) {
      card.appendChild(el("h3", "v2ry-sub-title", "Regency"));
      for (const line of regLines) {
        card.appendChild(el("p", "v2ry-note", line));
      }
    }
    if (!seen.size && !regLines.length) {
      card.appendChild(el("p", "v2ry-muted",
                          "Royal title details are not projected yet."));
    }
    return card;
  }

  function successionCard(s, royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-succession";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Succession"));
    const crownBox = el("div", "v2ry-block");
    crownBox.id = "v2ry-current-crown";
    const holder = royalty.office && str(royalty.office.holder_label);
    if (holder) {
      crownBox.appendChild(el("p", "v2ry-line", "Title holder: " + holder));
    }
    // Optional structured last-transition fields when A projects them.
    const lt = royalty.last_transition || null;
    if (lt && typeof lt === "object") {
      for (const v of [lt.basis_label, lt.label, lt.reason_line, lt.fallback_reason]) {
        if (str(v)) crownBox.appendChild(el("p", "v2ry-note", v));
      }
    }
    const hAll = Array.isArray(royalty.history) ? royalty.history : [];
    const lastH = hAll.length ? hAll[hAll.length - 1] : null;
    if (lastH) {
      if (str(lastH.new_holder_label) && lastH.new_holder_label !== holder) {
        crownBox.appendChild(el("p", "v2ry-line", lastH.new_holder_label));
      }
      if (str(lastH.basis_label)) {
        crownBox.appendChild(el("p", "v2ry-line", lastH.basis_label));
      }
      if (str(lastH.fallback_reason)) {
        crownBox.appendChild(el("p", "v2ry-note", lastH.fallback_reason));
      }
    }
    card.appendChild(crownBox);

    // Designation intro: A's designation.reason_line verbatim first.
    const des = el("div", "v2ry-block");
    des.id = "v2ry-designation";
    const d = royalty.designation || null;
    if (d) {
      const intro = str(d.reason_line);
      if (intro) des.appendChild(el("p", "v2ry-note", intro));
    }
    if (!des.children.length) {
      des.hidden = true;
    }
    card.appendChild(des);

    const es = el("div", "v2ry-block");
    es.id = "v2ry-effective-successor";
    const eff = royalty.effective_successor || null;
    if (eff) {
      const basis = str(eff.basis_label);
      if (basis) es.appendChild(el("p", "v2ry-es-basis", basis));
      const label = str(eff.label);
      if (label) es.appendChild(el("p", "v2ry-es-name", label));
      const fb = str(eff.fallback_reason);
      if (fb) es.appendChild(el("p", "v2ry-note", fb));
    }
    if (!es.children.length) {
      es.appendChild(el("p", "v2ry-muted",
                          "No effective successor label is projected."));
    }
    card.appendChild(es);

    const orderTitle = el("h3", "v2ry-sub-title", "Default line of succession");
    card.appendChild(orderTitle);
    const orderBox = el("div", "v2ry-tiles");
    orderBox.id = "v2ry-default-order";
    const succ = royalty.succession || {};
    const order = Array.isArray(succ.order) ? succ.order : [];
    if (order.length) {
      for (const row of order) {
        if (row && row.person_id) orderBox.appendChild(claimantRow(row, s));
      }
    }
    if (!orderBox.children.length) {
      orderBox.appendChild(el("p", "v2ry-muted",
                              "No claimants are listed in the default line."));
    }
    card.appendChild(orderBox);

    const excluded = Array.isArray(succ.excluded) ? succ.excluded : [];
    if (excluded.length) {
      const exBox = el("div", "v2ry-block v2ry-excluded");
      exBox.id = "v2ry-excluded";
      exBox.appendChild(el("h3", "v2ry-sub-title", "Not in the default line"));
      for (const ex of excluded) {
        if (!ex) continue;
        const row = el("div", "v2ry-person");
        if (ex.person_id) row.dataset.personId = ex.person_id;
        const who = el("div", "");
        who.style.flex = "1 1 auto";
        who.style.minWidth = "0";
        if (str(ex.name)) {
          who.appendChild(el("div", "v2ry-person-name", ex.name));
        }
        if (str(ex.exclusion_reason)) {
          who.appendChild(el("div", "v2ry-note", ex.exclusion_reason));
        }
        row.appendChild(who);
        exBox.appendChild(row);
      }
      card.appendChild(exBox);
    }

    // Name-heir controls: C's royal_designate_heir specs ONLY (Option A).
    // Non-null inline person_id = candidate tile; explicit null = Revoke.
    const specs = designateSpecs();
    card.appendChild(el("h3", "v2ry-sub-title", "Designated heir actions"));
    const candBox = el("div", "v2ry-tiles");
    candBox.id = "v2ry-candidates";
    const candSpecs = specs.filter((a) => !isRevokeSpec(a));
    const revokeSpecs = specs.filter((a) => isRevokeSpec(a));
    for (const a of candSpecs) candBox.appendChild(specTile(a));
    if (!candSpecs.length) {
      candBox.appendChild(el("p", "v2ry-muted",
                             "No heir-naming actions are available right now."));
    }
    card.appendChild(candBox);

    for (const a of revokeSpecs) {
      const wrap = el("div", "v2ry-tiles");
      wrap.appendChild(specTile(a));
      card.appendChild(wrap);
    }

    if (pendingConfirm && pendingConfirm.cardKind === "heir") {
      card.appendChild(confirmPanel(pendingConfirm.action));
    }

    const links = el("div", "v2ry-links");
    if (typeof hooks.openLegacy === "function") {
      const treeBtn = linkBtn("Open family tree",
                              () => hooks.openLegacy("tree"));
      const recBtn = linkBtn("Completed-life records",
                             () => hooks.openLegacy("records"));
      links.appendChild(treeBtn);
      links.appendChild(recBtn);
    }
    if (typeof hooks.navigate === "function") {
      links.appendChild(linkBtn("Open Relationships",
                                () => hooks.navigate("people")));
    }
    if (links.children.length) card.appendChild(links);
    const hItems = Array.isArray(royalty.history)
      ? royalty.history.filter((h) => h && str(h.text)) : [];
    const histBox = el("div", "v2ry-block");
    histBox.id = "v2ry-history";
    if (hItems.length) {
      histBox.appendChild(el("h3", "v2ry-sub-title", "Crown transition record"));
      hItems.forEach((h, idx) => {
        histBox.appendChild(el("p",
          idx === hItems.length - 1 ? "v2ry-line" : "v2ry-note", h.text));
      });
    } else {
      histBox.appendChild(el("p", "v2ry-muted",
                            "No crown transitions have been recorded yet."));
    }
    card.appendChild(histBox);
    return card;
  }

  function isRevokeSpec(a) {
    const p = a && a.assetPayload;
    return !!(p && hasOwn(p, "person_id") && p.person_id === null);
  }

  function claimantRow(row, s) {
    const wrap = el("div", "v2ry-person");
    wrap.dataset.personId = row.person_id;
    const avatar = el("div", "v2ry-avatar");
    avatar.setAttribute("aria-hidden", "true");
    wrap.appendChild(avatar);
    paintAvatar(avatar, row.person_id, row.minor === true);

    const btn = el("button", "v2ry-person-btn");
    btn.type = "button";
    btn.dataset.personId = row.person_id;
    const nameLine = el("span", "v2ry-person-name", str(row.name) || "");
    if (!nameLine.textContent) return nonButtonRow(row);
    btn.appendChild(nameLine);
    const meta = [str(row.relation_label), str(row.style_label)]
      .filter(Boolean).join(" · ");
    if (meta) btn.appendChild(el("span", "v2ry-person-meta", meta));
    if (str(row.status_label)) {
      btn.appendChild(el("span", "v2ry-note", row.status_label));
    }
    if (row.minor === true) btn.appendChild(el("span", "v2ry-tag", "Minor"));
    if (typeof hooks.leaveToPerson === "function") {
      btn.addEventListener("click", () => hooks.leaveToPerson(row.person_id));
    } else {
      btn.disabled = true;
    }
    wrap.appendChild(btn);
    return wrap;
  }

  function nonButtonRow(row) {
    const wrap = el("div", "v2ry-person");
    wrap.dataset.personId = row.person_id;
    if (str(row.name)) wrap.appendChild(el("span", "v2ry-person-name", row.name));
    return wrap;
  }

  function linkBtn(label, onClick) {
    const b = el("button", "v2ry-link-btn", label);
    b.type = "button";
    b.addEventListener("click", onClick);
    return b;
  }

  function specTile(a, cardKind) {
    const t = el("button", "v2ry-tile");
    t.type = "button";
    t.dataset.actionId = a.id || "";
    t.dataset.ryFocus = specFocusKey(a);
    const revoke = isRevokeSpec(a);
    if (cardKind === "exit" && a.assetPayload && a.assetPayload.kingdom_id) {
      t.dataset.kingdomId = a.assetPayload.kingdom_id;
    }
    if (cardKind === "duty") {
      if (a.id === "royal_rest") t.id = "v2ry-rest-tile";
      if (a.assetPayload && a.assetPayload.duty_id != null) {
        t.dataset.dutyId = String(a.assetPayload.duty_id);
      }
    } else if (revoke) {
      t.id = "v2ry-revoke-heir";
      t.dataset.revoke = "1";
    } else if (a.assetPayload &&
               hasOwn(a.assetPayload, "person_id") &&
               a.assetPayload.person_id !== null) {
      t.dataset.personId = String(a.assetPayload.person_id);
    }
    if (a.label) t.setAttribute("aria-label", a.label);
    t.appendChild(el("span", "v2ry-tile-label", a.label || a.id));
    if (cardKind === "duty") {
      let chips = dutyEffectChips(a);
      if (a.id === "royal_rest" && !chips.length) {
        chips = Array.isArray(a.limits) ? a.limits.filter((l) => str(l)) : [];
      }
      if (chips.length) {
        const line = el("span", "v2ry-chip v2ry-effect-line", chips.join(" · "));
        t.appendChild(line);
      }
    }
    if (pendingConfirm && pendingConfirm.action === a) {
      t.classList.add("v2ry-tile-on");
    }
    if (!a.enabled) {
      t.disabled = true;
      t.setAttribute("aria-disabled", "true");
      if (a.reason) {
        t.title = a.reason;
        t.appendChild(el("span", "v2ry-reason", a.reason));
      }
    } else {
      t.addEventListener("click", () => {
        if (busy) return;
        openConfirm(a, cardKind || "heir");
      });
    }
    return t;
  }

  /* ---------- M12 Batch 2: duties, finances/estates, scrutiny ------- */

  function dutiesCard(s, royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-duties";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Duties and public approval"));
    const appr = royalty.approval || {};
    const aLine = str(appr.line);
    if (aLine) {
      const ap = el("div", "v2ry-block");
      ap.id = "v2ry-approval";
      ap.appendChild(el("p", "v2ry-line", aLine));
      card.appendChild(ap);
    }
    const du = royalty.duties || {};
    const budgetBox = el("div", "v2ry-block");
    budgetBox.id = "v2ry-duty-budget";
    if (str(du.line)) budgetBox.appendChild(el("p", "v2ry-line", du.line));
    if (str(du.conflict_line)) {
      budgetBox.appendChild(el("p", "v2ry-note", du.conflict_line));
    }
    card.appendChild(budgetBox);

    card.appendChild(el("h3", "v2ry-sub-title", "Royal duty actions"));
    const tiles = el("div", "v2ry-tiles");
    tiles.id = "v2ry-duty-tiles";
    const dSpecs = actions().filter(
      (a) => a && (a.id === "royal_duty" || a.id === "royal_rest"));
    for (const a of dSpecs) tiles.appendChild(specTile(a, "duty"));
    if (!dSpecs.length) {
      const st = (hooks && hooks.getState && hooks.getState()) || {};
      tiles.appendChild(el("p", "v2ry-muted", st.pending_decision
        ? "Finish the decision in front of you to see this year's duties."
        : "No royal duties are available right now."));
    }
    card.appendChild(tiles);
    if (pendingConfirm && pendingConfirm.cardKind === "duty") {
      card.appendChild(confirmPanel(pendingConfirm.action));
    }
    return card;
  }

  function financesCard(s, royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-finances";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Allowance and crown estates"));

    const al = royalty.allowance || {};
    const alBox = el("div", "v2ry-block");
    alBox.id = "v2ry-allowance";
    if (Number.isFinite(al.amount)) {
      const formatted = formatMoney(al.amount);
      if (!String(al.line || "").includes(formatted)) {
        alBox.appendChild(el("p", "v2ry-line",
                             "Annual amount: " + formatted));
      }
    }
    for (const v of [al.line, al.last_payment_line, al.next_year_line]) {
      if (str(v)) alBox.appendChild(el("p", "v2ry-note", v));
    }
    card.appendChild(alBox);

    const es = royalty.estates || {};
    const esBox = el("div", "v2ry-block");
    esBox.id = "v2ry-estates";
    if (str(es.service_label)) {
      esBox.appendChild(el("p", "v2ry-note", es.service_label));
    }
    const rowsBox = el("div", "v2ry-tiles");
    rowsBox.id = "v2ry-estate-rows";
    const rows = Array.isArray(es.rows) ? es.rows : [];
    for (const row of rows) {
      if (!row) continue;
      const rEl = el("div", "v2ry-block v2ry-estate-row");
      if (row.asset_id) rEl.dataset.assetId = row.asset_id;
      if (str(row.label)) rEl.appendChild(el("p", "v2ry-es-name", row.label));
      if (str(row.use_line)) rEl.appendChild(el("p", "v2ry-line", row.use_line));
      if (Number.isFinite(row.current_value)) {
        rEl.appendChild(el("p", "v2ry-note",
                           "Current value: " + formatMoney(row.current_value)));
      }
      rowsBox.appendChild(rEl);
    }
    if (!rows.length) {
      rowsBox.appendChild(el("p", "v2ry-muted",
                            "No office-use crown estates are listed right now."));
    }
    esBox.appendChild(rowsBox);
    if (str(es.private_note_line)) {
      esBox.appendChild(el("p", "v2ry-note", es.private_note_line));
    }
    card.appendChild(esBox);

    if (typeof hooks.navigate === "function") {
      const links = el("div", "v2ry-links");
      links.appendChild(linkBtn("Open private Assets",
                                () => hooks.navigate("assets")));
      card.appendChild(links);
    }
    return card;
  }

  function scrutinyCard(s, royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-scrutiny";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Scrutiny and privacy"));
    card.appendChild(el("p", "v2ry-note",
      "Public approval for royal duties is separate from social-media " +
      "followers and fame reputation."));
    const box = el("div", "v2ry-block");
    box.id = "v2ry-scrutiny-lines";
    const lines = (royalty.scrutiny_summary &&
                   Array.isArray(royalty.scrutiny_summary.lines))
      ? royalty.scrutiny_summary.lines.filter((l) => str(l)) : [];
    for (const line of lines) box.appendChild(el("p", "v2ry-line", line));
    if (!lines.length) {
      box.appendChild(el("p", "v2ry-muted",
                        "No royal scrutiny notes are recorded right now."));
    }
    card.appendChild(box);
    if (typeof hooks.openFame === "function" && s.fame) {
      const links = el("div", "v2ry-links");
      links.appendChild(linkBtn("Open Fame", () => hooks.openFame()));
      card.appendChild(links);
    }
    return card;
  }

  function confirmPanel(action) {
    const panel = el("div", "v2ry-confirm");
    panel.tabIndex = -1;
    panel.setAttribute("role", "group");
    if (action.label) panel.setAttribute("aria-label", action.label);
    panel.appendChild(el("div", "v2ry-confirm-title",
                         action.label || action.id));
    if (action.description) {
      panel.appendChild(el("p", "v2ry-note", action.description));
    }
    const costs = Array.isArray(action.knownCosts) ? action.knownCosts : [];
    if (costs.length) {
      for (const c of costs) {
        if (!c) continue;
        const label = c.label || (Number.isFinite(c.amount)
          ? formatMoney(c.amount) : "");
        if (label) panel.appendChild(el("div", "v2ry-cost-line", label));
      }
    } else {
      panel.appendChild(el("div", "v2ry-cost-line", "No monetary cost."));
    }
    for (const lim of action.limits || []) {
      if (lim) panel.appendChild(el("div", "v2ry-note", String(lim)));
    }

    for (const inp of action.inputs || []) {
      if (!inp || !inp.id) continue;
      const wrap = el("label", "v2ry-field");
      wrap.appendChild(el("span", "", inp.label || inp.id));
      let field;
      if (inp.type === "choice" && inp.choices && inp.choices.length) {
        field = el("select", "v2ry-field-input");
        for (const ch of inp.choices) {
          const opt = el("option", "",
                         (ch && ch.label) || String(ch));
          opt.value = ch && ch.id !== undefined
            ? String(ch.id) : String(ch);
          field.appendChild(opt);
        }
      } else {
        field = el("input", "v2ry-field-input");
        field.type = inp.type === "number" ? "number" : "text";
      }
      field.dataset.inputId = inp.id;
      field.value = confirmValues[inp.id];
      field.addEventListener("input", () => {
        confirmValues[inp.id] = inp.type === "number"
          ? Number(field.value) : field.value;
      });
      field.addEventListener("change", () => {
        confirmValues[inp.id] = field.value;
      });
      wrap.appendChild(field);
      panel.appendChild(wrap);
    }

    if (action.id === "royal_abdicate") {
      panel.appendChild(el("p", "v2ry-note",
        "Abdication is permanent for you: you give up your own place in " +
        "the line of succession and your birthright. Your children's " +
        "birthrights are not removed. The crown advances once by the " +
        "current succession rules."));
    }
    if (confirmError) {
      const errBox = el("div", "v2ry-error", confirmError);
      errBox.setAttribute("role", "alert");
      panel.appendChild(errBox);
    }

    const row = el("div", "v2ry-confirm-btns");
    const cancel = el("button", "v2ry-cancel", "Cancel");
    cancel.type = "button";
    cancel.disabled = busy;
    cancel.addEventListener("click", cancelConfirm);
    const ok = el("button", "v2ry-confirm-go", "Confirm");
    ok.type = "button";
    ok.disabled = busy;
    ok.addEventListener("click", confirmDispatch);
    row.appendChild(cancel);
    row.appendChild(ok);
    panel.appendChild(row);
    return panel;
  }

  function regencyCard(s, royalty) {
    const reg = royalty.regency || null;
    if (!reg || reg.active !== true) return null;
    const card = el("section", "v2ry-card");
    card.id = "v2ry-regency";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Regency (minor sovereign)"));
    const lines = stringLines(reg);
    for (const l of lines) card.appendChild(el("p", "v2ry-line", l));
    if (!lines.length) {
      card.appendChild(el("p", "v2ry-muted",
                          "The crown is held under a supervised regency."));
    }
    // Read-only explanatory chrome from kickoff ruling 7 (no regent manager UI).
    card.appendChild(el("p", "v2ry-note",
      "Regency is a state of the office, not another playable person. " +
      "Supervised youth duties stay optional and adult contracts, estate " +
      "sales and irreversible exits stay closed until age 18."));
    // Render C's advertised abdicate specs right here as disabled controls
    // with their verbatim reasons (and skip them on exit card so never twice).
    const abdSpecs = actions().filter((a) => a && a.id === "royal_abdicate");
    if (abdSpecs.length) {
      const box = el("div", "v2ry-tiles");
      box.id = "v2ry-regency-controls";
      for (const a of abdSpecs) box.appendChild(specTile(a, "regency"));
      card.appendChild(box);
    }
    if (pendingConfirm && pendingConfirm.cardKind === "regency") {
      card.appendChild(confirmPanel(pendingConfirm.action));
    }
    return card;
  }

  function exitCard(s, royalty) {
    const card = el("section", "v2ry-card");
    card.id = "v2ry-exit";
    card.dataset.ryCard = "1";
    card.tabIndex = -1;
    card.appendChild(el("h2", "v2ry-card-title", "Office, exile and return"));

    const ex = royalty.exit_status || null;
    const stBox = el("div", "v2ry-block");
    stBox.id = "v2ry-exit-status";
    if (ex) {
      if (str(ex.state_label)) stBox.appendChild(el("p", "v2ry-es-basis", ex.state_label));
      if (str(ex.line)) stBox.appendChild(el("p", "v2ry-line", ex.line));
      if (str(ex.housing_line)) stBox.appendChild(el("p", "v2ry-note", ex.housing_line));
    }
    if (!stBox.children.length) {
      stBox.appendChild(el("p", "v2ry-muted", "No exit or exile status is projected."));
    }
    // Pure read-only status: NEVER an exile action button (Claude ruling 7).
    card.appendChild(stBox);

    const regActive = !!(royalty.regency && royalty.regency.active === true);
    const abdBox = el("div", "v2ry-tiles");
    abdBox.id = "v2ry-abdicate-tiles";
    const abdSpecs = regActive ? [] :
      actions().filter((a) => a && a.id === "royal_abdicate");
    for (const a of abdSpecs) abdBox.appendChild(specTile(a, "exit"));
    if (abdBox.children.length) card.appendChild(abdBox);

    const retBox = el("div", "v2ry-block");
    retBox.id = "v2ry-return-block";
    const retSpecs = actions().filter((a) => a && a.id === "royal_request_return");
    if (ex && str(ex.return_line) &&
        !retSpecs.some((a) => a.reason === ex.return_line)) {
      retBox.appendChild(el("p", "v2ry-note", ex.return_line));
    }
    const retTiles = el("div", "v2ry-tiles");
    retTiles.id = "v2ry-return-tiles";
    for (const a of retSpecs) retTiles.appendChild(specTile(a, "exit"));
    retBox.appendChild(retTiles);
    if ((ex && str(ex.return_line)) || retSpecs.length) card.appendChild(retBox);

    if (pendingConfirm && pendingConfirm.cardKind === "exit") {
      card.appendChild(confirmPanel(pendingConfirm.action));
    }
    return card;
  }

  render();

  return {
    update() {
      const st = state();
      if (st.pending && pendingConfirm) {
        pendingConfirm = null;
        confirmValues = {};
        confirmError = "";
      }
      render();
    },
    unmount() {
      pendingConfirm = null;
      confirmValues = {};
      confirmError = "";
      busy = false;
      for (const n of [...root.children]) n.remove();
    },
  };
}

/* Ordinary-life encounter tile mount (FROZEN B pinned reconciliation):
 * renders C's royal_household_visit specs via M5 confirm and self-hides
 * to an empty hidden host when no specs are advertised or the player is
 * already a royal member. */
export function mountRoyaltyVisit(root, hooks) {
  if (!root) throw new TypeError("mountRoyaltyVisit(root, hooks)");
  root.classList.add("v2ry-visit-host");

  let pending = null;
  let busy = false;
  let errorText = "";

  function visitSpecs() {
    const list = (hooks.getState() || {}).actions;
    if (!Array.isArray(list)) return [];
    return list.filter((a) => a && a.id === "royal_household_visit");
  }

  function dispatch() {
    if (busy || !pending) return;
    busy = true;
    errorText = "";
    render();
    const a = pending;
    hooks.sendAction(a.id, Object.assign({}, a.assetPayload || {}),
                     a.targetId)
      .then(() => {
        busy = false;
        pending = null;
        render();
      })
      .catch((err) => {
        busy = false;
        errorText = (err && err.message) || String(err);
        render();
      });
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const st = (typeof hooks.getState === "function" && hooks.getState()) || {};
    const specs = st.royalty ? [] : visitSpecs();
    if (!specs.length) {
      pending = null;
      root.hidden = true;
      return;
    }
    root.hidden = false;
    const card = el("section", "v2ry-card");
    card.id = "v2ry-visit-card";
    card.appendChild(el("h2", "v2ry-card-title", "Royal household visits"));
    const tiles = el("div", "v2ry-tiles");
    for (const a of specs) {
      const t = el("button", "v2ry-tile");
      t.type = "button";
      t.dataset.actionId = a.id;
      if (a.assetPayload && a.assetPayload.kingdom_id) {
        t.dataset.kingdomId = a.assetPayload.kingdom_id;
      }
      if (a.label) t.setAttribute("aria-label", a.label);
      t.appendChild(el("span", "v2ry-tile-label", a.label || a.id));
      if (pending === a) t.classList.add("v2ry-tile-on");
      if (!a.enabled) {
        t.disabled = true;
        t.setAttribute("aria-disabled", "true");
        if (a.reason) t.appendChild(el("span", "v2ry-reason", a.reason));
      } else {
        t.addEventListener("click", () => {
          if (busy) return;
          pending = a;
          errorText = "";
          render();
        });
      }
      tiles.appendChild(t);
    }
    card.appendChild(tiles);
    if (pending) {
      const p = el("div", "v2ry-confirm");
      p.tabIndex = -1;
      p.appendChild(el("div", "v2ry-confirm-title", pending.label || pending.id));
      if (pending.description) {
        p.appendChild(el("p", "v2ry-note", pending.description));
      }
      if (errorText) {
        const e = el("div", "v2ry-error", errorText);
        e.setAttribute("role", "alert");
        p.appendChild(e);
      }
      const row = el("div", "v2ry-confirm-btns");
      const cancel = el("button", "v2ry-cancel", "Cancel");
      cancel.type = "button";
      cancel.disabled = busy;
      cancel.addEventListener("click", () => {
        if (busy) return;
        pending = null;
        errorText = "";
        render();
      });
      const ok = el("button", "v2ry-confirm-go", "Confirm");
      ok.type = "button";
      ok.disabled = busy;
      ok.addEventListener("click", dispatch);
      row.appendChild(cancel);
      row.appendChild(ok);
      p.appendChild(row);
      card.appendChild(p);
    }
    root.appendChild(card);
  }

  render();

  return {
    update() { render(); },
    unmount() {
      pending = null;
      errorText = "";
      busy = false;
      for (const n of [...root.children]) n.remove();
      root.hidden = true;
    },
  };
}
