"""Core Persian/Arabic character normalization and numeral conversion utilities."""

from __future__ import annotations

import re
import unicodedata

# Bidirectional control marks commonly embedded in Divar UI strings (e.g. U+200F RLM)
_BIDI_CONTROL_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

PERSIAN_TO_ASCII_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
ARABIC_TO_ASCII_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

CHAR_NORMALIZATION_MAP = str.maketrans(
    {
        "ي": "ی",
        "ى": "ی",
        "ئ": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "ؤ": "و",
        "أ": "ا",
        "إ": "ا",
        "ٱ": "ا",
        "٬": ",",
        "٫": ".",
        "،": ",",
        "؛": ";",
    }
)


def normalize_digits(text: str) -> str:
    """Convert Persian and Arabic-Indic numerals to ASCII digits."""
    if not text:
        return ""
    return text.translate(PERSIAN_TO_ASCII_DIGITS).translate(ARABIC_TO_ASCII_DIGITS)


def strip_bidi_controls(text: str) -> str:
    """Remove invisible Unicode directional markers and BOM characters."""
    if not text:
        return ""
    return _BIDI_CONTROL_RE.sub("", text)


def normalize_persian_text(text: str, *, preserve_newlines: bool = False) -> str:
    """Normalize Arabic/Persian character variants, digits, and whitespace."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = strip_bidi_controls(cleaned)
    cleaned = cleaned.translate(CHAR_NORMALIZATION_MAP)
    cleaned = normalize_digits(cleaned)
    # Normalize ZWNJ runs to single space or keep single ZWNJ cleanly
    cleaned = re.sub(r"\u200c+", "\u200c", cleaned)
    if preserve_newlines:
        lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in cleaned.splitlines()]
        cleaned = "\n".join(lines)
        cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()
    else:
        cleaned = _MULTI_SPACE_RE.sub(" ", cleaned.replace("\n", " ")).strip()
    return cleaned


def normalize_neighborhood_exact_key(name: str) -> str:
    """Normalize Persian chars/digits/ZWNJ/spaces while preserving parenthetical qualifiers."""
    text = normalize_persian_text(name)
    text = text.replace("\u200c", " ")
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"\s*\(\s*", " (", text)
    text = re.sub(r"\s*\)\s*", ") ", text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    return text


def normalize_neighborhood_key(name: str) -> str:
    """Produce a canonical lookup key for neighborhood comparison (removes ZWNJ/punctuation)."""
    text = normalize_persian_text(name)
    # Replace ZWNJ and dashes/parens separators with space for fuzzy canonical key
    text = text.replace("\u200c", " ")
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"[-_/]+", " ", text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    return text
