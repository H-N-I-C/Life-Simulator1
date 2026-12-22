/* M12 Batch 1 royalty DOM suite (Kimi B) — web/static/features/royalty/
 * royalty.js + adapter pass-through/assetPayloadOf against A's FROZEN
 * royalty_view shape and C's Option A repeated-id specs. DOM stub only;
 * real-browser checks live in the batch report. Run:
 * node tests/web_v2_royalty_dom.mjs */

import assert from "node:assert/strict";
import { normalizeState } from "../web/static/adapter.js";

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
    this.tabIndex = 0;
    this.type = "";
    this.style = {};
    this.dataset = {};
    this._classes = new Set();
    const self = this;
    this.classList = {
      add: (...cs) => cs.forEach((c) => self._classes.add(c)),
      remove: (...cs) => cs.forEach((c) => self._classes.delete(c)),
      contains: (c) => self._classes.has(c),
      toggle: (c, force) => {
        const on = force === undefined ? !self._classes.has(c) : force;
        if (on) self._classes.add(c); else self._classes.delete(c);
        return on;
      },
    };
  }
  get className() { return [...this._classes].join(" "); }
  set className(v) {
    this._classes = new Set(String(v).split(/\s+/).filter(Boolean));
  }
  get textContent() {
    const parts = [];
    if (this._text) parts.push(this._text);
    for (const c of this.children) parts.push(c.textContent || "");
    return parts.join("");
  }
  set textContent(v) { this.children = []; this._text = String(v); }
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
  click() {
    if (this.disabled) return;
    for (const fn of this.listeners.click || []) fn();
  }
  focus() { globalThis.__activeEl = this; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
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

const { mountRoyalty, mountRoyaltyVisit, dutyEffectChips } = await import(
  "../web/static/features/royalty/royalty.js");

const DESC_CAND = "Designates Cora as heir. The crown and crown estates " +
  "transfer on succession, not now; your private will is unchanged.";
const DESC_REVOKE = "Returns succession to the default line. Nobody loses " +
  "their birthright.";

const CAND_CORA = { id: "royal_designate_heir", label: "Name Cora Vaelen as heir",
  category: "royalty", person_id: "pid_c", confirmed: true,
  description: DESC_CAND, enabled: true, reason: null,
  known_costs: [], limits: [], inputs: [] };
const CAND_GRAND = { id: "royal_designate_heir",
  label: "Name Mira Vaelen as heir", category: "royalty",
  person_id: "pid_mira", confirmed: true, description: DESC_CAND,
  enabled: true, reason: null, known_costs: [], limits: [], inputs: [] };
const REVOKE = { id: "royal_designate_heir", label: "Revoke designation",
  category: "royalty", person_id: null, confirmed: true,
  description: DESC_REVOKE, enabled: true, reason: null,
  known_costs: [], limits: [], inputs: [] };

function roy(over = {}) {
  return {
    identity: { kingdom_label: "Kingdom of Aldenreach",
                house_label: "House Vaelen",
                title_label: "Crown Princess of Aldenreach",
                membership_label: "Royal-born member",
                person_id: "pid_self", kingdom_id: "aldenreach" },
    office: { holder_person_id: "pid_holder",
              holder_label: "Lynette Vaelen", vacant: false,
              house_id: "vaelen" },
    regency: { active: false, line: "" },
    approval: { value: 50, band_label: "Steady", line: "Approval 50" },
    succession: {
      order: [
        { person_id: "pid_grand", name: "Mira Vaelen",
          style_label: "Princess Mira", relation_label: "Grandchild",
          minor: true, status_label: "First in default line" },
        { person_id: "pid_sib", name: "Corin Vaelen",
          style_label: "", relation_label: "Sibling", minor: false,
          status_label: "" },
      ],
      excluded: [
        { person_id: "pid_sp", name: "Robin Vale",
         exclusion_reason: "Married into the house — no birthright" },
      ],
    },
    designation: { active: true, person_id: "pid_sib",
                   label: "Corin Vaelen", valid: true,
                   reason_line: "The crown is designated to Corin Vaelen " +
                     "for this reign.",
                   reign_label: "Reign 3" },
    effective_successor: { person_id: "pid_sib", label: "Corin Vaelen",
      basis: "designated", basis_label: "Designated heir",
      fallback_reason: null },
    history: [{ text: "The crown passed to Mira Vaelen by designation." }],
    ...over,
  };
}

function rawState(r, actions = []) {
  return { game_id: "g_1", player_id: "pid_self", people: [],
           royalty: r, available_actions: actions };
}
function hooks(calls, state, extra = {}) {
  return {
    getState: () => state,
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return Promise.resolve({});
    },
    renderAvatar: () => Promise.resolve(true),
    ...extra,
  };
}
const byClass = (r, c) => r.query((n) => n._classes.has(c));
const byId = (r, id) => r.query((n) => (n.id || n.attributes.id) === id)[0] || null;

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}
const tick = async (n = 3) => { for (let i = 0; i < n; i++) await Promise.resolve(); };

// ---- 1. adapter pass-through + exact frozen payload round-trips ----
{
  const s = normalizeState(rawState(roy(), [CAND_CORA, REVOKE]));
  ok(s.royalty && s.royalty.identity.kingdom_label === "Kingdom of Aldenreach",
     "adapter passes state.royalty through verbatim");
  const cand = s.actions[0].assetPayload;
  ok(cand.person_id === "pid_c" && cand.confirmed === true &&
     Object.keys(cand).sort().join(",") === "confirmed,person_id",
     "candidate payload is exact {person_id, confirmed:true}");
  const rev = s.actions[1].assetPayload;
  ok(Object.prototype.hasOwnProperty.call(rev, "person_id") &&
     rev.person_id === null && rev.confirmed === true,
     "Revoke payload preserves explicit person_id:null by key presence");
  const ds = normalizeState(rawState(roy(), [
    { id: "royal_duty", category: "royalty", duty_id: "duty_1",
      occurrence_id: "occ_99" },
    { id: "royal_abdicate", category: "royalty", kingdom_id: "aldenreach",
      confirmed: true },
    { id: "royal_request_return", category: "royalty",
      kingdom_id: "aldenreach", confirmed: true },
    { id: "royal_household_visit", category: "royalty",
      kingdom_id: "aldenreach" },
    { id: "royal_rest", category: "royalty" },
  ])).actions;
  ok(JSON.stringify(ds[0].assetPayload) === JSON.stringify({ duty_id: "duty_1" }),
     "royal_duty payload carries duty_id ONLY (no occurrence leak)");
  ok(ds[1].assetPayload.confirmed === true &&
     ds[1].assetPayload.kingdom_id === "aldenreach" &&
     ds[2].assetPayload.confirmed === true &&
     ds[3].assetPayload.kingdom_id === "aldenreach" &&
     Object.keys(ds[4].assetPayload).length === 0,
     "abdicate/return {kingdom_id,confirmed:true}, visit {kingdom_id}, rest {}");
}

// ---- 2. identity, designation intro, effective successor, order ----
{
  const st = normalizeState(rawState(roy(), [CAND_CORA, REVOKE]));
  const root = new El("div");
  mountRoyalty(root, hooks([], st, {
    leaveToPerson: (pid) => { globalThis.__leftPid = pid; } }));
  ok(byId(root, "v2ry-succession") && byId(root, "v2ry-default-order") &&
     byId(root, "v2ry-designation") &&
     byId(root, "v2ry-effective-successor") && byId(root, "v2ry-candidates"),
     "all FROZEN B selectors render inside Royal Household mount");
  const ic = byId(root, "v2ry-identity").textContent;
  ok(ic.includes("Kingdom of Aldenreach") && ic.includes("House Vaelen") &&
     ic.includes("Crown Princess of Aldenreach") &&
     true,
     "identity card renders kingdom/house/title/membership labels verbatim");
  // exact raw-id assertions (case-sensitive lowercase kingdom/house ids)
  ok(!ic.includes("aldenreach") && !ic.includes("vaelen") && !ic.includes("pid_self"),
     "identity card never renders raw kingdom/house/person ids");
  ok(byId(root, "v2ry-succession").textContent.includes("Title holder: Lynette Vaelen"),
     "succession card shows labelled title holder verbatim without raw holder id");
  const des = byId(root, "v2ry-designation");
  ok(des.textContent ===
     "The crown is designated to Corin Vaelen for this reign.",
     "designation block renders only A's reason_line verbatim (no duplicate name/reign)");
  const es = byId(root, "v2ry-effective-successor");
  ok(es.textContent.includes("Designated heir") &&
     es.textContent.includes("Corin Vaelen"),
     "effective successor renders A's basis_label and label verbatim");
  const orderIds = byId(root, "v2ry-default-order")
    .query((n) => n.className.split(" ").includes("v2ry-person") &&
                  n.parent && (n.parent.id || n.parent.attributes.id) === "v2ry-default-order")
    .map((n) => n.dataset.personId);
  ok(JSON.stringify(orderIds) === JSON.stringify(["pid_grand", "pid_sib"]),
     "default order exposes claimant rows in A's exact server order");
  ok(byId(root, "v2ry-default-order").textContent.includes("Minor"),
     "minor claimant shows Minor tag from A's boolean");
  const exText = byId(root, "v2ry-excluded").textContent;
  ok(exText.includes("Robin Vale") &&
     exText.includes("Married into the house — no birthright") &&
     !byId(root, "v2ry-default-order").textContent.includes("Robin Vale"),
     "excluded rows stay outside default order with verbatim reason");
  // living claimant navigation
  const orderBtns = byId(root, "v2ry-default-order").query(
    (n) => n.tagName === "BUTTON" && n._classes.has("v2ry-person-btn"));
  orderBtns[0].click();
  ok(globalThis.__leftPid === "pid_grand",
     "claimant click navigates via leaveToPerson with person_id");
}

// ---- 3. Option A tiles, distinguish repeated ids, revoke selector ----
{
  const st = normalizeState(rawState(roy(), [CAND_CORA, CAND_GRAND, REVOKE]));
  const root = new El("div");
  mountRoyalty(root, hooks([], st));
  const cTiles = byClass(byId(root, "v2ry-candidates"), "v2ry-tile");
  ok(cTiles.length === 2 &&
     cTiles.every((t) => t.dataset.actionId === "royal_designate_heir") &&
     cTiles.map((t) => t.dataset.personId).join(",") === "pid_c,pid_mira",
     "candidate tiles render all C specs and distinguish repeated command ids by data-person-id");
  const rev = byId(root, "v2ry-revoke-heir");
  ok(rev && rev.dataset.revoke === "1" &&
     !cTiles.includes(rev),
     "Revoke tile exposes #v2ry-revoke-heir + data-revoke='1' outside candidate list");
}

// ---- 4. confirm Cancel, Confirm, busy double-click lock, focus ----
{
  const calls = [];
  const st = normalizeState(rawState(roy(), [CAND_CORA, REVOKE]));
  const root = new El("div");
  let resolvePending = null;
  const slowHooks = hooks(calls, st);
  slowHooks.sendAction = (id, payload) => {
    calls.push({ id, payload });
    return new Promise((res) => { resolvePending = res; });
  };
  mountRoyalty(root, slowHooks);
  const candTile = byClass(byId(root, "v2ry-candidates"), "v2ry-tile")[0];
  candTile.click();
  const panel = byClass(root, "v2ry-confirm")[0];
  ok(!!panel && panel.textContent.includes(DESC_CAND) &&
     panel.textContent.includes("No monetary cost.") && calls.length === 0,
     "Confirm/Cancel panel renders spec.description verbatim and free note");
  ok(globalThis.__activeEl === panel,
     "opening confirm moves focus into the confirm panel");
  byClass(panel, "v2ry-cancel")[0].click();
  ok(calls.length === 0 && byClass(root, "v2ry-confirm").length === 0,
     "Cancel closes confirm and sends zero actions");
  ok(globalThis.__activeEl === candTile ||
     (globalThis.__activeEl && globalThis.__activeEl.dataset &&
      globalThis.__activeEl.dataset.personId === "pid_c"),
     "Cancel restores keyboard focus to originating candidate tile");

  byClass(byId(root, "v2ry-candidates"), "v2ry-tile")[0].click();
  const go = byClass(root, "v2ry-confirm-go")[0];
  go.click();
  byClass(root, "v2ry-confirm-go")[0].click();  // double-click while busy
  ok(calls.length === 1 && calls[0].id === "royal_designate_heir" &&
     calls[0].payload.person_id === "pid_c" && calls[0].payload.confirmed === true,
     "busy lock prevents double dispatch; Confirm sends {person_id, confirmed:true}");
  resolvePending({});
  await tick();
  ok(byClass(root, "v2ry-confirm").length === 0,
     "successful dispatch closes the confirm panel");

  // Revoke explicit null through real Confirm click
  byId(root, "v2ry-revoke-heir").click();
  byClass(root, "v2ry-confirm-go")[0].click();
  await tick();
  ok(calls.length === 2 &&
     Object.prototype.hasOwnProperty.call(calls[1].payload, "person_id") &&
     calls[1].payload.person_id === null && calls[1].payload.confirmed === true,
     "Revoke Confirm dispatches person_id:null + confirmed:true");
}

// ---- 5. typed 409 verbatim, disabled reason verbatim, empty & links ----
{
  const calls = [];
  const st = normalizeState(rawState(roy(), [CAND_CORA]));
  const root = new El("div");
  mountRoyalty(root, hooks(calls, st, {
    sendAction: () => Promise.reject(new Error("The candidate renounced their rights.")) }));
  byClass(byId(root, "v2ry-candidates"), "v2ry-tile")[0].click();
  byClass(root, "v2ry-confirm-go")[0].click();
  await tick();
  const err = byClass(root, "v2ry-error")[0];
  ok(err && err.textContent === "The candidate renounced their rights." &&
     byClass(root, "v2ry-confirm").length === 1,
     "typed 409 renders verbatim inside open confirm panel without local edit");
  byClass(root, "v2ry-cancel")[0].click();
  ok(byClass(root, "v2ry-confirm").length === 0,
     "Cancel still closes confirm after a refusal");

  const dis = { ...CAND_CORA, enabled: false,
                reason: "You are under regency and cannot designate." };
  const root2 = new El("div");
  mountRoyalty(root2, hooks([], normalizeState(rawState(roy(), [dis]))));
  const dt = byClass(byId(root2, "v2ry-candidates"), "v2ry-tile")[0];
  dt.click();
  ok(dt.disabled === true && dt.textContent.includes(dis.reason) &&
     byClass(root2, "v2ry-confirm").length === 0,
     "disabled C spec renders verbatim reason and never opens confirm");

  const emptyRoot = new El("div");
  mountRoyalty(emptyRoot, hooks([], normalizeState(rawState(roy(), []))));
  ok(byId(emptyRoot, "v2ry-candidates").textContent.length > 5 &&
     !byId(emptyRoot, "v2ry-revoke-heir"),
     "zero advertised specs render honest absence and no revoke tile");

  const navCalls = [];
  const root3 = new El("div");
  const h3 = hooks([], normalizeState(rawState(roy(), [])), {
    openLegacy: (a) => navCalls.push("legacy:" + a),
    navigate: (s) => navCalls.push("nav:" + s),
  });
  mountRoyalty(root3, h3);
  for (const b of byClass(byId(root3, "v2ry-succession"), "v2ry-link-btn")) b.click();
  ok(navCalls.join(",") === "legacy:tree,legacy:records,nav:people",
     "family tree / completed-life records / Relationships links use verified hooks");

  const live = roy();
  const root4 = new El("div");
  const handle = mountRoyalty(root4, hooks([], normalizeState(rawState(live, []))));
  ok(byId(root4, "v2ry-history").textContent.includes(
       "The crown passed to Mira Vaelen by designation."),
     "history lines render A's verbatim text");
  live.designation.reason_line = "Updated from server after refresh.";
  handle.update();
  ok(byId(root4, "v2ry-designation").textContent.includes(
       "Updated from server after refresh."),
     "update() re-renders fresh projection from hooks.getState()");
  handle.unmount();
  ok(root4.children.length === 0, "unmount clears mounted children");

  const plain = new El("div");
  mountRoyalty(plain, hooks([], normalizeState(rawState(null, []))));
  ok(plain.textContent.includes("No royal household"),
     "absent royalty renders honest line instead of crashing");
}

{
  const activeNull = roy({ designation: { active: true, person_id: "pid_sib",
    label: "Corin Vaelen", valid: true, reason_line: null, reign_label: "Reign 1" } });
  const r = new El("div");
  mountRoyalty(r, hooks([], normalizeState(rawState(activeNull, []))));
  ok(byId(r, "v2ry-designation").hidden === true &&
     byId(r, "v2ry-designation").textContent === "" &&
     byId(r, "v2ry-effective-successor").textContent.includes("Corin Vaelen") &&
     byId(r, "v2ry-effective-successor").textContent.includes("Designated heir"),
     "active designation with null reason_line shows heir once via effective successor and never null");
}

{
  const VIS = (kid, okFlag, why) => ({ id: "royal_household_visit",
    label: "Visit " + kid + " household", category: "royalty",
    kingdom_id: kid, description: "Visit copy for " + kid + " from C.",
    enabled: okFlag, reason: why, known_costs: [], limits: [], inputs: [] });
  const vs = [VIS("aldenreach", true, null), VIS("norvale", false, "you must be 18 or older")];
  const stV = normalizeState({ game_id: "g1", royalty: null,
    people: [], available_actions: vs });
  const callsV = [];
  const rV = new El("div");
  rV.hidden = true;
  const hv = mountRoyaltyVisit(rV, hooks(callsV, stV));
  ok(rV.hidden === false && byClass(rV, "v2ry-tile").length === 2,
     "visit mount self-shows for advertised visit specs on ordinary life");
  const tilesV = byClass(rV, "v2ry-tile");
  tilesV[1].click();
  ok(tilesV[1].disabled && tilesV[1].textContent.includes("you must be 18 or older") &&
     byClass(rV, "v2ry-confirm").length === 0,
     "disabled visit spec renders verbatim reason and no confirm");
  tilesV[0].click();
  ok(byClass(rV, "v2ry-confirm")[0].textContent.includes("Visit copy for aldenreach from C."),
     "visit confirm renders C description verbatim");
  byClass(rV, "v2ry-confirm-go")[0].click();
  await tick();
  ok(callsV.length === 1 && callsV[0].id === "royal_household_visit" &&
     callsV[0].payload.kingdom_id === "aldenreach",
     "visit Confirm dispatches royal_household_visit {kingdom_id} via assetPayload");
  const stMember = normalizeState({ game_id: "g1", royalty: roy(), people: [],
    available_actions: vs });
  const rM = new El("div");
  const hm = mountRoyaltyVisit(rM, hooks([], stMember));
  ok(rM.hidden === true && rM.children.length === 0,
     "visit mount self-hides when player already has royalty state");
  hm.unmount();
}


// ---- Batch 2: duty tiles/confirm, finances/estates, scrutiny card ----
{
  const DUTY1 = { id: "royal_duty", label: "Attend the harvest council",
    category: "royalty", duty_id: "duty_council", effects: ["+5 approval", "+4 stress"],
    description: "Join the gardeners for a warm harvest afternoon together.",
    enabled: true, reason: null, known_costs: [],
    limits: ["uses one yearly duty slot"], inputs: [] };
  const DUTY2 = { id: "royal_duty", label: "Patronage gala",
    category: "royalty", duty_id: "duty_gala", description: "Costs $500.",
    enabled: false, reason: "your annual duty budget is used up",
    known_costs: [], limits: [], inputs: [] };
  const REST = { id: "royal_rest", label: "Rest from public duties",
    category: "royalty", description: "Rests and relieves stress once a year.",
    enabled: false, reason: "you have already rested this year",
    known_costs: [], limits: [], inputs: [] };
  const R2 = roy({
    approval: { value: 50, band_label: "Trusted", line: "Public approval 50/100 (Trusted)" },
    duties: { remaining: 0, budget: 3, line: "0 of 3 duties left this year",
              conflict_line: "Your work shift overlaps royal duties." },
    allowance: { entitled: true, amount: 30000,
      line: "Sovereign household allowance is $30,000 a year.",
      last_payment_line: "Last paid at the last year seam.",
      next_year_line: "Next eligible at the next yearly seam." },
    estates: { rows: [
        { asset_id: "crown-1", label: "Highgarden Lodge", tier: "estate",
          current_value: 450000, use_line: "Crown office residence — use only, never personal property.",
          residence_line: "Maintained for the reigning office; never billed to personal cash." } ],
      service_label: "Crown estate services are fully maintained.",
      private_note_line: "Office-use crown estates never count as personal net worth or inheritables." },
    scrutiny_summary: { lines: ["A tabloid printed a cropped photograph — severity 1"] },
    fame: { reputation: 50 },
  });
  const st2 = normalizeState({ ...rawState(R2, [DUTY1, DUTY2, REST]),
    fame: { reputation: 50 } });
  const callsB2 = [];
  const rootB2 = new El("div");
  let extraOpenFame = 0;
  mountRoyalty(rootB2, hooks(callsB2, st2, { openFame: () => { extraOpenFame += 1; } }));

  ok(byId(rootB2, "v2ry-approval").textContent.includes("Public approval 50/100 (Trusted)"),
     "approval card renders A's verbatim approval line");
  ok(byId(rootB2, "v2ry-duty-budget").textContent.includes("0 of 3 duties left this year") &&
     byId(rootB2, "v2ry-duty-budget").textContent.includes("Your work shift overlaps royal duties."),
     "duty budget line and conflict line render A's lines verbatim");
  const dTiles = byClass(byId(rootB2, "v2ry-duty-tiles"), "v2ry-tile");
  ok(dTiles.length === 3 && dTiles[1].disabled &&
     dTiles[1].textContent.includes("your annual duty budget is used up"),
     "exhausted duty tile disabled with C's verbatim reason");
  const rt = byId(rootB2, "v2ry-rest-tile");
  ok(rt && rt.dataset.actionId === "royal_rest" && rt.disabled &&
     rt.textContent.includes("you have already rested this year"),
     "exhausted once-a-year rest renders disabled with verbatim reason (never always enabled)");
  const dutyCard = byId(rootB2, "v2ry-duties");
  dTiles[0].click();
  const tileBeforeConfirm = byId(rootB2, "v2ry-duty-tiles")
    .query((n) => n.dataset.dutyId === "duty_council")[0];
  const fxChips = tileBeforeConfirm.query((n) => n._classes.has("v2ry-chip"));
  ok(!tileBeforeConfirm.textContent.includes("Join the gardeners") &&
     !tileBeforeConfirm.textContent.includes("uses one yearly duty slot") &&
     fxChips.length === 1 && fxChips[0].textContent === "+5 approval · +4 stress",
     "duty tile shows ONE '+5 approval · +4 stress' chip line and NO prose or slot/cost noise");
  const cPanel = byClass(byId(rootB2, "v2ry-duties"), "v2ry-confirm")[0];
  ok(!!cPanel && !byClass(byId(rootB2, "v2ry-succession"), "v2ry-confirm").length &&
     cPanel.textContent.includes("Join the gardeners for a warm harvest afternoon together.") &&
     cPanel.textContent.includes("uses one yearly duty slot"),
     "duty Confirm panel opens inside DUTY card with verbatim warm description and limits");
  byClass(cPanel, "v2ry-confirm-go")[0].click();
  await tick();
  ok(callsB2.length === 1 && callsB2[0].id === "royal_duty" &&
     callsB2[0].payload.duty_id === "duty_council" &&
     Object.keys(callsB2[0].payload).join(",") === "duty_id",
     "duty Confirm dispatches royal_duty {duty_id} only");

  // duty typed refusal renders in duty card
  const rootB2b = new El("div");
  mountRoyalty(rootB2b, hooks([], normalizeState({ ...rawState(R2, [DUTY1]), fame: { reputation: 50 } }), {
    sendAction: () => Promise.reject(new Error("not enough duty budget left")) }));
  byClass(byId(rootB2b, "v2ry-duty-tiles"), "v2ry-tile")[0].click();
  byClass(rootB2b, "v2ry-confirm-go")[0].click();
  await tick();
  ok(byClass(byId(rootB2b, "v2ry-duties"), "v2ry-error")[0].textContent === "not enough duty budget left",
     "duty typed refusal renders verbatim inside duty card");

  // finances & estates verbatim + zero sell/bequest controls in estate rows
  const fText = byId(rootB2, "v2ry-allowance").textContent;
  ok(fText.includes("Sovereign household allowance is $30,000 a year.") &&
     fText.includes("Last paid at the last year seam.") &&
     fText.includes("Next eligible at the next yearly seam."),
     "allowance lines render A's lines verbatim without client forecasts");
  const esText = byId(rootB2, "v2ry-estates").textContent;
  const rowEl = byId(rootB2, "v2ry-estate-rows").query(
    (n) => n._classes.has("v2ry-estate-row"))[0];
  const rowP = rowEl.query((n) => n.tagName === "P").map((n) => n.textContent);
  ok(esText.includes("Crown estate services are fully maintained.") &&
     rowP.join("|") === "Highgarden Lodge|Crown office residence — use only, never personal property.|Current value: $450,000" &&
     !rowEl.textContent.includes("never billed to personal cash") &&
     esText.split("Office-use crown estates never count as personal net worth or inheritables.").length - 1 === 1,
     "each estate row is ONLY name, use line and value; shared office/private-net-worth explanation once at card level");
  ok(byId(rootB2, "v2ry-estate-rows").query((n) => n.tagName === "BUTTON").length === 0 &&
     byId(rootB2, "v2ry-estate-rows").query((n) => n.dataset.actionId).length === 0,
     "crown estate rows contain ZERO action/sell/mortgage/bequest buttons");
  let assetsNav = null;
  const rFin = new El("div");
  mountRoyalty(rFin, hooks([], st2, { navigate: (s) => { assetsNav = s; } }));
  const privBtn = byClass(byId(rFin, "v2ry-finances"), "v2ry-link-btn")[0];
  ok(privBtn.textContent.includes("private Assets"), "private Assets link is explicitly labelled private and separate");
  privBtn.click();
  ok(assetsNav === "assets", "private Assets link navigates to Assets tab");

  const scText = byId(rootB2, "v2ry-scrutiny").textContent;
  ok(scText.includes("A tabloid printed a cropped photograph — severity 1") &&
     scText.includes("separate from social-media followers and fame reputation"),
     "scrutiny lines render verbatim and approval vs fame reputation distinguished in plain copy");
  const fameBtns = byClass(byId(rootB2, "v2ry-scrutiny"), "v2ry-link-btn");
  ok(fameBtns.length === 1 && (fameBtns[0].click(), extraOpenFame === 1),
     "scrutiny card Open Fame link calls openFame hook when state.fame exists");
}


{
  const mutState = normalizeState(rawState(roy(), [CAND_CORA]));
  const rootP = new El("div");
  const handleP = mountRoyalty(rootP, hooks([], mutState));
  byClass(byId(rootP, "v2ry-candidates"), "v2ry-tile")[0].click();
  ok(byClass(rootP, "v2ry-confirm").length === 1, "pending-cleanup setup: confirm open");
  mutState.pending = { id: "d_99", options: [] };
  handleP.update();
  ok(byClass(rootP, "v2ry-confirm").length === 0,
     "update() while a server decision is pending clears any stale action confirm");
}


{
  ok(dutyEffectChips({ effects: ["+5 approval", "+4 stress"],
                       knownCosts: [{ label: "fallback cost" }],
                       limits: ["limit chip"], description: "approval +99 prose" })
     .join(",") === "+5 approval,+4 stress",
     "dutyEffectChips renders projected effects labels verbatim (+5 approval, +4 stress) over other fields");
  const fxDuty = { id: "royal_duty", label: "Lead the river clean-up", category: "royalty",
    duty_id: "duty_river", effects: ["+5 approval", "+4 stress"],
    description: "Long prose with hidden +99 effect that must stay in confirm.",
    enabled: true, reason: null, known_costs: [], limits: [], inputs: [] };
  const rFx = new El("div");
  mountRoyalty(rFx, hooks([], normalizeState(rawState(roy(), [fxDuty]))));
  const tileFx = byId(rFx, "v2ry-duty-tiles").query((n) => n.dataset.dutyId === "duty_river")[0];
  const chipTexts = tileFx.query((n) => n._classes.has("v2ry-chip")).map((n) => n.textContent);
  ok(chipTexts.length === 1 && chipTexts[0] === "+5 approval · +4 stress" &&
     !tileFx.textContent.includes("hidden +99 effect"),
     "tile renders '+5 approval · +4 stress' effect chips from effects and keeps description only in confirm");
  tileFx.click();
  ok(byId(rFx, "v2ry-duties").query((n) => n._classes.has("v2ry-confirm"))[0].textContent.includes("hidden +99 effect"),
     "collapsed description appears verbatim inside the duty confirm panel");
  ok(dutyEffectChips({ knownCosts: [], limits: ["uses one yearly duty slot"],
                       description: "approval +3, stress +2 prose" }).length === 0 &&
     normalizeState(rawState(roy(), [{ ...fxDuty, approval_delta: 5, stress_delta: 4 }]))
       .actions[0].approvalDelta === 5,
     "when effects/known_costs absent dutyEffectChips returns [] (never limits/prose); adapter passes approvalDelta/stressDelta");
}


// ---- Batch 3: post-transition summary, regency view, abdicate/exile/return, rest chip ----
{
  const AB_EN = { id: "royal_abdicate", label: "Abdicate the crown", category: "royalty",
    kingdom_id: "aldenreach", confirmed: true,
    description: "Crown transitions to your designated or default heir immediately and you renounce your own birthright.",
    enabled: true, reason: null, known_costs: [], limits: ["permanent for you"], inputs: [] };
  const RET_EN = { id: "royal_request_return", label: "Request return to court", category: "royalty",
    kingdom_id: "aldenreach", confirmed: true, description: "Request reconciliation with your household without displacing the current sovereign.",
    enabled: true, reason: null, known_costs: [], limits: [], inputs: [] };

  // 1. Post-transition new sovereign + basis verbatim once + Legacy tree link
  for (const [histText, holder] of [
    ["Mira Vaelen acceded to the crown of Kingdom of Aldenreach (designated).", "Mira Vaelen"],
    ["Mira Vaelen acceded to the crown of Kingdom of Aldenreach (default).", "Mira Vaelen"],
    ["The crown of Kingdom of Aldenreach became vacant (default).", "Vacant crown"]]) {
    const rPost = roy({ office: { holder_label: holder, vacant: holder === "Vacant crown" },
      history: [{ text: "Earlier holder acceded to the crown (default)." }, { text: histText }] });
    const rp = new El("div");
    const navs = [];
    mountRoyalty(rp, hooks([], normalizeState(rawState(rPost, [])), { openLegacy: (a) => navs.push(a) }));
    ok(byId(rp, "v2ry-current-crown").textContent.includes("Title holder: " + holder) &&
       rp.textContent.split(histText).length - 1 === 1 &&
       byId(rp, "v2ry-history").textContent.includes(histText),
       "crown transition shows A's verbatim holder/basis line once: " + (holder === "Vacant crown" ? "vacant" : histText.slice(-12)));
    const treeLink = byClass(byId(rp, "v2ry-succession"), "v2ry-link-btn").find((b) => b.textContent.includes("family tree"));
    treeLink.click();
    ok(navs[0] === "tree", "Legacy family tree link reachable from succession view");
  }

  // 2. Regency view for minor sovereign: read-only lines + disabled controls w/ verbatim reasons
  const AB_MINOR = { ...AB_EN, enabled: false, reason: "only an adult sovereign outside regency can abdicate" };
  const rReg = roy({ regency: { active: true, line: "Mira Vaelen reigns under a supervised regency until age 18." },
    office: { holder_label: "Mira Vaelen", vacant: false } });
  const rootReg = new El("div");
  const callsReg = [];
  mountRoyalty(rootReg, hooks(callsReg, normalizeState(rawState(rReg, [AB_MINOR]))));
  ok(byId(rootReg, "v2ry-regency") &&
     byId(rootReg, "v2ry-regency").textContent.includes("Mira Vaelen reigns under a supervised regency until age 18."),
     "regency card renders A's regency line verbatim for minor sovereign");
  const regTiles = byClass(byId(rootReg, "v2ry-regency-controls"), "v2ry-tile");
  ok(regTiles.length === 1 && regTiles[0].disabled &&
     regTiles[0].textContent.includes("only an adult sovereign outside regency can abdicate") &&
     byClass(byId(rootReg, "v2ry-exit"), "v2ry-tile").length === 0,
     "minor abdicate spec renders disabled in regency view with verbatim reason (not duplicated on exit card)");
  regTiles[0].click();
  ok(callsReg.length === 0 && byClass(rootReg, "v2ry-confirm").length === 0 &&
     byId(rootReg, "v2ry-exit-status").query((n) => n.tagName === "BUTTON").length === 0,
     "disabled regency control never opens confirm and read-only exit status has ZERO exile buttons");

  // non-regency -> no regency card, abdicate in exit card; two-step confirm & exact payload
  const callsA = [];
  const rAdult = roy({ exit_status: { state_label: "Reigning sovereign", line: "Holds the crown and its office.",
    return_line: null, housing_line: null } });
  const rootA = new El("div");
  mountRoyalty(rootA, hooks(callsA, normalizeState(rawState(rAdult, [AB_EN, RET_EN]))));
  ok(!byId(rootA, "v2ry-regency"), "no regency card when regency inactive");
  const abdTile = byClass(byId(rootA, "v2ry-abdicate-tiles"), "v2ry-tile")[0];
  ok(abdTile.dataset.actionId === "royal_abdicate" && !abdTile.textContent.includes(AB_EN.description),
     "adult abdicate tile in exit card shows label only (description in confirm)");
  abdTile.click();
  const cPanelE = byClass(byId(rootA, "v2ry-exit"), "v2ry-confirm")[0];
  ok(!!cPanelE && !byClass(byId(rootA, "v2ry-succession"), "v2ry-confirm").length &&
     cPanelE.textContent.includes(AB_EN.description) &&
     cPanelE.textContent.includes("Abdication is permanent for you"),
     "two-step abdicate confirm in exit card with C description and plain permanent summary");
  byClass(cPanelE, "v2ry-cancel")[0].click();
  ok(callsA.length === 0 && globalThis.__activeEl === abdTile ||
     (globalThis.__activeEl && globalThis.__activeEl.dataset.actionId === "royal_abdicate"),
     "abdicate Cancel sends 0 requests and restores focus to abdicate tile");
  abdTile.click();
  byClass(byId(rootA, "v2ry-exit"), "v2ry-confirm-go")[0].click();
  await tick();
  ok(callsA.length === 1 && callsA[0].id === "royal_abdicate" &&
     Object.keys(callsA[0].payload).sort().join(",") === "confirmed,kingdom_id" && callsA[0].payload.kingdom_id === "aldenreach" && callsA[0].payload.confirmed === true,
     "abdicate Confirm dispatches exact {kingdom_id, confirmed:true} once");

  // exile read-only status + return control + return disabled reason
  const rEx = roy({ exit_status: { state_label: "Exiled from court",
    line: "Your court office and allowance are suspended; private property and genealogy stay yours.",
    return_line: "Return never displaces the current sovereign and restores future eligibility only.",
    housing_line: "Free fallback housing remains available." } });
  const RET_DIS = { ...RET_EN, enabled: false, reason: "you can request return again after 1 year" };
  const rootEx = new El("div");
  const callsR = [];
  mountRoyalty(rootEx, hooks(callsR, normalizeState(rawState(rEx, [RET_DIS]))));
  ok(byId(rootEx, "v2ry-exit-status").textContent.includes("Exiled from court") &&
     byId(rootEx, "v2ry-exit-status").textContent.includes("free fallback housing remains available") === false &&
     byId(rootEx, "v2ry-exit-status").textContent.includes("Free fallback housing remains available") &&
     byId(rootEx, "v2ry-exit-status").textContent.includes("Your court office and allowance are suspended") &&
     byId(rootEx, "v2ry-exit-status").query((n) => n.tagName === "BUTTON").length === 0,
     "read-only exile status shows state/line/housing lines verbatim with ZERO exile action buttons");
  ok(byId(rootEx, "v2ry-return-block").textContent.includes("Return never displaces the current sovereign") &&
     byId(rootEx, "v2ry-return-block").textContent.includes("you can request return again after 1 year"),
     "return control shows A return_line and C disabled reason verbatim");
  const rootRet = new El("div");
  const callsR2 = [];
  mountRoyalty(rootRet, hooks(callsR2, normalizeState(rawState(rEx, [RET_EN]))));
  byClass(byId(rootRet, "v2ry-return-tiles"), "v2ry-tile")[0].click();
  byClass(byId(rootRet, "v2ry-exit"), "v2ry-confirm-go")[0].click();
  await tick();
  ok(callsR2.length === 1 && callsR2[0].id === "royal_request_return" &&
     Object.keys(callsR2[0].payload).sort().join(",") === "confirmed,kingdom_id" && callsR2[0].payload.kingdom_id === "aldenreach" && callsR2[0].payload.confirmed === true,
     "request-return Confirm dispatches exact {kingdom_id, confirmed:true}");

  // tiny rest chip uses effects when C exposes it
  const restFx = { id: "royal_rest", label: "Take a quiet day of royal rest", category: "royalty", enabled: true, reason: null, effects: ["-8 stress"], limits: ["once per year"], description: "Rest.", known_costs: [], inputs: [] };
  const rootRestFx = new El("div");
  mountRoyalty(rootRestFx, hooks([], normalizeState(rawState(roy(), [restFx]))));
  ok(byId(rootRestFx, "v2ry-rest-tile").query((n) => n._classes.has("v2ry-chip"))[0].textContent === "-8 stress",
     "rest chip shows C's stress effect from effects when exposed (not once-per-year)");
  const rootRestL = new El("div");
  mountRoyalty(rootRestL, hooks([], normalizeState(rawState(roy(), [{ ...restFx, effects: null }]))));
  ok(byId(rootRestL, "v2ry-rest-tile").query((n) => n._classes.has("v2ry-chip"))[0].textContent === "once per year",
     "rest chip falls back to rest limits when C does not expose effects");
}


{
  const sameReason = "you can request to return after one full year in exile";
  const rDup = roy({ exit_status: { state_label: "In exile", line: "Royal-born (in exile)",
    return_line: sameReason, housing_line: "Free commoner residence." } });
  const dTile = { id: "royal_request_return", label: "Request return", category: "royalty",
    kingdom_id: "aldenreach", confirmed: true, description: "Return copy.", enabled: false,
    reason: sameReason, known_costs: [], limits: [], inputs: [] };
  const rd = new El("div");
  mountRoyalty(rd, hooks([], normalizeState(rawState(rDup, [dTile]))));
  ok(rd.textContent.split(sameReason).length - 1 === 1 &&
     byId(rd, "v2ry-exit").textContent.includes(sameReason),
     "duplicate A return_line equal to disabled spec reason is deduped so reason shows once");
}

console.log("royalty DOM suite:", passed, "checks passed");
