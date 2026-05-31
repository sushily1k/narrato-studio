"""
ManuscriptCleaner — convert raw book manuscripts into TTS-ready chapter scripts.

This module turns the one-off ``process_manuscript.py`` script that shipped with
the original "Wealth at Any Age" project into a reusable, configurable engine
that the Chatterbox Studio web UI, CLI, and API server all share.

Supported input formats: ``.md`` (Markdown), ``.txt`` (plain text), and
``.docx`` (Word — via the optional :mod:`docx` / ``python-docx`` package).

Typical usage::

    from chatterbox.manuscript import ManuscriptCleaner

    cleaner = ManuscriptCleaner(numbers="expand", tables="announce_read")
    chapters = cleaner.clean_file("my_book.md")
    for ch in chapters:
        print(ch.index, ch.title, ch.word_count, "words")

A command-line entry point is also provided::

    python -m chatterbox.manuscript input.md --output ./scripts --numbers expand
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple, Union

# ── Optional dependencies ─────────────────────────────────────────────────────

try:  # pragma: no cover - optional dep
    from num2words import num2words as _num2words

    _HAS_NUM2WORDS = True
except ImportError:  # pragma: no cover - exercised when dep missing
    _num2words = None
    _HAS_NUM2WORDS = False


def _docx_module():
    """Lazy import of python-docx so the dependency stays optional."""
    try:  # pragma: no cover - optional dep
        import docx  # type: ignore[import-untyped]

        return docx
    except ImportError as exc:  # pragma: no cover - exercised when dep missing
        raise ImportError(
            "Reading .docx files requires the 'python-docx' package. "
            "Install it with: pip install python-docx"
        ) from exc


# ── Public dataclass ──────────────────────────────────────────────────────────


@dataclass
class Chapter:
    """A single cleaned chapter ready for TTS rendering."""

    index: int
    title: str
    slug: str
    text: str
    word_count: int
    estimated_minutes: float
    source_warnings: List[str] = field(default_factory=list)


# ── Constants ─────────────────────────────────────────────────────────────────

ORDINALS_TITLE = [
    "",
    "First",
    "Second",
    "Third",
    "Fourth",
    "Fifth",
    "Sixth",
    "Seventh",
    "Eighth",
    "Ninth",
    "Tenth",
    "Eleventh",
    "Twelfth",
    "Thirteenth",
    "Fourteenth",
    "Fifteenth",
    "Sixteenth",
    "Seventeenth",
    "Eighteenth",
    "Nineteenth",
    "Twentieth",
]

ROMAN_TO_WORD = {
    "I": "One",
    "II": "Two",
    "III": "Three",
    "IV": "Four",
    "V": "Five",
    "VI": "Six",
    "VII": "Seven",
    "VIII": "Eight",
    "IX": "Nine",
    "X": "Ten",
    "XI": "Eleven",
    "XII": "Twelve",
}

ROMAN_TO_INT = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
    "IX": 9,
    "X": 10,
    "XI": 11,
    "XII": 12,
}

DIGIT_WORDS = {
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
}

ORDINAL_SUFFIX_WORDS = {
    1: "first",
    2: "second",
    3: "third",
    4: "fourth",
    5: "fifth",
    6: "sixth",
    7: "seventh",
    8: "eighth",
    9: "ninth",
    10: "tenth",
    11: "eleventh",
    12: "twelfth",
    13: "thirteenth",
    14: "fourteenth",
    15: "fifteenth",
    16: "sixteenth",
    17: "seventeenth",
    18: "eighteenth",
    19: "nineteenth",
    20: "twentieth",
    30: "thirtieth",
    40: "fortieth",
    50: "fiftieth",
    60: "sixtieth",
    70: "seventieth",
    80: "eightieth",
    90: "ninetieth",
    100: "hundredth",
}

NUMERIC_SUFFIX_RE = re.compile(r"\b(\d+)(st|nd|rd|th)\b", re.IGNORECASE)


# ── Number normalisation ──────────────────────────────────────────────────────


def _int_to_words(n: int) -> str:
    """Convert an integer to its English words representation."""
    if _HAS_NUM2WORDS:
        return _num2words(n)
    # Lightweight fallback — handles 0-9999 well enough for tests.
    if n < 0:
        return "minus " + _int_to_words(-n)
    if n < 20:
        return [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ][n]
    if n < 100:
        tens = [
            "",
            "",
            "twenty",
            "thirty",
            "forty",
            "fifty",
            "sixty",
            "seventy",
            "eighty",
            "ninety",
        ][n // 10]
        unit = n % 10
        return tens if unit == 0 else f"{tens}-{_int_to_words(unit)}"
    if n < 1000:
        rest = n % 100
        head = f"{_int_to_words(n // 100)} hundred"
        return head if rest == 0 else f"{head} and {_int_to_words(rest)}"
    if n < 1_000_000:
        rest = n % 1000
        head = f"{_int_to_words(n // 1000)} thousand"
        return head if rest == 0 else f"{head} {_int_to_words(rest)}"
    return str(n)


def _int_to_ordinal_words(n: int) -> str:
    """Convert an integer to its English ordinal words representation."""
    if _HAS_NUM2WORDS:
        return _num2words(n, to="ordinal")
    if n in ORDINAL_SUFFIX_WORDS:
        return ORDINAL_SUFFIX_WORDS[n]
    if n < 100:
        base = (n // 10) * 10
        unit = n % 10
        if unit == 0 and base in ORDINAL_SUFFIX_WORDS:
            return ORDINAL_SUFFIX_WORDS[base]
        tens = _int_to_words(base)
        return f"{tens}-{ORDINAL_SUFFIX_WORDS.get(unit, _int_to_words(unit))}"
    return f"{_int_to_words(n)}th"


def _digit_string_to_words(digits: str, separator: str = " ") -> str:
    """Speak a digit string one character at a time, e.g. '555' → 'five five five'."""
    return separator.join(DIGIT_WORDS[d] for d in digits if d in DIGIT_WORDS)


def _decimal_to_words(value: str) -> str:
    """Speak '10.5' as 'ten point five'."""
    if "." not in value:
        return _int_to_words(int(value))
    whole, frac = value.split(".", 1)
    whole_int = int(whole) if whole else 0
    whole_words = _int_to_words(whole_int)
    frac_words = " ".join(DIGIT_WORDS[d] for d in frac if d in DIGIT_WORDS)
    return f"{whole_words} point {frac_words}"


def _decimal_to_mixed_fraction_words(value: str) -> str:
    """Speak '1.5x' / '2.5x' style multipliers, e.g. '1.5' → 'one and a half'."""
    if "." not in value:
        return _int_to_words(int(value))
    whole, frac = value.split(".", 1)
    whole_int = int(whole) if whole else 0
    # Common fractional shortcuts when used with multipliers.
    common = {
        "5": "a half",
        "25": "a quarter",
        "75": "three quarters",
        "33": "a third",
        "66": "two thirds",
        "67": "two thirds",
    }
    if frac in common:
        return f"{_int_to_words(whole_int)} and {common[frac]}"
    return _decimal_to_words(value)


_MULTIPLIER_NAMES = {
    "K": "thousand",
    "k": "thousand",
    "M": "million",
    "m": "million",
    "B": "billion",
    "b": "billion",
    "T": "trillion",
    "t": "trillion",
}


def _expand_money_with_suffix(amount: str, suffix: str) -> str:
    """'$1.5M' → 'one point five million dollars'."""
    word_amount = _decimal_to_words(amount)
    scale = _MULTIPLIER_NAMES.get(suffix, suffix)
    return f"{word_amount} {scale} dollars".strip()


def _expand_plain_money(amount: str) -> str:
    """'$50,000' → 'fifty thousand dollars'; '$3.50' → 'three dollars and fifty cents'."""
    cleaned = amount.replace(",", "")
    if "." in cleaned:
        whole, cents = cleaned.split(".", 1)
        whole_int = int(whole) if whole else 0
        cents = (cents + "00")[:2]
        cents_int = int(cents)
        if cents_int == 0:
            return f"{_int_to_words(whole_int)} dollars"
        return (
            f"{_int_to_words(whole_int)} dollars and "
            f"{_int_to_words(cents_int)} cents"
        )
    return f"{_int_to_words(int(cleaned))} dollars"


def _expand_percent(value: str) -> str:
    """'10.5%' → 'ten point five percent'."""
    cleaned = value.replace(",", "")
    return f"{_decimal_to_words(cleaned)} percent"


def _expand_multiplier(value: str) -> str:
    """'2x' → 'two times'; '1.5x' → 'one and a half times'."""
    return f"{_decimal_to_mixed_fraction_words(value)} times"


def _expand_401k(match: re.Match) -> str:
    return "four-oh-one-k"


def _expand_403b(match: re.Match) -> str:
    return "four-oh-three-b"


def _expand_quarter_year(match: re.Match) -> str:
    """Leave 'Q1' alone, expand the trailing year to spoken form: 'Q1 2026' → 'Q1 twenty twenty-six'."""
    quarter = match.group(1)
    year = match.group(2)
    spoken_year = _year_to_words(year)
    return f"{quarter} {spoken_year}"


def _year_to_words(year: str) -> str:
    """Speak a 4-digit year naturally: '2026' → 'twenty twenty-six'; '2000' → 'two thousand'."""
    if len(year) != 4 or not year.isdigit():
        return _int_to_words(int(year)) if year.isdigit() else year
    first = int(year[:2])
    second = int(year[2:])
    if 1100 <= int(year) < 2000 or 2010 <= int(year) < 3000:
        if second == 0:
            return f"{_int_to_words(first)} hundred"
        return f"{_int_to_words(first)} {_int_to_words(second)}"
    if 2000 <= int(year) < 2010:
        # 2000-2009 → "two thousand", "two thousand one"...
        if second == 0:
            return "two thousand"
        return f"two thousand {_int_to_words(second)}"
    return _int_to_words(int(year))


def _expand_ratio(match: re.Match) -> str:
    """'50/50' → 'fifty-fifty'."""
    a, b = match.group(1), match.group(2)
    return f"{_int_to_words(int(a))}-{_int_to_words(int(b))}"


# ── Years, decades, and ranges (context-aware) ────────────────────────────────

_DECADE_TENS = {
    0: "hundreds", 10: "tens", 20: "twenties", 30: "thirties", 40: "forties",
    50: "fifties", 60: "sixties", 70: "seventies", 80: "eighties", 90: "nineties",
}


def _expand_decade(match: re.Match) -> str:
    """'1980s' → 'nineteen eighties'; \"'90s\" → 'nineteen nineties'; '2000s' → 'two thousands'."""
    raw = match.group(1)
    full = int("19" + raw) if len(raw) == 2 else int(raw)
    base = (full // 10) * 10
    within = base % 100
    century = base // 100
    if within == 0:
        if base % 1000 == 0:
            return f"{_int_to_words(base // 1000)} thousands"
        return f"{_int_to_words(century)} hundreds"
    return f"{_int_to_words(century)} {_DECADE_TENS.get(within, _int_to_words(within) + 's')}"


def _expand_year_in_context(match: re.Match) -> str:
    """'in 2026' → 'in twenty twenty-six' (keeps the leading preposition)."""
    return f"{match.group(1)} {_year_to_words(match.group(2))}"


def _expand_year_range(match: re.Match) -> str:
    """'1990-2000' → 'nineteen ninety to two thousand'."""
    return f"{_year_to_words(match.group(1))} to {_year_to_words(match.group(2))}"


def _expand_money_range(match: re.Match) -> str:
    """'$10-$20' / '$10-20' → 'ten to twenty dollars'."""
    a = _int_to_words(int(match.group(1).replace(",", "")))
    b = _int_to_words(int(match.group(2).replace(",", "")))
    return f"{a} to {b} dollars"


def _expand_percent_range(match: re.Match) -> str:
    """'10-20%' → 'ten to twenty percent'."""
    return f"{_decimal_to_words(match.group(1))} to {_decimal_to_words(match.group(2))} percent"


def _expand_int_range(match: re.Match) -> str:
    """'10-20' → 'ten to twenty'."""
    return f"{_int_to_words(int(match.group(1)))} to {_int_to_words(int(match.group(2)))}"


def _expand_phone(match: re.Match) -> str:
    """Speak a phone number as individual digits with comma breaks."""
    digits = re.sub(r"\D", "", match.group(0))
    if len(digits) == 7:
        return f"{_digit_string_to_words(digits[:3])}, {_digit_string_to_words(digits[3:])}"
    if len(digits) == 10:
        return (
            f"{_digit_string_to_words(digits[:3])}, "
            f"{_digit_string_to_words(digits[3:6])}, "
            f"{_digit_string_to_words(digits[6:])}"
        )
    if len(digits) == 11:
        return (
            f"{_digit_string_to_words(digits[:1])}, "
            f"{_digit_string_to_words(digits[1:4])}, "
            f"{_digit_string_to_words(digits[4:7])}, "
            f"{_digit_string_to_words(digits[7:])}"
        )
    return _digit_string_to_words(digits)


def _expand_ordinal_suffix(match: re.Match) -> str:
    n = int(match.group(1))
    return _int_to_ordinal_words(n)


def _expand_plain_number(match: re.Match) -> str:
    raw = match.group(0).replace(",", "")
    if "." in raw:
        return _decimal_to_words(raw)
    return _int_to_words(int(raw))


def expand_numbers(text: str) -> str:
    """Apply the full number-expansion pass to a chunk of text.

    The transformations cover currency, percentages, multipliers, ordinals,
    fractions, retirement-account names, phone numbers, ratios, years following
    a fiscal quarter, and remaining bare numbers.
    """
    # 401(k) and 403(b) — do these before generic number expansion so the
    # surrounding digits aren't picked up.
    text = re.sub(r"\b401\s*\(\s*k\s*\)", _expand_401k, text, flags=re.IGNORECASE)
    text = re.sub(r"\b403\s*\(\s*b\s*\)", _expand_403b, text, flags=re.IGNORECASE)

    # Fiscal quarters with year ("Q1 2026"); plain "Q1" is left as-is so the
    # downstream TTS engine pronounces the single letter.
    text = re.sub(r"\b(Q[1-4])\s+(\d{4})\b", _expand_quarter_year, text)

    # Decades: "1980s" → "nineteen eighties"; "'90s" → "nineteen nineties".
    text = re.sub(r"\b(1\d{3}|20\d{2})s\b", _expand_decade, text)
    text = re.sub(r"'(\d0)s\b", _expand_decade, text)

    # Year ranges: "1990-2000" → "nineteen ninety to two thousand". Must run
    # before the single-year rule so the leading year isn't consumed first.
    text = re.sub(
        r"\b(1[5-9]\d{2}|20\d{2})\s*[-–—]\s*(1[5-9]\d{2}|20\d{2})\b",
        _expand_year_range,
        text,
    )

    # Years in date context: "in 2026", "by 1999", "since 2008" → spoken year.
    text = re.sub(
        r"\b(in|by|since|until|from|around|before|after|during|circa|between)\s+(1[5-9]\d{2}|20\d{2})\b",
        _expand_year_in_context,
        text,
        flags=re.IGNORECASE,
    )

    # Money ranges: "$10-$20" / "$10-20" → "ten to twenty dollars" (before plain money).
    text = re.sub(
        r"\$(\d{1,3}(?:,\d{3})*)\s*[-–—]\s*\$?(\d{1,3}(?:,\d{3})*)\b",
        _expand_money_range,
        text,
    )

    # Percent ranges: "10-20%" → "ten to twenty percent" (before plain percent).
    text = re.sub(
        r"(\d+(?:\.\d+)?)\s*[-–—]\s*(\d+(?:\.\d+)?)\s*%",
        _expand_percent_range,
        text,
    )

    # Phone numbers — handle xxx-xxxx, xxx-xxx-xxxx, and 1-xxx-xxx-xxxx forms.
    text = re.sub(
        r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]\d{4}\b",
        _expand_phone,
        text,
    )

    # Money with suffix multiplier (e.g. "$1.5M", "$2B")
    text = re.sub(
        r"\$(\d+(?:\.\d+)?)\s*([KkMmBbTt])\b",
        lambda m: _expand_money_with_suffix(m.group(1), m.group(2)),
        text,
    )

    # Plain money: "$50,000", "$3.50"
    text = re.sub(
        r"\$(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)",
        lambda m: _expand_plain_money(m.group(1)),
        text,
    )

    # Percent: "10.5%"
    text = re.sub(
        r"(\d+(?:\.\d+)?)\s*%",
        lambda m: _expand_percent(m.group(1)),
        text,
    )

    # Multiplier: "2x", "1.5x" — only when preceded by a non-letter (so we don't
    # eat things like "tax")
    text = re.sub(
        r"(?<![A-Za-z])(\d+(?:\.\d+)?)x\b",
        lambda m: _expand_multiplier(m.group(1)),
        text,
    )

    # Ratios: "50/50", "80/20"
    text = re.sub(
        r"\b(\d{1,3})/(\d{1,3})\b",
        _expand_ratio,
        text,
    )

    # General numeric ranges: "10-20" → "ten to twenty" (after currency/percent
    # so it only catches bare integer ranges, not "$10-20" or "10-20%").
    text = re.sub(r"\b(\d{1,3})\s*[-–]\s*(\d{1,3})\b", _expand_int_range, text)

    # Ordinals with suffix: "1st", "2nd", "3rd", "4th"
    text = NUMERIC_SUFFIX_RE.sub(_expand_ordinal_suffix, text)

    # Remaining bare numbers — including comma-separated thousands.
    text = re.sub(
        r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+(?:\.\d+)?\b",
        _expand_plain_number,
        text,
    )

    # Tidy up: collapse extra whitespace introduced by substitutions.
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text


# ── Inline text cleaning ──────────────────────────────────────────────────────


_URL_PATTERNS = [
    re.compile(r"https?://\S+"),
    re.compile(r"\bwww\.\S+"),
    re.compile(
        r"\b[a-zA-Z][a-zA-Z0-9-]+\.(?:com|org|net|io|co|ai|app|edu|gov|info)(?:/\S*)?\b"
    ),
]
_EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w.-]+\.\w{2,}\b")


def _strip_markdown(text: str) -> str:
    """Remove Markdown emphasis, code spans, and checkbox markers."""
    text = re.sub(r"\*{3}(.+?)\*{3}", r"\1", text)
    text = re.sub(r"\*{2}(.+?)\*{2}", r"\1", text)
    text = re.sub(r"\*([^*\n]+?)\*", r"\1", text)
    text = re.sub(r"_{2}(.+?)_{2}", r"\1", text)
    text = re.sub(r"_([^_\n]+?)_", r"\1", text)
    text = re.sub(r"`([^`]+?)`", r"\1", text)
    text = re.sub(r"-\s*\[\s*[xX ]?\s*\]\s*", "", text)
    return text


def _normalise_typography(text: str) -> str:
    """Replace math symbols, em/en dashes, curly quotes, ellipses, etc."""
    replacements = [
        (" − ", " minus "),
        ("−", " minus "),
        (" × ", " times "),
        ("×", " times "),
        (" ÷ ", " divided by "),
        ("÷", " divided by "),
        ("≈", "approximately "),
        ("≥", " or more"),
        ("≤", " or less"),
        ("≠", " not equal to "),
        ("→", ", which means "),
        (" — ", ", "),
        ("—", ", "),
        (" – ", ", "),
        ("–", ", "),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")
    text = text.replace("…", "...")
    return text


# ── Abbreviation / acronym expansion ──────────────────────────────────────────

# (pattern, replacement) applied in order. Each pattern consumes the
# abbreviation's internal period so the TTS engine can't mistake it for a
# sentence boundary. High-precision only — ambiguous all-caps acronyms are left
# to the pronunciation lexicon rather than guessed at here.
_ABBREVIATION_RULES: List[Tuple[re.Pattern, str]] = [
    # Honorifics / names — always precede a proper noun, so the period is internal.
    (re.compile(r"\bDr\.(?=\s)"),       "Doctor"),
    (re.compile(r"\bMrs\.(?=\s)"),      "Missus"),
    (re.compile(r"\bMr\.(?=\s)"),       "Mister"),
    (re.compile(r"\bMs\.(?=\s)"),       "Miz"),
    (re.compile(r"\bProf\.(?=\s)"),     "Professor"),
    (re.compile(r"\bSt\.(?=\s+[A-Z])"), "Saint"),         # "St. John"
    (re.compile(r"\bJr\."),             "Junior"),
    (re.compile(r"\bSr\.(?=\s)"),       "Senior"),
    # Latin / editorial.
    (re.compile(r"\bi\.e\.,?"),         "that is,"),
    (re.compile(r"\be\.g\.,?"),         "for example,"),
    (re.compile(r"\bet al\."),          "and others"),
    (re.compile(r"\betc\."),            "et cetera"),
    (re.compile(r"\bvs\.?(?=\s)"),      "versus"),
    (re.compile(r"\bNo\.(?=\s*\d)"),    "number"),         # "No. 5"
    (re.compile(r"\bapprox\."),         "approximately"),
    # Time / places — read as letters where that's clearest.
    (re.compile(r"\ba\.m\."),           "A M"),
    (re.compile(r"\bp\.m\."),           "P M"),
    (re.compile(r"\bU\.S\.A\.?"),       "U S A"),
    (re.compile(r"\bU\.K\.?"),          "United Kingdom"),
    (re.compile(r"\bU\.S\.(?=\s)"),     "United States"),
]


def expand_abbreviations(text: str) -> str:
    """Expand common abbreviations to their spoken forms."""
    for pat, repl in _ABBREVIATION_RULES:
        text = pat.sub(repl, text)
    return text


# ── Helpers for joining list items ────────────────────────────────────────────


def _prose_join(items: Sequence[str]) -> str:
    """Join list items as natural spoken prose."""
    items = [i.strip().rstrip(".,;") for i in items if i.strip()]
    if not items:
        return ""
    if len(items) == 1:
        return items[0] + "."
    if len(items) == 2:
        return f"{items[0]} and {items[1]}."
    return ", ".join(items[:-1]) + f", and {items[-1]}."


def _numbered_join(items: Sequence[str]) -> List[str]:
    """Convert list items to 'First: …', 'Second: …', etc."""
    out: List[str] = []
    for idx, item in enumerate(items, 1):
        prefix = (
            ORDINALS_TITLE[idx] if idx < len(ORDINALS_TITLE) else f"Number {idx}"
        )
        s = item.strip()
        if s and not s.endswith((".", "!", "?")):
            s += "."
        if s:
            out.append(f"{prefix}: {s}")
    return out


# ── Slug utility ──────────────────────────────────────────────────────────────


def slugify(value: str, max_len: int = 42) -> str:
    """Filename-safe slug, e.g. 'The Beginning!' → 'the_beginning'."""
    value = value.lower().replace("—", "-").replace("–", "-")
    value = re.sub(r"[^\w\s-]", "", value)
    value = re.sub(r"[\s_-]+", "_", value.strip())
    return value[:max_len].strip("_")


# ── ManuscriptCleaner class ──────────────────────────────────────────────────


_VALID_NUMBERS = {"expand", "literal", "raw"}
_VALID_BULLETS = {"prose", "numbered", "skip"}
_VALID_HEADINGS = {"announce", "skip"}
_VALID_TABLES = {"announce_read", "placeholder"}
_VALID_URLS = {"remove", "placeholder", "keep"}
_VALID_WORKSHEETS = {"placeholder", "skip"}

_DEFAULT_PLACEHOLDER = (
    "For the complete table, please refer to the print or digital edition."
)
_URL_PLACEHOLDER = "[link]"


class ManuscriptCleaner:
    """Convert a raw manuscript file into a list of cleaned :class:`Chapter` objects."""

    def __init__(
        self,
        numbers: str = "expand",
        bullets: str = "prose",
        headings: str = "announce",
        tables: str = "announce_read",
        urls: str = "remove",
        worksheets: str = "placeholder",
        custom_placeholder: str = _DEFAULT_PLACEHOLDER,
        heading_prefix: str = "",
        words_per_minute: int = 150,
    ) -> None:
        self.numbers = self._validate("numbers", numbers, _VALID_NUMBERS)
        self.bullets = self._validate("bullets", bullets, _VALID_BULLETS)
        self.headings = self._validate("headings", headings, _VALID_HEADINGS)
        self.tables = self._validate("tables", tables, _VALID_TABLES)
        self.urls = self._validate("urls", urls, _VALID_URLS)
        self.worksheets = self._validate("worksheets", worksheets, _VALID_WORKSHEETS)
        self.custom_placeholder = custom_placeholder
        self.heading_prefix = heading_prefix
        self.words_per_minute = max(int(words_per_minute), 1)

    # ── Validation ────────────────────────────────────────────────────────

    @staticmethod
    def _validate(name: str, value: str, allowed: Iterable[str]) -> str:
        if value not in allowed:
            raise ValueError(
                f"Invalid value for {name}: {value!r}. "
                f"Expected one of {sorted(allowed)}."
            )
        return value

    # ── Public entry points ───────────────────────────────────────────────

    def clean_file(self, path: Union[str, Path]) -> List[Chapter]:
        """Read a manuscript file from disk and return cleaned chapters."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Manuscript not found: {path}")
        suffix = path.suffix.lower()
        if suffix == ".docx":
            text = self._read_docx(path)
        elif suffix in {".md", ".markdown", ".txt"}:
            text = path.read_text(encoding="utf-8")
        else:
            raise ValueError(
                f"Unsupported manuscript format: {suffix!r}. "
                "Expected .md, .markdown, .txt, or .docx."
            )
        return self.clean_text(text)

    def clean_text(self, text: str) -> List[Chapter]:
        """Clean raw manuscript text (already loaded) and return chapters."""
        sections = self._split_into_sections(text)
        chapters: List[Chapter] = []
        index = 0
        for title, body in sections:
            cleaned_paragraphs, warnings = self._process_block(body)
            announcement = self._format_heading(title)
            paragraphs: List[str] = []
            if announcement:
                paragraphs.append(announcement)
                paragraphs.append("")
            paragraphs.extend(cleaned_paragraphs)
            chapter_text = self._render_paragraphs(paragraphs)
            if not chapter_text.strip():
                # Drop empty chapters but remember the warning if any.
                continue
            index += 1
            wc = len(chapter_text.split())
            chapters.append(
                Chapter(
                    index=index,
                    title=title,
                    slug=self._make_slug(index, title),
                    text=chapter_text,
                    word_count=wc,
                    estimated_minutes=round(wc / self.words_per_minute, 2),
                    source_warnings=warnings,
                )
            )
        return chapters

    def write_chapters(
        self,
        chapters: Sequence[Chapter],
        output_dir: Union[str, Path],
    ) -> List[Path]:
        """Write each chapter to ``output_dir`` as a UTF-8 ``.txt`` file."""
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        written: List[Path] = []
        for ch in chapters:
            fname = f"{ch.index:02d}_{ch.slug}.txt"
            target = out_dir / fname
            target.write_text(ch.text, encoding="utf-8")
            written.append(target)
        return written

    # ── DOCX loader ───────────────────────────────────────────────────────

    @staticmethod
    def _read_docx(path: Path) -> str:
        """Read a .docx file and return a markdown-ish representation.

        Headings become ``#``-prefixed lines, list paragraphs become ``- ``
        prefixed lines, and tables are emitted as pipe-delimited blocks.
        """
        docx = _docx_module()
        doc = docx.Document(str(path))
        out: List[str] = []
        for block in doc.element.body.iterchildren():
            tag = block.tag.split("}")[-1]
            if tag == "p":
                para = next(
                    (p for p in doc.paragraphs if p._element is block), None
                )
                if para is None:
                    continue
                style_name = (para.style.name or "").lower()
                text = para.text.strip()
                if not text:
                    out.append("")
                    continue
                if style_name.startswith("heading 1"):
                    out.append(f"# {text}")
                elif style_name.startswith("heading 2"):
                    out.append(f"## {text}")
                elif style_name.startswith("heading 3"):
                    out.append(f"### {text}")
                elif "list" in style_name and "number" in style_name:
                    out.append(f"1. {text}")
                elif "list" in style_name:
                    out.append(f"- {text}")
                else:
                    out.append(text)
                out.append("")
            elif tag == "tbl":
                table = next(
                    (t for t in doc.tables if t._element is block), None
                )
                if table is None:
                    continue
                for row in table.rows:
                    cells = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                    out.append("| " + " | ".join(cells) + " |")
                out.append("")
        return "\n".join(out)

    # ── Heading / section splitting ───────────────────────────────────────

    _CHAPTER_RE = re.compile(
        r"^\s*(?:#{1,3}\s*)?chapter\s+(\d+|[ivxlcdm]+)\b(?:[:.\-\s]+(.+))?$",
        re.IGNORECASE,
    )
    _PART_RE = re.compile(
        r"^\s*(?:#{1,3}\s*)?part\s+([IVXLCDM\d]+)\b(?:[:.\-\s]+(.+))?$",
        re.IGNORECASE,
    )

    def _split_into_sections(self, text: str) -> List[Tuple[str, List[str]]]:
        """Split the manuscript into ``(title, body_lines)`` pairs."""
        lines = text.splitlines()
        sections: List[Tuple[str, List[str]]] = []
        current_title: Optional[str] = None
        current_body: List[str] = []

        def flush() -> None:
            if current_title is None:
                # Accumulated lines before any heading — treat as a synthetic
                # first chapter, but only if they contain non-empty content.
                if any(ln.strip() for ln in current_body):
                    sections.append(("", list(current_body)))
            else:
                sections.append((current_title, list(current_body)))

        for line in lines:
            heading_title = self._extract_heading_title(line)
            if heading_title is not None:
                flush()
                current_title = heading_title
                current_body = []
            else:
                current_body.append(line)
        flush()

        # Fallback: if no heading was ever detected, treat the entire body as a
        # single chapter.
        if not sections or all(not title for title, _ in sections):
            return [("", lines)]
        # If the very first chunk has no title but does have content, keep it
        # as an unnamed introductory chapter.
        return [(t, b) for t, b in sections if t or any(ln.strip() for ln in b)]

    def _extract_heading_title(self, line: str) -> Optional[str]:
        """Return the spoken title of a line if it is a chapter/part heading."""
        stripped = line.strip()
        if not stripped:
            return None

        # Markdown H1/H2 headings.
        md_match = re.match(r"^(#{1,2})\s+(.+?)\s*#*\s*$", stripped)
        if md_match:
            title = md_match.group(2).strip()
            return self._canonicalise_title(title)

        # "Chapter N" or "Chapter N: Title" (no leading #).
        chapter_match = self._CHAPTER_RE.match(stripped)
        if chapter_match:
            return self._canonicalise_title(stripped.lstrip("#").strip())

        # "PART N" or "PART N: Subtitle"
        part_match = self._PART_RE.match(stripped)
        if part_match:
            return self._canonicalise_title(stripped.lstrip("#").strip())

        return None

    @staticmethod
    def _canonicalise_title(title: str) -> str:
        """Strip stray punctuation/whitespace and collapse internal spaces."""
        return re.sub(r"\s{2,}", " ", title.strip()).rstrip(":")

    # ── Heading announcement ─────────────────────────────────────────────

    def _format_heading(self, title: str) -> str:
        """Render a heading according to the configured policy."""
        if not title:
            return ""
        if self.headings == "skip":
            return ""
        prefix = (self.heading_prefix + " ").lstrip() if self.heading_prefix else ""

        chapter_match = self._CHAPTER_RE.match(title)
        if chapter_match:
            number_raw = chapter_match.group(1)
            subtitle = chapter_match.group(2) or ""
            chapter_word = self._chapter_word(number_raw)
            spoken = f"Chapter {chapter_word}"
            if subtitle:
                subtitle_clean = subtitle.strip().rstrip(".?!,:")
                spoken += f". {subtitle_clean}"
            return f"{prefix}{spoken}."

        part_match = self._PART_RE.match(title)
        if part_match:
            number_raw = part_match.group(1)
            subtitle = part_match.group(2) or ""
            part_word = self._part_word(number_raw)
            spoken = f"Part {part_word}"
            if subtitle:
                subtitle_clean = subtitle.strip().rstrip(".?!,:")
                spoken += f". {subtitle_clean}"
            return f"{prefix}{spoken}."

        clean_title = title.strip().rstrip(".?!,:")
        return f"{prefix}{clean_title}."

    @staticmethod
    def _chapter_word(raw: str) -> str:
        raw_upper = raw.upper()
        if raw_upper in ROMAN_TO_INT:
            n = ROMAN_TO_INT[raw_upper]
        elif raw.isdigit():
            n = int(raw)
        else:
            return raw
        if 1 <= n < len(ORDINALS_TITLE):
            # Chapter announcements use cardinal-style ("Chapter One"), but the
            # ORDINALS_TITLE list contains the spoken forms we want.
            # Map: 1→One, 2→Two…  Reuse the int→words helper for clarity.
            return _int_to_words(n).capitalize()
        return _int_to_words(n).capitalize()

    @staticmethod
    def _part_word(raw: str) -> str:
        raw_upper = raw.upper()
        if raw_upper in ROMAN_TO_INT:
            return _int_to_words(ROMAN_TO_INT[raw_upper]).capitalize()
        if raw.isdigit():
            return _int_to_words(int(raw)).capitalize()
        return raw

    # ── Block processor ───────────────────────────────────────────────────

    def _process_block(self, lines: Sequence[str]) -> Tuple[List[str], List[str]]:
        """Run the cleaning state machine over a single chapter's body."""
        out: List[str] = []
        warnings: List[str] = []
        # Review flags — counted here, summarised into `warnings` at the end so a
        # human reviewing the Script Editor knows exactly where to look.
        flags = {"long_para": 0, "big_table": 0, "worksheet": 0}
        para: List[str] = []
        bullets: List[str] = []
        checkboxes: List[str] = []
        numbered: List[str] = []
        table_rows: List[List[str]] = []
        in_worksheet = False
        ws_noted = False

        def flush_para() -> None:
            if para:
                joined = " ".join(para)
                if len(joined) > 1200:
                    flags["long_para"] += 1
                out.append(joined)
                para.clear()

        def flush_bullets() -> None:
            if not bullets:
                return
            items = [self._clean_inline(b) for b in bullets]
            bullets.clear()
            self._emit_bullets(items, out)

        def flush_checkboxes() -> None:
            if not checkboxes:
                return
            items = [self._clean_inline(b) for b in checkboxes]
            checkboxes.clear()
            # Checkboxes are always rendered as numbered action items.
            for line in _numbered_join(items):
                out.append(line)

        def flush_numbered() -> None:
            if not numbered:
                return
            items = [self._clean_inline(n) for n in numbered]
            numbered.clear()
            for line in _numbered_join(items):
                out.append(line)

        def flush_table() -> None:
            nonlocal table_rows
            if not table_rows:
                return
            if self.tables == "placeholder":
                out.append(self.custom_placeholder)
            else:
                cols = len(table_rows[0]) if table_rows else 0
                if cols > 6 or len(table_rows) > 12:
                    flags["big_table"] += 1
                spoken = self._render_table(table_rows)
                out.extend(spoken)
            table_rows = []

        def flush_all() -> None:
            flush_para()
            flush_bullets()
            flush_checkboxes()
            flush_numbered()
            flush_table()

        for raw in lines:
            stripped = raw.strip()

            # Horizontal rule
            if re.match(r"^-{3,}$", stripped) or re.match(r"^\*{3,}$", stripped):
                flush_all()
                continue

            # Markdown table row (skip separator rows: |---|---|)
            if stripped.startswith("|") and stripped.endswith("|"):
                # Separator row (|----|----|)
                if re.match(r"^\|[\s:|\-]+\|$", stripped):
                    continue
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                flush_para()
                flush_bullets()
                flush_checkboxes()
                flush_numbered()
                table_rows.append(cells)
                continue

            # Worksheet / fill-in lines
            if "$________" in raw or re.search(r"\$_{4,}", raw) or re.search(
                r"_{6,}", raw
            ):
                if self.worksheets == "skip":
                    in_worksheet = True
                    continue
                in_worksheet = True
                continue

            if in_worksheet:
                if not stripped:
                    continue
                in_worksheet = False
                if self.worksheets == "placeholder" and not ws_noted:
                    flush_all()
                    out.append(self.custom_placeholder)
                    ws_noted = True
                    flags["worksheet"] += 1
                # Fall through and process this line normally.

            # Sub-headers inside body — silent paragraph break
            if re.match(r"^#{2,}\s", raw):
                flush_all()
                continue

            # Blank line — paragraph boundary
            if not stripped:
                flush_all()
                continue

            # Checkbox item — detect BEFORE _clean_inline strips the marker.
            if re.match(r"^[-*]\s*\[\s*[xX ]?\s*\]", stripped):
                flush_para()
                flush_bullets()
                flush_numbered()
                flush_table()
                item = self._clean_inline(raw).strip()
                if item:
                    checkboxes.append(item)
                continue

            cleaned = self._clean_inline(raw)
            if not cleaned:
                continue

            # Bullet item
            bm = re.match(r"^[-*+]\s+(.*)", cleaned)
            if bm:
                flush_para()
                flush_numbered()
                flush_checkboxes()
                flush_table()
                item = bm.group(1).strip()
                if item:
                    bullets.append(item)
                continue

            # Numbered item ("1. Foo" or "1) Foo")
            nm = re.match(r"^\d+[.)]\s+(.*)", cleaned)
            if nm:
                flush_para()
                flush_bullets()
                flush_checkboxes()
                flush_table()
                item = nm.group(1).strip()
                if item:
                    numbered.append(item)
                continue

            # Regular prose line
            flush_bullets()
            flush_checkboxes()
            flush_numbered()
            flush_table()
            para.append(cleaned)

        flush_all()
        cleaned_out = [p for p in out if p.strip()]

        # Leftover-markup detector — anything that should have been cleaned but
        # slipped through is worth a human glance.
        joined_all = "\n".join(cleaned_out)
        if re.search(r"https?://|\|\s*\||(?m:^#{1,6}\s)|_{4,}|\*{2,}", joined_all):
            warnings.append("Possible leftover formatting detected — review this chapter.")

        if flags["long_para"]:
            warnings.append(
                f"{flags['long_para']} very long paragraph(s) — consider manual breaks for natural pacing."
            )
        if flags["big_table"]:
            warnings.append(
                f"{flags['big_table']} large table(s) read aloud as prose — review for clarity."
            )
        if flags["worksheet"]:
            warnings.append("A worksheet/fill-in section was replaced with a placeholder.")

        return cleaned_out, warnings

    # ── Bullet emission ──────────────────────────────────────────────────

    def _emit_bullets(self, items: Sequence[str], out: List[str]) -> None:
        items = [i for i in items if i.strip()]
        if not items:
            return
        if self.bullets == "skip":
            return
        if self.bullets == "numbered":
            for line in _numbered_join(items):
                out.append(line)
            return
        # Default: prose
        avg_len = sum(len(x) for x in items) / max(len(items), 1)
        if avg_len < 90 and len(items) <= 8:
            joined = _prose_join(items)
            if joined:
                out.append(joined)
        else:
            for item in items:
                stripped = item.rstrip(".,;")
                if stripped:
                    out.append(stripped + ".")

    # ── Table emission ───────────────────────────────────────────────────

    def _render_table(self, rows: List[List[str]]) -> List[str]:
        """Speak a table: announce column names, then read each row as prose."""
        if not rows:
            return []
        # Clean each cell of inline markdown.
        cleaned_rows = [[self._clean_inline(cell) for cell in row] for row in rows]
        header, *data_rows = cleaned_rows
        if not header:
            return []
        col_count = len(header)
        header_clean = [h for h in header if h]
        if not header_clean:
            return []
        spoken: List[str] = []
        intro = (
            f"The following table has {_int_to_words(col_count)} columns: "
            + ", ".join(header_clean)
            + "."
        )
        spoken.append(intro)
        for row in data_rows:
            # Pad/truncate to header length.
            padded = (row + [""] * col_count)[:col_count]
            pieces: List[str] = []
            for col_name, value in zip(header, padded):
                if not value:
                    continue
                if col_name:
                    pieces.append(f"{col_name}: {value}")
                else:
                    pieces.append(value)
            if pieces:
                spoken.append("; ".join(pieces) + ".")
        return spoken

    # ── Inline cleaning ──────────────────────────────────────────────────

    def _clean_inline(self, text: str) -> str:
        text = _strip_markdown(text)
        text = _normalise_typography(text)
        text = self._apply_url_policy(text)
        text = expand_abbreviations(text)
        if self.numbers == "expand":
            text = expand_numbers(text)
        elif self.numbers == "literal":
            # Light-weight: drop thousands separators so they don't read as commas.
            text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
        # "raw" leaves digits untouched.
        return re.sub(r"\s{2,}", " ", text).strip()

    def _apply_url_policy(self, text: str) -> str:
        if self.urls == "keep":
            return text
        replacement = "" if self.urls == "remove" else _URL_PLACEHOLDER
        for pat in _URL_PATTERNS:
            text = pat.sub(replacement, text)
        text = _EMAIL_PATTERN.sub(replacement, text)
        if self.urls == "remove":
            # Tidy stray "at  " artefacts left behind by removed URLs.
            text = re.sub(r"\bat\s{2,}", "at ", text)
            text = re.sub(r"\bat\s+(?=to |and |or |for )", "", text)
        return text

    # ── Output helpers ───────────────────────────────────────────────────

    def _render_paragraphs(self, paragraphs: Sequence[str]) -> str:
        content = "\n\n".join(p for p in paragraphs if p is not None)
        content = re.sub(r"\n{3,}", "\n\n", content).strip()
        return content

    def _make_slug(self, index: int, title: str) -> str:
        base = slugify(title) if title else f"chapter_{index:02d}"
        # Chapter slugs are prefixed with "chapter_NN_" for sortability.
        if title and self._CHAPTER_RE.match(title):
            stripped = re.sub(
                r"^chapter\s+\d+\s*[:.\-]?\s*", "", title, flags=re.IGNORECASE
            )
            base = slugify(stripped) if stripped else f"chapter_{index:02d}"
            return f"chapter_{index:02d}_{base}".rstrip("_")
        if title and self._PART_RE.match(title):
            stripped = re.sub(
                r"^part\s+[ivxlcdm\d]+\s*[:.\-]?\s*", "", title, flags=re.IGNORECASE
            )
            base = slugify(stripped) if stripped else f"part_{index:02d}"
            return f"part_{index:02d}_{base}".rstrip("_")
        if not base:
            base = f"chapter_{index:02d}"
        return base


# ── CLI ──────────────────────────────────────────────────────────────────────


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m chatterbox.manuscript",
        description=(
            "Convert a manuscript (.md / .txt / .docx) into TTS-ready "
            "per-chapter scripts."
        ),
    )
    parser.add_argument("input", help="Path to the manuscript file.")
    parser.add_argument(
        "--output",
        "-o",
        default="./audiobook_scripts",
        help="Directory to write per-chapter .txt files (default: ./audiobook_scripts).",
    )
    parser.add_argument(
        "--numbers",
        choices=sorted(_VALID_NUMBERS),
        default="expand",
        help="Number normalisation policy (default: expand).",
    )
    parser.add_argument(
        "--bullets",
        choices=sorted(_VALID_BULLETS),
        default="prose",
        help="Bullet-list handling (default: prose).",
    )
    parser.add_argument(
        "--headings",
        choices=sorted(_VALID_HEADINGS),
        default="announce",
        help="Heading handling (default: announce).",
    )
    parser.add_argument(
        "--tables",
        choices=sorted({"announce-read", "placeholder"}),
        default="announce-read",
        help="Table handling (default: announce-read).",
    )
    parser.add_argument(
        "--urls",
        choices=sorted(_VALID_URLS),
        default="remove",
        help="URL / email handling (default: remove).",
    )
    parser.add_argument(
        "--worksheets",
        choices=sorted(_VALID_WORKSHEETS),
        default="placeholder",
        help="Worksheet / fill-in handling (default: placeholder).",
    )
    parser.add_argument(
        "--placeholder",
        default=_DEFAULT_PLACEHOLDER,
        help="Custom placeholder text for tables / worksheets.",
    )
    parser.add_argument(
        "--wpm",
        type=int,
        default=150,
        help="Words-per-minute used to estimate runtime (default: 150).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Process the manuscript but don't write any files.",
    )
    return parser


def clean_manuscript_cli(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point. Returns the process exit code."""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    cleaner = ManuscriptCleaner(
        numbers=args.numbers,
        bullets=args.bullets,
        headings=args.headings,
        tables=args.tables.replace("-", "_"),
        urls=args.urls,
        worksheets=args.worksheets,
        custom_placeholder=args.placeholder,
        words_per_minute=args.wpm,
    )

    try:
        chapters = cleaner.clean_file(args.input)
    except (FileNotFoundError, ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not chapters:
        print("No chapters detected in manuscript.", file=sys.stderr)
        return 1

    total_words = sum(ch.word_count for ch in chapters)
    total_minutes = round(total_words / cleaner.words_per_minute, 1)
    print(f"Detected {len(chapters)} chapter(s).")
    print(f"Total words: {total_words:,}  (~{total_minutes} minutes @ {cleaner.words_per_minute} wpm)\n")
    for ch in chapters:
        print(
            f"  {ch.index:02d}. {ch.title[:50]:<50} "
            f"{ch.word_count:>6,} words  ~{ch.estimated_minutes:>5.1f} min"
        )

    if not args.dry_run:
        written = cleaner.write_chapters(chapters, args.output)
        print(f"\nWrote {len(written)} files to {Path(args.output).resolve()}")

    return 0


def main() -> None:  # pragma: no cover - thin CLI wrapper
    raise SystemExit(clean_manuscript_cli())


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    main()
