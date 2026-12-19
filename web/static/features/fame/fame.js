/* v2 Fame module (Kimi B, M11 §UI, FROZEN 02-contracts-B.md + kickoff
 * rulings 1-11). TWO surfaces, NO new tab (the M8-M10 pattern):
 *
 *   1. A compact fame chip in the shell header (shell.js renders it
 *      from status.js helpers) — ONLY when famous AND with an audience
 *      (ruling 6). Opens the Fame screen.
 *   2. The Fame full screen from the header ⋯ menu (mountFame, M8
 *      Legacy / M9 Justice / M10 Business pattern, Back support,
 *      hidden until A projects state.fame).
 *
 * A's projection (FROZEN A §9) renders verbatim: accounts[] (label,
 * handle, followers, parental_safety), total_followers, fame_level
 * (frozen band vocab), reputation (int), scandals[] (label, severity,
 * active), posts_this_year {platform: n}. Zero client math: no
 * follower forecasts, no growth, no fame-point computation (the
 * no-spoilers pin). Post history is NOT in §9 — the feed card renders
 * projected posts[] when A ever adds them, plus this-year cadence
 * lines from posts_this_year verbatim, and one honest line when there
 * is nothing to show (flagged to A: projection gap).
 *
 * Every flow renders ONLY C's advertised specs — matched generically
 * by category === "fame" (C's frozen dialect, ruling 7: posting goes
 * only through advertised specs; no compose box). Tiles are grouped by
 * spec-id keyword (post/open_account → Post; deal/sign/decline/manager/
 * busk/gig/audition/track/release/quit/apology → the music track /
 * options cards), with any other advertised fame spec in a generic
 * "Your options" card so nothing advertised is ever dropped (the M10
 * id-drift lesson: never hard-fail on exact ids). The 18+ gates and
 * minors' parental-safety framing are C's, rendered verbatim — never
 * client-side gates. */

import { fameBandLine, fameChipText, fameIsRelevant } from "./status.js";

export { fameBandLine, fameChipText, fameIsRelevant };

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
function fameOf(hooks) { return stateOf(hooks).fame || null; }

/* C's advertised fame specs, category-matched (frozen dialect). */
function fameSpecs(hooks) {
  return actionsOf(hooks).filter(
    (a) => a.category === "fame" || /^fame_/.test(a.id));
}

/* Grouping by spec-id keyword — placement only, never eligibility. */
const POST_RE = /post|open_account/;
const TRACK_RE = new RegExp("deal|sign|decline|manager|busk|gig|join|" +
                            "audition|track|release|quit|apology|ledger");
function postSpecs(hooks) {
  return fameSpecs(hooks).filter((a) => POST_RE.test(a.id));
}
function trackSpecs(hooks) {
  return fameSpecs(hooks).filter(
    (a) => !POST_RE.test(a.id) && TRACK_RE.test(a.id));
}
function otherSpecs(hooks) {
  return fameSpecs(hooks).filter(
    (a) => !POST_RE.test(a.id) && !TRACK_RE.test(a.id));
}

/* ---------- shared tile + confirm panel (M5 dialect) -------------------- */

function actionTile(a, pendingConfirm, onOpen) {
  const t = el("button", "v2fm-tile", "");
  t.type = "button";
  t.dataset.actionId = a.id;
  const p = a.assetPayload || {};
  if (p.platform_id) t.dataset.platformId = p.platform_id;
  if (p.post_id) t.dataset.postId = p.post_id;
  t.setAttribute("aria-label", a.label || a.id);
  t.appendChild(el("span", "v2fm-tile-label", a.label || a.id));
  if (a.description) {
    t.appendChild(el("span", "v2fm-tile-desc", a.description));
  }
  if (pendingConfirm && pendingConfirm.action === a) {
    t.classList.add("v2fm-tile-on");
  }
  if (!a.enabled) {
    t.disabled = true;
    t.setAttribute("aria-disabled", "true");
    if (a.reason) {
      t.title = a.reason;
      t.appendChild(el("span", "v2fm-reason", a.reason));
    }
  } else {
    t.addEventListener("click", () => onOpen(a));
  }
  return t;
}

function confirmPanel(action, confirmError, values, onInput, onCancel,
                      onConfirm) {
  const panel = el("div", "v2fm-confirm");
  panel.appendChild(el("div", "v2fm-confirm-title", action.label || action.id));
  if (action.description) {
    panel.appendChild(el("div", "v2fm-note", action.description));
  }
  for (const c of action.knownCosts || []) {
    if (!c) continue;
    panel.appendChild(el("div", "v2fm-cost-line", c.label || ""));
  }
  for (const lim of action.limits || []) {
    panel.appendChild(el("div", "v2fm-note", lim));
  }
  for (const inp of action.inputs || []) {
    if (!inp) continue;
    const wrap = el("label", "v2fm-field");
    wrap.appendChild(el("span", "v2fm-field-label",
                        inp.label || inp.id || ""));
    let field;
    if (inp.type === "choice" && inp.choices && inp.choices.length) {
      field = el("select", "v2fm-field-input");
      for (const ch of inp.choices) {
        const opt = el("option", "", ch && ch.label || String(ch));
        opt.value = ch && ch.id !== undefined ? String(ch.id) : String(ch);
        field.appendChild(opt);
      }
    } else {
      field = el("input", "v2fm-field-input");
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
    panel.appendChild(el("div", "v2fm-error", confirmError));
  }
  const row = el("div", "v2fm-confirm-btns");
  const ok = el("button", "v2fm-confirm-go", "Confirm");
  ok.type = "button";
  const cancel = el("button", "v2fm-cancel", "Cancel");
  cancel.type = "button";
  cancel.addEventListener("click", onCancel);
  ok.addEventListener("click", onConfirm);
  row.appendChild(cancel);
  row.appendChild(ok);
  panel.appendChild(row);
  return panel;
}

/* ---------- Occupation card: the music track CONTROLS (ruling 8) --------
 * Careers own the career surface; C's advertised track specs (join /
 * play_gig / quit / busk / release…) render here as M5-dialect tiles
 * with typed 409s verbatim. The whole host self-hides when C advertises
 * nothing, so a non-musician never sees an empty card. */

export function mountMusicTrack(root, hooks) {
  if (!root) throw new TypeError("mountMusicTrack(root, hooks)");
  root.classList.add("v2fm-music-scope");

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

  function render() {
    for (const n of [...root.children]) n.remove();
    const music = (fameOf(hooks) || {}).music || null;
    let specs = trackSpecs(hooks);
    const onTrack = (music && music.on_track) ||
                    specs.some((a) => a.id === "quit_music");
    if (onTrack) {
      specs = specs.filter((a) => a.id !== "join_music");
    }
    if (!specs.length) {
      pendingConfirm = null;
      root.hidden = true;
      return;
    }
    root.hidden = false;
    const card = el("section", "v2fm-card");
    card.id = "v2fm-music-controls";
    card.appendChild(el("h2", "v2fm-card-title", "Music track"));
    const grid = el("div", "v2fm-tiles");
    for (const a of specs) grid.appendChild(
      actionTile(a, pendingConfirm, openConfirm));
    card.appendChild(grid);
    if (pendingConfirm) {
      card.appendChild(confirmPanel(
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
    root.appendChild(card);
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
      root.classList.remove("v2fm-music-scope");
    },
  };
}

/* ---------- Fame full screen -------------------------------------------- */

export function mountFame(root, hooks) {
  if (!root) throw new TypeError("mountFame(root, hooks)");
  root.classList.add("v2fm-scope");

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

  function render() {
    for (const n of [...root.children]) n.remove();
    const fame = fameOf(hooks);
    if (!fame) {
      root.appendChild(el("p", "v2fm-empty", "No fame data yet."));
      return;
    }
    const frag = document.createDocumentFragment();
    frag.appendChild(el("h1", "v2fm-title", "Fame"));

    // ---- You card: the fame meter + platform accounts, all verbatim.
    const youCard = el("section", "v2fm-card");
    youCard.id = "v2fm-you";
    youCard.appendChild(el("h2", "v2fm-card-title", "You"));
    const head = el("div", "v2fm-you-head");
    if (fame.fame_level) {
      head.appendChild(el("span", "v2fm-band", fame.fame_level));
    }
    if (typeof fame.total_followers === "number") {
      head.appendChild(el("span", "v2fm-followers",
                          fame.total_followers.toLocaleString() +
                          (fame.total_followers === 1
                            ? " follower" : " followers")));
    }
    youCard.appendChild(head);
    const accounts = fame.accounts || [];
    for (const acc of accounts) {
      if (!acc) continue;
      const rowEl = el("div", "v2fm-account");
      rowEl.dataset.platformId = acc.platform_id || "";
      const rHead = el("div", "v2fm-account-head");
      rHead.appendChild(el("span", "v2fm-account-label",
                           acc.label || acc.platform_id));
      if (acc.handle) {
        rHead.appendChild(el("span", "v2fm-handle", acc.handle));
      }
      if (typeof acc.followers === "number") {
        rHead.appendChild(el("span", "v2fm-account-followers",
                             acc.followers.toLocaleString()));
      }
      rowEl.appendChild(rHead);
      if (acc.parental_safety) {
        rowEl.appendChild(el("p", "v2fm-note",
                             "Parental-safety mode is on for this account."));
      }
      youCard.appendChild(rowEl);
    }
    if (!accounts.length) {
      youCard.appendChild(el("p", "v2fm-note", "No accounts yet."));
    }
    // Reputation row (only when projected, verbatim int).
    if (typeof fame.reputation === "number") {
      youCard.appendChild(el("p", "v2fm-note",
                             "Reputation " + fame.reputation + "/100"));
    }
    frag.appendChild(youCard);

    // ---- Your feed card: own posts, read-only (ruling 7). Post history
    // is not in A's §9 projection — render it verbatim when present,
    // else this-year cadence lines, else one honest line.
    const feedCard = el("section", "v2fm-card");
    feedCard.id = "v2fm-feed";
    feedCard.appendChild(el("h2", "v2fm-card-title", "Your feed"));
    // A's landed projection names the capped history "feed" (draft said
    // "posts" — both accepted, feed first). Render A's composed `line`
    // verbatim when present, else compose from text/platform_label/
    // engagement_label (legacy kind/engagement fallback). Internal turn
    // ids never render.
    const posts = Array.isArray(fame.feed) ? fame.feed
      : (Array.isArray(fame.posts) ? fame.posts : []);
    if (posts.length) {
      for (const p of posts) {
        if (!p) continue;
        const line = el("p", "v2fm-post-line");
        const label = p.text || p.kind || p.post_id || "";
        const eng = p.engagement_label != null ? p.engagement_label
          : (Number.isFinite(p.engagement) ? p.engagement : null);
        line.textContent = p.line ||
          (label + (p.platform_label || p.platform_id ? " — " +
            (p.platform_label || p.platform_id) : "") +
           (eng !== null ? " · " + eng : ""));
        feedCard.appendChild(line);
      }
    } else {
      const counts = fame.posts_this_year || {};
      const keys = Object.keys(counts);
      if (keys.length) {
        for (const k of keys) {
          feedCard.appendChild(el("p", "v2fm-post-line",
                                  counts[k] + (counts[k] === 1
                                    ? " post" : " posts") +
                                  " on " + k + " this year"));
        }
      } else {
        feedCard.appendChild(el("p", "v2fm-note", "Nothing posted yet."));
      }
    }
    frag.appendChild(feedCard);

    // ---- Post flow — C's advertised specs only; hides when none.
    const postsSpecs = postSpecs(hooks);
    if (postsSpecs.length) {
      const card = el("section", "v2fm-card");
      card.id = "v2fm-post";
      card.appendChild(el("h2", "v2fm-card-title", "Post"));
      const grid = el("div", "v2fm-tiles");
      for (const a of postsSpecs) grid.appendChild(
        actionTile(a, pendingConfirm, openConfirm));
      card.appendChild(grid);
      frag.appendChild(card);
    }

    // ---- The music track card (ruling 8: the track lives in
    // Occupation; this is a summary of advertised track specs + a
    // shortcut). No projected summary field exists in §9 — the summary
    // is whatever C advertises right now; flag to A if a track summary
    // is wanted here.
    // Ruling 8 (Codex M11 #7): the track CONTROLS live on Occupation;
    // the Fame card is the summary + shortcut only — no tiles here.
    const music = fame.music || null;
    if (music || trackSpecs(hooks).length) {
      const card = el("section", "v2fm-card");
      card.id = "v2fm-track";
      card.appendChild(el("h2", "v2fm-card-title", "The music track"));
      if (music) {
        const sum = el("div", "v2fm-music");
        sum.id = "v2fm-music-summary";
        if (music.on_track && music.role_label) {
          sum.appendChild(el("p", "v2fm-music-role",
                             music.role_label +
                             (Number.isFinite(music.level) &&
                              Number.isFinite(music.levels)
                                ? " — level " + music.level + "/" +
                                  music.levels : "")));
        } else {
          sum.appendChild(el("p", "v2fm-note",
                             "Not on the music track yet."));
        }
        if (Number.isFinite(music.gigs_played)) {
          sum.appendChild(el("p", "v2fm-note",
                             music.gigs_played + (music.gigs_played === 1
                               ? " gig played" : " gigs played")));
        }
        if (music.manager) {
          sum.appendChild(el("p", "v2fm-note", "Has a manager."));
        }
        if (music.next_step && music.next_step.label) {
          sum.appendChild(el("p", "v2fm-music-next",
                             "Next: " + music.next_step.label +
                             (music.next_step.ready ? "" : " (not ready)")));
          const missing = music.next_step.missing;
          if (Array.isArray(missing)) {
            for (const m of missing) {
              sum.appendChild(el("p", "v2fm-note", m));
            }
          }
        }
        card.appendChild(sum);
      }
      if (!music && trackSpecs(hooks).length) {
        card.appendChild(el("p", "v2fm-note",
                            "The track actions live on the Occupation tab."));
      }
      const jump = el("button", "v2fm-jump", "Open Occupation");
      jump.type = "button";
      jump.addEventListener("click", () => {
        if (typeof hooks.navigate === "function") {
          hooks.navigate("job");
        }
      });
      card.appendChild(jump);
      frag.appendChild(card);
    }

    // ---- The costs of fame card (ruling 9): scandals verbatim,
    // consequence-led, never hidden while one is active.
    const scandals = (fame.scandals || []).filter((s) => s && s.active);
    if (scandals.length) {
      const card = el("section", "v2fm-card");
      card.id = "v2fm-costs";
      card.appendChild(el("h2", "v2fm-card-title", "The costs of fame"));
      for (const s of scandals) {
        const rowEl = el("p", "v2fm-cost-line-text");
        rowEl.dataset.scandalId = s.scandal_id || "";
        rowEl.textContent = (s.label || s.scandal_id || "") +
          (Number.isFinite(s.severity) ? " — severity " + s.severity : "");
        card.appendChild(rowEl);
      }
      frag.appendChild(card);
    }

    // ---- Any other advertised fame spec (never dropped).
    const rest = otherSpecs(hooks);
    if (rest.length) {
      const card = el("section", "v2fm-card");
      card.id = "v2fm-options";
      card.appendChild(el("h2", "v2fm-card-title", "Your options"));
      const grid = el("div", "v2fm-tiles");
      for (const a of rest) grid.appendChild(
        actionTile(a, pendingConfirm, openConfirm));
      card.appendChild(grid);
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
      root.classList.remove("v2fm-scope");
    },
  };
}
