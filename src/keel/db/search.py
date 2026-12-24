"""SQLite FTS5 indexes for substring search.

Leading-wildcard LIKE cannot use a btree. Trigram FTS5 matches a substring
of three or more characters without scanning the whole table. Shorter
needles stay on LIKE. Triggers keep the indexes aligned with the rows.
"""

from __future__ import annotations

from typing import cast

from sqlalchemy import ColumnElement, event, text
from sqlalchemy.engine import Connection

MIN_FTS_CHARS = 3

_ISSUE_COLUMNS = (
    "title",
    "description",
    "definition_of_done",
    "location",
    "target_release",
    "issue_key",
)

_INSTALLED = False

_STATEMENTS = (
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS issue_search USING fts5(
        title,
        description,
        definition_of_done,
        location,
        target_release,
        issue_key,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS comment_search USING fts5(
        body,
        issue_id UNINDEXED,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS project_search USING fts5(
        key,
        name,
        description,
        readme,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS sprint_search USING fts5(
        name,
        goal,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS user_search USING fts5(
        display_name,
        username,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS request_log_search USING fts5(
        path,
        tokenize = "trigram case_sensitive 0"
    )
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_issues_ai AFTER INSERT ON issues BEGIN
        INSERT INTO issue_search(
            rowid, title, description, definition_of_done, location,
            target_release, issue_key
        )
        VALUES (
            new.id,
            new.title,
            coalesce(new.description, ''),
            coalesce(new.definition_of_done, ''),
            coalesce(new.location, ''),
            coalesce(new.target_release, ''),
            (SELECT key FROM projects WHERE id = new.project_id)
                || '-' || new.number
        );
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_issues_au
    AFTER UPDATE OF title, description, definition_of_done, location,
        target_release, number,
        project_id ON issues
    BEGIN
        DELETE FROM issue_search WHERE rowid = old.id;
        INSERT INTO issue_search(
            rowid, title, description, definition_of_done, location,
            target_release, issue_key
        )
        VALUES (
            new.id,
            new.title,
            coalesce(new.description, ''),
            coalesce(new.definition_of_done, ''),
            coalesce(new.location, ''),
            coalesce(new.target_release, ''),
            (SELECT key FROM projects WHERE id = new.project_id)
                || '-' || new.number
        );
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_issues_ad AFTER DELETE ON issues BEGIN
        DELETE FROM issue_search WHERE rowid = old.id;
        DELETE FROM comment_search WHERE issue_id = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_comments_ai AFTER INSERT ON comments BEGIN
        INSERT INTO comment_search(rowid, body, issue_id)
        VALUES (new.id, new.body, new.issue_id);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_comments_au
    AFTER UPDATE OF body, issue_id ON comments
    BEGIN
        DELETE FROM comment_search WHERE rowid = old.id;
        INSERT INTO comment_search(rowid, body, issue_id)
        VALUES (new.id, new.body, new.issue_id);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_comments_ad AFTER DELETE ON comments BEGIN
        DELETE FROM comment_search WHERE rowid = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_projects_ai AFTER INSERT ON projects BEGIN
        INSERT INTO project_search(rowid, key, name, description, readme)
        VALUES (
            new.id,
            new.key,
            new.name,
            coalesce(new.description, ''),
            coalesce(new.readme, '')
        );
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_projects_au
    AFTER UPDATE OF key, name, description, readme ON projects
    BEGIN
        DELETE FROM project_search WHERE rowid = old.id;
        INSERT INTO project_search(rowid, key, name, description, readme)
        VALUES (
            new.id,
            new.key,
            new.name,
            coalesce(new.description, ''),
            coalesce(new.readme, '')
        );
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_projects_au_keys
    AFTER UPDATE OF key ON projects
    BEGIN
        DELETE FROM issue_search
        WHERE rowid IN (SELECT id FROM issues WHERE project_id = new.id);
        INSERT INTO issue_search(
            rowid, title, description, definition_of_done, location,
            target_release, issue_key
        )
        SELECT
            i.id,
            i.title,
            coalesce(i.description, ''),
            coalesce(i.definition_of_done, ''),
            coalesce(i.location, ''),
            coalesce(i.target_release, ''),
            new.key || '-' || i.number
        FROM issues AS i
        WHERE i.project_id = new.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_projects_ad AFTER DELETE ON projects BEGIN
        DELETE FROM project_search WHERE rowid = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_sprints_ai AFTER INSERT ON sprints BEGIN
        INSERT INTO sprint_search(rowid, name, goal)
        VALUES (new.id, new.name, coalesce(new.goal, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_sprints_au
    AFTER UPDATE OF name, goal ON sprints
    BEGIN
        DELETE FROM sprint_search WHERE rowid = old.id;
        INSERT INTO sprint_search(rowid, name, goal)
        VALUES (new.id, new.name, coalesce(new.goal, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_sprints_ad AFTER DELETE ON sprints BEGIN
        DELETE FROM sprint_search WHERE rowid = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_users_ai AFTER INSERT ON users BEGIN
        INSERT INTO user_search(rowid, display_name, username)
        VALUES (new.id, new.display_name, new.username);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_users_au
    AFTER UPDATE OF display_name, username ON users
    BEGIN
        DELETE FROM user_search WHERE rowid = old.id;
        INSERT INTO user_search(rowid, display_name, username)
        VALUES (new.id, new.display_name, new.username);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_users_ad AFTER DELETE ON users BEGIN
        DELETE FROM user_search WHERE rowid = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_request_logs_ai
    AFTER INSERT ON request_logs BEGIN
        INSERT INTO request_log_search(rowid, path) VALUES (new.id, new.path);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_request_logs_au
    AFTER UPDATE OF path ON request_logs
    BEGIN
        DELETE FROM request_log_search WHERE rowid = old.id;
        INSERT INTO request_log_search(rowid, path) VALUES (new.id, new.path);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS fts_request_logs_ad
    AFTER DELETE ON request_logs BEGIN
        DELETE FROM request_log_search WHERE rowid = old.id;
    END
    """,
    """
    INSERT INTO issue_search(
        rowid, title, description, definition_of_done, location,
        target_release, issue_key
    )
    SELECT
        i.id,
        i.title,
        coalesce(i.description, ''),
        coalesce(i.definition_of_done, ''),
        coalesce(i.location, ''),
        coalesce(i.target_release, ''),
        p.key || '-' || i.number
    FROM issues AS i
    JOIN projects AS p ON p.id = i.project_id
    WHERE NOT EXISTS (SELECT 1 FROM issue_search WHERE rowid = i.id)
    """,
    """
    INSERT INTO comment_search(rowid, body, issue_id)
    SELECT c.id, c.body, c.issue_id
    FROM comments AS c
    WHERE NOT EXISTS (SELECT 1 FROM comment_search WHERE rowid = c.id)
    """,
    """
    INSERT INTO project_search(rowid, key, name, description, readme)
    SELECT
        p.id,
        p.key,
        p.name,
        coalesce(p.description, ''),
        coalesce(p.readme, '')
    FROM projects AS p
    WHERE NOT EXISTS (SELECT 1 FROM project_search WHERE rowid = p.id)
    """,
    """
    INSERT INTO sprint_search(rowid, name, goal)
    SELECT s.id, s.name, coalesce(s.goal, '')
    FROM sprints AS s
    WHERE NOT EXISTS (SELECT 1 FROM sprint_search WHERE rowid = s.id)
    """,
    """
    INSERT INTO user_search(rowid, display_name, username)
    SELECT u.id, u.display_name, u.username
    FROM users AS u
    WHERE NOT EXISTS (SELECT 1 FROM user_search WHERE rowid = u.id)
    """,
    """
    INSERT INTO request_log_search(rowid, path)
    SELECT r.id, r.path
    FROM request_logs AS r
    WHERE NOT EXISTS (SELECT 1 FROM request_log_search WHERE rowid = r.id)
    """,
)

_DROPS = (
    "fts_issues_ai",
    "fts_issues_au",
    "fts_issues_ad",
    "fts_comments_ai",
    "fts_comments_au",
    "fts_comments_ad",
    "fts_projects_ai",
    "fts_projects_au",
    "fts_projects_au_keys",
    "fts_projects_ad",
    "fts_sprints_ai",
    "fts_sprints_au",
    "fts_sprints_ad",
    "fts_users_ai",
    "fts_users_au",
    "fts_users_ad",
    "fts_request_logs_ai",
    "fts_request_logs_au",
    "fts_request_logs_ad",
)

_TABLES = (
    "issue_search",
    "comment_search",
    "project_search",
    "sprint_search",
    "user_search",
    "request_log_search",
)


def _projects_have_readme(connection: Connection) -> bool:
    rows = connection.exec_driver_sql("PRAGMA table_info(projects)").fetchall()
    return any(row[1] == "readme" for row in rows)


def _issues_have_target_release(connection: Connection) -> bool:
    rows = connection.exec_driver_sql("PRAGMA table_info(issues)").fetchall()
    return any(row[1] == "target_release" for row in rows)


def _project_search_statements(has_readme: bool) -> tuple[str, ...]:
    if has_readme:
        return (
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS project_search USING fts5(
                key,
                name,
                description,
                readme,
                tokenize = "trigram case_sensitive 0"
            )
            """,
            """
            CREATE TRIGGER IF NOT EXISTS fts_projects_ai AFTER INSERT ON projects BEGIN
                INSERT INTO project_search(rowid, key, name, description, readme)
                VALUES (
                    new.id,
                    new.key,
                    new.name,
                    coalesce(new.description, ''),
                    coalesce(new.readme, '')
                );
            END
            """,
            """
            CREATE TRIGGER IF NOT EXISTS fts_projects_au
            AFTER UPDATE OF key, name, description, readme ON projects
            BEGIN
                DELETE FROM project_search WHERE rowid = old.id;
                INSERT INTO project_search(rowid, key, name, description, readme)
                VALUES (
                    new.id,
                    new.key,
                    new.name,
                    coalesce(new.description, ''),
                    coalesce(new.readme, '')
                );
            END
            """,
            """
            INSERT INTO project_search(rowid, key, name, description, readme)
            SELECT
                p.id,
                p.key,
                p.name,
                coalesce(p.description, ''),
                coalesce(p.readme, '')
            FROM projects AS p
            WHERE NOT EXISTS (SELECT 1 FROM project_search WHERE rowid = p.id)
            """,
        )
    return (
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS project_search USING fts5(
            key,
            name,
            description,
            tokenize = "trigram case_sensitive 0"
        )
        """,
        """
        CREATE TRIGGER IF NOT EXISTS fts_projects_ai AFTER INSERT ON projects BEGIN
            INSERT INTO project_search(rowid, key, name, description)
            VALUES (new.id, new.key, new.name, coalesce(new.description, ''));
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS fts_projects_au
        AFTER UPDATE OF key, name, description ON projects
        BEGIN
            DELETE FROM project_search WHERE rowid = old.id;
            INSERT INTO project_search(rowid, key, name, description)
            VALUES (new.id, new.key, new.name, coalesce(new.description, ''));
        END
        """,
        """
        INSERT INTO project_search(rowid, key, name, description)
        SELECT p.id, p.key, p.name, coalesce(p.description, '')
        FROM projects AS p
        WHERE NOT EXISTS (SELECT 1 FROM project_search WHERE rowid = p.id)
        """,
    )


def _issue_statement(statement: str, has_target_release: bool) -> str:
    if has_target_release or "target_release" not in statement:
        return statement
    lines: list[str] = []
    for line in statement.splitlines(keepends=True):
        stripped = line.strip()
        if stripped == "target_release, issue_key":
            indent = line[: len(line) - len(line.lstrip())]
            ending = "\n" if line.endswith("\n") else ""
            lines.append(f"{indent}issue_key{ending}")
            continue
        if stripped in {
            "target_release,",
            "coalesce(new.target_release, ''),",
            "coalesce(i.target_release, ''),",
            "target_release, number,",
        }:
            continue
        lines.append(line)
    return "".join(lines)


def install_search(connection: Connection) -> None:
    """Create the virtual tables, triggers, and backfill any existing rows."""
    project_statements = _project_search_statements(_projects_have_readme(connection))
    has_target_release = _issues_have_target_release(connection)
    for statement in _STATEMENTS:
        if "project_search" in statement or "fts_projects_" in statement:
            continue
        connection.execute(text(_issue_statement(statement, has_target_release)))
    for statement in project_statements:
        connection.execute(text(statement))
    # The key-change trigger and the delete trigger do not name readme.
    for statement in _STATEMENTS:
        if "fts_projects_au_keys" in statement or "fts_projects_ad" in statement:
            connection.execute(text(_issue_statement(statement, has_target_release)))


def drop_search(connection: Connection) -> None:
    """Remove the search triggers and virtual tables."""
    for name in _DROPS:
        connection.execute(text(f"DROP TRIGGER IF EXISTS {name}"))
    for name in _TABLES:
        connection.execute(text(f"DROP TABLE IF EXISTS {name}"))


def register_search_indexes() -> None:
    """Build the indexes whenever ``create_all`` makes a fresh schema."""
    global _INSTALLED
    if _INSTALLED:
        return
    from keel.db.base import Base

    event.listen(Base.metadata, "after_create", _after_create)
    _INSTALLED = True


def _after_create(_target: object, connection: Connection, **_kw: object) -> None:
    install_search(connection)


def match_query(needle: str, columns: tuple[str, ...] = ()) -> str | None:
    """An FTS5 phrase, or None when the needle is too short to use trigrams."""
    cleaned = needle.strip()
    if len(cleaned) < MIN_FTS_CHARS:
        return None
    phrase = '"' + cleaned.replace('"', '""') + '"'
    if columns:
        return "{" + " ".join(columns) + "} : " + phrase
    return phrase


def id_in_fts(
    id_sql: str,
    table: str,
    needle: str,
    columns: tuple[str, ...] = (),
) -> ColumnElement[bool] | None:
    """``id_sql IN (SELECT rowid FROM table …)``, or None for a short needle."""
    query = match_query(needle, columns)
    if query is None:
        return None
    param = f"{table}_match"
    clause = text(
        f"{id_sql} IN (SELECT rowid FROM {table} WHERE {table} MATCH :{param})",
    ).bindparams(**{param: query})
    return cast(ColumnElement[bool], clause)


def issue_text_match(needle: str) -> ColumnElement[bool] | None:
    """Issues whose text, key, or comment body contains ``needle``.

    None means the needle is shorter than a trigram and the caller should
    use LIKE.
    """
    query = match_query(needle, _ISSUE_COLUMNS)
    if query is None:
        return None
    comment = match_query(needle, ("body",))
    assert comment is not None
    clause = text(
        "(issues.id IN ("
        "SELECT rowid FROM issue_search WHERE issue_search MATCH :issue_search_match"
        ") OR issues.id IN ("
        "SELECT issue_id FROM comment_search "
        "WHERE comment_search MATCH :comment_search_match"
        "))",
    ).bindparams(issue_search_match=query, comment_search_match=comment)
    return cast(ColumnElement[bool], clause)
