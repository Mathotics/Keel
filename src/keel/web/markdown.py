"""Turn stored note text into sanitized HTML. Presentation only; source stays plain."""

from __future__ import annotations

import re

import bleach
import markdown
from markupsafe import Markup

_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})")
_QUOTE_LINE = re.compile(r"^[ ]{0,3}>")
_QUOTE_BREAK = "<!-- keel-quote-break -->"
_DELIM_CELL = re.compile(r"^:?-{3,}:?$")
_DELIM_ATTEMPT = re.compile(r"^:?-+:?$")
_ALIGN_STYLE = re.compile(
    r'\sstyle="text-align:\s*(left|center|right);?"',
    re.IGNORECASE,
)
_HTML_PART = re.compile(r"(<[^>]+>)")
_SKIP_OPEN = re.compile(r"^<(pre|code)\b", re.IGNORECASE)
_SKIP_CLOSE = re.compile(r"^</(pre|code)\s*>", re.IGNORECASE)
_TASK_MARK = re.compile(r"\[([ xX])\][ \t]+")
_INPUT_TAG = re.compile(r"<input\b[^>]*>", re.IGNORECASE)

_EXTENSIONS = ("fenced_code", "tables", "nl2br", "sane_lists")
_ALLOWED_TAGS = frozenset(
    {
        "p",
        "br",
        "strong",
        "em",
        "a",
        "ul",
        "ol",
        "li",
        "code",
        "pre",
        "blockquote",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "del",
        "input",
    },
)
_ALLOWED_ATTRIBUTES: dict[str, list[str]] = {
    "a": ["href", "title"],
    "th": ["align"],
    "td": ["align"],
    "input": ["type", "checked", "disabled"],
}
_ALLOWED_PROTOCOLS = frozenset({"http", "https", "mailto"})


def _separate_blockquote_gaps(text: str) -> str:
    """Keep a blank line between quotes from collapsing them into one quote.

    Python-Markdown joins ``> one`` and ``> two`` across a blank line. A marker
    between them makes two quote blocks, and the sanitizer removes the marker.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    separated: list[str] = []
    in_fence = False
    fence_mark = ""
    index = 0
    while index < len(lines):
        line = lines[index]
        fence = _FENCE.match(line)
        if not in_fence and fence:
            in_fence = True
            fence_mark = fence.group(2)[0]
            separated.append(line)
            index += 1
            continue
        if in_fence:
            separated.append(line)
            indented = len(line) - len(line.lstrip())
            if indented <= 3 and line.lstrip().startswith(fence_mark * 3):
                in_fence = False
            index += 1
            continue
        separated.append(line)
        if _QUOTE_LINE.match(line):
            gap = index + 1
            while gap < len(lines) and lines[gap].strip() == "":
                gap += 1
            if gap > index + 1 and gap < len(lines) and _QUOTE_LINE.match(lines[gap]):
                separated.extend(("", _QUOTE_BREAK, ""))
                index = gap
                continue
        index += 1
    return "\n".join(separated)


def _table_cells(line: str) -> list[str] | None:
    """Split a table row on pipes that are not escaped or inside code."""
    if len(line) - len(line.lstrip()) > 3:
        return None
    stripped = line.strip()
    if "|" not in stripped:
        return None
    cells: list[str] = []
    current: list[str] = []
    in_code = False
    index = 0
    while index < len(stripped):
        char = stripped[index]
        if char == "\\" and index + 1 < len(stripped):
            current.append(stripped[index : index + 2])
            index += 2
            continue
        if char == "`":
            in_code = not in_code
            current.append(char)
            index += 1
            continue
        if char == "|" and not in_code:
            cells.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    cells.append("".join(current))
    if stripped.startswith("|"):
        cells = cells[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|") and cells:
        if cells[-1] == "":
            cells = cells[:-1]
    return cells or None


def _delimiter_cells(line: str) -> list[str] | None:
    cells = _table_cells(line)
    if cells is not None:
        return cells
    stripped = line.strip()
    if _DELIM_ATTEMPT.match(stripped):
        return [stripped]
    return None


def _delimiter_attempt(line: str) -> bool:
    cells = _delimiter_cells(line)
    if cells is None:
        return False
    return all(_DELIM_ATTEMPT.match(cell.strip()) for cell in cells)


def _valid_delimiter(line: str, columns: int) -> bool:
    cells = _delimiter_cells(line)
    if cells is None or len(cells) != columns:
        return False
    return all(_DELIM_CELL.match(cell.strip()) for cell in cells)


def _escape_splitting_pipes(line: str) -> str:
    escaped: list[str] = []
    in_code = False
    index = 0
    while index < len(line):
        char = line[index]
        if char == "\\" and index + 1 < len(line):
            escaped.append(line[index : index + 2])
            index += 2
            continue
        if char == "`":
            in_code = not in_code
            escaped.append(char)
            index += 1
            continue
        if char == "|" and not in_code:
            escaped.append("\\|")
            index += 1
            continue
        escaped.append(char)
        index += 1
    return "".join(escaped)


def _prepare_tables(text: str) -> str:
    """Keep GFM tables, and leave near-miss delimiter rows as plain text.

    A table starts after a blank line, or at the start of the note. Each
    delimiter cell needs at least three hyphens. A following paragraph or
    list stays outside the table even when the blank line after it is missing.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    prepared: list[str] = []
    in_fence = False
    fence_mark = ""
    index = 0
    while index < len(lines):
        line = lines[index]
        fence = _FENCE.match(line)
        if not in_fence and fence:
            in_fence = True
            fence_mark = fence.group(2)[0]
            prepared.append(line)
            index += 1
            continue
        if in_fence:
            prepared.append(line)
            indented = len(line) - len(line.lstrip())
            if indented <= 3 and line.lstrip().startswith(fence_mark * 3):
                in_fence = False
            index += 1
            continue
        header = _table_cells(line)
        next_line = lines[index + 1] if index + 1 < len(lines) else None
        previous_blank = index == 0 or lines[index - 1].strip() == ""
        if (
            header
            and next_line is not None
            and previous_blank
            and _delimiter_attempt(next_line)
        ):
            if _valid_delimiter(next_line, len(header)):
                end = index + 2
                while (
                    end < len(lines)
                    and lines[end].strip()
                    and _table_cells(
                        lines[end],
                    )
                ):
                    end += 1
                prepared.extend(lines[index:end])
                if end < len(lines) and lines[end].strip() != "":
                    prepared.append("")
                index = end
                continue
            prepared.append(_escape_splitting_pipes(line))
            prepared.append(_escape_splitting_pipes(next_line))
            index += 2
            continue
        prepared.append(line)
        index += 1
    return "\n".join(prepared)


def _keep_table_alignment(html: str) -> str:
    """Turn Markdown alignment styles into align attributes the sanitizer keeps."""

    def replace(match: re.Match[str]) -> str:
        align = match.group(1).lower()
        if align == "left":
            return ""
        return f' align="{align}"'

    return _ALIGN_STYLE.sub(replace, html)


def _checkbox_html(mark: str, *, interactive: bool) -> str:
    checked = " checked" if mark in "xX" else ""
    disabled = "" if interactive else " disabled"
    return f'<input type="checkbox"{checked}{disabled}>'


def _render_checkboxes(html: str, *, interactive: bool) -> str:
    """Turn ``[ ] ``, ``[x] ``, and ``[X] `` into checkboxes outside code."""
    rendered: list[str] = []
    skip = 0
    for part in _HTML_PART.split(html):
        if part.startswith("<"):
            if _SKIP_OPEN.match(part):
                skip += 1
            elif _SKIP_CLOSE.match(part):
                skip = max(0, skip - 1)
            rendered.append(part)
            continue
        if skip:
            rendered.append(part)
            continue
        rendered.append(
            _TASK_MARK.sub(
                lambda match: _checkbox_html(
                    match.group(1),
                    interactive=interactive,
                ),
                part,
            ),
        )
    return "".join(rendered)


def _only_task_checkboxes(html: str) -> str:
    """Keep task checkboxes and drop any other input the sanitizer left."""

    def keep(match: re.Match[str]) -> str:
        tag = match.group(0)
        if re.search(r'\btype\s*=\s*["\']?checkbox["\']?', tag, re.IGNORECASE):
            return tag
        return ""

    return _INPUT_TAG.sub(keep, html)


def render_markdown(text: str, *, interactive: bool = False) -> Markup:
    """HTML for an issue description or comment; empty source stays empty."""
    if not text.strip():
        return Markup("")
    source = _separate_blockquote_gaps(_prepare_tables(text))
    html = markdown.markdown(source, extensions=_EXTENSIONS)
    cleaned = bleach.clean(
        _render_checkboxes(_keep_table_alignment(html), interactive=interactive),
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
    )
    return Markup(bleach.linkify(_only_task_checkboxes(cleaned)))
