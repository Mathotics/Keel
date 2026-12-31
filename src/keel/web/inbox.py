"""Collapsed home widgets (cookie, not a user row)."""

from collections.abc import Iterable

INBOX_COOKIE = "keel_inbox"
INBOX_COOKIE_MAX_AGE = 400 * 24 * 60 * 60

SECTIONS: tuple[str, ...] = (
    "now",
    "due",
    "week",
    "month",
    "starting",
    "assigned",
    "blocked",
    "sprint",
    "waiting",
    "completed",
)
KNOWN = frozenset(SECTIONS)


def fold_key(widget_id: int) -> str:
    """Cookie key for a SQL widget disclosure."""
    return f"w{widget_id}"


def is_fold_key(key: str) -> bool:
    if key in KNOWN:
        return True
    return key.startswith("w") and key[1:].isdigit()


def known_keys(parts: Iterable[str]) -> tuple[str, ...]:
    """Unique known fold keys: inbox sections, then SQL widget ids."""
    selected = {part.strip() for part in parts if is_fold_key(part.strip())}
    inbox = tuple(key for key in SECTIONS if key in selected)
    widgets = tuple(
        sorted(
            (key for key in selected if key not in KNOWN),
            key=lambda key: int(key[1:]),
        )
    )
    return inbox + widgets


def parse_collapsed(raw: str | None) -> frozenset[str]:
    """Known collapsed keys from a cookie; blank means every widget is open."""
    if not raw:
        return frozenset()
    return frozenset(known_keys(raw.replace(",", ".").split(".")))


def encode_collapsed(keys: Iterable[str]) -> str:
    return ".".join(known_keys(keys))


def encode_toggle(collapsed: Iterable[str], key: str) -> str:
    """Cookie value after opening or closing one widget."""
    current = set(known_keys(collapsed))
    if key in current:
        current.remove(key)
    elif is_fold_key(key):
        current.add(key)
    return encode_collapsed(current)
