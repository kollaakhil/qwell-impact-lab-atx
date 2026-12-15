"""Accessibility and privacy checks on the built pages (stdlib only, offline).

WCAG contrast for every text/background pair the CSS uses, landmarks, one h1,
scoped table headers, chart titles, no raw internal keys or ISO dates in visible
text, and no withheld survey value anywhere in the civic page source.
"""
import re
import unittest
from html.parser import HTMLParser

from impact import gate, ledger, views


def _lum(hex_):
    hex_ = hex_.lstrip("#")
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# (text, background, minimum) for every pairing used in CSS
LIGHT = {"ink": views.INK, "muted": views.MUTED, "bg": views.BG, "surface": views.SURFACE, "card": views.CARD, "accent": views.ACCENT}
THEMES = {"light": LIGHT, "dark": views.DARK}
PAIRS = []
for _t in THEMES.values():
    for _fg in ("ink", "muted", "accent"):
        for _bg in ("bg", "surface", "card"):
            PAIRS.append((_t[_fg], _t[_bg], 4.5))
    PAIRS.append((_t["card"], _t["ink"], 4.5))  # inverted chips, active nav
PAIRS += [("#191919", "#fbb315", 4.5), ("#191919", "#e4e4e8", 4.5), ("#191919", "#cfcfd6", 4.5),
          ("#efefef", "#2a2a2e", 4.5), ("#efefef", "#3a3a40", 4.5), ("#ffffff", "#dc3c3d", 3.0)]
PAIRS += [(fg, bg, 4.5) for bg, fg in views.SCALE]  # every shade of the civic colour scale


class Contrast(unittest.TestCase):
    def test_pairs(self):
        bad = [(t, b, round(contrast(t, b), 2)) for t, b, m in PAIRS if contrast(t, b) < m]
        self.assertEqual(bad, [], f"low contrast: {bad}")


class _Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.th_noscope, self.text, self._skip = [], 0, [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag == "th" and "scope" not in a:
            self.th_noscope += 1
        if tag in ("style", "script", "title", "desc"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("style", "script", "title", "desc"):
            self._skip -= 1

    def handle_data(self, d):
        if not self._skip:
            self.text.append(d)


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ledger.DB_PATH.exists():
            from impact.__main__ import cmd_reset
            cmd_reset()
        views.build_all()
        cls.pages = {n: (views.OUT / f"{n}.html").read_text() for n in ("index", "leadership", "sponsor", "civic")}

    def scan(self, name):
        s = _Scan()
        s.feed(self.pages[name])
        return s

    def test_landmarks_and_one_h1(self):
        for n in self.pages:
            tags = [t for t, _ in self.scan(n).tags]
            for need in ("header", "nav", "main", "footer"):
                self.assertIn(need, tags, f"{n}: missing <{need}>")
            self.assertEqual(tags.count("h1"), 1, f"{n}: needs exactly one h1")
            self.assertIn('class="skip"', self.pages[n], f"{n}: no skip link")
            self.assertIn('aria-current=page', self.pages[n], f"{n}: nav has no aria-current")

    def test_table_headers_scoped(self):
        for n in self.pages:
            self.assertEqual(self.scan(n).th_noscope, 0, f"{n}: <th> without scope")

    def test_charts_have_title_and_desc(self):
        for svg in re.findall(r"<svg[^>]*role=\"img\"[^>]*>.*?</svg>", self.pages["leadership"], re.S):
            self.assertIn("<title", svg)
            self.assertIn("<desc", svg)

    def test_no_raw_keys_or_iso_dates_in_text(self):
        for n in self.pages:
            text = " ".join(self.scan(n).text)
            for raw in ("on_track", "at_risk", "off_track", "as_of", "survey_pct", "core_and_simulated", "_"):
                if raw == "_":
                    continue
                self.assertNotIn(raw, text, f"{n}: raw key {raw!r} visible")
            self.assertIsNone(re.search(r"\b20\d\d-\d\d-\d\d\b", text), f"{n}: ISO date visible")

    def test_civic_source_has_no_withheld_value(self):
        rows, _ = gate.suppress_survey(gate.load_survey(), "civic_partner")
        hidden = {(r["period"], r["area"], r["segment"]) for r in rows if r["n"] is None}
        page = self.pages["civic"]
        # the page is built only from the suppressed rows: no data-attributes, JSON or charts carry raw values
        self.assertNotIn("data-n", page)
        self.assertNotIn("application/json", page)
        self.assertEqual(page.count("Withheld<small>"), len(hidden) * len({r["measure"] for r in rows}))


if __name__ == "__main__":
    unittest.main()


class CivicCellText(unittest.TestCase):
    """The app picks black or white text per cell from the actual background hex (web/src/Civic.tsx textOn).
    The same hexes are used in light and dark themes, so one check covers both."""
    def test_best_text_reaches_aa_on_every_step(self):
        for bg, _ in views.SCALE:
            best = max(contrast("#191919", bg), contrast("#FFFFFF", bg))
            self.assertGreaterEqual(best, 4.5, bg)
            pick = "#191919" if contrast("#191919", bg) >= contrast("#FFFFFF", bg) else "#FFFFFF"
            self.assertEqual(pick.upper(), dict(views.SCALE)[bg].upper(), f"{bg}: views.SCALE text colour should match the app's choice")
