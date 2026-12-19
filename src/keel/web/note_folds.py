"""Collapsed note sections (cookie, not a user row)."""

import re
from collections.abc import Iterable

NOTES_FOLDED_COOKIE = "keel_notes_folded"
NOTES_FOLDED_COOKIE_MAX_AGE = 400 * 24 * 60 * 60

_MAX_KEYS = 200
_SECTION = re.compile(r"[1-9]\d{0,17}")


def parse_folded(raw: str | None) -> frozenset[str]:
    """Collapsed section ids. Blank means every section is open."""
    if not raw:
        return frozenset()
    return frozenset(_known(raw))


def encode_folded(keys: Iterable[str]) -> str:
    return ".".join(_sort(_known_from(keys)))


def encode_toggle(folded: Iterable[str], key: str) -> str:
    """Cookie value after opening or closing one section."""
    current = set(parse_folded(encode_folded(folded)))
    if key in current:
        current.remove(key)
    elif _valid(key):
        current.add(key)
    return encode_folded(current)


def merge_folded(
    folded: Iterable[str],
    posted: str | None,
    present: str | None,
) -> frozenset[str]:
    """Replace the collapsed set, keeping sections that are not on this page.

    A missing `present` means the post already carries the full set, which is
    what the no-JavaScript Hide control sends.
    """
    closed = parse_folded(posted)
    if present is None:
        return closed
    on_page = parse_folded(present)
    kept = {key for key in parse_folded(encode_folded(folded)) if key not in on_page}
    return frozenset(kept | {key for key in closed if key in on_page})


def _known(raw: str) -> tuple[str, ...]:
    found: list[str] = []
    for part in raw.replace(",", ".").split("."):
        key = part.strip()
        if _valid(key) and key not in found:
            found.append(key)
        if len(found) >= _MAX_KEYS:
            break
    return tuple(found)


def _known_from(keys: Iterable[str]) -> tuple[str, ...]:
    return _known(".".join(keys))


def _valid(key: str) -> bool:
    return _SECTION.fullmatch(key) is not None


def _sort(keys: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(set(keys), key=int))
