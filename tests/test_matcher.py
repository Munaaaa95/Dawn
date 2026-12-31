"""Run from the repo root: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "ingredients"))

from matcher import check_all, load_flags, load_vocab, scan_label

INDEX = load_flags(ROOT / "flags" / "prohibited.csv")
VOCAB = load_vocab(ROOT / "flags" / "common_ingredients.txt")

CASES = [
    # "free" claims are not ingredients
    ("Hydroquinone-free. INGREDIENTS: Aqua, Urea", set()),
    ("Hydroquinone free. INGREDIENTS: Aqua, Urea", set()),
    ("Contains no hydroquinone. Ingredients: Aqua", set()),
    ("Free from hydroquinone and mercury. Ingredients: Aqua", set()),
    # ...but a claim must never hide a listed ingredient
    ("Hydroquinone-free. Ingredients: Aqua, Hydroquinone", {"hydroquinone"}),
    ("Mercury-free. Ingredients: Aqua, Hydroquinone", {"hydroquinone"}),
    ("No parabens. Ingredients: Aqua, Hydroquinone", {"hydroquinone"}),
    ("Paraben-free, Hydroquinone, Aqua", {"hydroquinone"}),
    ("Fragrance free hydroquinone cream", {"hydroquinone"}),
    ("Aqua, Hydroquinone Free Fatty Acids", {"hydroquinone"}),
    # OCR look-alikes and line breaks
    ("Aqua, Calome1, Urea", {"mercury"}),
    ("Aqua, Ca1omel, Urea", {"mercury"}),
    ("Aqua, Quino1, Urea", {"hydroquinone"}),
    ("Aqua, Hydr0quin0ne, Urea", {"hydroquinone"}),
    ("Aqua, C1obetaso1, Urea", {"clobetasol propionate"}),
    ("Aqua, Hydro-\nquinone, Urea", {"hydroquinone"}),
    ("Aqua, Hydro- quinone, Urea", {"hydroquinone"}),
    ("Aqua, Calomel- Urea", {"mercury"}),
    # short names joined to a neighbour
    ("Aquacalomel, Urea", {"mercury"}),
    ("Aqua, Mercuryurea", {"mercury"}),
    # plain matches
    ("Aqua, Hydroqinone, Parfum", {"hydroquinone"}),
    ("Aqua Mercurous Chloride Glycerin", {"mercury"}),
    # safe ingredients, including ones that look like flagged names
    ("Aqua, 8-Hydroxyquinoline, Quinoline Yellow, Bethanechol, Caramel", set()),
    ("""Aqua, Glycerin, Niacinamide, Panthenol, Tocopherol, Phenoxyethanol,
     Ethylhexylglycerin, Sodium Hyaluronate, Salicylic Acid, Retinol, Kojic Acid, Arbutin,
     Tranexamic Acid, Azelaic Acid, Cetearyl Alcohol, Dimethicone, Parfum, Citric Acid,
     Sodium Benzoate, Potassium Sorbate, Zinc Oxide, Titanium Dioxide, Ceramide NP,
     Allantoin, Urea, Lactic Acid, Glycolic Acid, Benzoyl Peroxide, Hydroxyacetophenone,
     Hydrolyzed Collagen, Hydrogenated Castor Oil, Hydroxyethylcellulose, Betaine,
     Beta-Glucan, Methylparaben""", set()),
]


class TestCheckAll(unittest.TestCase):
    def test_cases(self):
        for text, expected in CASES:
            with self.subTest(text=text):
                self.assertEqual({h["flag"] for h in check_all(text, INDEX)}, expected)


class TestScanLabel(unittest.TestCase):
    def status(self, text):
        return scan_label(text, INDEX, VOCAB)["status"]

    def test_clean_label(self):
        self.assertEqual(self.status(
            "INGREDIENTS: Aqua, Glycerin, Niacinamide, Cetearyl Alcohol, Dimethicone, Citric Acid"),
            "no_flags_found")

    def test_garbled_label_is_not_reported_as_clean(self):
        # real OCR output from a blurred label that contained mercurous chloride
        self.assertEqual(self.status(
            "Squlane Crcen Dxetecone Cenaryd Marquous Chona WCREDEMTS Phenoxyeandl Sodum "
            "Hyaronan Akord Cetande P Urea Cac Aod Kaonarede"), "unreadable")

    def test_empty_or_tiny_text(self):
        self.assertEqual(self.status(""), "unreadable")
        self.assertEqual(self.status("INGREDIENTS: Aqua"), "unreadable")

    def test_marked_gap_is_not_reported_as_clean(self):
        label = "INGREDIENTS: Aqua, Glycerin, Niacinamide, {}, Cetearyl Alcohol, Dimethicone, Citric Acid"
        self.assertEqual(self.status(label.format("Urea")), "no_flags_found")
        for mark in ("[unreadable]", "[Unreadable]", "[ unreadable ]"):
            with self.subTest(mark=mark):
                self.assertEqual(self.status(label.format(mark)), "unreadable")

    def test_match_wins_over_marked_gap(self):
        self.assertEqual(self.status("INGREDIENTS: Aqua, [unreadable], Hydroquinone, Glycerin"), "flagged")

    def test_match_wins_over_garbled_text(self):
        self.assertEqual(self.status("Squlane Crcen Dxetecone Cenaryd Hydroquinone Kaonarede"), "flagged")


if __name__ == "__main__":
    unittest.main()
