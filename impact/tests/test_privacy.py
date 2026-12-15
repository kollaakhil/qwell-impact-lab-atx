"""Privacy and ledger tests. Run: python -m unittest discover -s impact/tests -t ."""
import unittest

from impact import gate, views


class Allowlist(unittest.TestCase):
    def test_member_ref_refused(self):
        with self.assertRaises(gate.DisallowedField):
            gate.sanitize({"requests_received": 5, "member_ref": "M-0001"})

    def test_free_text_refused_even_if_allowlisted(self):
        with self.assertRaises(gate.DisallowedField):
            gate.sanitize({"free_text": "hello"}, allowlist={"free_text"})

    def test_unknown_field_fails_closed(self):
        with self.assertRaises(gate.DisallowedField):
            gate.sanitize({"sponsor_contact": "x"})

    def test_released_fields_pass(self):
        self.assertEqual(gate.sanitize({"requests_received": 25}), {"requests_received": 25})


class ReleaseGate(unittest.TestCase):
    def test_small_count_withheld_not_zero(self):
        v, why = gate.release("requests_fulfilled", "business_partner", 3)
        self.assertIsNone(v)
        self.assertIn("withheld", why)

    def test_internal_only_not_released(self):
        v, why = gate.release("volunteers_never_activated", "public", 11)
        self.assertIsNone(v)

    def test_leadership_sees_all(self):
        self.assertEqual(gate.release("volunteers_never_activated", "leadership", 11)[0], 11)

    def test_unknown_metric_fails_closed(self):
        self.assertIsNone(gate.release("made_up_metric", "public", 99)[0])


class Survey(unittest.TestCase):
    def test_no_hidden_cell_recoverable(self):
        rows, rep = gate.suppress_survey(gate.load_survey(), "civic_partner")
        self.assertEqual(rep["audit_recoverable_after"], 0)
        self.assertGreaterEqual(rep["complementary_withheld"], 1)

    def test_internal_measure_never_exported(self):
        rows, _ = gate.suppress_survey(gate.load_survey(), "civic_partner")
        self.assertNotIn("survey_pct_feel_valued", {r["measure"] for r in rows})


class Rate(unittest.TestCase):
    def test_zero_requests(self):
        from impact import sponsor_update
        v = {"requests_received": 0, "period_start": "2025-12-29", "period_end": "2026-01-04"}
        self.assertIn("no requests", sponsor_update.template_sentence(v))


if __name__ == "__main__":
    unittest.main()
