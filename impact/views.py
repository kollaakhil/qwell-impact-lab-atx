"""Build every view from the ledger: one source of truth, many audiences.

Writes static HTML + JSON + CSV into impact/out/. Leadership sees everything; each
external view is built only from numbers the gate released for that audience.
Stdlib only, offline: charts are inline SVG, no CDNs, one tiny optional script (copy button).
Accessibility: landmarks, skip link, one h1, scoped table headers, status as icon + text,
focus outlines, reduced motion, every chart with a title, description and data table.
"""
from __future__ import annotations

import csv
import html
import json
import re
import shutil
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from . import gate, ledger

OUT = Path(__file__).resolve().parent / "out"
CT = ZoneInfo("America/Chicago")
FICTIONAL = "Fictional data for the QWELL Impact Lab, not QWELL's real numbers"

STATUS = {"on_track": "On track", "at_risk": "At risk", "off_track": "Off track"}
STATUS_ICON = {"on_track": "✓", "at_risk": "!", "off_track": "✕"}
RISK_ORDER = {"off_track": 0, "at_risk": 1, "on_track": 2}
MEASURE_NAMES = {
    "survey_loneliness_mean": ("Loneliness score", "Average score from 3 to 9. Lower is better."),
    "survey_pct_lonely": ("Feel lonely", "Share of respondents scoring 6 or more on the loneliness scale."),
    "survey_pct_part_of_community": ("Feel part of a community", "Share of respondents who agree they feel part of a community."),
    "survey_pct_visited_affirming_business_30d": ("Visited an affirming business", "Share who visited one in the last 30 days."),
    "survey_pct_feel_valued": ("Feel valued", "Share who answered 4 or 5 out of 5."),
}
ROLE_NAMES = {"CEO": "Executive Director (Clayton)", "CRO": "Revenue lead", "CMO": "Marketing lead", "CTO": "Tech lead"}


def role(code: str) -> str:
    return ROLE_NAMES.get(code, code)


SEGMENT_NAMES = {"all_respondents": "All respondents", "housing_insecure": "Respondents with unstable housing"}

# Colours (WCAG contrast checked in impact/tests/test_a11y.py)
INK, MUTED, BG, SURFACE, LINE = "#24212B", "#55505C", "#FBF8F4", "#F3EEE7", "#DDD5CB"
PINK, PINK_TEXT = "#E44B7E", "#B01E57"

CSS = f"""
:root{{--ink:{INK};--muted:{MUTED};--bg:{BG};--surface:{SURFACE};--line:{LINE};--pink:{PINK};--pinkt:{PINK_TEXT};--card:#FFFFFF}}
*{{box-sizing:border-box}}html{{-webkit-text-size-adjust:100%}}
body{{margin:0;font:16px/1.55 "Plus Jakarta Sans",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
a{{color:var(--ink);text-underline-offset:3px}}
:focus-visible{{outline:3px solid var(--pinkt);outline-offset:2px;border-radius:4px}}
.skip{{position:absolute;left:-9999px;top:8px;background:var(--ink);color:#fff;padding:8px 14px;border-radius:8px;z-index:9}}.skip:focus{{left:12px}}
.sr{{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
.wrap{{max-width:1120px;margin:0 auto;padding:0 20px}}
header.site{{background:var(--card);border-bottom:1px solid var(--line)}}
header.site .wrap{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-top:12px;padding-bottom:12px}}
.brand{{display:flex;align-items:center;gap:10px;font-weight:800;font-size:18px;letter-spacing:.02em;text-decoration:none}}.brand img{{width:30px;height:30px}}
nav ul{{list-style:none;margin:0;padding:0;display:flex;gap:4px;flex-wrap:wrap}}
nav a{{display:block;padding:8px 12px;border-radius:999px;text-decoration:none;font-weight:600;color:var(--muted)}}
nav a:hover{{background:var(--surface);color:var(--ink)}}nav a[aria-current=page]{{background:var(--ink);color:#fff}}
main.wrap{{padding:22px 20px 64px}}.chips{{margin-top:18px!important}}
.chips{{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 10px}}
.chip{{display:inline-block;border-radius:999px;padding:3px 12px;font-size:13px;font-weight:600;background:var(--surface);color:var(--muted)}}
.chip.dark{{background:var(--ink);color:#fff}}
h1{{font-size:clamp(28px,4vw,40px);line-height:1.12;margin:4px 0 8px;letter-spacing:-.01em}}
h2{{font-size:22px;line-height:1.25;margin:36px 0 12px}}h3{{font-size:17px;margin:0 0 6px}}
.lede{{font-size:19px;color:var(--muted);margin:0 0 22px;max-width:62ch}}.lede strong{{color:var(--ink)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px 22px;margin:14px 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}}.grid>.card{{margin:0}}
.kicker{{font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0 0 6px}}
.num{{font-size:34px;font-weight:800;line-height:1.1;margin:2px 0 4px;font-variant-numeric:tabular-nums}}
.num small{{font-size:16px;font-weight:600;color:var(--muted)}}
.hero{{font-size:clamp(64px,12vw,112px);font-weight:800;line-height:1;letter-spacing:-.03em;font-variant-numeric:tabular-nums}}
.bar{{height:12px;background:var(--surface);border-radius:99px;overflow:hidden;margin:12px 0 4px;position:relative}}.bar i{{display:block;height:100%;background:var(--ink);border-radius:99px}}
.bar.off_track i,.bar.at_risk i{{background:var(--pinkt)}}.bar b{{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--pinkt)}}
.status{{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;border-radius:999px;padding:3px 12px 3px 4px;font-size:14px;font-weight:700}}
.status i{{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;font-style:normal;font-size:12px;color:#fff}}
.status.off_track{{background:#FBE3EA;color:#7E1238}}.status.off_track i{{background:#7E1238}}
.status.at_risk{{background:#FFF1CC;color:#5C3D00}}.status.at_risk i{{background:#5C3D00}}
.status.on_track{{background:#E3F2E8;color:#17502D}}.status.on_track i{{background:#17502D}}
details.how{{margin-top:10px;font-size:14px;color:var(--muted)}}details.how summary{{cursor:pointer;font-weight:600;color:var(--ink)}}
details.how dl{{margin:8px 0 0;display:grid;grid-template-columns:max-content 1fr;gap:4px 12px}}details.how dt{{font-weight:700;color:var(--ink)}}details.how dd{{margin:0}}
.decide{{border-left:6px solid var(--pinkt)}}
.action h3{{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}}
.due{{font-size:14px;font-weight:700;color:var(--pinkt);white-space:nowrap}}
.owner{{font-size:14px;color:var(--muted)}}
.goal{{display:grid;grid-template-columns:auto 1fr auto;gap:6px 16px;align-items:center;padding:14px 0;border-bottom:1px solid var(--line)}}
.goal:last-child{{border-bottom:0}}.goal .what{{font-weight:650}}.goal .val{{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}}
.goal .val span{{display:block;font-size:13px;font-weight:500;color:var(--muted)}}.goal .full{{grid-column:1/-1}}
table{{width:100%;border-collapse:collapse;font-size:15px}}th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}}
thead th{{font-size:13px;color:var(--muted);font-weight:700}}tbody th{{font-weight:600}}
.scroll{{overflow-x:auto}}
.note{{background:var(--surface);border-radius:14px;padding:14px 18px;color:var(--ink)}}
.paused{{background:var(--ink);color:#fff}}.paused .wrap{{padding:10px 20px}}
blockquote{{margin:0;padding:18px 22px;border-left:6px solid var(--pink);background:var(--surface);border-radius:0 14px 14px 0;font-size:20px;line-height:1.45}}
button{{font:inherit;font-weight:700;border:0;border-radius:999px;padding:10px 18px;background:var(--ink);color:#fff;cursor:pointer;margin-top:12px}}
.sgrid{{min-width:560px;table-layout:fixed}}.sgrid th:first-child{{width:150px}}.sgrid td,.sgrid th{{text-align:center;padding:4px;border:0}}.sgrid th:first-child,.sgrid th[scope=row]{{text-align:left;font-weight:600;white-space:nowrap;padding-right:10px}}
.cell{{border-radius:10px;padding:8px 4px;background:var(--surface);font-weight:750;font-variant-numeric:tabular-nums;line-height:1.2}}
.cell small{{display:block;font-weight:500;color:var(--muted);font-size:12px;margin-top:2px}}
.total .cell{{box-shadow:inset 0 0 0 2px var(--ink)}}
.lock{{background:repeating-linear-gradient(135deg,#ECE6DE 0 6px,#DCD3C7 6px 12px);color:var(--ink);font-size:13px;font-weight:700}}
.lock.prot{{background:repeating-linear-gradient(45deg,#F4E6EC 0 6px,#E6CFD9 6px 12px)}}
.lock svg{{width:14px;height:14px;vertical-align:-2px;margin-right:3px}}
.legend{{display:flex;gap:18px;flex-wrap:wrap;font-size:14px;color:var(--muted);margin-top:10px}}.legend span{{display:inline-flex;align-items:center;gap:6px}}
.legend .sw{{width:36px;height:24px;border-radius:5px;display:inline-block}}.legend .ramp{{display:inline-flex;gap:0}}.legend .ramp .sw{{width:22px;height:16px;border-radius:0}}.legend .ramp .sw:first-child{{border-radius:4px 0 0 4px}}.legend .ramp .sw:last-child{{border-radius:0 4px 4px 0}}
.tabs{{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 4px}}
.tabs input{{position:absolute;opacity:0;width:1px;height:1px}}
.tabs label{{padding:9px 16px;border-radius:999px;border:1px solid var(--line);background:var(--card);font-weight:650;cursor:pointer}}
.tabs input:checked+label{{background:var(--ink);color:#fff;border-color:var(--ink)}}
.tabs input:focus-visible+label{{outline:3px solid var(--pinkt);outline-offset:2px}}
.panels{{flex-basis:100%;min-width:0;max-width:100%}}.grid>*,.card,section{{min-width:0}}main{{overflow-wrap:anywhere}}.panels>section{{display:none}}
{''.join(f"#m{i}:checked~.panels #p{i}{{{{display:block}}}}" for i in range(6)).replace('{{', '{').replace('}}', '}')}
.pass{{color:#17502D;font-weight:800}}
.narrow{{max-width:820px}}main .narrow>section:last-child{{margin-bottom:8px}}.note h3{{margin-top:0}}
.gbar{{padding-bottom:22px}}.gbar .bar{{overflow:visible}}.gbar .bar i{{border-radius:99px}}
.gbar .bar b{{position:absolute;top:-5px;bottom:-5px;width:3px;background:var(--ink);border-radius:2px}}
.gbar .bar em{{position:absolute;top:18px;transform:translateX(-50%);font-style:normal;font-size:13px;font-weight:700;color:var(--ink);white-space:nowrap}}
.gbar.at_risk .bar i,.gbar.off_track .bar i{{background:var(--pinkt)}}
.minis{{display:flex;gap:28px;flex-wrap:wrap;margin-top:6px}}.minis b{{display:block;font-size:24px;font-variant-numeric:tabular-nums}}.minis .kicker{{margin:0}}
.takeaway{{margin:0 0 10px;font-weight:600}}
footer{{border-top:1px solid var(--line);color:var(--muted);font-size:14px;padding:18px 0 30px}}
@media (max-width:640px){{.sgrid{{min-width:480px}}.sgrid th:first-child{{width:104px;white-space:normal}}nav a{{padding:6px 10px}}.goal{{grid-template-columns:1fr}}.goal .val{{text-align:left}}h2{{font-size:20px}}.card{{padding:16px}}}}
@media (prefers-reduced-motion:reduce){{*{{transition:none!important;animation:none!important}}}}
@media print{{header.site,nav,footer,.skip,button,.noprint{{display:none!important}}body{{background:#fff;font-size:12pt}}
.card{{border:1px solid #ccc;break-inside:avoid}}main{{padding:0}}.hero{{font-size:72pt}}details.how{{display:none}}}}
"""

LOCK_SVG = ('<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path fill="currentColor" d="M4 7V5a4 4 0 1 1 8 0v2h1v8H3V7h1zm2 0h4V5a2 2 0 1 0-4 0v2z"/></svg>')

COPY_JS = """<script>
document.querySelectorAll('[data-copy]').forEach(function(b){b.hidden=false;b.addEventListener('click',function(){
var t=document.getElementById(b.getAttribute('data-copy')).innerText;var s=document.getElementById('copy-status');
(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){s.textContent='Copied to clipboard';},
function(){s.textContent='Select the text and copy it';});});});
</script>"""


# --------------------------------------------------------------------------- helpers

def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def plain(text: str) -> str:
    for k, v in STATUS.items():
        text = text.replace(k, v.lower())
    text = text.replace("as_of", "the report date").replace("GR002", "the Capitol Arts Fund letter of intent")
    return re.sub(r"\b(20\d\d-\d\d-\d\d)\b", lambda m: nice_date(m.group(1)), text)


def nice_date(d: str | None) -> str:
    if not d:
        return ""
    try:
        return date.fromisoformat(d[:10]).strftime("%b %-d, %Y")
    except ValueError:
        return d


def nice_range(a: str | None, b: str | None) -> str:
    if not a:
        return ""
    da, db = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
    if da == db:
        return nice_date(a)
    if da.year == db.year and da.month == db.month:
        return f"{da.strftime('%b %-d')}–{db.day}, {db.year}"
    if da.year == db.year:
        return f"{da.strftime('%b %-d')} – {db.strftime('%b %-d')}, {db.year}"
    return f"{nice_date(a)} – {nice_date(b)}"


def nice_ts(ts: str | None) -> str:
    if not ts:
        return ""
    try:
        t = datetime.fromisoformat(ts)
        if t.tzinfo is None:
            t = t.replace(tzinfo=CT)
        t = t.astimezone(CT)
        return t.strftime("%b %-d, %Y, %-I:%M %p").replace("AM", "am").replace("PM", "pm") + " CT"
    except ValueError:
        return ts


def fresh_text(v: str) -> str:
    """'2026-11-30 (app counts ... simulated)' -> 'Through Nov 30, 2026 (app counts ... simulated)'."""
    v = v or ""
    head, rest = v[:10], v[10:].strip()
    try:
        out = "Through " + nice_date(head)
    except Exception:
        return v
    if rest:
        rest = rest.strip("()")
        for iso in set(__import__("re").findall(r"\d{4}-\d{2}-\d{2}", rest)):
            rest = rest.replace(iso, nice_date(iso))
        out += f" ({rest})"
    return out


def status_badge(s: str) -> str:
    return f'<span class="status {esc(s)}"><i aria-hidden="true">{STATUS_ICON[s]}</i>{STATUS[s]}</span>'


def how(period, definition, denominator, source) -> str:
    return (f'<details class="how"><summary>How this is counted</summary><dl>'
            f'<dt>Period</dt><dd>{esc(period)}</dd><dt>Definition</dt><dd>{esc(definition)}</dd>'
            f'<dt>Denominator</dt><dd>{esc(denominator)}</dd><dt>Source</dt><dd>{esc(source)}</dd></dl></details>')


def stat(label, value_html, period, definition, denominator, source, sub="") -> str:
    return (f'<div class="card"><p class="kicker">{esc(label)}</p><div class="num">{value_html}</div>'
            f'{f"<p class=owner>{sub}</p>" if sub else ""}{how(period, definition, denominator, source)}</div>')


def shown(v, reason, fmt="{:,}"):
    if v is None:
        return f'<span class="owner">{esc(reason or "withheld")}</span>'
    return esc(fmt.format(v))


def page(title: str, h1: str, body: str, audience: str, active: str, subtitle: str = "") -> str:
    links = [("index.html", "Overview"), ("leadership.html", "Leadership"), ("sponsor.html", "Sponsor"), ("civic.html", "Civic partner")]
    nav = "".join(f'<li><a href="{h}"{" aria-current=page" if h.startswith(active) else ""}>{t}</a></li>' for h, t in links)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{CSS}</style></head><body>
<a class="skip" href="#content">Skip to content</a>{paused_banner()}
<header class="site"><div class="wrap"><a class="brand" href="index.html"><img src="assets/qwell-logo.png" alt="">QWELL impact</a>
<nav aria-label="Views"><ul>{nav}</ul></nav></div></header>
<main id="content" class="wrap" tabindex="-1">
<div class="chips"><span class="chip dark">{esc(FICTIONAL)}</span><span class="chip">For {esc(audience)}</span></div>
<h1>{h1}</h1>{f'<p class="owner" style="margin:-4px 0 12px;font-weight:600">{subtitle}</p>' if subtitle else ""}
{body}
</main>
<footer><div class="wrap">Built {esc(nice_ts(ledger.now_iso()))} from the QWELL impact ledger. Every view is built from the same append-only record, and each audience sees only what it's approved to see.</div></footer>
</body></html>"""


def paused_banner() -> str:
    from .sponsor_update import paused
    if not paused():
        return ""
    return ('<div class="paused" role="status"><div class="wrap"><b>Paused.</b> No drafts or messages go out until someone resumes. '
            'The views still update.</div></div>')


def copy_assets() -> None:
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    src = gate.ROOT / "brand" / "qwell-logo.png"
    if src.exists():
        shutil.copyfile(src, OUT / "assets" / "qwell-logo.png")


# --------------------------------------------------------------------------- sponsor view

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


def ledger_last_update() -> str | None:
    p = OUT / "approved_update.json"
    if p.exists():
        return json.loads(p.read_text()).get("sentence")
    return None


def program_goal() -> float | None:
    """The resource navigation program's fulfillment goal (G07 target), from the goals file in the ledger."""
    goals, _ = goals_latest()
    g = next((g for g in goals if g["goal_id"] == "G07"), None)
    try:
        return float(g["target"]) if g else None
    except ValueError:
        return None


def goal_bar(value: float, target: float | None, scale_max: float, status: str = "", label: str = "",
             tick_label: str = "") -> str:
    """A progress bar on a fixed 0..scale_max scale, with a labelled tick at the goal."""
    w = max(0.0, min(100.0, 100 * value / scale_max)) if scale_max else 0
    tick = ""
    if target is not None and scale_max:
        tx = max(0.0, min(100.0, 100 * target / scale_max))
        tick = (f'<b style="left:calc({tx:.1f}% - 1px)" aria-hidden="true"></b>'
                f'<em style="left:{tx:.1f}%" aria-hidden="true">{esc(tick_label)}</em>')
    return (f'<div class="gbar {esc(status)}" role="img" aria-label="{esc(label)}"><div class="bar"><i style="width:{w:.1f}%"></i>{tick}</div></div>')


def build_sponsor(update_sentence: str | None = None) -> dict:
    d = sponsor_totals()
    period = nice_range(d["period_start"], d["period_end"]) if d["period_start"] else ""
    sentence = update_sentence or ledger_last_update()
    pct = d["fulfillment_rate_pct"]
    goal = program_goal()
    src = "Updated " + nice_ts(d["last_source_update"]) if d["last_source_update"] else "No data yet"
    if not d["period_start"]:
        hero = '<p class="lede">No days have been reported for this program yet.</p>'
    elif pct is None:
        hero = f'<div class="hero" style="font-size:48px">{esc(d["rate_display"])}</div><p class="lede">{esc(period)}</p>'
    else:
        vs = ""
        if goal is not None:
            gap = round(goal - pct, 1)
            vs = (f' That is <strong>below the program\'s {goal:g}% goal</strong>, by {gap:g} points.' if gap > 0
                  else f' That meets the program\'s {goal:g}% goal.')
        hero = (f'<p class="kicker">Requests fulfilled</p><div class="hero">{pct:g}%</div>'
                f'<p class="lede" style="margin:10px 0 0"><strong>{d["requests_fulfilled"]} of {d["requests_received"]}</strong> '
                f'requests for a resource connection were fulfilled, {esc(period)}.{vs}</p>'
                + goal_bar(pct, goal, 100, "at_risk" if goal and pct < goal else "",
                           f"{pct:g} percent fulfilled; the goal is {goal:g} percent" if goal else f"{pct:g} percent fulfilled",
                           f"Goal {goal:g}%" if goal else "")
                + '<div class="minis">'
                f'<div><span class="kicker">Received</span><b>{shown(d["requests_received"], d["requests_received_note"])}</b></div>'
                f'<div><span class="kicker">Fulfilled</span><b>{shown(d["requests_fulfilled"], d["requests_fulfilled_note"])}</b></div>'
                f'<div><span class="kicker">Days included</span><b>{d["days_included"]}</b></div></div>')
    quote = (f'<blockquote id="update-text">{esc(sentence)}</blockquote>'
             '<button type="button" data-copy="update-text" hidden>Copy update</button><span id="copy-status" class="sr" aria-live="polite"></span>'
             '<p class="owner" style="margin:8px 0 0">Approved by a person at QWELL before it appeared here.</p>'
             if sentence else '<p class="lede" style="margin:0">Update pending QWELL approval.</p>')
    body = f"""<div class="narrow"><p class="lede">A program update from QWELL for the sponsor of our resource referral program.</p>
<section class="card" aria-labelledby="h-result"><h2 id="h-result" class="sr">Result</h2>{hero}
{how(period, "Requests fulfilled divided by requests received, for the same days", d["denominator"], src)}</section>
<section class="card" aria-labelledby="h-update"><h2 id="h-update" style="margin-top:0">In one sentence</h2>{quote}</section>
<section aria-labelledby="h-means"><h2 id="h-means">What this means, and what it doesn't</h2>
<div class="grid"><div class="note"><h3>It means</h3>People who asked for help were connected to a resource, such as housing or legal help, by the reporting cutoff.</div>
<div class="note"><h3>It doesn't mean</h3>That anyone's wellbeing changed, or that requests equal people: one person can ask for more than one thing.
Daily figures aren't shown, so a small day can't be worked out from the total.</div></div></section></div>
{COPY_JS if sentence else ""}"""
    OUT.mkdir(exist_ok=True)
    copy_assets()
    (OUT / "sponsor.html").write_text(page("Sponsor update · QWELL", "Your support at work: resource referrals", body,
                                           "a program sponsor", "sponsor"))
    d["program_goal_pct"] = goal
    (OUT / "sponsor.json").write_text(json.dumps(d, indent=2))
    return d


# --------------------------------------------------------------------------- leadership view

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


def rolling_rates(sr: list[dict], window: int = 4, last: int = 12):
    """Trailing 4-week fulfillment rate = total fulfilled / total received (never averaged weekly rates)."""
    pts = []
    for i in range(window - 1, len(sr)):
        w = sr[i - window + 1:i + 1]
        rec = sum(int(r["requests_received"]) for r in w)
        ful = sum(int(r["requests_fulfilled"]) for r in w)
        pts.append((sr[i]["week_end"], round(100 * ful / rec, 1) if rec else None, ful, rec))
    return pts[-last:]


def axis_floor(pts) -> float:
    vals = [p[1] for p in pts if p[1] is not None]
    return min(60.0, (min(vals) // 10) * 10) if vals else 60.0


def trend_svg(pts, target: float = 75.0) -> str:
    W, H, L, R, T, B = 760, 260, 46, 24, 20, 40
    vals = [p[1] for p in pts if p[1] is not None]
    lo = axis_floor(pts)
    hi = 100.0
    xs = lambda i: L + i * (W - L - R) / max(1, len(pts) - 1)
    ys = lambda v: T + (hi - v) * (H - T - B) / (hi - lo)
    grid = "".join(f'<line x1="{L}" x2="{W-R}" y1="{ys(v):.1f}" y2="{ys(v):.1f}" stroke="{LINE}"/>'
                   f'<text x="{L-8}" y="{ys(v)+4:.1f}" font-size="13" text-anchor="end" fill="{MUTED}">{v:.0f}%</text>'
                   for v in range(int(lo), 101, 10))
    tgt = (f'<line x1="{L}" x2="{W-R}" y1="{ys(target):.1f}" y2="{ys(target):.1f}" stroke="{PINK_TEXT}" stroke-width="2" stroke-dasharray="7 6"/>'
           f'<text x="{L+8}" y="{ys(target)-8:.1f}" font-size="13" font-weight="700" fill="{PINK_TEXT}">Goal: {target:.0f}%</text>')
    good = [(i, p) for i, p in enumerate(pts) if p[1] is not None]
    path = " ".join(f"{'M' if k == 0 else 'L'}{xs(i):.1f},{ys(p[1]):.1f}" for k, (i, p) in enumerate(good))
    dots = "".join(f'<circle cx="{xs(i):.1f}" cy="{ys(p[1]):.1f}" r="{7 if i == len(pts) - 1 else 4}" '
                   f'fill="{PINK_TEXT if p[1] < target else INK}" stroke="#fff" stroke-width="2"/>' for i, p in good)
    lab = ""
    if len(good) >= 2:
        (i1, p1), (i2, p2) = good[-2], good[-1]
        lab = (f'<text x="{xs(i1):.1f}" y="{ys(p1[1])-14:.1f}" font-size="14" text-anchor="middle" fill="{INK}">{p1[1]}%</text>'
               f'<text x="{xs(i2)-12:.1f}" y="{ys(p2[1])+26:.1f}" font-size="18" font-weight="800" text-anchor="end" fill="{PINK_TEXT}">{p2[1]}%</text>')
    xl = "".join(f'<text x="{xs(i):.1f}" y="{H-14}" font-size="13" text-anchor="middle" fill="{MUTED}">'
                 f'{date.fromisoformat(p[0]).strftime("%b %-d")}</text>'
                 for i, p in enumerate(pts) if (len(pts) - 1 - i) % 2 == 0)
    desc = (f"Four-week fulfillment rate for the {len(pts)} weeks ending {nice_date(pts[-1][0])}. "
            f"It was {pts[-2][1]}% the week before and is {pts[-1][1]}% now, below the {target:.0f}% goal.")
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-labelledby="chart-t chart-d">'
            f'<title id="chart-t">Resource requests fulfilled, 4-week rate</title><desc id="chart-d">{esc(desc)}</desc>'
            f'{grid}{tgt}<path d="{path}" fill="none" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>{dots}{lab}{xl}</svg>')


def chart_table(pts) -> str:
    rows = "".join(f"<tr><th scope=row>{esc(nice_date(p[0]))}</th><td>{p[2]} of {p[3]}</td><td>{p[1]}%</td></tr>" for p in pts)
    return ('<details class="how"><summary>Show the numbers behind this chart</summary><div class="scroll"><table>'
            '<thead><tr><th scope=col>4 weeks ending</th><th scope=col>Fulfilled of received</th><th scope=col>Rate</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></details>')


def _progress(g) -> str:
    try:
        cur, tgt = float(g["current"]), float(g["target"])
    except ValueError:
        return ""
    pctu = g["unit"] == "percent"
    scale = 100.0 if pctu else max(tgt, cur) * 1.1
    unit = "%" if pctu else f" {g['unit']}"
    tick = f"Goal {g['target']}%" if pctu else f"Goal {_n(g['target'])}"
    return '<div class="full">' + goal_bar(cur, tgt, scale, g["status"],
                                           f"{_n(g['current'])}{unit} against a goal of {_n(g['target'])}{unit}", tick) + "</div>"


def _n(x: str) -> str:
    try:
        return f"{int(x):,}"
    except ValueError:
        return x


def _goal_row(g, p) -> str:
    pctu = g["unit"] == "percent"
    unit = "%" if pctu else ""
    goal_txt = f"goal {g['target']}%" if pctu else f"goal {_n(g['target'])} {g['unit']}"
    prev_txt = (f"was {_n(p['current'])}{unit}" if p and p["current"] != g["current"] else "no change")
    if p and p["status"] != g["status"]:
        prev_txt += f", {STATUS[p['status']].lower()}"
    return (f'<div class="goal">{status_badge(g["status"])}<div class="what">{esc(g["objective"])}'
            f'<div class="owner">Owner: {esc(role(g["owner_role"]))}</div></div>'
            f'<div class="val">{esc(_n(g["current"]))}{esc(unit)} <span>{esc(goal_txt)} · {esc(prev_txt)}</span></div>'
            f'{_progress(g)}<div class="full">{how(plain(g["period"]), g["objective"], plain(g["status_rule"]), f"Goals file, recomputed with each weekly export (goal {g['goal_id']})")}</div></div>')


def build_leadership() -> dict:
    goals, prev = goals_latest()
    sr = ledger.rows("service_requests_weekly")
    wk = ledger.rows("weekly_operating_totals")
    vol = ledger.rows("volunteer_activity_weekly")
    ch = ledger.rows("channel_reach_weekly")
    fresh, drop = freshness()
    demo = sponsor_totals(audience="leadership")
    M = gate.METRICS
    as_of = goals[0]["as_of"] if goals else ""

    flipped = [g for g in goals if g["goal_id"] in prev and RISK_ORDER[g["status"]] < RISK_ORDER[prev[g["goal_id"]]["status"]]]
    exception = flipped[0] if flipped else next((g for g in goals if g["status"] == "off_track"), None)
    last4 = sr[-4:]
    rec4 = sum(int(r["requests_received"]) for r in last4)
    ful4 = sum(int(r["requests_fulfilled"]) for r in last4)
    latest = sr[-1] if sr else {}
    latest_wk = wk[-1] if wk else {}
    latest_vol = vol[-1] if vol else {}
    pts = rolling_rates(sr)

    decision = {}
    if exception:
        p = prev.get(exception["goal_id"])
        decision = {
            "goal_id": exception["goal_id"],
            "what_changed": (f"{exception['objective']}: {p['current']}% → {exception['current']}% "
                             f"({STATUS[p['status']].lower()} → {STATUS[exception['status']].lower()}), goal {exception['target']}%."
                             if p else exception["status_rule"]),
            "why": exception["status_rule"],
            "decision": ("Decide this week whether to add navigator hours to the resource navigation program until the 4-week "
                         "fulfillment rate is back above 75%, or accept the dip and tell sponsors why."),
            "owner": "Executive Director (Clayton Gibson, who runs the resource navigation program)",
            "due": "2026-12-16",
            "partner_impact": ("Sponsors of the referral program will see a lower fulfillment rate in their next update; "
                               "the App Partnerships Lead explains it with the same period and denominator."),
        }

    # headline
    headline = ""
    if pts and pts[-1][1] is not None and len(pts) > 1:
        below_before = [p for p in pts[:-1] if p[1] is not None and p[1] < 75]
        streak = "" if below_before else f" for the first time in {len(pts)} weeks"
        headline = (f'<p class="lede">Resource requests fulfilled fell below the 75% goal{streak}, to '
                    f'<strong>{pts[-1][1]}%</strong>. <strong>Three things need your decision this week.</strong></p>')

    # decide this week
    from .brief import _grant
    gr = _grant("GR002")
    g04 = next((g for g in goals if g["goal_id"] == "G04"), None)
    actions = []
    if decision:
        actions.append(("Add navigator hours to resource navigation?", decision["decision"], role("CEO"), decision["due"],
                        f"4-week rate {pts[-1][2]} of {pts[-1][3]} requests ({pts[-1][1]}%), goal 75%." if pts else ""))
    if gr:
        actions.append((f"Submit the {gr['funder'].split(' (')[0]} letter of intent", f"A ${int(gr['amount_usd']):,} application, still {gr['status']}. "
                        "The board approved applying on Nov 30.", role(gr["owner_role"]), gr["deadline"], ""))
    if g04 and g04["status"] == "off_track":
        actions.append(("Get new volunteers to a first shift within a week",
                        f"{g04['current']}% did, against a goal of {g04['target']}%. The volunteer signup pipeline shows where they wait.",
                        role(g04["owner_role"]), "", g04["status_rule"].split(". ")[0] + "."))
    action_html = "".join(
        f'<div class="card action decide"><h3><span>{esc(t)}</span>'
        f'{f"<span class=due>Due {esc(nice_date(due))}</span>" if due else "<span class=due>This week</span>"}</h3>'
        f'<p style="margin:4px 0">{esc(body)}</p><p class="owner">Owner: {esc(owner)}{(" · " + esc(extra)) if extra else ""}</p></div>'
        for t, body, owner, due, extra in actions)

    chart = ""
    if exception and exception["goal_id"] == "G07" and pts:
        chart = (f'<section class="card" aria-labelledby="h-trend"><h2 id="h-trend" style="margin-top:0">Resource requests fulfilled, '
                 f'4-week rate</h2>{trend_svg(pts)}<p class="owner" style="margin:2px 0 0">Vertical axis starts at {axis_floor(pts):g}%, not zero. Dashed line: the 75% goal.</p>{chart_table(pts)}'
                 f'{how(nice_range(last4[0]["week_start"], last4[-1]["week_end"]), M["service_request_fulfillment_rate"]["definition"], "Total requests received in the same 4 weeks. Never an average of weekly rates.", fresh_text(fresh.get("service_requests", "2026-11-29")))}'
                 '</section>')

    attention = [g for g in goals if g["status"] != "on_track"]
    on_track = [g for g in goals if g["status"] == "on_track"]
    attention.sort(key=lambda g: (RISK_ORDER[g["status"]], g["goal_id"]))
    goals_html = (f'<section aria-labelledby="h-goals"><h2 id="h-goals">Goals that need attention</h2>'
                  f'<div class="card">{"".join(_goal_row(g, prev.get(g["goal_id"])) for g in attention)}</div>'
                  f'<details class="card"><summary><b>{len(on_track)} goals on track</b> <span class="owner">(show)</span></summary>'
                  f'{"".join(_goal_row(g, prev.get(g["goal_id"])) for g in on_track)}</details></section>')

    try:
        from . import brief as _brief
        b = _brief.build()
        brief_html = ('<section aria-labelledby="h-brief"><h2 id="h-brief">Monday brief</h2><div class="card">'
                      '<h3>Progress this week</h3><ul>' + "".join(f"<li>{esc(x)}</li>" for x in b["progress"]) + "</ul>"
                      f'<h3>Next action</h3><p>{esc(b["next_action"])}</p>'
                      '<p class="owner">Every number is checked against the ledger before the brief is written. Also saved as brief.md.</p></div></section>')
    except SystemExit as e:
        brief_html = f'<div class="card decide" role="alert">{esc(e)}</div>'
    except Exception:
        brief_html = ""

    sr_src = fresh_text(fresh.get("service_requests", "2026-11-29"))
    simulated = " Includes simulated app counts after Nov 30." if "simulated" in latest_wk.get("provenance", "") else ""
    fb = [r for r in ch if r["channel"] == "facebook"]
    numbers = "".join([
        stat("Requests fulfilled this week",
             (f"{latest.get('requests_fulfilled')} <small>of {latest.get('requests_received')} · {latest.get('rate_display')}</small>"
              if str(latest.get("requests_received")) not in ("None", "0") else "No requests"),
             nice_range(latest.get("week_start"), latest.get("week_end")), M["requests_fulfilled"]["definition"],
             "Requests received that week", sr_src, sub="A service delivered, not a wellbeing outcome"),
        stat("Sponsor referral program", esc(demo["rate_display"]),
             nice_range(demo["period_start"], demo["period_end"]) if demo["period_start"] else "", demo["definition"],
             "Total requests received over the same days", "Updated " + nice_ts(demo["last_source_update"]) if demo["last_source_update"] else "",
             sub=nice_range(demo["period_start"], demo["period_end"]) if demo["period_start"] else ""),
        stat("Members active in the last 7 days", f"{int(latest_wk.get('members_active_7d', 0)):,}",
             "Week ending " + nice_date(latest_wk.get("week_end")), M["members_active_7d"]["definition"], "A count of members",
             fresh_text(fresh.get("org_metrics_daily.csv", "2026-11-29")) + simulated),
        stat("Gifts this week", f"${float(latest_wk.get('donations_usd', 0)):,.0f} <small>{int(latest_wk.get('gifts_count', 0))} gifts</small>",
             "Week ending " + nice_date(latest_wk.get("week_end")), M["donations_usd"]["definition"], "A sum, not a rate",
             fresh_text(fresh.get("gifts.csv", "2026-11-29")), sub="Includes Giving Tuesday, Dec 1" if latest_wk.get("week_start") == "2026-11-30" else ""),
        stat("Roster volunteers with no shift yet", f"{latest_vol.get('never_activated')} <small>of {latest_vol.get('roster')}</small>",
             "Week ending " + nice_date(latest_vol.get("week_end")),
             "Volunteers on the roster who joined since Dec 1, 2025 and have no checked-in shift. The volunteer signup pipeline counts "
             "web signups instead (65 of 84 never activated), so the two numbers describe different groups.",
             "Everyone on the volunteer roster", fresh_text(fresh.get("volunteer_shifts.csv", "2026-11-29"))),
        stat("Facebook followers", f"{int(fb[-1]['audience_size']):,} <small>from {int(fb[0]['audience_size']):,}</small>" if len(fb) > 1 else "",
             ("Weeks starting " + nice_range(fb[0]["week_start"], fb[-1]["week_start"])) if fb else "", "Followers at the end of the week",
             "A count", fresh_text(fresh.get("channels", "2026-11-29")), sub="Losing followers every week while other channels grow"),
    ])
    fresh_rows = "".join(f"<tr><th scope=row>{esc(k.replace('.csv', '').replace('_', ' ').capitalize())}</th><td>{esc(fresh_text(v))}</td></tr>"
                         for k, v in fresh.items())
    body = f"""{headline}
{chart}
<section aria-labelledby="h-decide"><h2 id="h-decide">Decide this week</h2>{action_html}</section>
{goals_html}
<section aria-labelledby="h-numbers"><h2 id="h-numbers">This week's numbers</h2><div class="grid">{numbers}</div></section>
<section aria-labelledby="h-outcomes"><h2 id="h-outcomes">Wellbeing outcomes</h2><div class="note">Survey results come from different people
each quarter, and nothing here claims a program caused a change in them. See them with small groups protected in the
<a href="civic.html">civic partner view</a>.</div></section>
{brief_html}
<section aria-labelledby="h-fresh"><h2 id="h-fresh">How fresh each source is</h2><div class="card scroll"><table>
<thead><tr><th scope=col>Source</th><th scope=col>Fresh through</th></tr></thead><tbody>{fresh_rows}</tbody></table>
<p class="owner">Sources don't refresh together. App counts after Nov 30 are simulated in this week's export.</p></div></section>"""
    OUT.mkdir(exist_ok=True)
    copy_assets()
    (OUT / "leadership.html").write_text(page("Leadership · QWELL impact", "What changed this week",
                                              body, "QWELL leadership (private)", "leadership",
                                              subtitle=f"Private to QWELL leadership · data through {esc(nice_date(as_of))}"))
    out = {"decision": decision, "goals": goals, "service_4wk": {"received": rec4, "fulfilled": ful4}, "freshness": fresh}
    (OUT / "leadership.json").write_text(json.dumps(out, indent=2, default=str))
    return out


# --------------------------------------------------------------------------- civic partner survey view

SCALE = [("#F4EFF8", INK), ("#E2D5EE", INK), ("#C9B2E0", INK), ("#7A529F", "#FFFFFF"), ("#4B2E6B", "#FFFFFF")]
MEASURE_DIRECTION = {  # what "darker" means, and whether higher is worse
    "survey_loneliness_mean": ("higher loneliness score", True),
    "survey_pct_lonely": ("more people feeling lonely", True),
    "survey_pct_part_of_community": ("more people feeling part of a community", False),
    "survey_pct_visited_affirming_business_30d": ("more people visiting an affirming business", False),
    "survey_pct_feel_valued": ("more people feeling valued", False),
}


def _shade(v: float, lo: float, hi: float) -> tuple[str, str]:
    if hi <= lo:
        return SCALE[2]
    k = min(len(SCALE) - 1, int((v - lo) / (hi - lo) * len(SCALE)))
    return SCALE[k]


def _fmt(v: float, pct: str) -> str:
    return f"{v:.{1 if pct else 2}f}{pct}"


def _survey_grid(rows: list[dict], measure: str, segment: str, caption: str) -> str:
    periods = gate.QUARTERS + [gate.YEAR]
    areas = sorted({r["area"] for r in rows if r["area"] != gate.ALL}) + [gate.ALL]
    by = {(r["period"], r["area"]): r for r in rows if r["measure"] == measure and r["segment"] == segment}
    pct = "%" if "pct" in measure else ""
    # colour domain from PUBLISHED cells only, so a withheld value can't shape the scale
    pub = [r["value"] for r in by.values() if r["n"] is not None]
    lo, hi = (min(pub), max(pub)) if pub else (0, 0)
    head = "".join(f"<th scope=col>{esc(p.replace('FY2026-', '').replace('FY2026', 'Full year'))}</th>" for p in periods)
    body = ""
    for a in areas:
        tds = ""
        for p in periods:
            r = by.get((p, a))
            if not r:
                tds += "<td></td>"
            elif r["n"] is None:
                small = "fewer" in r["status"]
                tds += (f'<td><div class="cell lock{"" if small else " prot"}">{LOCK_SVG}Withheld'
                        f'<small>{"fewer than 10" if small else "protects a small group"}</small></div></td>')
            else:
                bg, fg = _shade(r["value"], lo, hi)
                tds += (f'<td><div class="cell" style="background:{bg};color:{fg}">{_fmt(r["value"], pct)}'
                        f'<small style="color:{fg}">{r["n"]:,} people</small></div></td>')
        body += f'<tr class="{"total" if a == gate.ALL else ""}"><th scope=row>{esc(a)}</th>{tds}</tr>'
    # one-line takeaway from published full-year area cells
    yr = [(r["value"], r["area"]) for (p, a), r in by.items() if p == gate.YEAR and a != gate.ALL and r["n"] is not None]
    take = ""
    if len(yr) >= 2:
        (vmax, amax), (vmin, amin) = max(yr), min(yr)
        take = (f'<p class="takeaway">Full year: highest in {esc(amax)} ({_fmt(vmax, pct)}), '
                f'lowest in {esc(amin)} ({_fmt(vmin, pct)}).</p>')
    elif pub:
        take = '<p class="takeaway">Full-year results by area are withheld for this group to protect small numbers.</p>'
    what, _worse = MEASURE_DIRECTION.get(measure, ("a higher value", False))
    ramp = "".join(f'<span class="sw" style="background:{c}"></span>' for c, _ in SCALE)
    legend = (f'<div class="legend"><span>Lighter</span><span class="ramp" aria-hidden="true">{ramp}</span>'
              f'<span>Darker = {esc(what)}</span><span>Scale: {_fmt(lo, pct)} to {_fmt(hi, pct)}, shown cells only</span></div>')
    return (f'{take}<div class="scroll"><table class="sgrid"><caption class="sr">{esc(caption)}</caption>'
            f'<thead><tr><th scope=col>Area</th>{head}</tr></thead><tbody>{body}</tbody></table></div>{legend}')


def build_civic() -> dict:
    rows, rep = gate.suppress_survey(gate.load_survey(), "civic_partner")
    OUT.mkdir(exist_ok=True)
    copy_assets()
    with open(OUT / "survey_civic_partner.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["period", "area", "segment", "measure", "n", "value", "unit", "status"])
        w.writeheader()
        w.writerows(rows)
    with open(gate.DASH / "population_reach.csv", newline="") as f:
        pop = list(csv.DictReader(f))
    pop_rows = ""
    for r in pop:
        m, mw = gate.release("members_by_area", "civic_partner", int(r["members"]))
        s, sw = gate.release("served_by_program", "civic_partner", int(r["served_by_program"]))
        pc, pw = gate.release("pct_reached", "civic_partner", r["pct_reached"])
        pop_rows += (f"<tr><th scope=row>{esc(r['area'])}</th><td>{shown(m, mw)}</td><td>{shown(s, sw)}</td>"
                     f"<td>{shown(pc, 'Not yet approved for sharing' if pw else '', '{}%')}</td></tr>")
    tabs, panels = "", ""
    for i, measure in enumerate(rep["measures"]):
        name, expl = MEASURE_NAMES.get(measure, (measure, ""))
        tabs += f'<input type="radio" name="measure" id="m{i}"{" checked" if i == 0 else ""}><label for="m{i}">{esc(name)}</label>'
        panels += (f'<section id="p{i}" aria-labelledby="h-p{i}"><h2 id="h-p{i}">{esc(name)}</h2><p class="owner">{esc(expl)} '
                   'Rows are areas of Greater Austin; columns are quarters of the study year.</p>'
                   + "".join(f'<div class="card"><h3>{esc(SEGMENT_NAMES[seg])}</h3>'
                             f'{_survey_grid(rows, measure, seg, name + ", " + SEGMENT_NAMES[seg])}</div>'
                             for seg in ("all_respondents", "housing_insecure")) + "</section>")
    summary = (f'<section class="card" aria-labelledby="h-protect"><h2 id="h-protect" style="margin-top:0">How small groups are protected</h2>'
               f'<p style="margin:0"><strong>{rep["primary_withheld"]} cell is withheld because fewer than 10 people answered</strong>, '
               f'plus <strong>{rep["complementary_withheld"]} more</strong> so it can\'t be worked out by subtracting from the totals. '
               f'Disclosure check: <span class="pass">passed</span>.</p>'
               '<div class="legend"><span><span class="sw lock"></span>Withheld: fewer than 10 people answered</span>'
               '<span><span class="sw lock prot"></span>Withheld to protect a small group</span>'
               '<span><span class="sw" style="box-shadow:inset 0 0 0 2px #24212B"></span>Greater Austin total (outlined)</span></div></section>')
    body = f"""<p class="lede">Fictional survey results for our civic partners. Study year Dec 1, 2025 – Nov 30, 2026, released quarterly.</p>
{summary}
<h2>Choose a measure</h2>
<div class="tabs">{tabs}<div class="panels">{panels}</div></div>
<div class="note">These are wellbeing outcomes from survey respondents, not counts of services, and no program is claimed to have caused them.
Different people answer each quarter.</div>
<section aria-labelledby="h-reach"><h2 id="h-reach">Reach by area</h2><div class="card scroll"><table>
<thead><tr><th scope=col>Area</th><th scope=col>Members</th><th scope=col>Event attendance, study year</th><th scope=col>Share reached</th></tr></thead>
<tbody>{pop_rows}</tbody></table>
<p class="owner">Population estimates are illustrative. Event attendance counts visits, so one person at two events counts twice.
The Northern suburbs have members and survey respondents but no events yet.</p></div></section>"""
    (OUT / "civic.html").write_text(page("Civic partner · QWELL impact", "Community wellbeing in Greater Austin", body,
                                         "a civic partner", "civic"))
    return rep


def build_index() -> None:
    body = """<p class="lede">One weekly update feeds three views. Each audience sees only what it's approved to see, and every number comes from the same record.</p>
<div class="grid"><a class="card" href="leadership.html" style="text-decoration:none"><p class="kicker">Private</p><h2 style="margin:0">Leadership</h2>
<p>What changed, what to decide this week, goals by risk, the Monday brief.</p></a>
<a class="card" href="sponsor.html" style="text-decoration:none"><p class="kicker">External</p><h2 style="margin:0">Sponsor</h2>
<p>A one-page update with the approved sentence, ready to send or print.</p></a>
<a class="card" href="civic.html" style="text-decoration:none"><p class="kicker">External</p><h2 style="margin:0">Civic partner</h2>
<p>Wellbeing results by area and quarter, with small groups protected.</p></a></div>"""
    copy_assets()
    (OUT / "index.html").write_text(page("QWELL impact views", "QWELL impact", body, "the QWELL team", "index"))


def build_all() -> dict:
    s = build_sponsor()
    l = build_leadership()
    c = build_civic()
    build_index()
    return {"sponsor": s, "leadership": l, "civic": c}
