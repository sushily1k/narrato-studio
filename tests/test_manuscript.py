"""Tests for the :mod:`chatterbox.manuscript` cleaner."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Make the in-repo package importable without installing it.
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from chatterbox.manuscript import (  # noqa: E402  (import after sys.path tweak)
    Chapter,
    ManuscriptCleaner,
    expand_numbers,
    slugify,
)


# ── Number normalisation ─────────────────────────────────────────────────────


class TestExpandNumbers(unittest.TestCase):
    def test_money_with_commas(self) -> None:
        self.assertEqual(expand_numbers("$50,000"), "fifty thousand dollars")

    def test_money_with_suffix(self) -> None:
        self.assertEqual(expand_numbers("$1M"), "one million dollars")
        self.assertEqual(expand_numbers("$1.5M"), "one point five million dollars")
        self.assertEqual(expand_numbers("$2B"), "two billion dollars")

    def test_percentage(self) -> None:
        self.assertEqual(expand_numbers("10.5%"), "ten point five percent")
        self.assertEqual(expand_numbers("100%"), "one hundred percent")

    def test_multipliers(self) -> None:
        self.assertEqual(expand_numbers("2x"), "two times")
        self.assertEqual(expand_numbers("1.5x"), "one and a half times")

    def test_retirement_account(self) -> None:
        self.assertEqual(expand_numbers("401(k)"), "four-oh-one-k")
        self.assertEqual(expand_numbers("Open a 401(k)."), "Open a four-oh-one-k.")

    def test_quarter_year(self) -> None:
        self.assertEqual(expand_numbers("Q1 2026"), "Q1 twenty twenty-six")
        # Bare "Q2" should be left as-is so TTS pronounces the letter.
        self.assertIn("Q2", expand_numbers("Q2"))

    def test_ordinal_suffixes(self) -> None:
        out = expand_numbers("1st, 2nd, 3rd, 4th")
        self.assertIn("first", out)
        self.assertIn("second", out)
        self.assertIn("third", out)
        self.assertIn("fourth", out)

    def test_ratio_and_phone(self) -> None:
        self.assertEqual(expand_numbers("50/50"), "fifty-fifty")
        self.assertEqual(
            expand_numbers("555-1234"),
            "five five five, one two three four",
        )

    def test_money_with_cents(self) -> None:
        self.assertEqual(
            expand_numbers("$3.50"),
            "three dollars and fifty cents",
        )


# ── Inline / URL cleaning ────────────────────────────────────────────────────


class TestInlineCleaning(unittest.TestCase):
    def test_removes_markdown_emphasis(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw")
        out = cleaner._clean_inline("This is **bold** and *italic*.")
        self.assertEqual(out, "This is bold and italic.")

    def test_url_removal_default(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", urls="remove")
        out = cleaner._clean_inline("Visit https://example.com today.")
        self.assertNotIn("example.com", out)
        self.assertNotIn("https", out)

    def test_url_placeholder(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", urls="placeholder")
        out = cleaner._clean_inline("Visit https://example.com today.")
        self.assertIn("[link]", out)

    def test_url_keep(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", urls="keep")
        out = cleaner._clean_inline("Visit https://example.com today.")
        self.assertIn("https://example.com", out)


# ── Bullet handling ──────────────────────────────────────────────────────────


class TestBulletHandling(unittest.TestCase):
    SAMPLE = (
        "Shopping list:\n"
        "\n"
        "- apples\n"
        "- bananas\n"
        "- oranges\n"
    )

    def test_prose_joining(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", bullets="prose", headings="skip")
        chapters = cleaner.clean_text(self.SAMPLE)
        self.assertEqual(len(chapters), 1)
        self.assertIn("apples, bananas, and oranges.", chapters[0].text)

    def test_numbered_joining(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", bullets="numbered", headings="skip")
        chapters = cleaner.clean_text(self.SAMPLE)
        text = chapters[0].text
        self.assertIn("First: apples", text)
        self.assertIn("Second: bananas", text)
        self.assertIn("Third: oranges", text)

    def test_skip_bullets(self) -> None:
        cleaner = ManuscriptCleaner(numbers="raw", bullets="skip", headings="skip")
        chapters = cleaner.clean_text(self.SAMPLE)
        self.assertNotIn("apples", chapters[0].text)

    def test_checkbox_always_numbered(self) -> None:
        text = (
            "Action items:\n"
            "\n"
            "- [ ] Open account\n"
            "- [x] Fund account\n"
            "- [ ] Review allocations\n"
        )
        cleaner = ManuscriptCleaner(numbers="raw", bullets="prose", headings="skip")
        chapters = cleaner.clean_text(text)
        body = chapters[0].text
        self.assertIn("First:", body)
        self.assertIn("Second:", body)
        self.assertIn("Third:", body)


# ── Table handling ───────────────────────────────────────────────────────────


class TestTableHandling(unittest.TestCase):
    TABLE_MD = (
        "# Chapter 1: Allocation\n"
        "\n"
        "Here is the allocation:\n"
        "\n"
        "| Asset | Allocation | Risk |\n"
        "| --- | --- | --- |\n"
        "| Stocks | 60% | High |\n"
        "| Bonds | 30% | Medium |\n"
        "| Cash | 10% | Low |\n"
    )

    def test_announce_read(self) -> None:
        cleaner = ManuscriptCleaner(numbers="expand", tables="announce_read")
        chapters = cleaner.clean_text(self.TABLE_MD)
        text = chapters[0].text
        self.assertIn("three columns", text)
        self.assertIn("Asset", text)
        self.assertIn("Allocation", text)
        self.assertIn("Risk", text)
        # Numbers inside rows are expanded.
        self.assertIn("sixty percent", text)
        self.assertIn("thirty percent", text)
        self.assertIn("ten percent", text)

    def test_placeholder_table(self) -> None:
        cleaner = ManuscriptCleaner(
            numbers="raw",
            tables="placeholder",
            custom_placeholder="See the print edition.",
        )
        chapters = cleaner.clean_text(self.TABLE_MD)
        self.assertIn("See the print edition.", chapters[0].text)
        self.assertNotIn("Stocks", chapters[0].text)


# ── Chapter detection ────────────────────────────────────────────────────────


class TestChapterDetection(unittest.TestCase):
    def test_markdown_h1_chapters(self) -> None:
        text = (
            "# Chapter 1: The Beginning\n"
            "Once upon a time.\n"
            "\n"
            "# Chapter 2: The Middle\n"
            "Things happened.\n"
            "\n"
            "# Chapter 3: The End\n"
            "And they lived.\n"
        )
        cleaner = ManuscriptCleaner(numbers="raw")
        chapters = cleaner.clean_text(text)
        self.assertEqual(len(chapters), 3)
        self.assertEqual(chapters[0].index, 1)
        self.assertEqual(chapters[1].index, 2)
        self.assertEqual(chapters[2].index, 3)
        self.assertIn("Chapter One. The Beginning.", chapters[0].text)
        self.assertIn("Chapter Two. The Middle.", chapters[1].text)
        self.assertIn("Chapter Three. The End.", chapters[2].text)

    def test_part_heading_announcement(self) -> None:
        text = (
            "# PART II: The Journey\n"
            "An introduction.\n"
            "\n"
            "# Chapter 4: Onward\n"
            "Walking.\n"
        )
        cleaner = ManuscriptCleaner(numbers="raw")
        chapters = cleaner.clean_text(text)
        # One Part section + one chapter section
        self.assertEqual(len(chapters), 2)
        self.assertTrue(chapters[0].text.startswith("Part Two. The Journey."))
        self.assertIn("Chapter Four. Onward.", chapters[1].text)

    def test_no_headings_single_chapter(self) -> None:
        text = (
            "Just some prose.\n"
            "\n"
            "More prose with no chapter headings at all.\n"
        )
        cleaner = ManuscriptCleaner(numbers="raw")
        chapters = cleaner.clean_text(text)
        self.assertEqual(len(chapters), 1)
        self.assertIn("Just some prose.", chapters[0].text)

    def test_headings_skip_setting(self) -> None:
        text = "# Chapter 1: Foo\n\nBody text.\n"
        cleaner = ManuscriptCleaner(numbers="raw", headings="skip")
        chapters = cleaner.clean_text(text)
        self.assertNotIn("Chapter One", chapters[0].text)
        self.assertIn("Body text.", chapters[0].text)


# ── Worksheets, slug, dataclass ──────────────────────────────────────────────


class TestWorksheetsAndSlugs(unittest.TestCase):
    def test_worksheet_placeholder(self) -> None:
        text = (
            "# Chapter 1: Money Plan\n"
            "Fill in your numbers:\n"
            "\n"
            "Income: $________\n"
            "Savings: $________\n"
            "\n"
            "Then review.\n"
        )
        cleaner = ManuscriptCleaner(
            numbers="raw",
            worksheets="placeholder",
            custom_placeholder="See the print edition.",
        )
        chapters = cleaner.clean_text(text)
        self.assertIn("See the print edition.", chapters[0].text)
        self.assertNotIn("$________", chapters[0].text)
        self.assertIn("Then review.", chapters[0].text)

    def test_slugify(self) -> None:
        self.assertEqual(slugify("The Beginning!"), "the_beginning")
        self.assertEqual(slugify("Chapter — One"), "chapter_one")
        self.assertEqual(slugify("  Spaces   here  "), "spaces_here")

    def test_chapter_dataclass_fields(self) -> None:
        text = "# Chapter 1: Demo\n\nThe quick brown fox jumps over the lazy dog.\n"
        cleaner = ManuscriptCleaner(numbers="raw", words_per_minute=150)
        chapters = cleaner.clean_text(text)
        self.assertEqual(len(chapters), 1)
        ch = chapters[0]
        self.assertIsInstance(ch, Chapter)
        self.assertEqual(ch.index, 1)
        self.assertGreater(ch.word_count, 0)
        self.assertAlmostEqual(
            ch.estimated_minutes, ch.word_count / 150, places=2
        )
        self.assertTrue(ch.slug.startswith("chapter_01_"))


# ── Configuration validation ─────────────────────────────────────────────────


class TestConfigValidation(unittest.TestCase):
    def test_invalid_numbers_setting_raises(self) -> None:
        with self.assertRaises(ValueError):
            ManuscriptCleaner(numbers="bogus")

    def test_invalid_bullets_setting_raises(self) -> None:
        with self.assertRaises(ValueError):
            ManuscriptCleaner(bullets="bogus")

    def test_default_settings_construct(self) -> None:
        cleaner = ManuscriptCleaner()
        self.assertEqual(cleaner.numbers, "expand")
        self.assertEqual(cleaner.bullets, "prose")
        self.assertEqual(cleaner.tables, "announce_read")


# ── End-to-end: numbers inside a chapter body ───────────────────────────────


class TestEndToEnd(unittest.TestCase):
    def test_numbers_inside_chapter_body(self) -> None:
        text = (
            "# Chapter 1: Money\n"
            "\n"
            "Save $50,000 each year and you can earn 10.5% returns.\n"
            "Open a 401(k) before Q1 2026 to double your money 2x faster.\n"
        )
        cleaner = ManuscriptCleaner(numbers="expand")
        chapters = cleaner.clean_text(text)
        body = chapters[0].text
        self.assertIn("fifty thousand dollars", body)
        self.assertIn("ten point five percent", body)
        self.assertIn("four-oh-one-k", body)
        self.assertIn("Q1 twenty twenty-six", body)
        self.assertIn("two times", body)

    def test_raw_mode_leaves_numbers(self) -> None:
        text = "# Chapter 1: Money\n\nSave $50,000.\n"
        cleaner = ManuscriptCleaner(numbers="raw")
        body = cleaner.clean_text(text)[0].text
        self.assertIn("$50,000", body)


if __name__ == "__main__":
    unittest.main()
