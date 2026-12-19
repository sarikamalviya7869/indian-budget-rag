"""Markdown and text cleaning helpers for Union Budget 2026-2027 PDFs."""

import re

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]+")
_HTML_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_SUP_TAG_RE = re.compile(r"</?sup>", re.IGNORECASE)
_STANDALONE_PAGE_NUM_RE = re.compile(r"^\s*\d{1,3}\s*$")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_PICTURE_COMMENT_RE = re.compile(r"<!--\s*(?:Start|End) of picture text\s*-->")

# Verified structured summary for the Rupee Comes From / Goes To infographics
# in Budget at a Glance 2026-2027 (pages 6 and 7).
RUPEE_COMES_FROM_TABLE = """## Rupee Comes From (Budget 2026-27 vs 2025-26, in paise)

| Source | Budget 2025-26 (paise) | Budget 2026-27 (paise) |
|---|---:|---:|
| Borrowings & Other Liabilities | 24 | 24 |
| Income Tax (includes STT) | 22 | 21 |
| Corporation Tax | 17 | 18 |
| GST & Other Taxes | 18 | 15 |
| Non-Tax Revenue | 9 | 10 |
| Union Excise Duties | 5 | 6 |
| Customs | 4 | 4 |
| Non-Debt Capital Receipts | 1 | 2 |

Notes: Total receipts include States' share of taxes and duties. Income tax includes Securities Transaction Tax (STT)."""

RUPEE_GOES_TO_TABLE = """## Rupee Goes To (Budget 2026-27 vs 2025-26, in paise)

| Expenditure Item | Budget 2025-26 (paise) | Budget 2026-27 (paise) |
|---|---:|---:|
| States' Share of Taxes | 22 | 22 |
| Interest Payment | 20 | 20 |
| Central Sector Scheme (excl. capital outlay on defence & major subsidies) | 16 | 17 |
| Defence | 8 | 11 |
| Centrally Sponsored Scheme | 8 | 8 |
| Finance Commission & Other Transfers | 8 | 7 |
| Other Expenditures | 8 | 7 |
| Major Subsidies | 6 | 6 |
| Civil Pension | 2 | 2 |

Notes: Total expenditure includes States' share of taxes and duties."""


def strip_bilingual_noise(text: str) -> str:
    """Remove Devanagari text and Hindi chart-unit artifacts."""
    cleaned = text.replace("[ िै. p.]", "").replace("[पै. p.]", "").replace("[ िै.p.]", "")
    cleaned = _DEVANAGARI_RE.sub(" ", cleaned)
    return cleaned


def clean_markdown_table_line(line: str) -> str:
    """Clean empty Hindi columns and inline HTML tags from a Markdown table row."""
    if not line.lstrip().startswith("|"):
        return line
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    # Drop cells that became empty after Devanagari stripping, except in separator rows
    is_sep = all(set(c) <= set("-: ") for c in cells if c)
    if is_sep:
        non_empty = [c for c in cells if c]
        return "| " + " | ".join(non_empty) + " |" if non_empty else ""

    cleaned_cells: list[str] = []
    for idx, cell in enumerate(cells):
        cell = _HTML_BR_RE.sub(" ", cell)
        cell = _SUP_TAG_RE.sub("", cell)
        cell = _MULTI_SPACE_RE.sub(" ", cell).strip()
        # Drop duplicate leftover Hindi index column like "**1.**" when English column also starts with "1."
        if idx == 0 and re.fullmatch(r"\*{0,2}\d{1,2}\.\*{0,2}", cell) and len(cells) >= 3:
            continue
        if cell:
            cleaned_cells.append(cell)
    if not cleaned_cells:
        return ""
    return "| " + " | ".join(cleaned_cells) + " |"


def clean_page_markdown(
    text: str,
    *,
    is_bilingual: bool = False,
) -> str:
    """Normalize extracted page Markdown and remove noise."""
    if not text or not text.strip():
        return ""

    text = _PICTURE_COMMENT_RE.sub("", text)
    text = _SUP_TAG_RE.sub("", text)
    text = _HTML_BR_RE.sub(" ", text)

    if is_bilingual:
        text = strip_bilingual_noise(text)

    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if _STANDALONE_PAGE_NUM_RE.match(line):
            continue
        if line.startswith("|"):
            line = clean_markdown_table_line(line)
            if not line:
                continue
        else:
            line = _MULTI_SPACE_RE.sub(" ", line)
        cleaned_lines.append(line)

    result = "\n".join(cleaned_lines)
    result = _MULTI_NEWLINE_RE.sub("\n\n", result).strip()
    return result
