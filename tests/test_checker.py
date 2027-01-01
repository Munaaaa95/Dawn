import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "ingredients"))

from checker import avoid_hits, check_product, packaging_warnings

CLEAN = "INGREDIENTS: Aqua, Glycerin, Niacinamide, Cetearyl Alcohol, Dimethicone, Citric Acid, Methylparaben, Parfum"


def product(text, pack=None, **kw):
    def read(photo, offline=False, prompt=None):
        return {"text": pack if prompt else text, "model": "fake"}
    return check_product("list.jpg", package=["pack.jpg"] if pack is not None else [], read=read, **kw)


class TestProduct(unittest.TestCase):
    def test_clean_result_never_says_safe(self):
        r = product(CLEAN)
        self.assertEqual(r["status"], "no_flags_found")
        self.assertIn("No listed flagged ingredient found", r["message"])
        self.assertIn("does not mean", r["message"])

    def test_no_list_in_photo(self):
        self.assertEqual(product("NO INGREDIENT LIST")["status"], "no_ingredient_list")

    def test_flag_has_tier_and_source(self):
        hit = product(CLEAN + ", Hydroquinone")["hits"][0]
        self.assertTrue(hit["tier"] and hit["reason"] and hit["source"].startswith("http"))

    def test_active_only_label(self):
        self.assertTrue(product("ACTIVE INGREDIENTS: Homosalate 7%, Avobenzone 3%")["notes"])
        self.assertFalse(product("ACTIVE INGREDIENTS: Homosalate. INACTIVE INGREDIENTS: Aqua")["notes"])
        self.assertFalse(product(CLEAN)["notes"])

    def test_avoid_list(self):
        found = lambda *a: {h["found"] for h in avoid_hits(CLEAN, a)}
        self.assertEqual(found("fragrance"), {"parfum"})
        self.assertEqual(found("Parabens"), {"methylparaben"})
        self.assertEqual(found("glycerine"), {"glycerin"})
        self.assertEqual(found("lanolin", ""), set())
        self.assertEqual({h["found"] for h in avoid_hits("Ingredients: Aqua, Ethylhexylglycerin", ["glycerin"])}, set())


class TestPackaging(unittest.TestCase):
    def test_registration_number(self):
        for text in ("NAFDAC REG. NO. A4-1234", "NAFDAC Reg No: 02-3456", "Nafdac No.: 04-12345L", "NAFDAC REG NUMBER A1 - 0123"):
            with self.subTest(text=text):
                self.assertEqual(packaging_warnings(text), [])
        for text in ("", "NAFDAC", "NAFDAC REG NO:", "Mfg Lic. No.: MH-105005"):
            with self.subTest(text=text):
                self.assertEqual(len(packaging_warnings(text)), 1)

    def test_lightening_needs_a_precaution(self):
        reg = "NAFDAC REG NO: 02-3456. "
        self.assertEqual(len(packaging_warnings(reg + "Skin Whitening Cream")), 1)
        self.assertEqual(packaging_warnings(reg + "Skin Whitening Cream. Caution: patch test first"), [])

    def test_only_runs_with_package_photos(self):
        self.assertEqual(product(CLEAN)["packaging"], [])
        self.assertEqual(len(product(CLEAN, pack="Lightening cream")["packaging"]), 2)


if __name__ == "__main__":
    unittest.main()
