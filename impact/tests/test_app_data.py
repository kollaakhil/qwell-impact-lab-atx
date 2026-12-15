"""The React app reads only impact/out/data/*.json. Check those files keep the privacy model."""
import json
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
