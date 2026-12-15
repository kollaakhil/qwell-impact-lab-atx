"""The React app reads only impact/out/data/*.json. Check those files keep the privacy model."""
import json
from pathlib import Path
import re
import unittest

from impact import export_views, gate, views


class AppData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        export_views.export()
        cls.civic = json.loads((export_views.DATA / "civic.json").read_text())
        cls.raw = {n: (export_views.DATA / f"{n}.json").read_text() for n in ("leadership", "sponsor", "civic")}

    def test_withheld_cells_carry_no_numbers(self):
        withheld = [r for r in self.civic["rows"] if r["status"] != "shown"]
        self.assertTrue(withheld)
        for r in withheld:
            self.assertIsNone(r["n"])
            self.assertIsNone(r["value"])

    def test_no_identifying_fields_in_any_json(self):
        for name, text in self.raw.items():
            for f in ("member_ref", "free_text", "email", "phone"):
                self.assertNotIn(f'"{f}"', text, f"{f} in {name}.json")

    def test_external_files_have_no_internal_codes_or_staff_controls(self):
        for name in ("sponsor", "civic"):
            self.assertIsNone(re.search(r"\b(G0\d|GR00\d|P5|CEO|CRO)\b", self.raw[name]), name)
        views.build_sponsor()
        html = (views.OUT / "sponsor.html").read_text()
        for word in ("Approve", "Queue", "Staff preview", "/api/"):
            self.assertNotIn(word, html)


class FirstPaint(unittest.TestCase):
    """Headline numbers must be right at first paint: the JSON matches the ledger and the app has no count-up."""
    def test_headline_values_match_ledger(self):
        from impact import ledger
        export_views.export()
        d = json.loads((export_views.DATA / "leadership.json").read_text())
        k = {x["label"].split(" (")[0]: x["value"] for x in d["kpis"]}
        sr = ledger.rows("service_requests_weekly")[-4:]
        rec, ful = sum(int(r["requests_received"]) for r in sr), sum(int(r["requests_fulfilled"]) for r in sr)
        self.assertEqual(k["Requests fulfilled, 4 weeks"], round(100 * ful / rec, 1))
        w = ledger.rows("weekly_operating_totals")[-1]
        self.assertEqual(k["Members active, 7 days"], int(w["members_active_7d"]))
        self.assertEqual(k["Gifts this week"], round(float(w["donations_usd"])))
        self.assertEqual(k["Roster volunteers with no shift yet"], int(ledger.rows("volunteer_activity_weekly")[-1]["never_activated"]))
        s = json.loads((export_views.DATA / "sponsor.json").read_text())
        self.assertEqual(s["rate"], views.sponsor_totals("business_partner")["fulfillment_rate_pct"])

    def test_no_count_up_in_the_app(self):
        from pathlib import Path
        src = (Path(__file__).resolve().parents[2] / "web" / "src" / "ui.tsx").read_text()
        self.assertNotIn("requestAnimationFrame", src)
        self.assertIn("isAnimationActive={false}", (Path(__file__).resolve().parents[2] / "web" / "src" / "Leadership.tsx").read_text())


class WidgetOrder(unittest.TestCase):
    """Leadership widgets are ordered from data only: off track, at risk, grant applications still being
    prepared (nearest deadline first), then on track (closest to its goal first)."""
    def test_order(self):
        export_views.export()
        w = json.loads((export_views.DATA / "leadership.json").read_text())["widgets"]
        band = {"off_track": 0, "at_risk": 1}
        keys = [(0 if x["status"] == "off_track" else 1 if x["status"] == "at_risk" and x["kind"] == "goal"
                 else 2 if x["kind"] == "grant" else 3) for x in w]
        self.assertEqual(keys, sorted(keys))
        grants = [x for x in w if x["kind"] == "grant"]
        days = [int(x["why"].split()[2]) for x in grants]
        self.assertEqual(days, sorted(days))
        att = [x for x in w if x["attention"]]
        self.assertEqual(w[:len(att)], att, "everything needing attention comes first")
        for x in att:
            self.assertTrue(x["status"] in band or (x["kind"] == "grant" and int(x["why"].split()[2]) <= 21))


class DataLine(unittest.TestCase):
    """One quiet data-source line, saying the figures are synthetic, on every page and export; no fiction chip in titles."""
    LINE = "Data: QWELL Impact Lab data pack (synthetic)"

    def test_everywhere(self):
        export_views.export()
        for name in ("leadership", "sponsor", "civic"):
            d = json.loads((export_views.DATA / f"{name}.json").read_text())
            self.assertTrue(d["data_line"].startswith(self.LINE), name)
            html = (export_views.views.OUT / f"{name}.html").read_text()
            self.assertIn(self.LINE, html, name)
            self.assertNotIn("Impact Lab sample data", html)
            self.assertNotIn("Fictional", html)
        self.assertTrue((export_views.DATA / "civic_rows_download.csv").read_text().startswith("# " + self.LINE))
        self.assertFalse((export_views.DATA / "civic_rows.csv").read_text().startswith("#"), "scorer copy stays plain")
        app = (Path(__file__).resolve().parents[1] / "app").glob("assets/*.js")
        js = "".join(p.read_text() for p in app)
        self.assertIn("data-line", js)
        self.assertNotIn("Impact Lab sample data", js)
