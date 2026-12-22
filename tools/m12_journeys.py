"""M12 Royalty journey runner (Kimi D, QA).

    python3 tools/m12_journeys.py [--seed N]

Plays tests/browser/m12_journeys.py against the real service + headless
Chromium at 390x844 and 320x568 (M12's own viewports per the frozen D
contract — shared harness defaults untouched). Honest PASS/FAIL/PENDING
per step (M3-M11 rules): PENDING(owner, want) while A/B/C surfaces are
still landing; FAIL only when the surface exists and behavior is wrong;
a harness exception is a diagnosed FAIL, never a product verdict.

Evidence: docs/collab/evidence/M12/journeys.{md,json} + per-seed copies
+ m12-<journey>-<step>-{390,320}.png. QA rules: TMPDIR=~/.lifesim-tmp,
one chromium launch, profile + save dir deleted after the run. Run with
3 distinct seeds per the QA rule (e.g. --seed 8101 / 8203 / 8309).
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

TMP_HOME = os.path.expanduser("~/.lifesim-tmp")  # RULE: never /tmp
os.makedirs(TMP_HOME, exist_ok=True)
os.environ["TMPDIR"] = TMP_HOME

import web.server as server  # noqa: E402
from tools.cdp_client import CHROMIUM, launch_chrome  # noqa: E402
from tools.m3_journeys import JourneyCtx, RUNNER  # noqa: E402
from tests.browser.m12_journeys import JOURNEYS  # noqa: E402

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M12")

# M12-owned viewports (frozen D contract: 390x844 and 320x568). Local
# to this runner — the shared harness VIEWS stay untouched.
VIEWS_M12 = {"390": (390, 844), "320": (320, 568)}


class M12JourneyCtx(JourneyCtx):
    """JourneyCtx plus the three documented M12 QA fixture hooks."""

    VIEWS = VIEWS_M12

    def read_env(self):
        """QA read hook: the raw save envelope (journeys only) — D
        asserts envelope-authoritative fields the projection may omit.
        Read-only."""
        return RUNNER["httpd"].service._load(self.game_id)

    def qa_env_call(self, fn):
        """QA read-only probe (journeys only): load the game's env,
        return fn(env, service). NEVER saves."""
        svc = RUNNER["httpd"].service
        return fn(svc._load(self.game_id), svc)

    def strip_to_legacy_m12(self):
        """QA hook (journeys only): turn this game's save into a pre-M12
        save by removing the M12 envelope key — the exact migration
        delta (empty env['royalty']). Never invents records. Returns
        True when the key was actually removed (a no-op means the
        engine had not landed and the migration probe is PENDING)."""
        svc = RUNNER["httpd"].service
        env = svc._load(self.game_id)
        removed = False
        if "royalty" in env:
            env.pop("royalty", None)
            removed = True
        svc._save(env)
        return removed

    def open_page(self, width):
        """M12 viewports (320x568), local to this runner."""
        import json as _json

        wh = VIEWS_M12[str(width)]
        s = self.conn.new_session()
        s.call("Emulation.setDeviceMetricsOverride",
               {"width": wh[0], "height": wh[1], "deviceScaleFactor": 1,
                "mobile": True})
        s.call("Page.navigate", {"url": self.base + "/game"})
        s.wait_js("document.readyState === 'complete'", timeout=20)
        s.js("sessionStorage.setItem('game_id', %s); true"
             % _json.dumps(self.game_id))
        s.call("Page.navigate", {"url": self.base + "/game"})
        s.wait_js("!!document.querySelector('.v2-tabbar') && "
                  "document.getElementById('gameView').checkVisibility()",
                  timeout=20, desc="game page mounted")
        s.js("new Promise(r => setTimeout(r, 1200))")
        return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=8101,
                    help="base hash seed for the journeys")
    ap.add_argument("--journeys", default=None,
                    help="comma-separated journey ids to run (default: all)")
    args = ap.parse_args()
    if not CHROMIUM:
        print("FAIL: chromium not found")
        return 1
    os.makedirs(EVIDENCE, exist_ok=True)
    wanted = None
    if args.journeys:
        wanted = set(args.journeys.split(","))
    to_run = [j for j in JOURNEYS
              if wanted is None or j["id"] in wanted]
    if not to_run:
        print("FAIL: no matching journeys in the manifest")
        return 1
    save_dir = tempfile.mkdtemp(prefix="lifesim-m12j-", dir=TMP_HOME)
    profile_dir = None
    httpd = server.make_server(0, save_dir=save_dir)
    httpd.dev_mode = True
    RUNNER["httpd"] = httpd
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_port
    before = set(os.listdir(TMP_HOME))
    chrome = None
    rows = []
    try:
        profile_dir = tempfile.mkdtemp(prefix="chrome-profile-",
                                       dir=TMP_HOME)
        chrome, conn = launch_chrome(profile_dir)
        seed = args.seed
        for j in to_run:
            ctx = M12JourneyCtx(base, conn, EVIDENCE, j["id"])
            ctx.start(j.get("scenario"), seed)
            seed += 1
            print("== %s: %s (%s)" % (j["id"], j["title"],
                                      ctx.game_id[:9]))
            for sid, title, fn in j["steps"]:
                try:
                    status, detail = fn(ctx)
                except Exception as exc:  # harness/step crash: honest FAIL
                    import traceback; traceback.print_exc()
                    status, detail = "FAIL", "step crashed: %r" % exc
                rows.append({"journey": j["id"], "step": sid,
                             "title": title, "status": status,
                             "detail": detail})
                print("  %-7s %s — %s" % (status, sid, detail[:160]))
        counts = {}
        for r in rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        out = {"seed_base": args.seed, "counts": counts, "rows": rows}
        with open(os.path.join(EVIDENCE, "journeys.json"), "w") as f:
            json.dump(out, f, indent=1)
        with open(os.path.join(EVIDENCE, "journeys.md"), "w") as f:
            f.write("# M12 browser journeys (Kimi D QA, %s, seed %d)\n\n"
                    % (time.strftime("%Y-%m-%d"), args.seed))
            f.write("Harness: tools/m12_journeys.py + "
                    "tests/browser/m12_journeys.py — real service + "
                    "headless Chromium at 390x844 and 320x568. PENDING = "
                    "frozen surface not landed (owner named); FAIL = "
                    "surface exists but behavior is wrong. Commands per "
                    "C's frozen table; envelopes/projections per A; hosts "
                    "per B.\n")
            cur = None
            for r in rows:
                if r["journey"] != cur:
                    cur = r["journey"]
                    f.write("\n## %s\n" % cur)
                f.write("- **%s** `%s` — %s\n"
                        % (r["status"], r["step"],
                           (r["detail"] or r["title"])[:240]))
            f.write("\nCounts: %s\n" % json.dumps(counts))
        print("counts: %s" % json.dumps(counts))
        print("evidence: %s" % EVIDENCE)
        return 1 if any(r["status"] == "FAIL" for r in rows) else 0
    finally:
        try:
            if chrome is not None:
                chrome.terminate()
                try:
                    chrome.wait(timeout=8)
                except Exception:
                    pass
                if chrome.poll() is None:
                    import signal
                    os.killpg(chrome.pid, signal.SIGKILL)
        except Exception:
            pass
        if profile_dir:
            shutil.rmtree(profile_dir, ignore_errors=True)
        shutil.rmtree(save_dir, ignore_errors=True)
        for name in os.listdir(TMP_HOME):
            if name.startswith("org.chromium.") and name not in before:
                shutil.rmtree(os.path.join(TMP_HOME, name),
                              ignore_errors=True)
        httpd.shutdown()


if __name__ == "__main__":
    sys.exit(main())
