"""Audience-safe JSON for the React app (web/). Python stays the privacy boundary.

Each file holds only what that audience may see:
  data/leadership.json  private to QWELL leadership (internal goals, decisions)
  data/sponsor.json     built through gate.release for the business partner audience
  data/civic.json       built through gate.suppress_survey; withheld cells carry no n or value
The civic rows are also written as data/civic_rows.csv so the pack's disclosure scorer can check
exactly what the app renders.
"""
from __future__ import annotations

import csv
import json

from . import gate, ledger, views
from .views import OUT, nice_date, nice_range, nice_ts, role

DATA = OUT / "data"


def _num(x):
    try:
        f = float(x)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return None


def _why(g: dict) -> str:
    cur, tgt = _num(g["current"]), _num(g["target"])
    if cur is None or tgt is None:
        return ""
    if g["unit"] == "percent":
        gap = round(abs(tgt - cur), 1)
        return f"Below the {tgt}% goal by {gap:g} pts" if cur < tgt else f"At or above the {tgt}% goal by {gap:g} pts"
    gap = abs(tgt - cur)
    return (f"{gap:,} {g['unit']} short of the goal of {tgt:,}" if cur < tgt
            else f"{gap:,} {g['unit']} past the goal of {tgt:,}")


def rank_widgets(goals: list[dict], as_of: str | None) -> list[dict]:
    """Order every goal and open grant application from data only:
    off track, then at risk, then grant applications still being prepared (nearest deadline first),
    then on track (closest to its goal first). Grants due within 21 days of the report date count as needing attention."""
    from datetime import date
    out = []
    for g in goals:
        cur, tgt = _num(g["current"]), _num(g["target"])
        dist = abs((cur or 0) - (tgt or 0)) / (tgt or 1)
        rank = {"off_track": 0, "at_risk": 1}.get(g["status"], 3)
        out.append({"kind": "goal", "name": g["objective"], "status": g["status"], "status_label": views.STATUS[g["status"]],
                    "value": cur, "target": tgt, "unit": g["unit"], "owner": role(g["owner_role"]), "due": "",
                    "why": _why(g), "source": "Goals file", "attention": rank < 3, "_k": (rank, dist if rank == 3 else 0, g["goal_id"])})
    if as_of:
        d0 = date.fromisoformat(as_of)
        with open(gate.ROOT / "data" / "org-ops" / "grants.csv", newline="") as f:
            for gr in csv.DictReader(f):
                try:
                    dl = date.fromisoformat(gr["deadline"])
                except ValueError:
                    continue
                if gr["status"] not in ("drafting", "researching") or dl < d0:
                    continue
                days = (dl - d0).days
                out.append({"kind": "grant", "name": f"{gr['funder'].split(' (')[0]} application", "status": "at_risk" if days <= 21 else "upcoming",
                            "status_label": f"Still {gr['status']}", "value": int(gr["amount_usd"]), "target": None, "unit": "usd",
                            "owner": role(gr["owner_role"]), "due": nice_date(gr["deadline"]),
                            "why": f"Due in {days} days ({nice_date(gr['deadline'])}), counted from the report date",
                            "source": "Grants file", "attention": days <= 21, "_k": (2, days, gr["grant_id"])})
    out.sort(key=lambda w: w["_k"])
    for w in out:
        w.pop("_k")
    return out


def leadership() -> dict:
    goals, prev = views.goals_latest()
    sr = ledger.rows("service_requests_weekly")
    wk = ledger.rows("weekly_operating_totals")
    vol = ledger.rows("volunteer_activity_weekly")
    fresh, _ = views.freshness()
    pts = views.rolling_rates(sr)
    lw, pw = (wk[-1], wk[-2]) if len(wk) > 1 else (wk[-1] if wk else {}, {})
    lv, pv = (vol[-1], vol[-2]) if len(vol) > 1 else (vol[-1] if vol else {}, {})
    views.build_leadership()
    kpis = []
    if len(pts) > 1:
        kpis.append({"label": "Requests fulfilled, 4 weeks", "value": pts[-1][1], "unit": "%", "prev": pts[-2][1],
                     "delta_unit": "pts", "good_when": "up", "sub": f"{pts[-1][2]} of {pts[-1][3]} · goal 75%", "spark": [p[1] for p in pts]})
    if lw:
        kpis.append({"label": "Members active, 7 days", "value": int(lw["members_active_7d"]), "unit": "",
                     "prev": int(pw["members_active_7d"]) if pw else None, "delta_unit": "", "good_when": "up",
                     "sub": "Week ending " + nice_date(lw["week_end"]), "spark": [int(r["members_active_7d"]) for r in wk[-12:]]})
        kpis.append({"label": "Gifts this week", "value": round(float(lw["donations_usd"])), "unit": "$",
                     "prev": round(float(pw["donations_usd"])) if pw else None, "delta_unit": "$", "good_when": "up",
                     "sub": f"{int(lw['gifts_count'])} gifts · includes Giving Tuesday", "spark": [round(float(r['donations_usd'])) for r in wk[-12:]]})
    if lv:
        kpis.append({"label": "Roster volunteers with no shift yet (joined since Dec 2025)", "value": int(lv["never_activated"]), "unit": "",
                     "prev": int(pv["never_activated"]) if pv else None, "delta_unit": "", "good_when": "down",
                     "sub": f"of {int(lv['roster'])} on the roster · different from the website-signup pipeline count", "spark": [int(r['never_activated']) for r in vol[-12:]]})
    widgets = rank_widgets(goals, goals[0]["as_of"] if goals else None)
    gl = []
    for g in sorted(goals, key=lambda g: (views.RISK_ORDER[g["status"]], g["goal_id"])):
        p = prev.get(g["goal_id"])
        gl.append({"name": g["objective"], "status": g["status"], "status_label": views.STATUS[g["status"]],
                   "current": _num(g["current"]), "target": _num(g["target"]), "unit": g["unit"],
                   "previous": _num(p["current"]) if p else None, "owner": role(g["owner_role"]),
                   "rule": views.plain(g["status_rule"]), "period": views.plain(g["period"]), "code": g["goal_id"]})
    b = {}
    try:
        from . import brief as _b
        bb = _b.build()
        b = {"progress": bb["progress"]}
    except SystemExit as e:
        b = {"blocked": str(e)}
    return {
        "audience": "QWELL leadership (private)", "data_line": views.data_line(nice_date(goals[0]["as_of"]) if goals else ""),
        "as_of": nice_date(goals[0]["as_of"]) if goals else "", "built": nice_ts(ledger.now_iso()),
        "headline": {"value": pts[-1][1] if pts else None, "goal": 75,
                     "first_time_weeks": len(pts) if pts and not [p for p in pts[:-1] if p[1] is not None and p[1] < 75] else None},
        "kpis": kpis,
        "trend": [{"week_end": nice_date(p[0]), "short": views.date.fromisoformat(p[0]).strftime("%b %-d"),
                   "rate": p[1], "fulfilled": p[2], "received": p[3]} for p in pts],
        "axis_floor": views.axis_floor(pts) if pts else 60,
        "widgets": widgets, "attention": [w for w in widgets if w["attention"]], "goals": gl, "brief": b,
        "freshness": [{"source": k.replace(".csv", "").replace("_", " ").capitalize(), "through": views.fresh_text(v)}
                      for k, v in fresh.items()],
    }


def sponsor() -> dict:
    d = views.sponsor_totals("business_partner")
    return {
        "audience": "a program sponsor", "data_line": views.data_line(nice_date(d["period_end"]) if d["period_end"] else ""), "built": nice_ts(ledger.now_iso()),
        "period": nice_range(d["period_start"], d["period_end"]) if d["period_start"] else "",
        "rate": d["fulfillment_rate_pct"], "rate_display": d["rate_display"],
        "received": d["requests_received"], "fulfilled": d["requests_fulfilled"], "days": d["days_included"],
        "goal": views.program_goal(), "definition": d["definition"], "denominator": d["denominator"],
        "updated": nice_ts(d["last_source_update"]) if d["last_source_update"] else "",
        "approved_sentence": views.ledger_last_update(),
    }


def civic() -> tuple[dict, list[dict]]:
    rows, rep = gate.suppress_survey(gate.load_survey(), "civic_partner")
    with open(gate.DASH / "population_reach.csv", newline="") as f:
        pop = list(csv.DictReader(f))
    reach = []
    for r in pop:
        m, _ = gate.release("members_by_area", "civic_partner", int(r["members"]))
        s, _ = gate.release("served_by_program", "civic_partner", int(r["served_by_program"]))
        pc, pw = gate.release("pct_reached", "civic_partner", r["pct_reached"])
        reach.append({"area": r["area"], "members": m, "served": s, "pct": pc if pw is None else None})
    safe = []
    for r in rows:
        x = dict(r)
        if x["n"] is None:
            x["value"] = None  # the gate already blanks it; make sure the app never gets it
        safe.append(x)
    measures = [{"key": m, "name": views.MEASURE_NAMES.get(m, (m, ""))[0], "explain": views.MEASURE_NAMES.get(m, ("", ""))[1],
                 "darker": views.MEASURE_DIRECTION.get(m, ("a higher value", False))[0]} for m in rep["measures"]]
    return ({"audience": "a civic partner", "data_line": views.data_line("Nov 30, 2026 (study year end)"), "built": nice_ts(ledger.now_iso()),
             "quarters": gate.QUARTERS, "year": gate.YEAR, "all": gate.ALL,
             "segments": views.SEGMENT_NAMES, "measures": measures, "rows": safe, "reach": reach,
             "primary_withheld": rep["primary_withheld"], "complementary_withheld": rep["complementary_withheld"],
             "scale": [{"bg": b, "fg": f} for b, f in views.SCALE]}, safe)


def export() -> list[str]:
    DATA.mkdir(parents=True, exist_ok=True)
    views.build_all()
    c, rows = civic()
    for name, obj in (("leadership", leadership()), ("sponsor", sponsor()), ("civic", c)):
        (DATA / f"{name}.json").write_text(json.dumps(obj, indent=1, default=str))
    with open(DATA / "civic_rows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["period", "area", "segment", "measure", "n", "value", "unit", "status"])
        w.writeheader()
        w.writerows(rows)
    # Download copy for people: same rows, with the data-source line on top. civic_rows.csv stays plain for the scorer.
    with open(DATA / "civic_rows_download.csv", "w", newline="") as f:
        f.write("# " + views.data_line("Nov 30, 2026 (study year end)") + " Small groups withheld.\n")
        w = csv.DictWriter(f, fieldnames=["period", "area", "segment", "measure", "n", "value", "unit", "status"])
        w.writeheader()
        w.writerows(rows)
    return sorted(p.name for p in DATA.iterdir())
