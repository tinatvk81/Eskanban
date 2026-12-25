"""Shared per-city neighbourhood extraction from free-text addresses.

The Mashhad neighbourhood catalog is loaded from the same JSON source used
by migration 0012. Multiple municipal-region rows with the same name become
one extraction candidate.

Aliases are maintained separately because some names used in real ads are
not present in the official catalog.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

# The migration and runtime extractor intentionally share this source file.
_CATALOG_PATH = (
    Path(__file__).resolve().parents[2]
    / "alembic"
    / "data"
    / "mashhad_neighborhoods.json"
)

# (written form, canonical display name)
#
# Keep aliases explicit. Do not use substring matching, stemming, or fuzzy
# matching: for example, "سجاد" and "سجادیه" are separate neighbourhoods.
_MASHHAD_ALIASES: tuple[tuple[str, str], ...] = (
    ("آزادشهر", "آزاد شهر"),
    ("احمدآباد", "احمد آباد"),
    ("وکیل‌آباد", "وکیل آباد"),
    ("وکیل اباد", "وکیل آباد"),
    ("وکیلاباد", "وکیل آباد"),
    ("کوه سنگی", "کوهسنگی"),
    ("طوس", "توس"),
    ("ده‌نو", "ده‌نو"),
    ("دهنو", "ده‌نو"),
    ("عباس‌آباد", "عباس آباد"),
    ("عباس اباد", "عباس آباد"),
    ("قاسم‌آباد", "قاسم‌آباد"),
    ("قاسم آباد", "قاسم‌آباد"),
    ("هاشمی‌نژاد", "هاشمی‌نژاد"),
    ("هاشمی نژاد", "هاشمی‌نژاد"),
    ("شهرک لادن", "لادن"),
    ("شهرک ولیعصر", "ولیعصر"),
    ("شهرک ولی‌عصر", "ولیعصر"),
    ("ولی عصر", "ولیعصر"),
    ("شهید کاوه", "شهید کاوه"),
    ("کاوه", "شهید کاوه"),
    ("حسابی", "حسابی"),
    ("نقویه", "نقویه"),
    ("امیرآباد", "امیرآباد"),
    ("فوکا", "فوکا"),
    ("افق", "افق"),
    ("راستی", "راستی"),
    ("ابوذر", "ابوذر"),
    ("گلشهر", "گلشهر"),
    ("فردوسی", "فردوسی"),
    ("دلاویز", "دلاویز"),
    ("اسکناس", "اسکناس"),
    ("برغمد", "برغمد"),
    ("ملک‌آباد", "ملک آباد"),
    ("ملک آباد", "ملک آباد"),
    ("سعدی", "سعدی"),
    ("مصفا", "مصفا"),
    ("میثاق", "میثاق"),
    ("بزرگمهر", "بزرگمهر"),
    ("شهید کاوه", "شهید کاوه"),
    ("اقدسیه", "اقدسیه"),
    ("عصمتیه", "عصمتیه"),
    ("فکوری", "فکوری"),
    ("طرحچی", "طرحچی"),
    ("عمادخراسانی", "عماد خراسانی"),
    ("عماد خراسانی", "عماد خراسانی"),
    ("مجیدیه", "مجیدیه"),
    ("دلاوران", "دلاوران"),
    ("مطهری", "شهید مطهری"),
    ("ستاری", "ستاری"),
    ("چراغچی", "چراغچی"),
    ("سامانیه", "سامانیه"),
    ("شیرحصار", "شیرحصار"),
)

_CHARMAP = str.maketrans({
    "ي": "ی",
    "ك": "ک",
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ة": "ه",
    "ؤ": "و",
    "ئ": "ی",
})

# Space, ZWNJ, hyphens and dash variants are interchangeable separators.
_SEP = r"[\u200c\s\-\u2010\u2011\u2012\u2013\u2014]*"
_LEADING = r"(?<![A-Za-zآ-ی])"
_TRAILING = r"(?![A-Za-zآ-ی])"

# A match immediately following one of these words is probably a street,
# boulevard, road, square, etc., rather than a neighbourhood.
_STREET_PREFIX = re.compile(
    r"(?:^|[\s،,؛;])"
    r"(?:خیابان|بلوار|کوچه|میدان|بزرگراه|اتوبان|جاده|آزادراه|"
    r"چهارراه|پل|زیرگذر|بزرگراهِ)"
    r"\s*$"
)


def _fold(value: str) -> str:
    """Normalize spelling for matching and alias lookup."""
    value = value.translate(_CHARMAP)
    value = value.replace("\u200c", " ")
    return " ".join(value.split()).strip().lower()


def _load_mashhad_catalog() -> tuple[str, ...]:
    if not _CATALOG_PATH.is_file():
        raise FileNotFoundError(
            "Mashhad neighbourhood catalog is missing: "
            f"{_CATALOG_PATH}. Ensure alembic/data is included in the API image."
        )

    data = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
    items = data.get("items")

    if not isinstance(items, list):
        raise ValueError(
            f"Invalid Mashhad neighbourhood catalog format: {_CATALOG_PATH}"
        )

    names: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict):
            continue

        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            continue

        names.setdefault(_fold(name), name.strip())

    if not names:
        raise ValueError("Mashhad neighbourhood catalog contains no valid names.")

    return tuple(names.values())


def _build_mashhad_entries() -> tuple[tuple[str, str], ...]:
    catalog_names = _load_mashhad_catalog()
    canonical_by_key = {_fold(name): name for name in catalog_names}

    entries: dict[tuple[str, str], None] = {}

    # Every catalog neighbourhood is an extraction candidate.
    for name in catalog_names:
        entries[(name, name)] = None

    # Aliases may point to a catalog name with a different spelling.
    # If the target is not in the catalog, preserve the explicit alias target.
    for pattern, display in _MASHHAD_ALIASES:
        canonical = canonical_by_key.get(_fold(display), display)
        entries[(pattern, canonical)] = None

    return tuple(entries)


# Public compatibility mapping: callers can inspect the city's lexicon.
DISTRICTS_BY_CITY: dict[str, tuple[tuple[str, str], ...]] = {
    "مشهد": _build_mashhad_entries(),
}


@lru_cache(maxsize=512)
def _district_regex(name: str) -> re.Pattern[str]:
    folded = name.translate(_CHARMAP)
    parts = [
        part
        for part in re.split(r"[\u200c\s]+", folded)
        if part
    ]
    body = _SEP.join(re.escape(part) for part in parts)
    return re.compile(_LEADING + body + _TRAILING, re.IGNORECASE)


@lru_cache(maxsize=32)
def regexes(city: str) -> tuple[tuple[re.Pattern[str], str], ...]:
    """Compiled extraction patterns for one city."""
    return tuple(
        (_district_regex(pattern), display)
        for pattern, display in DISTRICTS_BY_CITY.get(city, ())
    )


# Only names that are genuinely ambiguous between a neighbourhood and
# a street/place name should be rejected in street context.
_STREET_AMBIGUOUS_NAMES = frozenset({"دانشگاه"})


def _is_street_context(text: str, start: int, display: str) -> bool:
    """Reject ambiguous neighbourhood names when used as street names."""
    if display not in _STREET_AMBIGUOUS_NAMES:
        return False

    prefix = text[max(0, start - 45):start]
    return _STREET_PREFIX.search(prefix) is not None


def extract_district(city: str, *texts: str | None) -> str | None:
    """Return the earliest valid canonical neighbourhood found in free text.

    At the same position, the longest match wins. Matches immediately
    following street markers such as "خیابان" or "بلوار" are ignored.
    """
    text = " ".join(value for value in texts if value)
    if not text:
        return None

    text = text.translate(_CHARMAP)

    best_key: tuple[int, int] | None = None
    best_display: str | None = None

    for rx, display in regexes(city):
        for match in rx.finditer(text):
            if _is_street_context(text, match.start(), display):
                continue

            key = (match.start(), -(match.end() - match.start()))
            if best_key is None or key < best_key:
                best_key = key
                best_display = display

    return best_display


def curated_names(city: str) -> tuple[str, ...]:
    """Return unique catalog names, excluding extraction-only aliases."""
    if city == "مشهد":
        return _load_mashhad_catalog()
    return ()
