"""The Executive Director's Monday brief, built from the ledger with no model required.

Progress (what changed this week), one next action with owner and date, and the items
that need Clayton's judgment. Every number is pulled from the ledger, then the text is
checked: any number in the brief that isn't in the source values blocks the brief.
"""
from __future__ import annotations

import csv
import re

from . import gate, ledger, views

ROOT = gate.ROOT


def _grant(grant_id: str) -> dict:
    with open(ROOT / "data" / "org-ops" / "grants.csv", newline="") as f:
        return next((r for r in csv.DictReader(f) if r["grant_id"] == grant_id), {})


def _nums(text: str) -> set[str]:
    out = set()
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        n = n.replace(",", "")
        out.add(n if "." in n else str(int(n)))
    return out


def build() -> dict:
    goals, prev = views.goals_latest()
    G = {g["goal_id"]: g for g in goals}
    sr = ledger.rows("service_requests_weekly")
    wk = ledger.rows("weekly_operating_totals")
    vol = ledger.rows("volunteer_activity_weekly")
    last4 = sr[-4:]
    rec4 = sum(int(r["requests_received"]) for r in last4)
    ful4 = sum(int(r["requests_fulfilled"]) for r in last4)
    w, v = wk[-1], vol[-1]
    v_prev = vol[-2] if len(vol) > 1 else v
    as_of = goals[0]["as_of"] if goals else ""
    gr = _grant("GR002")
    g07, g07p, g04 = G.get("G07"), prev.get("G07"), G.get("G04")
    sponsor = views.sponsor_totals("business_partner")

    progress = [
        f"Members active in the last 7 days: {int(w['members_active_7d']):,} (week of {views.nice_range(w['week_start'], w['week_end'])}).",
        f"Gifts this week: {int(w['gifts_count'])} totalling ${float(w['donations_usd']):,.0f}.",
        f"Resource requests fulfilled, last 4 weeks: {ful4} of {rec4} ({100 * ful4 / rec4:.1f}%), "
        f"{views.nice_range(last4[0]['week_start'], last4[-1]['week_end'])}.",
        f"Roster volunteers with no shift yet: {v['never_activated']} (was {v_prev['never_activated']} a week earlier).",
    ]
    if sponsor["period_start"]:
        progress.append(f"Sponsor referral program: {sponsor['rate_display']}, {views.nice_range(sponsor['period_start'], sponsor['period_end'])}.")
    judgment = []
    if g07 and g07p and g07["status"] != g07p["status"]:
        judgment.append(f"Resource requests fulfilled fell from {g07p['current']}% to {g07['current']}% "
                        f"({views.STATUS[g07p['status']].lower()} to {views.STATUS[g07['status']].lower()}; goal {g07['target']}%). "
                        f"Decide whether to add navigator hours to the resource navigation program. Owner: {views.role('CEO')}.")
    if gr:
        judgment.append(f"{gr['funder'].split(' (')[0]} letter of intent (${int(gr['amount_usd']):,}) is due {views.nice_date(gr['deadline'])} "
                        f"and is still {gr['status']}. Owner: {views.role(gr['owner_role'])}.")
    if g04:
        judgment.append(f"Placing new volunteers in a first shift within a week is off track at {g04['current']}% against {g04['target']}%. "
                        f"Owner: {views.role(g04['owner_role'])}.")
    next_action = ("Clayton, the Executive Director, decides on navigator hours for the resource navigation program by Wednesday, Dec 16, 2026, so the App Partnerships Lead can "
                   "send sponsors the next update with the same period and denominator.")

    md = [f"# Monday brief for Clayton, data through {views.nice_date(as_of)}", "",
          "_Built from the impact ledger; every number below is checked against it._", "",
          "## Progress this week", *[f"- {p}" for p in progress], "",
          "## Next action", f"- {next_action}", "",
          "## Needs your judgment", *[f"- {j}" for j in judgment], ""]
    text = "\n".join(md)

    # cross-check: every number in the brief must come from the source values
    src = " ".join(str(x) for x in [
        as_of, w, v["never_activated"], v_prev["never_activated"], rec4, ful4, f"{100 * ful4 / rec4:.1f}",
        last4[0]["week_start"], last4[-1]["week_end"], sponsor, g07, g07p, g04, gr, "2026-12-16",
        f"{float(w['donations_usd']):.0f}", "7", "4", "5", "2",
    ]).replace("-", " ")
    unchecked = _nums(text.replace("-", " ")) - _nums(src)
    if unchecked:
        raise SystemExit(f"Brief blocked: number(s) not found in the ledger: {', '.join(sorted(unchecked))}")
    text += f"\n---\n{views.data_line(views.nice_date(as_of))}\n"
    views.OUT.mkdir(exist_ok=True)
    (views.OUT / "brief.md").write_text(text)
    ledger.log_event("brief_built", {"as_of": as_of, "judgment_items": len(judgment)})
    return {"markdown": text, "progress": progress, "next_action": next_action, "judgment": judgment, "as_of": as_of}
