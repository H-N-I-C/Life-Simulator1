/* v2 Fame DOM tests (Kimi B, M11 §UI). Exercises
 * web/static/features/fame/fame.js (mountFame) and the status helpers
 * against a minimal DOM stub with no server, using A's FROZEN
 * projection shape (02-contracts-A.md §9: accounts/total_followers/
 * fame_level/reputation/scandals/posts_this_year) and C's advertised
 * spec dialect (category "fame", M5 confirm dialect, typed 409s). The
 * module renders category-matched specs generically (the M10 id-drift
 * lesson): placement by keyword, never eligibility. Zero client fame
 * math, no-spoilers pin, tone pins honoured (original platforms,
 * consequence-led costs, minors see only advertised specs).
 * Run: node tests/web_v2_fame_dom.mjs */

import assert from "node:assert/strict";
import { mountFame, mountMusicTrack, fameIsRelevant, fameChipText,
         fameBandLine } from "../web/static/features/fame/fame.js";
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
    this.required = false;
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

/* ---------- fixtures (A §9 projection + C spec dialect) ---------- */
const FAMOUS = {
  accounts: [
    { platform_id: "videogram", label: "Videogram", handle: "@maya.reyes",
      followers: 12400, parental_safety: false },
    { platform_id: "chatterbox", label: "Chatterbox", handle: "@maya_m",
      followers: 800, parental_safety: true },
  ],
  total_followers: 13200,
  fame_level: "known",
  reputation: 62,
  scandals: [{ scandal_id: "sc_1", label: "The feud that wasn't",
               severity: 2, active: true }],
  posts_this_year: { videogram: 2 },
};
const POSTS_HISTORY = { ...FAMOUS,
  feed: [{ post_id: "p_1", platform_id: "videogram",
           platform_label: "Videogram", kind: "cover_song",
           turn: "t_000091", engagement: 412 }] };
const MUSIC_SUMMARY = { ...FAMOUS,
  music: { on_track: true, role_id: "open_mic_regular",
           role_label: "Open mic regular", level: 2, levels: 5,
           gigs_played: 3, manager: false,
           next_step: { role_id: "session_musician",
                        label: "Session musician", ready: false,
                        missing: ["play 2 more gigs"] } } };
const NOT_FAMOUS = {
  accounts: [], total_followers: 0, fame_level: "unknown",
  reputation: 50, scandals: [], posts_this_year: {},
};
const NO_ACCOUNTS_FAMOUS = { ...FAMOUS, accounts: [] };

const POST_SPEC = { id: "post", label: "Post a cover song (Videogram)",
  category: "fame", platform_id: "videogram", post_type_id: "cover_song",
  enabled: true, reason: null,
  limits: ["4 posts per platform per year"], known_costs: [], inputs: [] };
const GATED_POST_SPEC = { id: "post_update", label: "Post a late-night take",
  category: "fame", platform_id: "chatterbox", enabled: false,
  reason: "you already posted 4 times on Chatterbox this year",
  limits: [], known_costs: [] };
const DEAL_SPEC = { id: "sign_deal", label: "Sign with Copper Kettle Roasters",
  category: "fame", deal_id: "deal_1", enabled: false,
  reason: "you must be 18 or older to sign a sponsorship deal",
  limits: [], known_costs: [] };
const GIG_SPEC = { id: "play_gig", label: "Play the open mic",
  category: "fame", gig_id: "gig_open_mic", enabled: true,
  reason: null, limits: [], known_costs: [] };
const ORPHAN_SPEC = { id: "fame_mystery", label: "Something odd arrives",
  category: "fame", enabled: true, reason: null, limits: [],
  known_costs: [] };

function rawState(fame, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           fame, available_actions: actions };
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

/* ---------- 1. adapter pass-through ---------- */
{
  const s = normalizeState(rawState(FAMOUS, [POST_SPEC]));
  ok(s.fame && s.fame.total_followers === 13200 &&
     s.fame.fame_level === "known",
     "normalizeState wires state.fame verbatim (A §9)");
  const post = s.actions.find((a) => a.id === "post");
  ok(post.assetPayload && post.assetPayload.platform_id === "videogram",
     "post_update carries platform_id in assetPayload");
}

/* ---------- 2. relevance + chip/band lines (ruling 6) ---------- */
{
  ok(fameIsRelevant(null) === false,
     "no projection: not relevant (pre-M11 save shows no chip)");
  ok(fameIsRelevant(NOT_FAMOUS) === false,
     "zero followers + baseline band: not relevant");
  ok(fameIsRelevant({ total_followers: 500, fame_level: "unknown" }) === false,
     "followers but baseline band: still no chip (not famous yet)");
  ok(fameIsRelevant({ total_followers: 0, fame_level: "known" }) === false,
     "band but no audience: no chip");
  ok(fameIsRelevant(FAMOUS) === true,
     "famous + audience: chip shows (ruling 6)");
  ok(fameChipText(FAMOUS) === "known · 13,200",
     "chip text renders band + comma followers verbatim");
  ok(fameBandLine(FAMOUS) === "known · 2 accounts",
     "band line renders accounts count verbatim");
}

/* ---------- 3. screen: You card (verbatim meter + accounts) ---------- */
{
  const st = normalizeState(rawState(FAMOUS, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const you = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-you");
  ok(!!you && byClass(you, "v2fm-band")[0].textContent === "known" &&
     you.textContent.includes("13,200 followers") &&
     you.textContent.includes("Reputation 62/100"),
     "You card renders fame_level, followers and reputation verbatim");
  const rows = byClass(you, "v2fm-account");
  ok(rows.length === 2 && rows[0].dataset.platformId === "videogram" &&
     rows[0].textContent.includes("Videogram") &&
     rows[0].textContent.includes("@maya.reyes") &&
     rows[0].textContent.includes("12,400"),
     "account rows render label + handle + followers verbatim");
  ok(rows[1].textContent.includes("Parental-safety mode is on"),
     "parental_safety accounts say so verbatim (minor-safety pin)");
  ok(!you.textContent.includes("videogram ·"), "no id soup in the meter");
}

/* ---------- 4. feed card (ruling 7: own posts, read-only) ---------- */
{
  const st = normalizeState(rawState(POSTS_HISTORY, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const feed = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-feed");
  ok(!!feed && feed.textContent.includes("cover_song") &&
     feed.textContent.includes("Videogram") &&
     feed.textContent.includes("412"),
     "projected post history (A's 'feed' field) renders kind/platform_label/engagement verbatim");
  ok(!feed.textContent.includes("t_000"),
     "internal turn ids never reach the feed lines");
  const withText = { ...POSTS_HISTORY,
    feed: [{ ...POSTS_HISTORY.feed[0],
             text: "My honest caption from the server" }] };
  const root2 = new El("div");
  mountFame(root2, hooks([], normalizeState(rawState(withText, []))));
  const feed2 = byClass(root2, "v2fm-card").find((c) => c.id === "v2fm-feed");
  ok(feed2.textContent.includes("My honest caption from the server") &&
     !feed2.textContent.includes("cover_song —"),
     "when projection supplies feed text it renders instead of raw kind");
  const withLine = { ...POSTS_HISTORY,
    feed: [{ ...POSTS_HISTORY.feed[0],
             line: "Server caption — Videogram · 412 likes · 34 comments" }] };
  const root3 = new El("div");
  mountFame(root3, hooks([], normalizeState(rawState(withLine, []))));
  const feed3 = byClass(root3, "v2fm-card").find((c) => c.id === "v2fm-feed");
  ok(feed3.textContent.includes("Server caption — Videogram · 412 likes · 34 comments") &&
     !feed3.textContent.includes("cover_song"),
     "projection feed line renders verbatim over kind/engagement");
}
{
  const st = normalizeState(rawState(FAMOUS, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const feed = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-feed");
  ok(!!feed && feed.textContent.includes("2 posts on videogram this year"),
     "no history: feed falls back to posts_this_year cadence verbatim");
}
{
  const empty = { ...FAMOUS, posts_this_year: {} };
  const st = normalizeState(rawState(empty, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const feed = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-feed");
  ok(!!feed && feed.textContent.includes("Nothing posted yet."),
     "nothing to show renders one honest line");
  ok(!byClass(root, "v2fm-tile").some((t) => t.textContent.includes("compose")),
     "no compose box anywhere (ruling 7)");
}

/* ---------- 5. flows: post / track / gated / orphan ---------- */
async function postFlow() {
  const calls = [];
  const st = normalizeState(rawState(FAMOUS, [POST_SPEC]));
  const root = new El("div");
  mountFame(root, hooks(calls, st));
  const card = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-post");
  ok(!!card, "advertised post specs render the Post card");
  const tile = byClass(card, "v2fm-tile")[0];
  tile.click();
  const panel = byClass(root, "v2fm-confirm")[0];
  ok(!!panel, "clicking a post spec opens the M5 confirm panel");
  const sel = panel.query((n) => n.dataset.inputId === "post_type_id")[0];
  ok(!sel, "no invented inputs — the spec carries the post kind inline");
  byClass(panel, "v2fm-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "post" &&
     calls[0].payload.platform_id === "videogram" &&
     calls[0].payload.post_type_id === "cover_song",
     "confirm dispatches post {platform_id, post_type_id}");
}
{
  // Gated spec: verbatim reason, no client gate.
  const st = normalizeState(rawState(FAMOUS, [GATED_POST_SPEC]));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const gated = byClass(root, "v2fm-tile")
    .find((t) => t.dataset.platformId === "chatterbox");
  ok(gated && gated.disabled === true &&
     gated.textContent.includes(
       "you already posted 4 times on Chatterbox this year"),
     "cadence-gated post tile disabled with C's verbatim reason");
}
async function refusalFlow() {
  const calls = [];
  const st = normalizeState(rawState(FAMOUS, [POST_SPEC]));
  const root = new El("div");
  mountFame(root, hooks(calls, st, {},
                        "you already posted 4 times on Videogram this year"));
  byClass(root, "v2fm-tile")[0].click();
  byClass(root, "v2fm-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  const err = byClass(root, "v2fm-error")[0];
  ok(!!err && err.textContent ===
     "you already posted 4 times on Videogram this year",
     "typed refusal renders verbatim and the panel stays open");
}
{
  // Track card: music specs + Occupation shortcut (ruling 8).
  const st = normalizeState(rawState(FAMOUS, [GIG_SPEC]));
  const root = new El("div");
  const nav = [];
  mountFame(root, hooks([], st, { navigate: (s) => nav.push(s) }));
  const card = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-track");
  ok(!!card && byClass(card, "v2fm-tile").length === 0,
     "ruling 8 (Codex M11 #7): no track CONTROL tiles on the Fame card");
  byClass(card, "v2fm-jump")[0].click();
  ok(nav.length === 1 && nav[0] === "job",
     "the shortcut jumps to the Occupation tab (M3 owns careers)");
  // The controls themselves live on Occupation, in mountMusicTrack.
  const occ = new El("div");
  mountMusicTrack(occ, hooks([], st));
  const ctrl = byClass(occ, "v2fm-card")
    .find((c) => c.id === "v2fm-music-controls");
  ok(!!ctrl && byClass(ctrl, "v2fm-tile").length === 1,
     "the track controls render on the Occupation mount");
  byClass(ctrl, "v2fm-tile")[0].click();
  ok(byClass(occ, "v2fm-confirm").length === 1,
     "clicking a control opens the M5 confirm panel");
}
{
  // 18+ deal gate is C's advertised reason, verbatim (never client-side)
  // — deal specs are TRACK controls, so they render on Occupation
  // (ruling 8), not on the Fame screen.
  const st = normalizeState(rawState(FAMOUS, [DEAL_SPEC]));
  const root = new El("div");
  mountFame(root, hooks([], st));
  ok(!byClass(root, "v2fm-tile").some(
      (t) => t.dataset.actionId === "sign_deal"),
     "no deal CONTROL tiles on the Fame screen (ruling 8)");
  const occ = new El("div");
  mountMusicTrack(occ, hooks([], st));
  const tile = byClass(occ, "v2fm-tile")
    .find((t) => t.dataset.actionId === "sign_deal");
  ok(tile && tile.disabled === true &&
     tile.textContent.includes("you must be 18 or older"),
     "adult-contract gate renders C's verbatim reason on Occupation");
}
{
  // Any other advertised fame spec lands in "Your options" — never dropped.
  const st = normalizeState(rawState(FAMOUS, [ORPHAN_SPEC]));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const card = byClass(root, "v2fm-card")
    .find((c) => c.id === "v2fm-options");
  ok(!!card && card.textContent.includes("Something odd arrives"),
     "unmatched advertised fame specs render in a generic options card");
}
{
  // No specs at all: no Post/track/options cards — nothing invented.
  const st = normalizeState(rawState(FAMOUS, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  ok(!byClass(root, "v2fm-card").some((c) => c.id === "v2fm-post") &&
     !byClass(root, "v2fm-card").some((c) => c.id === "v2fm-track") &&
     !byClass(root, "v2fm-card").some((c) => c.id === "v2fm-options"),
     "nothing advertised renders nothing invented (empty market honesty)");
}

/* ---------- 5b. music track summary (A's projection, ruling 8) ---------- */
{
  const st = normalizeState(rawState(MUSIC_SUMMARY, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const card = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-track");
  const sum = card.query((n) => n.id === "v2fm-music-summary")[0];
  ok(!!sum && sum.textContent.includes("Open mic regular") &&
     sum.textContent.includes("level 2/5") &&
     sum.textContent.includes("3 gigs played") &&
     sum.textContent.includes("Next: Session musician") &&
     sum.textContent.includes("not ready") &&
     sum.textContent.includes("play 2 more gigs"),
     "music summary renders role/level/gigs/next-step/missing verbatim");
  ok(byClass(card, "v2fm-jump").length === 1,
     "the Occupation shortcut renders with the summary");
}
{
  const notOnTrack = { ...FAMOUS,
    music: { on_track: false, role_id: null, role_label: null, level: 0,
             levels: 5, gigs_played: 0, manager: false,
             next_step: null } };
  const st = normalizeState(rawState(notOnTrack, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const card = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-track");
  ok(!!card && card.textContent.includes("Not on the music track yet."),
     "off-track music summary renders one honest line");
  // No track specs advertised anywhere: the Occupation mount hides.
  const occ2 = new El("div");
  mountMusicTrack(occ2, hooks([], st));
  ok(occ2.hidden === true && occ2.children.length === 0,
     "no advertised track specs hide the whole Occupation card");
}

/* ---------- 6. costs card (ruling 9) + honest absence + unmount ---------- */
{
  const st = normalizeState(rawState(FAMOUS, []));
  const root = new El("div");
  mountFame(root, hooks([], st));
  const card = byClass(root, "v2fm-card").find((c) => c.id === "v2fm-costs");
  ok(!!card && card.textContent.includes("The feud that wasn't") &&
     card.textContent.includes("severity 2"),
     "active scandals render as the costs-of-fame card, verbatim");
  ok(!card.textContent.toLowerCase().includes("how to"),
     "no harassment how-to anywhere (tone pin)");

  const quiet = { ...FAMOUS, scandals: [] };
  const st2 = normalizeState(rawState(quiet, []));
  const root2 = new El("div");
  mountFame(root2, hooks([], st2));
  ok(!byClass(root2, "v2fm-card").some((c) => c.id === "v2fm-costs"),
     "no active scandals: the costs card hides");
}
{
  const st = normalizeState(rawState(null, []));
  const root = new El("div");
  const handle = mountFame(root, hooks([], st));
  ok(root.textContent.includes("No fame data yet"),
     "no projection renders honest absence");
  handle.update();
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the screen host");
  // no-accounts fame: honest line, no crash.
  const st2 = normalizeState(rawState(NO_ACCOUNTS_FAMOUS, []));
  const root2 = new El("div");
  mountFame(root2, hooks([], st2));
  const you = byClass(root2, "v2fm-card").find((c) => c.id === "v2fm-you");
  ok(you.textContent.includes("No accounts yet."),
     "famous with no accounts renders an honest line");
}

async function controlsFlow() {
  const calls = [];
  const st = normalizeState(rawState(FAMOUS, [GIG_SPEC]));
  const occ = new El("div");
  mountMusicTrack(occ, hooks(calls, st));
  byClass(occ, "v2fm-tile").find(
    (t) => t.dataset.actionId === "play_gig").click();
  byClass(occ, "v2fm-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "play_gig" &&
     calls[0].payload.gig_id === "gig_open_mic",
     "a control dispatches play_gig {gig_id}");
  const st2 = normalizeState(rawState(FAMOUS, [GIG_SPEC]));
  const occ2 = new El("div");
  mountMusicTrack(occ2, hooks(calls, st2, {},
                              "you must be 18 or older for that gig"));
  byClass(occ2, "v2fm-tile").find(
    (t) => t.dataset.actionId === "play_gig").click();
  byClass(occ2, "v2fm-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(byClass(occ2, "v2fm-error")[0].textContent ===
     "you must be 18 or older for that gig",
     "a control's typed refusal renders verbatim");
  const JOIN_SPEC = { id: "join_music", label: "Become a Bedroom Musician",
    category: "fame", role_id: "bedroom_musician", enabled: true,
    reason: null, limits: [], known_costs: [] };
  const calls3 = [];
  const occ3 = new El("div");
  mountMusicTrack(occ3, hooks(calls3,
                              normalizeState(rawState(FAMOUS, [JOIN_SPEC]))));
  byClass(occ3, "v2fm-tile").find(
    (t) => t.dataset.actionId === "join_music").click();
  byClass(occ3, "v2fm-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls3.length === 1 && calls3[0].id === "join_music" &&
     calls3[0].payload.role_id === "bedroom_musician",
     "a join control dispatches join_music {role_id}");
  const onTrackSpecs = [JOIN_SPEC, GIG_SPEC,
    { id: "advance_track", label: "Break through as Open Mic Regular",
      category: "fame", role_id: "open_mic_regular", enabled: true,
      reason: null, limits: [], known_costs: [] },
    { id: "quit_music", label: "Step away from Bedroom Musician",
      category: "fame", enabled: true, reason: null,
      limits: [], known_costs: [] },
    { id: "hire_manager", label: "Hire a manager ($500 signing fee)",
      category: "fame", enabled: true, reason: null,
      limits: [], known_costs: [] }];
  const stOn = normalizeState(rawState(MUSIC_SUMMARY, onTrackSpecs));
  const occOn = new El("div");
  mountMusicTrack(occOn, hooks([], stOn));
  const onIds = byClass(occOn, "v2fm-tile").map((t) => t.dataset.actionId);
  ok(!onIds.includes("join_music") && onIds.includes("advance_track") &&
     onIds.includes("play_gig") && onIds.includes("quit_music") &&
     onIds.includes("hire_manager"),
     "on track: join tiles hidden; advance, gigs, quit and manager remain");
}

await postFlow();
await refusalFlow();
await controlsFlow();
console.log("fame DOM suite:", passed, "checks passed");
