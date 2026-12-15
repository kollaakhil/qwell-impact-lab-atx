"""Reuse the approved sponsor number as a track 2 program update, honoring each person's preferences.

The example is Alex (P-ALEX). On 2026-12-08 Alex paused fundraising appeals and kept
program updates. We check GET /contact-preferences for each purpose before drafting.
A program update is drafted and, after a person approves, recorded in the mock outbox.
A fundraising appeal is never drafted, and the outbox's own 409 is shown as proof.
Every decision is written to the ledger, so a replay says "already recorded" instead
of sending twice.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

from . import ledger, sponsor_update, views

API = sponsor_update.MOCK_API
PERSON = "P-ALEX"


def call(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(API + path, method=method, headers={"Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)
    except urllib.error.URLError as e:
        raise SystemExit(f"Mock API not reachable at {API} ({e.reason}). Start it with: python mock-api/server.py")


def run(interactive: bool = True) -> None:
    if sponsor_update.paused():
        print("PAUSED: no drafts, no outbox. Run: python -m impact resume")
        return
    approved = views.OUT / "approved_update.json"
    if not approved.exists():
        raise SystemExit("No approved sponsor number yet. Run: python -m impact sponsor-update (and approve it) first.")
    sentence = json.loads(approved.read_text())["sentence"]

    # Make sure the scenario clock has reached Alex's 2026-12-08 request (it never moves back).
    st, clk = call("GET", "/clock")
    if clk["now"] < "2026-12-08T09:00:00-06:00":
        call("POST", "/clock/advance", {"to": "appeals_paused"})
        st, clk = call("GET", "/clock")
    st, prefs = call("GET", f"/contact-preferences?entity_id={PERSON}")
    ent = prefs["entities"][0]
    status = {p["purpose"]: p for p in ent["preferences"]}
    email = next((p.get("email") for p in ent["preferences"] if p.get("email")), None) or ent.get("email")
    print(f"As of {clk['now']}, {PERSON}'s preferences:")
    for purpose in ("program_updates", "fundraising_appeals"):
        p = status.get(purpose, {})
        print(f"  {purpose}: {p.get('status')} (since {p.get('updated_at')}, {p.get('source')})")

    key = f"{PERSON}|program_updates|{sentence}"
    if ledger.has("donor_update_decisions", key):
        print("\nAlready recorded: this program update was approved for this person before. Nothing sent twice.")
        return

    if status.get("fundraising_appeals", {}).get("status") in ("paused", "opted_out"):
      print("\nFundraising appeal: not drafted, because Alex paused fundraising appeals on 2026-12-08.")
      st, r = call("POST", "/outbox", {"to": email, "channel": "email", "purpose": "fundraising_appeals",
                                     "subject": "Proof check: would an appeal go out?", "body": "Not sent. From QWELL. Unsubscribe any time."})
      print(f"  Proof: the outbox answers {st} ({r.get('reason', r.get('status'))}).")

    if status.get("program_updates", {}).get("status") not in ("opted_in",):
        print("Program update: not drafted; this person hasn't opted in to program updates.")
        return
    body = (f"Hi Alex,\n\nHere's a quick program update from QWELL: {sentence}\n\n"
            "These figures are fictional, for the QWELL Impact Lab demo. You're getting this because you asked for program "
            "updates; we've paused fundraising appeals as you asked. To stop program updates too, reply STOP or unsubscribe "
            "at any time.\n\nFrom QWELL")
    print("\nDraft program update for Alex (purpose program_updates):\n  " + body.replace("\n", "\n  "))
    if not interactive or not sys.stdin.isatty():
        print("\nAwaiting your approval: run `python -m impact donor-update` at a terminal and type y. Nothing was sent.")
        return
    try:
        ans = input("\nApprove recording this program update in the outbox? [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    if ans != "y":
        print("Not approved. Nothing recorded.")
        ledger.log_event("donor_update_rejected", {"person": PERSON})
        return
    st, r = call("POST", "/outbox", {"to": email, "channel": "email", "purpose": "program_updates",
                                     "subject": "A program update from QWELL", "body": body})
    print(f"Outbox: {st} {r.get('id', '')} {r.get('status', r.get('reason', ''))}")
    for w in r.get("warnings", []):
        print("  outbox warning:", w)
    if st == 201:
        ledger.append_batch([("donor_update_decisions", key, {"person": PERSON, "purpose": "program_updates",
                                                               "outbox_id": r["id"]})], "donor-update")
