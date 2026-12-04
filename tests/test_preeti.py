import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "linux"))

from preeti import AKSHARA, from_unicode, to_unicode


class PreetiTest(unittest.TestCase):
    def test_words_and_legacy_glyphs(self):
        for preeti, unicode in [
            ("g]kfn", "नेपाल"),
            ("df]/Ë", "मोरङ्ग"),
            ("Ë", "ङ्ग"),
            ("ls", "कि"),
            ("lË", "ङ्गि"),
            ("s{f", "र्का"),
            ("km", "फ"),
            ("qmf", "क्रा"),
            ("lË+", "ङ्गिं"),
            ("!@#.", "१२३।"),
        ]:
            with self.subTest(preeti=preeti):
                self.assertEqual(to_unicode(preeti), unicode)

    def test_unicode_and_line_breaks(self):
        self.assertEqual(to_unicode("मोरङ्ग\tË\r\n\r\nक्ति 😀"), "मोरङ्ग\tङ्ग\n\nक्ति 😀")

    def test_conjuncts_and_vowel_marks_stay_together_for_inspection(self):
        self.assertEqual(AKSHARA.findall("मोरङ्ग ङ्गि क् कि।"), ["मो", "र", "ङ्ग", "ङ्गि", "क्", "कि"])

    def test_unicode_to_preeti_round_trips_expected_spellings(self):
        for unicode, preeti in [
            ("नेपाल", "g]kfn"),
            ("मोरङ्ग", "df]/Ë"),
            ("ङ्गिं", "lË+"),
            ("र्कि", "ls{"),
            ("र्\u200dकि", "¥ls"),
            ("फ्रि", "lk|m"),
            ("१२३।", "!@#."),
            ("नेपाल\nमोरङ्ग", "g]kfn\ndf]/Ë"),
        ]:
            with self.subTest(unicode=unicode):
                self.assertEqual(from_unicode(unicode), preeti)
                self.assertEqual(to_unicode(preeti), unicode)

    def test_unsupported_characters_are_preserved(self):
        self.assertEqual(from_unicode("ॠ 😀"), "ॠ 😀")
        self.assertIn("\u200c", from_unicode("क्\u200cष"))


if __name__ == "__main__":
    unittest.main()
