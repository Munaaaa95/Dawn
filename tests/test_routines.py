"""Dawn must not recommend anything on its own list of harmful ingredients."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src" / "ingredients"), str(ROOT / "src" / "classifier")]

from classifier import NAMED
from matcher import check_all, load_flags

ROUTINES = json.loads((ROOT / "web" / "src" / "routines.json").read_text(encoding="utf-8"))
INDEX = load_flags(ROOT / "flags" / "prohibited.csv")


class TestRoutines(unittest.TestCase):
    def test_every_answer_has_a_routine(self):
        self.assertLessEqual({*NAMED, "basics", "marks"}, set(ROUTINES))

    def test_nothing_harmful_is_recommended(self):
        for name, r in ROUTINES.items():
            for _, steps in r["groups"]:
                for step in steps:
                    for item in step["look"]:
                        with self.subTest(routine=name, item=item):
                            self.assertEqual(check_all(f"Aqua, {item}, Urea", INDEX), [])
                            self.assertNotRegex(item.lower(), "steroid|cortisone|retino|hydroquinone")

    def test_each_one_says_when_to_get_help_and_where_it_comes_from(self):
        for name, r in ROUTINES.items():
            with self.subTest(routine=name):
                self.assertTrue(r["doctor"] and r["pharmacist"] and r["skip"] and r["sources"])
                self.assertTrue(all(url.startswith("https://") for _, url in r["sources"]))


if __name__ == "__main__":
    unittest.main()
