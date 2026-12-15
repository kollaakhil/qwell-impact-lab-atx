"""Staff server: `python -m impact serve`. Bound to 127.0.0.1 only.

Serves the static views (impact/out), the React app (impact/app) and a few staff-only actions:
  POST /api/decide            record a leadership decision (append-only), draft any follow-up into the queue
  POST /api/queue/<id>/approve  a person approves a draft -> mock outbox only (never delivered); idempotent
  POST /api/queue/<id>/discard
  GET  /api/sponsor/draft      the checked sponsor sentence;  POST /api/sponsor/approve  a person approves it
Every POST is refused while impact/PAUSED exists. Replays send nothing twice: decisions and resolutions are
keyed rows in the ledger, which refuses a repeated key.
"""
from __future__ import annotations

import http.server
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from . import ledger, sponsor_update, views

APP = Path(__file__).resolve().parent / "app"
ACTIONS = os.environ.get("IMPACT_ACTIONS") == "1"   # off by default: dashboards only
OWNER_INBOX = {"Executive Director (Clayton)": "executive-director@qwell-staff.example",
               "Revenue lead": "revenue-lead@qwell-staff.example", "Marketing lead": "marketing-lead@qwell-staff.example",
               "Tech lead": "tech-lead@qwell-staff.example"}
OPT_OUT = "From QWELL. To stop receiving program updates, reply STOP at any time."


def _actions() -> dict:
    p = views.OUT / "data" / "leadership.json"
    return {a["id"]: a for a in json.loads(p.read_text())["actions"]} if p.exists() else {}


def _drafts(a: dict, choice: str) -> list[dict]:
    owner_to = OWNER_INBOX.get(a["owner"], "staff@qwell-staff.example")
    if choice == "Accept the dip and tell sponsors":
        return [{"to": sponsor_update.FAKE_SPONSOR_INBOX, "purpose": "program_updates",
                 "subject": "Program update: resource referrals",
                 "body": ("Thank you for supporting resource referrals. Over the four weeks ending Dec 6, 2026, we fulfilled "
                          f"{a['evidence'].replace('4-week rate ', '').split(', goal')[0]} for a resource connection, "
                          "below our 75% goal. We are watching it closely and will share the next update with the same period "
                          f"and denominator.\n\n{OPT_OUT}")}]
    if choice in ("Add navigator hours", "Notify owner"):
        what = "add navigator hours to the resource navigation program" if choice == "Add navigator hours" else a["title"].lower()
        return [{"to": owner_to, "purpose": "direct_reply", "subject": f"Decision needed or made: {a['title']}",
                 "body": (f"Hi, this is a note from the QWELL impact dashboard. Leadership chose to {what}. "
                          f"{a['body']} Due: {a['due']}.\n\nFrom QWELL.")}]
    return []


def _queue() -> list[dict]:
    resolved = {r["id"]: r["state"] for r in ledger.rows("queue_resolutions")}
    return [{**r, "state": resolved.get(r["id"], "waiting")} for r in ledger.rows("action_queue")]


def _post_outbox(item: dict) -> tuple[int, dict]:
    req = urllib.request.Request(sponsor_update.MOCK_API + "/outbox", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"to": item["to"], "channel": "email", "purpose": item["purpose"],
                                                  "subject": item["subject"], "body": item["body"]}).encode())
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)
    except urllib.error.URLError as e:
        return 0, {"error": f"mock API not reachable ({e.reason}); start it with: python mock-api/server.py"}


def _refresh() -> None:
    from . import export_views
    export_views.export()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(views.OUT), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        # Pages and data change on every rebuild; never let a browser show a stale build in a demo.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def translate_path(self, path):
        if path.split("?")[0].startswith("/app/") or path.split("?")[0] == "/app":
            rel = path.split("?")[0][len("/app"):].lstrip("/") or "index.html"
            return str(APP / rel)
        return super().translate_path(path)

    def _json(self, code: int, obj: dict):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/status":
            return self._json(200, {"paused": sponsor_update.paused(), "actions": ACTIONS,
                                   "queue": sum(1 for i in _queue() if i["state"] == "waiting") if ACTIONS else 0})
        if p == "/api/decisions":
            return self._json(200, {"decisions": {r["action_id"]: r["choice"] for r in ledger.rows("decisions")}})
        if p == "/api/queue":
            return self._json(200, {"items": _queue()})
        if p.startswith("/api/") and p != "/api/status" and not ACTIONS:
            return self._json(403, {"error": "Actions are off."})
        if p == "/api/sponsor/draft":
            if sponsor_update.paused():
                return self._json(423, {"error": "Paused: no drafts while QWELL has paused agent actions."})
            return self._json(200, {"sentence": sponsor_update.draft()["sentence"]})
        return super().do_GET()

    def do_POST(self):
        if not ACTIONS:
            return self._json(403, {"error": "Actions are off. Start the server with IMPACT_ACTIONS=1 to turn them on."})
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return self._json(403, {"error": "Staff actions only from this computer."})
        if sponsor_update.paused():
            return self._json(423, {"error": "Paused: nothing is recorded or sent until someone runs python -m impact resume."})
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        p = self.path.split("?")[0]
        if p == "/api/decide":
            a = _actions().get(body.get("action_id", ""))
            if not a or body.get("choice") not in a["choices"]:
                return self._json(400, {"error": "Unknown decision."})
            at = views.nice_ts(ledger.now_iso())
            try:
                ledger.append_batch([("decisions", a["id"], {"action_id": a["id"], "choice": body["choice"],
                                                              "by": a["owner"], "at": at})], f"decision-{a['id']}")
            except ledger.AlreadyIngested:
                return self._json(200, {"message": "Already decided. Nothing recorded twice."})
            drafts = _drafts(a, body["choice"])
            if drafts:
                ledger.append_batch([("action_queue", f"{a['id']}-{i}", {"id": f"{a['id']}-{i}", "from_action": body["choice"], **d})
                                     for i, d in enumerate(drafts)], f"queue-{a['id']}")
            return self._json(200, {"message": f"Recorded “{body['choice']}” at {at}." + (" A draft is waiting in the action queue for your approval." if drafts else "")})
        if p.startswith("/api/queue/"):
            _, _, _, qid, what = p.split("/")
            item = next((i for i in _queue() if i["id"] == qid), None)
            if not item:
                return self._json(404, {"error": "No such draft."})
            if item["state"] != "waiting":
                return self._json(200, {"message": "Already sent to the mock outbox. Nothing sent twice." if item["state"] == "sent" else "Already discarded."})
            if what == "discard":
                ledger.append_batch([("queue_resolutions", qid, {"id": qid, "state": "discarded"})], f"discard-{qid}")
                return self._json(200, {"message": "Discarded. Nothing was sent."})
            status, resp = _post_outbox(item)
            if status != 201:
                return self._json(409 if status == 409 else 502, {"error": f"The mock outbox refused it ({status}): {resp.get('error') or resp}"})
            ledger.append_batch([("queue_resolutions", qid, {"id": qid, "state": "sent", "outbox_id": resp.get("id")})], f"send-{qid}")
            return self._json(200, {"message": f"Recorded in the mock outbox as {resp.get('id')} (never delivered)."})
        if p == "/api/sponsor/approve":
            if views.ledger_last_update():
                return self._json(200, {"sentence": views.ledger_last_update(), "message": "Already approved. Nothing sent twice."})
            d = sponsor_update.draft()
            (views.OUT / "approved_update.json").write_text(json.dumps({"sentence": d["sentence"], "approved_at": ledger.now_iso(),
                                                                        "source": d["source"], "approved_in": "staff dashboard"}, indent=2))
            views.build_sponsor(d["sentence"])
            status, resp = sponsor_update.post_outbox(d["sentence"], d["view"])
            ledger.log_event("update_approved", {"source": d["source"], "outbox_status": status, "via": "staff dashboard"})
            _refresh()
            msg = (f"Approved. Recorded in the mock outbox as {resp.get('id')} (never delivered)." if status == 201
                   else f"Approved for the page; the mock outbox did not record it ({status}).")
            return self._json(200, {"sentence": d["sentence"], "message": msg})
        return self._json(404, {"error": "Not found"})


def serve(port: int = 8000) -> None:
    views.OUT.mkdir(exist_ok=True)
    _refresh()
    print(f"Staff server on http://127.0.0.1:{port}/app/  (static views at /leadership.html; Ctrl+C to stop)")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
