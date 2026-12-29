"""Rules for the one read-only SQL call.

Nothing here opens a database. The service uses these checks before it runs a
command, and again while SQLite reports which columns the command asked for.
"""

from __future__ import annotations

# Stored secrets. A query that asks for any of these is refused for every caller,
# including an Owner. Other columns on the same tables stay readable to an Owner.
SECRET_COLUMNS: frozenset[str] = frozenset(
    {
        "password_hash",
        "token_hash",
        "token",
        "topic",
        "sql_encrypted",
    },
)

# Tables that are not project work. Only an Owner receives rows from them.
ADMIN_TABLES: frozenset[str] = frozenset(
    {
        "users",
        "auth_sessions",
        "api_tokens",
        "password_reset_tokens",
        "login_failures",
        "request_logs",
        "request_log_search",
        "user_search",
        "permissions",
        "permission_dependencies",
        "roles",
        "role_permissions",
        "user_roles",
        "user_permissions",
        "project_everyone_roles",
        "project_everyone_permissions",
        "notices",
        "notification_preferences",
        "reminder_rules",
        "reminder_issue_states",
        "phone_devices",
        "phone_topics",
        "alembic_version",
    },
)

# Credential and session tables. The schema sidebar never lists them.
SENSITIVE_TABLES: frozenset[str] = frozenset(
    {
        "api_tokens",
        "auth_sessions",
        "password_reset_tokens",
        "login_failures",
        "phone_devices",
        "phone_topics",
    },
)

READ_STARTERS: frozenset[str] = frozenset({"select", "with", "explain"})

WRITE_WORDS: frozenset[str] = frozenset(
    {
        "insert",
        "update",
        "delete",
        "replace",
        "create",
        "drop",
        "alter",
        "attach",
        "detach",
        "pragma",
        "vacuum",
        "reindex",
        "analyze",
        "begin",
        "commit",
        "rollback",
        "savepoint",
        "release",
    },
)


def is_secret_column(name: str | None) -> bool:
    if name is None:
        return False
    return name.lower() in SECRET_COLUMNS


def is_sensitive_table(name: str | None) -> bool:
    if name is None:
        return False
    return name.lower() in SENSITIVE_TABLES


def asks_for_secret(sql: str) -> bool:
    """True when a secret column name appears as an identifier."""
    return any(token in SECRET_COLUMNS for token in identifiers(sql))


def asks_for_table_list(sql: str) -> bool:
    names = identifiers(sql)
    return "sqlite_master" in names or "sqlite_schema" in names


def one_read_command(sql: str) -> str:
    """Return the single read command, or raise ValueError with a refusal kind.

    The error message is ``multiple``, ``empty``, or ``write``. Callers turn
    those into coded errors and never put ``sql`` into the response.
    """
    parts = statements(sql)
    if len(parts) > 1:
        raise ValueError("multiple")
    if not parts:
        raise ValueError("empty")
    command = parts[0]
    words = identifiers(command)
    if not words:
        raise ValueError("empty")
    starter = words[0]
    if starter not in READ_STARTERS:
        raise ValueError("write")
    if starter == "explain":
        rest = words[1:]
        if rest and rest[0] == "query":
            rest = rest[1:]
        if rest and rest[0] == "plan":
            rest = rest[1:]
        if not rest or rest[0] not in {"select", "with"}:
            raise ValueError("write")
    if any(word in WRITE_WORDS for word in words):
        raise ValueError("write")
    return command


def statements(sql: str) -> list[str]:
    """Split on semicolons that sit outside strings and comments."""
    found: list[str] = []
    current: list[str] = []
    index = 0
    length = len(sql)
    while index < length:
        char = sql[index]
        nxt = sql[index + 1] if index + 1 < length else ""
        if char == "-" and nxt == "-":
            index = _skip_line_comment(sql, index + 2)
            current.append(" ")
            continue
        if char == "/" and nxt == "*":
            index = _skip_block_comment(sql, index + 2)
            current.append(" ")
            continue
        if char in {"'", '"'}:
            chunk, index = _read_quoted(sql, index, char)
            current.append(chunk)
            continue
        if char == ";":
            piece = "".join(current).strip()
            if piece:
                found.append(piece)
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    piece = "".join(current).strip()
    if piece:
        found.append(piece)
    return found


def identifiers(sql: str) -> list[str]:
    """Lowercased identifiers and keywords, skipping strings and comments."""
    found: list[str] = []
    index = 0
    length = len(sql)
    while index < length:
        char = sql[index]
        nxt = sql[index + 1] if index + 1 < length else ""
        if char == "-" and nxt == "-":
            index = _skip_line_comment(sql, index + 2)
            continue
        if char == "/" and nxt == "*":
            index = _skip_block_comment(sql, index + 2)
            continue
        if char in {"'", '"'}:
            _chunk, index = _read_quoted(sql, index, char)
            continue
        if char.isalpha() or char == "_":
            start = index
            index += 1
            while index < length and (sql[index].isalnum() or sql[index] == "_"):
                index += 1
            found.append(sql[start:index].lower())
            continue
        index += 1
    return found


def _skip_line_comment(sql: str, index: int) -> int:
    while index < len(sql) and sql[index] != "\n":
        index += 1
    return index


def _skip_block_comment(sql: str, index: int) -> int:
    while index + 1 < len(sql) and not (sql[index] == "*" and sql[index + 1] == "/"):
        index += 1
    return min(index + 2, len(sql))


def _read_quoted(sql: str, index: int, quote: str) -> tuple[str, int]:
    start = index
    index += 1
    length = len(sql)
    while index < length:
        if sql[index] == quote:
            if index + 1 < length and sql[index + 1] == quote:
                index += 2
                continue
            index += 1
            break
        index += 1
    return sql[start:index], index
