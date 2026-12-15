"""QWELL impact: one weekly change in, every audience's view out.

    python -m impact reset                      # empty ledger + baseline (data through 2026-11-29)
    python -m impact add-day 2026-12-07 12 9    # sponsor demo row: date, received, fulfilled
    python -m impact update data/impact/dashboard/live-drop   # the Monday command
    python -m impact sponsor-update             # draft (Claude or template), check, person approves, outbox
    python -m impact audit                      # privacy checks incl. the pack's disclosure scorer
    python -m impact serve                      # http://127.0.0.1:8000
    python -m impact pause | resume             # stop / allow every agent action and outbox post
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import gate, ledger, sponsor_update, views

ROOT = gate.ROOT

# File name -> (ledger source, key builder, required columns)
SCHEMAS = {
    "service_requests_weekly.csv": ("service_requests_weekly", lambda r: r["week_start"],
                                    ["week_start", "week_end", "requests_received", "requests_fulfilled"]),
    "weekly_operating_totals.csv": ("weekly_operating_totals", lambda r: r["week_start"],
                                    ["week_start", "week_end", "members_active_7d", "gifts_count", "donations_usd"]),
    "volunteer_activity_weekly.csv": ("volunteer_activity_weekly", lambda r: r["week_start"],
                                      ["week_start", "week_end", "roster", "never_activated"]),
    "channel_reach_weekly.csv": ("channel_reach_weekly", lambda r: f"{r['week_start']}|{r['channel']}",
                                 ["week_start", "channel", "audience_size"]),
    "goals.csv": ("goals", lambda r: f"{r['as_of']}|{r['goal_id']}",
                  ["goal_id", "objective", "target", "current", "status", "as_of", "owner_role"]),
}


def read_folder(folder: Path, batch: str) -> list[tuple[str, str, dict]]:
    """Validate and read every recognized CSV in a folder. Clear errors for a person, not a stack trace."""
    if not folder.is_dir():
        sys.exit(f"Not a folder: {folder}. Point me at the folder holding this week's CSV export.")
    found, out = [], []
    for name, (source, key, cols) in SCHEMAS.items():
        p = folder / name
        if not p.exists():
            continue
        found.append(name)
        with open(p, newline="") as f:
            rd = csv.DictReader(f)
            missing = [c for c in cols if c not in (rd.fieldnames or [])]
            if missing:
                sys.exit(f"{name}: missing column(s) {', '.join(missing)}. Expected the same columns as data/impact/dashboard/{name}.")
            keys = set()
            for i, r in enumerate(rd, start=2):
                for c in cols:
                    if (r.get(c) or "").strip() == "" and c not in ("audience_size",):
                        sys.exit(f"{name} line {i}: '{c}' is empty.")
                for c in ("requests_received", "requests_fulfilled"):
                    if c in r and not r[c].strip().isdigit():
                        sys.exit(f"{name} line {i}: '{c}' should be a whole number, got {r[c]!r}.")
                if "requests_received" in r and int(r["requests_fulfilled"]) > int(r["requests_received"]):
                    sys.exit(f"{name} line {i}: more requests fulfilled than received. Check the export.")
                k = key(r)
                if k in keys:
                    sys.exit(f"{name}: {k} appears twice in the same file.")
                keys.add(k)
                out.append((source, k, gate.sanitize(dict(r), set(r.keys()) - gate.ALWAYS_BLOCKED)))
    if not found:
        sys.exit(f"No recognized CSV in {folder}. Expected one or more of: {', '.join(SCHEMAS)}.")
    meta = folder / "drop.json"
    if meta.exists():
        d = json.loads(meta.read_text())
        out.append(("drop_meta", d.get("week_start", batch), {k: d[k] for k in
                    ("week_start", "week_end", "latest_source_date_before", "latest_source_date_after", "source_freshness") if k in d}))
    return out


def cmd_reset():
    if ledger.STATE_DIR.exists():
        shutil.rmtree(ledger.STATE_DIR)
    if views.OUT.exists():
        shutil.rmtree(views.OUT)
    rows = read_folder(gate.DASH, "baseline")
    ledger.append_batch(rows, "baseline-2026-11-29")
    views.build_all()
    print(f"Reset. Baseline loaded ({len(rows)} rows, data through 2026-11-29). Views in impact/out/.")


def cmd_add_day(day: str, received: str, fulfilled: str):
    t0 = time.time()
    try:
        rec, ful = int(received), int(fulfilled)
    except ValueError:
        sys.exit("Usage: python -m impact add-day YYYY-MM-DD RECEIVED FULFILLED (whole numbers)")
    if ful > rec or rec < 0 or ful < 0:
        sys.exit("Fulfilled can't be more than received, and neither can be negative.")
    try:
        ledger.append_batch([("p5_demo_daily", day, {"date": day, "requests_received": rec, "requests_fulfilled": ful})], f"day-{day}")
    except ledger.AlreadyIngested as e:
        print(f"Refused: {day} is {e}. Nothing was double counted.")
        return
    s = views.build_sponsor()
    views.build_leadership()
    print(f"Ingested {day}: {rec} received, {ful} fulfilled.")
    print(f"Sponsor view now: {s['rate_display']} · period {s['period_start']} to {s['period_end']} · latest included date {s['latest_included_date']}")
    print(f"Both views rebuilt from the ledger in {time.time() - t0:.2f}s.")


def cmd_update(folder: str):
    t0 = time.time()
    if not ledger.DB_PATH.exists():
        cmd_reset()
    rows = read_folder(Path(folder), folder)
    weeks = sorted({k.split("|")[0] for s, k, _ in rows if s != "goals" and s != "drop_meta"})
    try:
        at = ledger.append_batch(rows, f"update-{','.join(weeks)}")
    except ledger.AlreadyIngested as e:
        print(f"Refused: this week is {e}.\nNothing was double counted. The views are unchanged.")
        return
    out = views.build_all()
    dec = out["leadership"]["decision"]
    print(f"Ingested {len(rows)} rows for week(s) {', '.join(weeks)} at {at}.")
    if dec:
        print(f"Exception for leadership: {dec['what_changed']}\nDecision: {dec['decision']}\nOwner: {dec['owner']}")
    print(f"Civic survey view: {out['civic']['primary_withheld']} small cell withheld + {out['civic']['complementary_withheld']} complementary; recoverable after audit: {out['civic']['audit_recoverable_after']}")
    print(f"Leadership, sponsor and civic views rebuilt in {time.time() - t0:.2f}s (source update → usable view).")
    ledger.log_event("views_built", {"seconds": round(time.time() - t0, 3)})
    print("Next: python -m impact sponsor-update   (draft, check, you approve)")


def cmd_audit():
    views.build_civic()
    f = views.OUT / "survey_civic_partner.csv"
    print("1) Field allowlist: a record with member_ref is refused ->", end=" ")
    try:
        gate.sanitize({"requests_received": 5, "member_ref": "M-1"})
        print("NOT REFUSED (bug)")
    except gate.DisallowedField:
        print("refused ✓")
    print("2) Pack disclosure scorer on our civic partner export:")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "score_disclosure.py"), str(f)], capture_output=True, text=True)
    print("   " + r.stdout.strip().replace("\n", "\n   "))
    print("3) Unit tests:")
    t = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(ROOT / "impact" / "tests"), "-t", str(ROOT)],
                       capture_output=True, text=True, cwd=ROOT)
    print("   " + (t.stderr.strip().splitlines() or ["?"])[-1])
    sys.exit(0 if r.returncode == 0 and t.returncode == 0 else 1)


def cmd_serve(port: str = "8000"):
    import functools
    import http.server
    views.OUT.mkdir(exist_ok=True)
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(views.OUT))
    print(f"Serving impact/out on http://127.0.0.1:{port}/  (Ctrl+C to stop)")
    http.server.ThreadingHTTPServer(("127.0.0.1", int(port)), h).serve_forever()


def main(argv):
    if not argv:
        print(__doc__)
        return
    cmd, args = argv[0], argv[1:]
    if cmd == "reset":
        cmd_reset()
    elif cmd == "add-day" and len(args) == 3:
        cmd_add_day(*args)
    elif cmd == "update" and len(args) == 1:
        cmd_update(args[0])
    elif cmd == "build":
        views.build_all()
        print("Views rebuilt in impact/out/.")
    elif cmd == "sponsor-update":
        sponsor_update.run()
    elif cmd == "audit":
        cmd_audit()
    elif cmd == "serve":
        cmd_serve(*args[:1])
    elif cmd == "pause":
        sponsor_update.PAUSE_FILE.write_text("Paused: no agent drafts or outbox posts until this file is removed.\n")
        print("Paused. Remove impact/PAUSED (or run: python -m impact resume) to resume.")
    elif cmd == "resume":
        sponsor_update.PAUSE_FILE.unlink(missing_ok=True)
        print("Resumed.")
    elif cmd == "log":
        for e in ledger.events():
            print(e["at"], e["kind"], json.dumps(e["detail"]))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
