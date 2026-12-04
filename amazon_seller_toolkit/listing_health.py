"""Offline listing health checks.

Feed in the listing content you already have (from a flat file, the SP-API
Listings Items API, or a copy/paste) and get back a list of findings with a
severity. The defaults follow Amazon's published title requirements and
common style-guide limits; category style guides can differ, so every limit
is configurable through ``Rules``.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# Words that may repeat in a title without counting as keyword stuffing.
_STOP_WORDS = {
    "a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of",
    "on", "or", "the", "to", "with", "&", "-", "+",
}


@dataclass(frozen=True)
class Rules:
    title_max_chars: int = 200
    title_banned_chars: str = "!$?_{}^¬¦"
    title_max_word_repeats: int = 2
    min_bullets: int = 5
    bullet_max_chars: int = 500
    search_terms_max_bytes: int = 249
    min_images: int = 6
    min_image_side_px: int = 1000  # needed for zoom
    min_description_chars: int = 200


@dataclass
class Listing:
    title: str = ""
    brand: str = ""
    bullets: list[str] = field(default_factory=list)
    description: str = ""
    search_terms: str = ""
    image_sizes: list[tuple[int, int]] = field(default_factory=list)  # (w, h), main image first
    has_a_plus: bool = False
    rating: float | None = None
    review_count: int | None = None


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # "error" | "warning" | "info"
    message: str


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w'&+-]+", text.lower()) if w]


def check_title(title: str, brand: str = "", rules: Rules = Rules()) -> list[Finding]:
    out: list[Finding] = []
    t = title.strip()
    if not t:
        return [Finding("title_missing", "error", "Title is empty.")]
    if len(t) > rules.title_max_chars:
        out.append(Finding("title_too_long", "error",
                           f"Title is {len(t)} characters; limit is {rules.title_max_chars}."))
    brand_l = brand.lower()
    bad = sorted({c for c in t if c in rules.title_banned_chars and c not in brand_l})
    if bad:
        out.append(Finding("title_banned_chars", "error",
                           f"Title uses characters that are not allowed: {' '.join(bad)}"))
    counts = Counter(w for w in _words(t) if w not in _STOP_WORDS)
    repeated = sorted(w for w, n in counts.items() if n > rules.title_max_word_repeats)
    if repeated:
        out.append(Finding("title_word_repeats", "error",
                           f"Words used more than {rules.title_max_word_repeats} times: {', '.join(repeated)}"))
    if brand and not t.lower().startswith(brand_l):
        out.append(Finding("title_brand_not_first", "warning", "Title does not start with the brand name."))
    if t.isupper() and len(t) > 10:
        out.append(Finding("title_all_caps", "warning", "Title is all capitals."))
    return out


def check_bullets(bullets: list[str], rules: Rules = Rules()) -> list[Finding]:
    out: list[Finding] = []
    filled = [b.strip() for b in bullets if b and b.strip()]
    if len(filled) < rules.min_bullets:
        out.append(Finding("bullets_few", "warning",
                           f"{len(filled)} bullet points; aim for {rules.min_bullets}."))
    for i, b in enumerate(filled, 1):
        if len(b) > rules.bullet_max_chars:
            out.append(Finding("bullet_too_long", "warning",
                               f"Bullet {i} is {len(b)} characters; keep under {rules.bullet_max_chars}."))
    dupes = [b for b, n in Counter(b.lower() for b in filled).items() if n > 1]
    if dupes:
        out.append(Finding("bullets_duplicate", "warning", "Two or more bullet points are identical."))
    return out


def check_search_terms(terms: str, title: str = "", rules: Rules = Rules()) -> list[Finding]:
    out: list[Finding] = []
    size = len(terms.strip().encode("utf-8"))
    if size == 0:
        return [Finding("search_terms_missing", "warning", "No backend search terms.")]
    if size > rules.search_terms_max_bytes:
        out.append(Finding("search_terms_too_long", "error",
                           f"Search terms are {size} bytes; anything over {rules.search_terms_max_bytes} "
                           "can cause the whole field to be ignored."))
    words = _words(terms)
    dup = sorted(w for w, n in Counter(words).items() if n > 1)
    if dup:
        out.append(Finding("search_terms_repeats", "info", f"Repeated words waste bytes: {', '.join(dup)}"))
    in_title = sorted(set(words) & set(_words(title)) - _STOP_WORDS)
    if in_title:
        out.append(Finding("search_terms_in_title", "info",
                           f"Already in the title, so not needed here: {', '.join(in_title)}"))
    if "," in terms:
        out.append(Finding("search_terms_commas", "info", "Use spaces, not commas, between search terms."))
    return out


def check_images(sizes: list[tuple[int, int]], rules: Rules = Rules()) -> list[Finding]:
    if not sizes:
        return [Finding("images_missing", "error", "No images.")]
    out: list[Finding] = []
    if len(sizes) < rules.min_images:
        out.append(Finding("images_few", "warning", f"{len(sizes)} images; aim for {rules.min_images} or more."))
    small = [i for i, (w, h) in enumerate(sizes, 1) if max(w, h) < rules.min_image_side_px]
    if small:
        out.append(Finding("images_no_zoom", "warning",
                           f"Images {', '.join(map(str, small))} are under {rules.min_image_side_px}px "
                           "on the longest side, so zoom is off."))
    return out


def check_listing(listing: Listing, rules: Rules = Rules()) -> list[Finding]:
    """Run every check and return findings, errors first."""
    findings = (
        check_title(listing.title, listing.brand, rules)
        + check_bullets(listing.bullets, rules)
        + check_search_terms(listing.search_terms, listing.title, rules)
        + check_images(listing.image_sizes, rules)
    )
    if not listing.has_a_plus and len(listing.description.strip()) < rules.min_description_chars:
        findings.append(Finding("description_thin", "warning",
                                "No A+ content and the description is short."))
    if listing.rating is not None and listing.rating < 4.0:
        findings.append(Finding("rating_low", "warning",
                                f"Rating {listing.rating} is under 4.0, which tends to hurt conversion."))
    if listing.review_count is not None and listing.review_count < 15:
        findings.append(Finding("reviews_few", "info", f"Only {listing.review_count} reviews."))
    order = {"error": 0, "warning": 1, "info": 2}
    return sorted(findings, key=lambda f: order[f.severity])


def score(findings: list[Finding]) -> int:
    """A simple 0-100 score: -15 per error, -5 per warning, -1 per info."""
    penalty = {"error": 15, "warning": 5, "info": 1}
    return max(0, 100 - sum(penalty[f.severity] for f in findings))
