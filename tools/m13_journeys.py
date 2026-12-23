"""M13 world journey runner (Kimi A, QA takeover from Kimi D).

    python3 tools/m13_journeys.py --seed 8101

Plays tests/browser/m13_journeys.py against the real service + headless
Chromium at 390x844 and 320x568. Honest PASS/FAIL/PENDING per step: a
harness exception is a diagnosed FAIL, never a product verdict.

CONCURRENCY RULE (t7): each --seed run writes ONLY its own result files
(journeys-<seed>.{md,json}, m13-*-<seed>-*.png) and uses its own temp
save dir + chrome profile under ~/.lifesim-tmp, so three seeds can run
at the same time:

    python3 tools/m13_journeys.py --seed 8101 &
    python3 tools/m13_journeys.py --seed 8203 &
    python3 tools/m13_journeys.py --seed 8309 &

QA rules: TMPDIR=~/.lifesim-tmp (never /tmp), one chromium launch, the
profile + save dir deleted after the run.

Evidence: docs/collab/evidence/M13/journeys-<seed>.{md,json}.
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
from tests.browser.m13_journeys import JOURNEYS  # noqa: E402

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M13")


class M13JourneyCtx(JourneyCtx):
    """JourneyCtx plus the M13 QA fixture hooks."""

    def read_env(self):
        """QA read hook: the raw save envelope (journeys only)."""
        return RUNNER["httpd"].service._load(self.game_id)

    def qa_env_call(self, fn):
        """QA read-only probe (journeys only): fn(env, service) on a
        loaded copy. NEVER saves."""
        svc = RUNNER["httpd"].service
        return fn(svc._load(self.game_id), svc)

    def runner_service(self):
        """QA hook: the in-process service (for save-backed fixtures that
        must persist, e.g. the death stamp before continue_as)."""
        return RUNNER["httpd"].service

    def strip_to_legacy_world(self, game_id=None):
        """QA hook (journeys only): turn a save into a pre-M13 save by
        removing env['world'] — the exact migration delta. Returns True
        when the key was actually removed (False means the engine had
        not landed and the migration probe is PENDING)."""
        svc = RUNNER["httpd"].service
        gid = game_id or self.game_id
        env = svc._load(gid)
        removed = False
        if "world" in env:
            env.pop("world", None)
            removed = True
        svc._save(env)
        return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=8101,
                    help="base hash seed for the journeys (each seed "
                         "owns its result files + temp folders)")
    ap.add_argument("--journeys", default=None,
                    help="comma-separated journey ids (default: all)")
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
    # own temp save dir per seed run (concurrency rule)
    save_dir = tempfile.mkdtemp(prefix="lifesim-m13j-%d-" % args.seed,
                                dir=TMP_HOME)
    profile_dir = None
    httpd = server.make_server(0, save_dir=save_dir)
    httpd.dev_mode = True
    RUNNER["httpd"] = httpd
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_port
    before = set(os.listdir(TMP_HOME))
    chrome = None
    rows = []
    json_path = os.path.join(EVIDENCE, "journeys-%d.json" % args.seed)
    md_path = os.path.join(EVIDENCE, "journeys-%d.md" % args.seed)
    try:
        profile_dir = tempfile.mkdtemp(
            prefix="chrome-profile-m13-%d-" % args.seed, dir=TMP_HOME)
        chrome, conn = launch_chrome(profile_dir)
        seed = args.seed
        for j in to_run:
            ctx = M13JourneyCtx(base, conn, EVIDENCE, j["id"])
            ctx.seed = seed
            ctx.start(j.get("scenario"), seed)
            seed += 1
            print("== %s: %s (%s, seed base %d)"
                  % (j["id"], j["title"], ctx.game_id[:9], args.seed))
            for sid, title, fn in j["steps"]:
                try:
                    status, detail = fn(ctx)
                except Exception as exc:  # harness crash: honest FAIL
                    import traceback
                    traceback.print_exc()
                    status, detail = "FAIL", "step crashed: %r" % exc
                rows.append({"journey": j["id"], "step": sid,
                             "title": title, "status": status,
                             "detail": detail})
                print("  %-7s %s — %s" % (status, sid, detail[:160]))
        counts = {}
        for r in rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        out = {"seed_base": args.seed, "counts": counts, "rows": rows}
        with open(json_path, "w") as f:
            json.dump(out, f, indent=1)
        with open(md_path, "w") as f:
            f.write("# M13 browser journeys (Kimi A QA, %s, seed %d)\n\n"
                    % (time.strftime("%Y-%m-%d"), args.seed))
            f.write("Harness: tools/m13_journeys.py + "
                    "tests/browser/m13_journeys.py — real service + "
                    "headless Chromium at 390x844 and 320x568. PENDING = "
                    "frozen surface not landed (owner named); FAIL = "
                    "surface exists but behavior is wrong.\n")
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
        print("evidence: %s" % md_path)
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
