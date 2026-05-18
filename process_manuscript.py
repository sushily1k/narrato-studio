#!/usr/bin/env python3
"""
Wealth at Any Age — Manuscript to Audiobook Script Processor

Reads the markdown manuscript and writes per-chapter clean .txt files
optimised for TTS (Chatterbox Audiobook app).

What it does:
  • Splits into chapters / named sections
  • Strips all markdown formatting (headers, bold, italic, code)
  • Converts bullet lists → comma-joined prose (short) or sentence-per-item (long)
  • Converts numbered lists → "First: … Second: …"
  • Replaces fill-in worksheets and tables with a brief spoken note
  • Injects Part announcements before the first chapter of each Part
  • Condenses the legal disclaimer to 4 sentences
  • Skips copyright page, table of contents, and cheat-sheet
  • Removes URLs and email addresses
"""

import re
from pathlib import Path

INPUT  = Path("/Volumes/Exp/AI_Work/chatterbox-isolated/Book/FINAL_MANUSCRIPT_v3.md")
OUTPUT = Path("/Volumes/Exp/AI_Work/chatterbox-isolated/Book/audiobook_scripts")

# ── Constants ─────────────────────────────────────────────────────────────────

ORDINALS = [
    "", "First", "Second", "Third", "Fourth", "Fifth",
    "Sixth", "Seventh", "Eighth", "Ninth", "Tenth",
    "Eleventh", "Twelfth", "Thirteenth", "Fourteenth", "Fifteenth",
    "Sixteenth", "Seventeenth", "Eighteenth", "Nineteenth", "Twentieth",
]

ROMAN = {
    "I": "One", "II": "Two", "III": "Three", "IV": "Four",
    "V": "Five", "VI": "Six", "VII": "Seven",
}

# H1 sections to drop entirely (visual-only content)
SKIP_HEADINGS = frozenset({
    "WEALTH AT ANY AGE",
    "Copyright Page",
    "Table of Contents",
    "The Wealth at Any Age Cheat Sheet",
})


# ── Inline text cleaning ──────────────────────────────────────────────────────

def clean_inline(text: str) -> str:
    """Strip markdown markup and normalise typographic characters."""
    # Bold-italic, bold, italic (non-greedy within a line)
    text = re.sub(r'\*{3}(.+?)\*{3}', r'\1', text)
    text = re.sub(r'\*{2}(.+?)\*{2}', r'\1', text)
    text = re.sub(r'\*([^*\n]+?)\*',  r'\1', text)
    text = re.sub(r'_{2}(.+?)_{2}',   r'\1', text)
    text = re.sub(r'_([^_\n]+?)_',    r'\1', text)
    # Inline code
    text = re.sub(r'`([^`]+?)`', r'\1', text)
    # Markdown checkboxes  - [ ] / - [x]
    text = re.sub(r'-\s*\[\s*[xX ]?\s*\]\s*', '', text)
    # URLs and emails (full URLs, www-prefixed, bare domains, emails)
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'\bwww\.\S+',   '', text)
    text = re.sub(r'\b[a-zA-Z][a-zA-Z0-9-]+\.(?:com|org|net|io|co|ai|app|edu|gov|info)(?:/\S*)?\b', '', text)
    text = re.sub(r'\b[\w.+-]+@[\w.-]+\.\w{2,}\b', '', text)
    # Clean up "at  " or "at  to" artefacts from removed URLs
    text = re.sub(r'\bat\s{2,}', 'at ', text)
    text = re.sub(r'\bat\s+(?=to |and |or |for )', '', text)
    # Math / special symbols → spoken equivalents
    replacements = [
        (' − ', ' minus '), ('−', ' minus '),
        (' × ', ' times '), ('×', ' times '),
        (' ÷ ', ' divided by '), ('÷', ' divided by '),
        ('≈', 'approximately '), ('≥', ' or more'), ('≤', ' or less'),
        ('≠', ' not equal to '), ('→', ', which means '),
        (' — ', ', '), ('—', ', '),   # em-dash → comma (most natural for TTS)
        (' – ', ', '), ('–', ', '),   # en-dash too
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    # Curly quotes → straight (model punc_norm expects straight)
    text = text.replace('“', '"').replace('”', '"')
    text = text.replace('‘', "'").replace('’', "'")
    text = text.replace('…', '...')
    # Collapse extra spaces
    return re.sub(r' {2,}', ' ', text).strip()


# ── List helpers ──────────────────────────────────────────────────────────────

def prose_join(items: list[str]) -> str:
    """Join list items as natural spoken prose."""
    items = [i.strip().rstrip('.,;') for i in items if i.strip()]
    if not items:   return ''
    if len(items) == 1: return items[0] + '.'
    if len(items) == 2: return f"{items[0]} and {items[1]}."
    return ', '.join(items[:-1]) + f', and {items[-1]}.'


def numbered_join(items: list[str]) -> list[str]:
    """Convert list items to 'First: …', 'Second: …' etc."""
    out = []
    for i, item in enumerate(items, 1):
        prefix = ORDINALS[i] if i < len(ORDINALS) else f"Number {i}"
        s = item.strip()
        if s and not s.endswith(('.', '!', '?')): s += '.'
        if s: out.append(f"{prefix}: {s}")
    return out


# ── Content block processor ───────────────────────────────────────────────────

def process_block(lines: list[str]) -> list[str]:
    """
    Convert raw markdown body lines into a list of clean paragraph strings.

    Rules:
      • Horizontal rules, ## / ### headers → silent break (empty slot)
      • Tables and $________ lines → replaced once with a single spoken note
      • Bullet lists → prose joined (short) or one sentence per item (long)
      • Numbered lists → ordinal-prefixed sentences
      • Everything else → cleaned prose paragraph
    """
    out: list[str] = []
    para:    list[str] = []   # accumulating prose words
    bullets: list[str] = []   # accumulating bullet items
    nums:    list[str] = []   # accumulating numbered items
    in_ws    = False           # inside worksheet / table block
    ws_noted = False           # have we already inserted the worksheet note?

    def flush_para():
        if para:
            out.append(' '.join(para))
            para.clear()

    def flush_bullets():
        if not bullets: return
        items = [clean_inline(b) for b in bullets]
        bullets.clear()
        avg_len = sum(len(x) for x in items) / max(len(items), 1)
        if avg_len < 90 and len(items) <= 8:
            s = prose_join(items)
            if s: out.append(s)
        else:
            for item in items:
                s = item.rstrip('.,;')
                if s: out.append(s + '.')

    def flush_nums():
        if not nums: return
        items = [clean_inline(n) for n in nums]
        nums.clear()
        for s in numbered_join(items):
            out.append(s)

    def flush_all():
        flush_para(); flush_bullets(); flush_nums()

    for raw in lines:
        stripped = raw.strip()

        # ── Horizontal rules ──────────────────────────────────────────────────
        if re.match(r'^-{3,}$', stripped) or re.match(r'^\*{3,}$', stripped):
            flush_all()
            continue

        # ── Tables and fill-in worksheet lines ───────────────────────────────
        if stripped.startswith('|') or '$________' in raw or re.search(r'\$_{4,}', raw):
            in_ws = True
            continue

        # ── Exiting a worksheet block ─────────────────────────────────────────
        if in_ws:
            if not stripped:
                continue   # drain trailing blanks inside worksheet
            in_ws = False
            if not ws_noted:
                flush_all()
                out.append(
                    'For the complete fill-in worksheet, please refer to the '
                    'print or digital edition of this book.'
                )
                ws_noted = True
            # Fall through to process this non-blank, non-worksheet line normally

        # ── Sub-headers (## / ###) → silent paragraph break ───────────────────
        if re.match(r'^#{2,}\s', raw):
            flush_all()
            continue

        # ── Empty line → paragraph boundary ───────────────────────────────────
        if not stripped:
            flush_all()
            continue

        # ── Checkbox item (action items: - [ ] text) → numbered list ─────────
        # Must detect BEFORE clean_inline, which strips the checkbox marker.
        if re.match(r'^[-*]\s*\[\s*[xX ]?\s*\]', stripped):
            flush_para(); flush_bullets()
            item = clean_inline(raw).strip()
            if item: nums.append(item)
            continue

        cleaned = clean_inline(raw)
        if not cleaned:
            continue

        # ── Bullet item ───────────────────────────────────────────────────────
        bm = re.match(r'^[-*+]\s+(.*)', cleaned)
        if bm:
            flush_para(); flush_nums()
            item = bm.group(1).strip()
            if item: bullets.append(item)
            continue

        # ── Numbered item ─────────────────────────────────────────────────────
        nm = re.match(r'^\d+[.)]\s+(.*)', cleaned)
        if nm:
            flush_para(); flush_bullets()
            item = nm.group(1).strip()
            if item: nums.append(item)
            continue

        # ── Regular prose line ────────────────────────────────────────────────
        flush_bullets(); flush_nums()
        para.append(cleaned)

    flush_all()
    return [p for p in out if p.strip()]


# ── File writer ───────────────────────────────────────────────────────────────

def write_file(path: Path, paragraphs: list[str]):
    """Write paragraphs to file, separated by blank lines. Collapse triple+ newlines."""
    content = '\n\n'.join(p for p in paragraphs if p is not None)
    content = re.sub(r'\n{3,}', '\n\n', content).strip()
    path.write_text(content, encoding='utf-8')
    return len(content.split())


def slugify(s: str) -> str:
    s = s.lower().replace('—', '-').replace('–', '-')
    s = re.sub(r'[^\w\s-]', '', s)
    s = re.sub(r'[\s_-]+', '_', s.strip())
    return s[:42]


# ── Main processor ────────────────────────────────────────────────────────────

def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    text = INPUT.read_text(encoding='utf-8')

    # ── Parse into flat list of (heading, body_lines) ─────────────────────────
    # Split on every line that starts with "# " (H1 only)
    parts = re.split(r'(?m)^(?=# (?!#))', text)
    sections: list[tuple[str, list[str]]] = []
    for part in parts:
        if not part.strip():
            continue
        lines = part.splitlines()
        heading_line = lines[0] if lines else ''
        if not heading_line.startswith('# '):
            continue
        heading = heading_line[2:].strip()
        body    = lines[1:]
        sections.append((heading, body))

    print(f"Parsed {len(sections)} H1 sections from manuscript.\n")

    # ── State machine ──────────────────────────────────────────────────────────
    file_seq            = 0
    pending_part        = ''    # Part announcement line to prepend to next chapter
    pending_part_intro: list[str] = []   # Part body paragraphs (Parts IV-VII have these)
    skip_next           = False  # True after consuming a PART heading (skip subtitle)
    last_ch_num: int | None = None   # Set when we see "Chapter N", consumed by title

    produced: list[tuple[Path, int]] = []   # (path, word_count)

    def emit(path_suffix: str, paragraphs: list[str]) -> Path:
        nonlocal file_seq
        file_seq += 1
        p = OUTPUT / path_suffix
        wc = write_file(p, paragraphs)
        produced.append((p, wc))
        return p

    for idx, (heading, body) in enumerate(sections):

        # ── Always consume skip_next first ────────────────────────────────────
        if skip_next:
            skip_next = False
            # This heading was the Part subtitle — already folded into pending_part
            # BUT: check if there's actual content in the body (e.g. step 0 scenarios)
            # If the body is just hyphens/blanks, truly skip. Otherwise treat as prose.
            non_empty = [l for l in body if l.strip() and not re.match(r'^-{3,}$', l.strip())]
            # Part subtitle bodies are always empty — safe to skip
            if non_empty:
                # Unexpected content under a subtitle; attach to pending block
                print(f"  [NOTE] Non-empty subtitle body for '{heading}' — content dropped.")
            continue

        # ── Completely skip these ─────────────────────────────────────────────
        if heading in SKIP_HEADINGS:
            continue

        # ── Subtitle-style headings that are Part subtitles ───────────────────
        # Guard in case skip_next missed them (shouldn't happen, but be safe)
        if re.match(r'^(WHERE ARE YOU NOW\?|YOUR \d|THE MODERN WEALTH|EXECUTION)', heading):
            continue

        # ── Legal disclaimer → 4-sentence condensed version ──────────────────
        if heading == "Financial and Legal Disclaimer":
            emit("00_disclaimer.txt", [
                "Disclaimer.",
                "",
                "This book is for educational and informational purposes only. "
                "Nothing in it constitutes financial, legal, or tax advice of any kind. "
                "Please consult a qualified financial advisor, attorney, or tax professional "
                "before making any financial decisions. "
                "All investing involves risk, and past performance does not guarantee future results.",
            ])
            continue

        # ── Dedication ────────────────────────────────────────────────────────
        if heading == "Dedication":
            emit("00_dedication.txt", ["Dedication.", ""] + process_block(body))
            continue

        # ── Preface ───────────────────────────────────────────────────────────
        if heading == "Preface":
            emit("01_preface.txt", ["Preface.", ""] + process_block(body))
            continue

        # ── PART heading — two formats ────────────────────────────────────────
        #   Format A (Parts I-III): "PART II"  — subtitle in the NEXT H1
        #   Format B (Parts IV-VII): "PART IV: YOUR 40s — THE LEVERAGE DECADE"
        #                             — subtitle embedded, body has intro paragraphs
        m_part = re.match(r'^PART ([IVX]+)(?::\s*(.+))?$', heading)
        if m_part:
            roman          = m_part.group(1)
            spoken         = ROMAN.get(roman, roman)
            inline_sub     = m_part.group(2)   # None for Format A, text for Format B

            if inline_sub:
                # Format B: subtitle in heading, body has 1-3 intro paragraphs
                sub_clean    = clean_inline(inline_sub).rstrip('?!.,')
                pending_part = f"Part {spoken}. {sub_clean}."
                # Collect the body intro paragraphs to prepend to first chapter
                pending_part_intro = process_block(body)
            else:
                # Format A: subtitle is the next H1 heading
                subtitle = ""
                if idx + 1 < len(sections):
                    subtitle  = sections[idx + 1][0]
                    skip_next = True   # consume subtitle heading
                sub_clean    = subtitle.rstrip('?!.,')
                pending_part = f"Part {spoken}. {sub_clean}." if sub_clean else f"Part {spoken}."
                pending_part_intro = []
            continue

        # ── "Step 0" — treated as a named chapter ────────────────────────────
        if heading.startswith("Step 0:"):
            preamble = ([pending_part, ""] + pending_part_intro + [""]
                        if pending_part else [])
            pending_part       = ""
            pending_part_intro = []
            title_spoken = clean_inline(heading) + "."
            paras = [title_spoken, ""] + preamble + process_block(body)
            slug  = slugify("step 0 priority decision")
            emit(f"{file_seq + 1:02d}_{slug}.txt", paras)
            continue

        # ── "Chapter N" heading → save number, wait for title ────────────────
        m_ch = re.match(r'^Chapter (\d+)$', heading)
        if m_ch:
            last_ch_num = int(m_ch.group(1))
            continue   # title heading comes next

        # ── Chapter title heading (follows Chapter N) ─────────────────────────
        if last_ch_num is not None:
            ch_num      = last_ch_num
            last_ch_num = None
            ch_title    = heading

            preamble = []
            if pending_part:
                preamble += [pending_part, ""]
            if pending_part_intro:
                preamble += pending_part_intro + [""]
            pending_part       = ""
            pending_part_intro = []

            announcement = f"Chapter {ch_num}. {ch_title}."
            content      = process_block(body)
            paras        = [announcement, ""] + preamble + content

            slug  = slugify(ch_title)
            fname = f"{file_seq + 1:02d}_chapter_{ch_num:02d}_{slug}.txt"
            emit(fname, paras)
            continue

        # ── Epilogue ──────────────────────────────────────────────────────────
        if heading.startswith("Epilogue"):
            paras = ["Epilogue. The Wealth You Cannot Count.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_epilogue.txt", paras)
            continue

        # ── A Note on the Information in This Book ────────────────────────────
        if "Note on the Information" in heading:
            paras = ["A Note on the Information in This Book.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_note_on_information.txt", paras)
            continue

        # ── Appendix ──────────────────────────────────────────────────────────
        if heading.startswith("Appendix"):
            paras = ["Appendix. The Wealth Builder's Toolkit.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_appendix.txt", paras)
            continue

        # ── Glossary ──────────────────────────────────────────────────────────
        if heading.startswith("Glossary"):
            paras = ["Glossary of Key Financial Terms.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_glossary.txt", paras)
            continue

        # ── Acknowledgments ───────────────────────────────────────────────────
        if heading == "Acknowledgments":
            paras = ["Acknowledgments.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_acknowledgments.txt", paras)
            continue

        # ── About the Author ──────────────────────────────────────────────────
        if heading == "About the Author":
            paras = ["About the Author.", ""] + process_block(body)
            emit(f"{file_seq + 1:02d}_about_the_author.txt", paras)
            continue

        # ── Unrecognised section ──────────────────────────────────────────────
        print(f"  [WARN] Unhandled section (idx {idx}): '{heading[:80]}'")

    # ── Summary ───────────────────────────────────────────────────────────────
    total_words = sum(wc for _, wc in produced)
    print(f"\n{'─'*60}")
    print(f"Produced {len(produced)} audiobook script files")
    print(f"Total words: {total_words:,}  (~{total_words // 150} min at 150 wpm)")
    print(f"Output directory: {OUTPUT}\n")
    for path, wc in produced:
        print(f"  {path.name:<55} {wc:>6,} words")


if __name__ == "__main__":
    main()
