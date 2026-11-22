"""M5 journey runner (Kimi D, QA).

    python3 tools/m5_journeys.py [--seed N]

Plays tests/browser/m5_journeys.py against the real service + headless
Chromium at 390x844 and 320x844: rent -> mortgage -> arrears -> recover;
used car -> insure -> breakdown -> sell; inheritance + migration; money
conservation + undo; no-trap starts; preview parity. Honest
PASS/FAIL/PENDING/SKIP per step (M3/M4 rules); FAIL gates the exit code.
PENDING dominates while A/B/C surfaces are still landing.

Evidence: docs/collab/evidence/M5/journeys.{md,json} + m5-*.png.
QA rules: TMPDIR=~/.lifesim-tmp, one chromium launch, profile + save dir
deleted after the run. Run with 3 distinct hash seeds per the QA rule
(e.g. --seed 5511 / 7727 / 9931).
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
from tests.browser.m5_journeys import JOURNEYS  # noqa: E402

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M5")


class M5JourneyCtx(JourneyCtx):
    """JourneyCtx plus the one documented M5 QA fixture hook."""

    def strip_to_legacy_m5(self):
        """QA hook (journeys only): turn this game's save into a pre-M5
        save by removing the M5 envelope key(s) — the exact delta A's
        migration contract defines (pre-M5 saves validate to the empty
        envelope). Never invents asset records."""
        svc = RUNNER["httpd"].service
        env = svc._load(self.game_id)
        env.pop("assets", None)
        svc._save(env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=5511,
                    help="base hash seed for the journeys")
    args = ap.parse_args()
    if not CHROMIUM:
        print("FAIL: chromium not found")
        return 1
    os.makedirs(EVIDENCE, exist_ok=True)
    save_dir = tempfile.mkdtemp(prefix="lifesim-m5j-", dir=TMP_HOME)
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
        profile_dir = tempfile.mkdtemp(prefix="chrome-profile-", dir=TMP_HOME)
        chrome, conn = launch_chrome(profile_dir)
        seed = args.seed
        for j in JOURNEYS:
            ctx = M5JourneyCtx(base, conn, EVIDENCE, j["id"])
            ctx.start(j.get("scenario"), seed)
            seed += 1
            print("== %s: %s (%s)" % (j["id"], j["title"],
                                      ctx.game_id[:9]))
            for sid, title, fn in j["steps"]:
                try:
                    status, detail = fn(ctx)
                except Exception as exc:  # harness/step crash: honest FAIL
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
            f.write("# M5 browser journeys (Kimi D QA, %s, seed %d)\n\n"
                    % (time.strftime("%Y-%m-%d"), args.seed))
            f.write("Harness: tools/m5_journeys.py + "
                    "tests/browser/m5_journeys.py — real service + headless "
                    "Chromium at 390x844 and 320x844. PENDING = frozen surface "
                    "not landed (owner named); FAIL = surface exists but "
                    "behavior is wrong. Command ids per C's frozen §2 table; "
                    "projection per A's freeze; hosts per B's freeze.\n")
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
