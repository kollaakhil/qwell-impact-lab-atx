"""Draft the one-sentence sponsor update, check every number, a person approves, then outbox.

Claude (Haiku) only ever sees the sponsor view's released aggregates, passed through
gate.sanitize. With no API key, or if Claude writes a number that isn't on the view,
the update falls back to a template sentence built from the same numbers.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from . import gate, ledger, views

MODEL = "claude-haiku-5-5"
PRICE_PER_MILLION = {"input": 0.10, "output": 0.50}  # USD, Claude Haiku 5.5 list price (starter/README.md)
MOCK_API = os.environ.get("QWELL_MOCK_API", "http://127.0.0.1:8787")
PAUSE_FILE = Path(__file__).resolve().parent / "PAUSED"
USAGE = ledger.STATE_DIR / "usage.jsonl"
FAKE_SPONSOR_INBOX = "sponsor-updates@referral-sponsor.example"  # fake address; real contacts never leave the CRM

SYSTEM = ("You write for QWELL, an LGBTQIA+ community nonprofit in Austin. Warm, plain and direct. "
          "Write exactly one sentence for a program sponsor. Use only numbers given to you, with the same "
          "period and denominator. Say requests were fulfilled; never claim wellbeing improved or that the "
          "program caused an outcome. Don't mention individual people.")


def paused() -> bool:
    return PAUSE_FILE.exists() or os.environ.get("QWELL_IMPACT_PAUSED") == "1"


def _nice(d: str) -> str:
    y, m, dd = (int(x) for x in d.split("-"))
    return date(y, m, dd).strftime("%B %-d, %Y")


def template_sentence(v: dict) -> str:
    if v["requests_received"] in (None, 0):
        return (f"From {_nice(v['period_start'])} to {_nice(v['period_end'])}, the resource referral program "
                f"you support had no requests.")
    return (f"From {_nice(v['period_start'])} to {_nice(v['period_end'])}, the resource referral program you support "
            f"fulfilled {v['requests_fulfilled']} of {v['requests_received']} requests for a resource connection "
            f"({v['fulfillment_rate_pct']:g}%).")


def numbers(text: str) -> set[str]:
    out = set()
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        n = n.replace(",", "")
        out.add(str(float(n)).rstrip("0").rstrip(".") if "." in n else n)
    return out


def allowed_numbers(v: dict) -> set[str]:
    txt = " ".join(str(v.get(k)) for k in ("requests_received", "requests_fulfilled", "fulfillment_rate_pct",
                                          "period_start", "period_end", "latest_included_date"))
    s = numbers(txt.replace("-", " "))
    for k in ("period_start", "period_end"):
        if v.get(k):
            y, m, d = v[k].split("-")
            s |= {str(int(d)), str(int(m)), y}
    return s


def ask_claude(payload: dict):
    try:
        import anthropic
    except ImportError:
        return None, None, "anthropic SDK not installed"
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None, None, "no ANTHROPIC_API_KEY ($0 AI budget mode)"
    client = anthropic.Anthropic()
    try:
        r = client.messages.create(
            model=MODEL, max_tokens=300, system=SYSTEM,
            thinking={"type": "disabled"},  # one sentence: no thinking budget needed
            messages=[{"role": "user", "content": "Released sponsor-view numbers (JSON):\n" + json.dumps(payload)}],
        )
    except Exception as e:  # any API problem: fall back, never block the person
        return None, None, f"Claude API unavailable ({type(e).__name__})"
    text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip()
    if r.stop_reason != "end_turn" or not text:
        return None, r.usage, f"Claude stopped early ({r.stop_reason}); rejected"
    return text, r.usage, ""


def draft() -> dict:
    v = views.sponsor_totals("business_partner")
    if not v["period_start"]:
        raise SystemExit("Nothing ingested for the sponsor program yet. Run: python -m impact add-day 2026-12-07 12 9")
    payload = gate.sanitize({k: v[k] for k in gate.MODEL_FIELDS if k in v})
    text, usage, why = ask_claude(payload)
    source, cost, tokens = "template", 0.0, None
    if text:
        extra = numbers(text) - allowed_numbers(v)
        if extra:
            why = f"Claude wrote number(s) not on the view: {', '.join(sorted(extra))}; rejected"
            text = None
        elif len(re.findall(r"[.!?](\s|$)", text)) > 1:
            why = "Claude wrote more than one sentence; rejected"
            text = None
        else:
            source = MODEL
    if usage is not None:
        tokens = {"input": usage.input_tokens, "output": usage.output_tokens}
        cost = (usage.input_tokens * PRICE_PER_MILLION["input"] + usage.output_tokens * PRICE_PER_MILLION["output"]) / 1e6
        ledger.STATE_DIR.mkdir(exist_ok=True)
        with open(USAGE, "a") as f:
            f.write(json.dumps({"at": ledger.now_iso(), "model": MODEL, **tokens, "usd": cost}) + "\n")
    sentence = text or template_sentence(v)
    return {"sentence": sentence, "source": source, "fallback_reason": why, "tokens": tokens, "usd": cost, "view": v}


def post_outbox(sentence: str, v: dict) -> tuple[int, dict]:
    body = (f"{sentence}\n\nPeriod: "
            f"{views.nice_range(v['period_start'], v['period_end'])}; rate = requests fulfilled / requests received.\n\n"
            "From QWELL. To stop receiving program updates, reply STOP or unsubscribe at any time.\n\n"
            + views.data_line(views.nice_date(v["period_end"])))
    req = urllib.request.Request(MOCK_API + "/outbox", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"to": FAKE_SPONSOR_INBOX, "channel": "email", "purpose": "program_updates",
                                                  "subject": f"Program update: resource referrals through {views.nice_date(v['period_end'])}",
                                                  "body": body}).encode())
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)
    except urllib.error.URLError as e:
        return 0, {"error": f"mock API not reachable at {MOCK_API} ({e.reason}); start it with: python mock-api/server.py"}


def run(interactive: bool = True) -> dict:
    if paused():
        print("PAUSED: impact/PAUSED exists (or QWELL_IMPACT_PAUSED=1). No drafting, no outbox. Remove it to resume.")
        return {"paused": True}
    d = draft()
    print("\nDraft sponsor update:\n  " + d["sentence"])
    print(f"  written by: {d['source']}" + (f"  (fallback: {d['fallback_reason']})" if d["fallback_reason"] else ""))
    print("  every number checked against the sponsor view: yes")
    if d["tokens"]:
        print(f"  tokens: {d['tokens']['input']} in, {d['tokens']['output']} out · cost ${d['usd']:.5f}")
    else:
        print("  tokens: 0 · cost $0.00000")
    if not interactive or not sys.stdin.isatty():
        print("\nNot approved: a person must approve at an interactive terminal. Nothing was sent.")
        ledger.log_event("update_not_approved", {"reason": "non-interactive"})
        return d
    try:
        ans = input("\nApprove this update for the sponsor view and the outbox? [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    if ans != "y":
        print("Not approved. Nothing changed.")
        ledger.log_event("update_rejected", {"by": "person"})
        return d
    if paused():
        print("PAUSED while waiting. Nothing sent.")
        return d
    views.OUT.mkdir(exist_ok=True)
    (views.OUT / "approved_update.json").write_text(json.dumps({"sentence": d["sentence"], "approved_at": ledger.now_iso(),
                                                                "source": d["source"]}, indent=2))
    md = (f"**Program update: resource referrals ({views.nice_range(d['view']['period_start'], d['view']['period_end'])})**\n\n"
          f"{d['sentence']}\n\n_Rate = requests fulfilled / requests received over the same days. From QWELL; reply STOP to "
          f"opt out of program updates._\n\n---\n{views.data_line(views.nice_date(d['view']['period_end']))}\n")
    (views.OUT / "sponsor_update.md").write_text(md)
    views.build_sponsor(d["sentence"])
    status, resp = post_outbox(d["sentence"], d["view"])
    if status == 201:
        print(f"Recorded in the mock outbox as {resp['id']} (status {resp['status']}; never delivered).")
        for w in resp.get("warnings", []):
            print("  outbox warning:", w)
    else:
        print(f"Outbox did not record it ({status}): {resp}")
    ledger.log_event("update_approved", {"source": d["source"], "outbox_status": status})
    print("Ready to paste: impact/out/sponsor_update.md")
    return d
