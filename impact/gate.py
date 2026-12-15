"""Privacy gate: release labels, field allowlists and complementary suppression.

Nothing reaches an external view, the log or a model without passing through here.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "data" / "impact" / "dashboard"
EXTERNAL_AUDIENCES = ("civic_partner", "business_partner", "donor", "public")
SURVEY_MIN_N = 10  # research release threshold, applies to every audience


# --------------------------------------------------------------------------- allowlists

class DisallowedField(ValueError):
    """A field that isn't on the allowlist tried to leave the machine or reach a log."""


# The only fields a model ever sees: released aggregates of the sponsor view.
MODEL_FIELDS = {
    "program", "audience", "data_label", "period_start", "period_end", "latest_included_date",
    "requests_received", "requests_fulfilled", "fulfillment_rate_pct", "rate_display",
    "definition", "denominator",
}
# Fields that are never allowed anywhere outside the machine, whatever the allowlist says.
ALWAYS_BLOCKED = {
    "member_ref", "member_id", "free_text", "response_text", "comment", "email", "phone",
    "contact_email", "contact_name", "contact_phone", "address", "name", "respondent_id",
}


def sanitize(record: dict, allowlist: set[str] = MODEL_FIELDS) -> dict:
    """Return the record unchanged if every field is allowlisted; raise otherwise.

    Fails closed: an unknown field is an error, not something silently dropped, so a
    schema change upstream is noticed instead of leaking.
    """
    bad = sorted(k for k in record if k in ALWAYS_BLOCKED or k not in allowlist)
    if bad:
        raise DisallowedField(f"refused: field(s) not on the allowlist: {', '.join(bad)}")
    return dict(record)


# --------------------------------------------------------------------------- release labels

def load_release_labels() -> dict[str, dict]:
    with open(DASH / "release_labels.csv", newline="") as f:
        return {r["metric_key"]: r for r in csv.DictReader(f)}


def load_metric_dictionary() -> dict[str, dict]:
    with open(DASH / "metric_dictionary.csv", newline="") as f:
        return {r["metric_key"]: r for r in csv.DictReader(f)}


LABELS = load_release_labels()
METRICS = load_metric_dictionary()


def allowed(metric: str, audience: str) -> bool:
    """Leadership sees everything; other audiences only approved metrics they're listed for."""
    if audience == "leadership":
        return True
    lab = LABELS.get(metric)
    if not lab:
        return False  # unknown metric: fail closed
    return lab["approval_status"] == "approved" and audience in lab["audiences"].split(";")


def min_cell(metric: str) -> int:
    v = (LABELS.get(metric) or {}).get("min_cell") or "0"
    return int(v)


def release(metric: str, audience: str, value, count_for_min=None):
    """The one function that decides what an audience sees for a number.

    Returns (value_or_None, reason). None means "don't show"; the reason says why, so a
    page can say "withheld to protect people" instead of showing 0.
    """
    if not allowed(metric, audience):
        return None, "not approved for this audience"
    if audience == "leadership":
        return value, ""
    count = value if count_for_min is None else count_for_min
    m = min_cell(metric)
    if m and count is not None and 0 < count < m:
        return None, f"withheld (fewer than {m})"
    return value, ""


# --------------------------------------------------------------------------- survey suppression

QUARTERS = ["FY2026-Q1", "FY2026-Q2", "FY2026-Q3", "FY2026-Q4"]
YEAR = "FY2026"
ALL = "All areas"


def load_survey() -> list[dict]:
    with open(DASH / "survey_aggregates.csv", newline="") as f:
        return list(csv.DictReader(f))


def _groups(areas: list[str], segment: str):
    """Total-and-parts groups along the area and period lines: (total_cell, [part_cells])."""
    periods = QUARTERS + [YEAR]
    for p in periods:
        yield (p, ALL, segment), [(p, a, segment) for a in areas]
    for a in areas + [ALL]:
        yield (YEAR, a, segment), [(q, a, segment) for q in QUARTERS]


def recoverable(hidden: set, known_n: dict, areas: list[str], segments: list[str]) -> dict:
    """Cells in `hidden` whose n can be worked out from what's shown.

    Repeatedly solves any total-and-parts group with exactly one unknown, so chains are
    found too (the same rule the pack's scorer uses). Our own audit, run before export.
    """
    n = {c: v for c, v in known_n.items() if c not in hidden}
    how = {}
    changed = True
    while changed:
        changed = False
        for seg in segments:
            for total, parts in _groups(areas, seg):
                cells = [total] + parts
                unknown = [c for c in cells if c not in n]
                if len(unknown) == 1:
                    u = unknown[0]
                    if u == total:
                        n[u] = sum(n[p] for p in parts)
                    else:
                        n[u] = n[total] - sum(n[p] for p in parts if p != u)
                    how[u] = cells
                    changed = True
    return {c: how[c] for c in hidden if c in n}


def suppress_survey(rows: list[dict], audience: str) -> tuple[list[dict], dict]:
    """Build an external survey view with primary and complementary suppression.

    Primary: any cell with n under the threshold (or withheld in the source).
    Complementary: while a hidden cell can be recovered, hide the smallest sibling in
    the group that gives it away, then audit again. Whole cells are hidden (all
    measures together), because n is the same for every measure of a cell.
    """
    measures = sorted({r["measure"] for r in rows if allowed(r["measure"], audience)})
    segments = ["all_respondents", "housing_insecure"]
    areas = sorted({r["area"] for r in rows if r["area"] != ALL})
    known_n, primary = {}, set()
    for r in rows:
        cell = (r["period"], r["area"], r["segment"])
        if r["n"] in ("", None) or int(r["n"]) < SURVEY_MIN_N:
            primary.add(cell)
        else:
            known_n[cell] = int(r["n"])
    # Complementary: hide a rectangle around each small cell. With (p,a) hidden we also
    # hide (p,a2), (p2,a) and (p2,a2): every row and column total then has two unknowns,
    # so no chain of subtractions can isolate any of them. a2/p2 are the smallest
    # siblings, to lose as little as possible.
    hidden = set(primary)
    complementary = []
    for (p, a, seg) in sorted(primary):
        if p not in QUARTERS or a == ALL:
            raise RuntimeError(f"no rectangle rule for a total cell {p}/{a}; publish coarser totals instead")
        a2 = min((x for x in areas if x != a), key=lambda x: known_n.get((p, x, seg), 10**9))
        p2 = min((q for q in QUARTERS if q != p), key=lambda q: known_n.get((q, a, seg), 10**9) + known_n.get((q, a2, seg), 10**9))
        for c in [(p, a2, seg), (p2, a, seg), (p2, a2, seg)]:
            if c not in hidden:
                hidden.add(c)
                complementary.append(c)
    leaks = recoverable(hidden, {**known_n, **{c: 0 for c in primary}}, areas, segments)
    if leaks:
        raise RuntimeError(f"audit failed: {len(leaks)} hidden cell(s) still recoverable; nothing exported")

    out = []
    for r in rows:
        if r["measure"] not in measures or r["segment"] not in segments:
            continue
        cell = (r["period"], r["area"], r["segment"])
        shown = cell not in hidden
        out.append({
            "period": r["period"], "area": r["area"], "segment": r["segment"], "measure": r["measure"],
            "n": int(r["n"]) if shown else None,
            "value": float(r["value"]) if shown else None,
            "unit": r["unit"],
            "status": "shown" if shown else (
                "withheld (fewer than 10 respondents)" if cell in primary
                else "withheld (so a small group can't be worked out from totals)"),
        })
    report = {
        "audience": audience, "measures": measures,
        "primary_withheld": len(primary), "complementary_withheld": len(complementary),
        "audit_recoverable_after": len(recoverable(hidden, {**known_n, **{c: 0 for c in primary}}, areas, segments)),
    }
    return out, report
