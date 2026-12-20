"""Data integrity checks: run with `python -m unittest discover -s tests` (or pytest)."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from stampcatalogue import load_catalogue  # noqa: E402


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load_catalogue(ROOT)
        cls.img = ROOT / cls.cat.config["paths"]["images"]

    def test_every_monarch_has_groups(self):
        for m in self.cat.monarchs:
            self.assertTrue(m.groups, m.id)

    def test_every_group_has_stamps_and_a_year(self):
        for m in self.cat.monarchs:
            for g in m.groups:
                self.assertTrue(g.stamps, g.id)
                self.assertTrue(g.year, g.id)

    def test_images_exist_when_named(self):
        for m in self.cat.monarchs:
            for f in (m.photo, m.portrait):
                if f:
                    self.assertTrue((self.img / f).exists(), f"{m.id}: missing {f}")

    def test_plates_reference_real_monarchs_and_images(self):
        ids = {m.id for m in self.cat.monarchs}
        for pl in self.cat.plates:
            self.assertIn(pl.before, ids | {"end"})
            self.assertTrue((self.img / pl.image).exists(), pl.image)

    def test_articles_reference_real_monarchs_and_have_text(self):
        ids = {m.id for m in self.cat.monarchs}
        for a in self.cat.articles:
            self.assertIn(a.before, ids | {"end"})
            self.assertTrue(a.title and a.paragraphs, a.title)

    def test_sections_have_topics_with_issues(self):
        for s in self.cat.sections:
            self.assertTrue(s.topics, s.id)
            for t in s.topics:
                self.assertTrue(t.title and t.intro and t.issues, t.id)
                for iss in t.issues:
                    self.assertIn(iss.format, {"pack", "stamps", "sheet"}, iss.title)

    def test_stamp_numbers_unique(self):
        seen = {}
        for m in self.cat.monarchs:
            for g in m.groups:
                for s in g.stamps:
                    key = (s.no, s.type)
                    self.assertNotIn(key, seen, f"duplicate {key} in {g.id} and {seen.get(key)}")
                    seen[key] = g.id

    def test_detail_fields_are_known(self):
        known = {"Date", "WM", "Sheet size", "Perforation", "Design", "Engraving"}
        for m in self.cat.monarchs:
            for g in m.groups:
                self.assertTrue({k for k, _ in g.details} <= known)

    def test_builds_a_pdf(self):
        import tempfile
        from stampcatalogue import build_pdf
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "x.pdf"
            build_pdf(self.cat, out)
            self.assertGreater(out.stat().st_size, 10_000)


if __name__ == "__main__":
    unittest.main()
