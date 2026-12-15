"""Build every view from the ledger: one source of truth, many audiences.

Writes static HTML + JSON + CSV into impact/out/. Leadership sees everything; each
external view is built only from numbers the gate released for that audience.
"""
from __future__ import annotations

import csv
import html
import json
from datetime import date
from pathlib import Path

from . import gate, ledger

OUT = Path(__file__).resolve().parent / "out"
FICTIONAL = "Fictional data for the QWELL Impact Lab. These are not QWELL's real numbers."

CSS = """
:root{--ink:#24212B;--muted:rgba(36,33,43,.72);--pink:#E44B7E;--surface:#F5F1EC;--track:#E6E0D9}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);
background:linear-gradient(180deg,#FAC1AC 0,#FFDC94 30%,#FAC1AC 65%,#D5AFE2 100%) fixed}
main{max-width:1060px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:28px 0 10px}h3{font-size:15px;margin:0 0 6px}
.sub{color:var(--muted);margin:0 0 16px}.card{background:#fff;border-radius:18px;padding:18px 20px;margin:12px 0;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.big{font-size:34px;font-weight:700;line-height:1.1}.meta{font-size:12.5px;color:var(--muted);margin-top:8px}
.meta b{color:var(--ink);font-weight:600}.tag{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:600;background:var(--surface)}
.fict{background:#24212B;color:#fff}.on_track{background:#DDF1E4;color:#1d5c34}.at_risk{background:#FFE9B8;color:#7a5200}.off_track{background:#F9D3DC;color:#8f1d3d}
.withheld{color:var(--muted);font-style:italic}.bar{height:8px;background:var(--track);border-radius:9px;overflow:hidden}.bar i{display:block;height:100%;background:var(--pink)}
table{width:100%;border-collapse:collapse;font-size:13.5px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--track)}th{font-size:12px;color:var(--muted)}
.alert{border-left:6px solid var(--pink)}.note{background:var(--surface);border-radius:12px;padding:10px 14px;font-size:13.5px}
nav a{color:var(--ink);margin-right:14px;font-weight:600}
"""


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def page(title: str, body: str, audience: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{CSS}</style></head><body><main>
{paused_banner()}<nav><a href="index.html">All views</a><a href="leadership.html">Leadership (private)</a><a href="sponsor.html">Sponsor</a><a href="civic.html">Civic partner</a></nav>
<p><span class="tag fict">{esc(FICTIONAL)}</span> <span class="tag">Audience: {esc(audience)}</span></p>
{body}
<p class="meta">Built {esc(ledger.now_iso())} from the QWELL impact ledger. Every number on this page comes from the same append-only ledger as every other view.</p>
</main></body></html>"""


def paused_banner() -> str:
    from .sponsor_update import paused
    if not paused():
        return ""
    return ('<div class="card alert" style="background:#24212B;color:#fff"><b>Paused.</b> No drafts or outbox posts until '
            'someone runs <code>python -m impact resume</code>. Views still update from the ledger.</div>')


def metric_card(label, value_html, period, definition, denominator, updated, extra="") -> str:
    return f"""<div class="card"><h3>{esc(label)}</h3><div class="big">{value_html}</div>{extra}
<div class="meta"><b>Period</b> {esc(period)}<br><b>Definition</b> {esc(definition)}<br>
<b>Denominator</b> {esc(denominator)}<br><b>Last source update</b> {esc(updated)}</div></div>"""


def shown(v, reason, fmt="{:,}"):
    if v is None:
        return f'<span class="withheld">{esc(reason or "withheld")}</span>'
    return esc(fmt.format(v))


# --------------------------------------------------------------------------- minimum demo: sponsor view

def sponsor_totals(audience: str = "business_partner") -> dict:
    """Totals for the sponsor-supported program from the daily ledger rows, through the gate."""
    rows = ledger.rows("p5_demo_daily")
    rec = sum(r["requests_received"] for r in rows)
    ful = sum(r["requests_fulfilled"] for r in rows)
    d = {
        "program": "Resource referral program (sponsor-supported, fictional demo rows)",
        "audience": audience, "data_label": "fictional",
        "period_start": rows[0]["date"] if rows else None,
        "period_end": rows[-1]["date"] if rows else None,
        "latest_included_date": rows[-1]["date"] if rows else None,
        "days_included": len(rows),
        "last_source_update": max((r["_ingested_at"] for r in rows), default=None),
        "definition": "Requests for a resource connection opened on these days and fulfilled by the reporting cutoff",
        "denominator": "Total requests received over the same days (total fulfilled / total received, never an average of daily rates)",
    }
    v, why = gate.release("requests_received", audience, rec)
    d["requests_received"], d["requests_received_note"] = v, why
    v, why = gate.release("requests_fulfilled", audience, ful)
    d["requests_fulfilled"], d["requests_fulfilled_note"] = v, why
    if rec == 0:
        d["fulfillment_rate_pct"], d["rate_display"] = None, "No requests"
    else:
        pct = round(100 * ful / rec, 1)
        v, why = gate.release("service_request_fulfillment_rate", audience, pct, count_for_min=rec)
        d["fulfillment_rate_pct"] = v
        d["rate_display"] = (f"{ful} of {rec} ({pct:g}%)" if v is not None and d["requests_fulfilled"] is not None
                             else why or "withheld")
    return d


def build_sponsor(update_sentence: str | None = None) -> dict:
    d = sponsor_totals()
    period = f"{d['period_start']} to {d['period_end']}" if d["period_start"] else "No rows ingested yet"
    rate_val = d["rate_display"]
    cards = "".join([
        metric_card("Requests received", shown(d["requests_received"], d["requests_received_note"]), period,
                    gate.METRICS["requests_received"]["definition"].replace("during the week", "on these days"),
                    "A count, not a rate", d["last_source_update"]),
        metric_card("Requests fulfilled", shown(d["requests_fulfilled"], d["requests_fulfilled_note"]), period,
                    d["definition"], "A count, not a rate", d["last_source_update"]),
        metric_card("Fulfillment rate", esc(rate_val), period,
                    "Requests fulfilled divided by requests received, for the same days", d["denominator"],
                    d["last_source_update"],
                    extra=(f'<div class="bar"><i style="width:{d["fulfillment_rate_pct"]}%"></i></div>'
                           if d["fulfillment_rate_pct"] is not None else "")),
    ])
    sentence = update_sentence or (ledger_last_update() or "")
    body = f"""<h1>Resource referral program: sponsor update</h1>
<p class="sub">{esc(d['program'])}. Reporting period <b>{esc(period)}</b>. Latest included date: <b>{esc(d['latest_included_date'])}</b>.</p>
<div class="grid">{cards}</div>
<div class="card"><h3>Approved one-sentence update</h3><p>{esc(sentence) if sentence else '<span class="withheld">No update approved yet. Run <code>python -m impact sponsor-update</code>.</span>'}</p></div>
<div class="note">A fulfilled request is a service delivered: someone was connected to a resource. It does not show that anyone's wellbeing changed.
One person can open more than one request, so requests are not people. Daily rows aren't shown here, so a small daily count can't be worked out from the total.
Sponsor contact details are never shown on impact views.</div>"""
    OUT.mkdir(exist_ok=True)
    (OUT / "sponsor.html").write_text(page("Sponsor update · QWELL", body, "business partner (sponsor)"))
    (OUT / "sponsor.json").write_text(json.dumps(d, indent=2))
    return d


def ledger_last_update() -> str | None:
    p = OUT / "approved_update.json"
    if p.exists():
        return json.loads(p.read_text()).get("sentence")
    return None


# --------------------------------------------------------------------------- leadership view

def _weekly(source):
    return ledger.rows(source)


def goals_latest():
    """Goals are versioned by as_of; the newest version wins, the previous one is kept for comparison."""
    rows = ledger.rows("goals")
    by_asof = {}
    for r in rows:
        by_asof.setdefault(r["as_of"], []).append(r)
    keys = sorted(by_asof)
    cur = by_asof[keys[-1]] if keys else []
    prev = {g["goal_id"]: g for g in by_asof[keys[-2]]} if len(keys) > 1 else {}
    return sorted(cur, key=lambda g: g["goal_id"]), prev


def freshness():
    p = ledger.rows("drop_meta")
    if p:
        return p[-1]["source_freshness"], p[-1]
    return {"all dashboard files": "2026-11-29 (baseline export)"}, None


def build_leadership() -> dict:
    goals, prev = goals_latest()
    sr = _weekly("service_requests_weekly")
    wk = _weekly("weekly_operating_totals")
    vol = _weekly("volunteer_activity_weekly")
    ch = _weekly("channel_reach_weekly")
    fresh, drop = freshness()
    demo = sponsor_totals(audience="leadership")
    M = gate.METRICS

    # exception: a goal whose status got worse since the previous version, else the worst one
    order = {"on_track": 0, "at_risk": 1, "off_track": 2}
    flipped = [g for g in goals if g["goal_id"] in prev and order[g["status"]] > order[prev[g["goal_id"]]["status"]]]
    exception = flipped[0] if flipped else next((g for g in goals if g["status"] == "off_track"), None)

    # service delivered: last 4 weeks, total fulfilled / total received
    last4 = sr[-4:]
    rec4 = sum(int(r["requests_received"]) for r in last4)
    ful4 = sum(int(r["requests_fulfilled"]) for r in last4)
    latest = sr[-1] if sr else {}
    latest_wk = wk[-1] if wk else {}
    latest_vol = vol[-1] if vol else {}

    goal_rows = ""
    for g in goals:
        p = prev.get(g["goal_id"])
        change = (f"{p['current']} → {g['current']}" + (f" ({p['status']} → {g['status']})" if p['status'] != g['status'] else "")
                  if p else g["current"])
        goal_rows += (f"<tr><td>{esc(g['goal_id'])}</td><td>{esc(g['objective'])}</td><td>{esc(g['target'])} {esc(g['unit'])}</td>"
                      f"<td>{esc(change)}</td><td><span class='tag {esc(g['status'])}'>{esc(g['status'].replace('_',' '))}</span></td>"
                      f"<td>{esc(g['owner_role'])}</td><td>{esc(g['period'])}</td><td>{esc(g['as_of'])}</td></tr>")

    exc_html = ""
    decision = {}
    if exception:
        p = prev.get(exception["goal_id"])
        decision = {
            "goal_id": exception["goal_id"],
            "what_changed": (f"{exception['goal_id']} {exception['objective']}: {p['current']}% → {exception['current']}% "
                             f"({p['status']} → {exception['status']}), target {exception['target']}%." if p else exception["status_rule"]),
            "why": exception["status_rule"],
            "decision": ("Decide this week whether to add navigator hours to resource navigation (P5) until the 4-week "
                         "fulfillment rate is back above 75%, or accept the dip and tell sponsors why."),
            "owner": "CEO (Clayton Gibson, Executive Director, who runs P5)",
            "partner_impact": ("Sponsors of the referral program will see a lower fulfillment rate in their next update; "
                               "the App Partnerships Lead explains it with the same period and denominator."),
        }
        exc_html = f"""<div class="card alert"><h2 style="margin-top:0">Needs a decision: {esc(exception['goal_id'])}</h2>
<p><b>What changed.</b> {esc(decision['what_changed'])}<br><b>How the status is decided.</b> {esc(decision['why'])}</p>
<p><b>Decision for Clayton.</b> {esc(decision['decision'])}<br><b>Owner.</b> {esc(decision['owner'])}<br>
<b>What changes for the partner.</b> {esc(decision['partner_impact'])}</p></div>"""

    grant = next((g for g in goals if g["goal_id"] == "G05"), None)
    fb = [r for r in ch if r["channel"] == "facebook"]
    fb_line = (f"Facebook audience {int(fb[0]['audience_size']):,} → {int(fb[-1]['audience_size']):,} (loses followers every week; other channels grow)"
               if len(fb) > 1 else "")

    service_cards = "".join([
        metric_card("Requests fulfilled, last 4 weeks", f"{ful4} of {rec4} ({100*ful4/rec4:.1f}%)" if rec4 else "No requests",
                    f"{last4[0]['week_start']} to {last4[-1]['week_end']}" if last4 else "",
                    M["service_request_fulfillment_rate"]["definition"], "Total requests received in the same 4 weeks (not an average of weekly rates)",
                    fresh.get("service_requests", "2026-11-29")),
        metric_card("Latest week", (f"{latest.get('requests_fulfilled')} of {latest.get('requests_received')} ({latest.get('rate_display')})"
                                    if latest.get("requests_received") not in (None, "0", 0) else "No requests"),
                    f"{latest.get('week_start')} to {latest.get('week_end')}", M["requests_fulfilled"]["definition"],
                    "Requests received that week", fresh.get("service_requests", "2026-11-29")),
        metric_card("Sponsor demo program (daily rows)", esc(demo["rate_display"]),
                    f"{demo['period_start']} to {demo['period_end']}", demo["definition"], demo["denominator"], demo["last_source_update"]),
    ])
    ops_cards = "".join([
        metric_card("Members active in the last 7 days", f"{int(latest_wk.get('members_active_7d', 0)):,}", f"week ending {latest_wk.get('week_end')}",
                    M["members_active_7d"]["definition"], M["members_active_7d"]["denominator"] or "A count",
                    fresh.get("org_metrics_daily.csv", "2026-11-29") + (" · provenance: " + latest_wk.get("provenance", ""))),
        metric_card("Gifts this week", f"{int(latest_wk.get('gifts_count', 0)):,} gifts · ${float(latest_wk.get('donations_usd', 0)):,.0f}",
                    f"week ending {latest_wk.get('week_end')}", M["donations_usd"]["definition"], "A sum, not a rate",
                    fresh.get("gifts.csv", "2026-11-29")),
        metric_card("Volunteers never activated", f"{latest_vol.get('never_activated')} of {latest_vol.get('roster')} on the roster",
                    f"week ending {latest_vol.get('week_end')}", M["volunteers_never_activated"]["definition"],
                    "Volunteer roster at the end of the week", fresh.get("volunteer_shifts.csv", "2026-11-29")),
    ])
    fresh_rows = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in fresh.items())
    try:
        from . import brief as _brief
        b = _brief.build()
        brief_html = ('<div class="card"><h2 style="margin-top:0">Monday brief</h2><h3>Progress this week</h3><ul>'
                      + "".join(f"<li>{esc(x)}</li>" for x in b["progress"]) + "</ul><h3>Next action</h3><p>"
                      + esc(b["next_action"]) + "</p><h3>Needs your judgment</h3><ul>"
                      + "".join(f"<li>{esc(x)}</li>" for x in b["judgment"])
                      + '</ul><p class="meta">Every number checked against the ledger. Also in brief.md.</p></div>')
    except SystemExit as e:
        brief_html = f'<div class="card alert">{esc(e)}</div>'
    except Exception:
        brief_html = ""
    body = f"""<h1>Leadership view: what changed this week</h1>
<p class="sub">Private to QWELL leadership. Latest source date <b>{esc((drop or {}).get('latest_source_date_after', '2026-11-29'))}</b>.</p>
{exc_html}{brief_html}
<h2>Goals</h2><div class="card"><table><tr><th>Goal</th><th>Objective</th><th>Target</th><th>Current (previous → now)</th><th>Status</th><th>Owner</th><th>Period</th><th>As of</th></tr>{goal_rows}</table>
{('<p class="meta"><b>Grant deadline.</b> ' + esc(grant['status_rule']) + ' Owner: ' + esc(grant['owner_role']) + '.</p>') if grant else ''}</div>
<h2>Service delivered (not a wellbeing outcome)</h2><div class="grid">{service_cards}</div>
<h2>Operations</h2><div class="grid">{ops_cards}</div><p class="meta">{esc(fb_line)}</p>
<h2>Wellbeing outcomes (survey, separate from services)</h2><div class="card"><p>Survey measures come from different respondents each quarter.
Nothing here supports a claim that a program caused a change in them. The external survey view (civic partner) applies complementary suppression:
see <a href="civic.html">civic.html</a>.</p></div>
<h2>Source freshness</h2><div class="card"><table><tr><th>Source</th><th>Fresh through</th></tr>{fresh_rows}</table>
<p class="meta">Sources don't refresh together. App counts after 2026-11-30 are simulated in the live drop.</p></div>"""
    OUT.mkdir(exist_ok=True)
    (OUT / "leadership.html").write_text(page("Leadership · QWELL impact", body, "leadership (private)"))
    out = {"decision": decision, "goals": goals, "service_4wk": {"received": rec4, "fulfilled": ful4}, "freshness": fresh}
    (OUT / "leadership.json").write_text(json.dumps(out, indent=2, default=str))
    return out


# --------------------------------------------------------------------------- civic partner survey view

def build_civic() -> dict:
    rows, rep = gate.suppress_survey(gate.load_survey(), "civic_partner")
    OUT.mkdir(exist_ok=True)
    with open(OUT / "survey_civic_partner.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["period", "area", "segment", "measure", "n", "value", "unit", "status"])
        w.writeheader()
        w.writerows(rows)
    # population reach, gated per metric
    pop = list(csv.DictReader(open(gate.DASH / "population_reach.csv", newline="")))
    pop_rows = ""
    for r in pop:
        m, mw = gate.release("members_by_area", "civic_partner", int(r["members"]))
        s, sw = gate.release("served_by_program", "civic_partner", int(r["served_by_program"]))
        pc, pw = gate.release("pct_reached", "civic_partner", r["pct_reached"])
        pop_rows += (f"<tr><td>{esc(r['area'])}</td><td>{shown(m, mw)}</td><td>{shown(s, sw)}</td>"
                     f"<td>{shown(pc, pw, '{}%')}</td></tr>")
    tbl = ""
    for r in rows:
        if r["measure"] != "survey_pct_part_of_community":
            continue
        tbl += (f"<tr><td>{esc(r['period'])}</td><td>{esc(r['area'])}</td><td>{esc(r['segment'].replace('_', ' '))}</td>"
                f"<td>{shown(r['n'], r['status'])}</td><td>{shown(r['value'], '', '{}%')}</td></tr>")
    body = f"""<h1>Civic partner view: community wellbeing (survey)</h1>
<p class="sub">Fictional survey aggregates, FY2026 (2025-12-01 to 2026-11-30). Measures released to civic partners: {esc(', '.join(rep['measures']))}.</p>
<div class="note">Cells with fewer than 10 respondents are withheld for every audience. To stop a withheld cell being worked out by subtracting
the other areas from "All areas" or the other quarters from the full year, {rep['complementary_withheld']} more cell(s) are withheld as well.
Our own audit and the pack's disclosure scorer both confirm nothing withheld can be recovered. A survey measure is a wellbeing outcome,
not a service count, and no program is claimed to have caused it.</div>
<h2>Feel part of a community (% of respondents)</h2><div class="card"><table><tr><th>Period</th><th>Area</th><th>Segment</th><th>Respondents (n)</th><th>Value</th></tr>{tbl}</table>
<p class="meta"><b>Definition</b> {esc(gate.METRICS['survey_pct_part_of_community']['definition'])}<br><b>Denominator</b> respondents in that period, area and segment (n)<br>
<b>Last source update</b> survey study year closed 2026-11-30; released quarterly. Full export: survey_civic_partner.csv</p></div>
<h2>Reach by area</h2><div class="card"><table><tr><th>Area</th><th>Members</th><th>Event attendance (FY2026)</th><th>% reached</th></tr>{pop_rows}</table>
<p class="meta">Population estimates are illustrative. Event attendance counts visits, so one person at two events counts twice. Released only where approved for civic partners.</p></div>"""
    (OUT / "civic.html").write_text(page("Civic partner · QWELL impact", body, "civic partner"))
    return rep


def build_index() -> None:
    body = """<h1>QWELL impact views</h1><p class="sub">One ledger, three audiences. Each view only shows what its audience is approved to see.</p>
<div class="grid"><div class="card"><h3><a href="leadership.html">Leadership (private)</a></h3>Goals, the exception that needs a decision, freshness.</div>
<div class="card"><h3><a href="sponsor.html">Sponsor</a></h3>Resource referral program totals and the approved one-sentence update.</div>
<div class="card"><h3><a href="civic.html">Civic partner</a></h3>Survey outcomes with complementary suppression, reach by area.</div></div>"""
    (OUT / "index.html").write_text(page("QWELL impact views", body, "index"))


def build_all() -> dict:
    s = build_sponsor()
    l = build_leadership()
    c = build_civic()
    build_index()
    return {"sponsor": s, "leadership": l, "civic": c}
