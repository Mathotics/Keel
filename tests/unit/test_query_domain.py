import pytest

from keel.domain.query import (
    asks_for_secret,
    asks_for_table_list,
    is_sensitive_table,
    one_read_command,
    statements,
)


def test_one_select_is_accepted() -> None:
    assert one_read_command("SELECT title FROM issues") == "SELECT title FROM issues"


def test_a_trailing_semicolon_is_still_one_command() -> None:
    assert one_read_command("SELECT 1;") == "SELECT 1"


def test_two_commands_are_refused() -> None:
    with pytest.raises(ValueError, match="multiple"):
        one_read_command("SELECT 1; SELECT 2")


def test_a_write_is_refused() -> None:
    with pytest.raises(ValueError, match="write"):
        one_read_command("DELETE FROM issues")


def test_with_select_is_accepted() -> None:
    sql = "WITH named AS (SELECT title FROM issues) SELECT title FROM named"
    assert one_read_command(sql) == sql


def test_secret_column_names_are_detected() -> None:
    assert asks_for_secret("SELECT password_hash FROM users")
    assert asks_for_secret("SELECT token_hash FROM api_tokens")
    assert not asks_for_secret("SELECT username FROM users")
    assert not asks_for_secret("SELECT 'password_hash' FROM users")


def test_table_list_queries_are_detected() -> None:
    assert asks_for_table_list("SELECT name FROM sqlite_master")
    assert not asks_for_table_list("SELECT title FROM issues")


def test_semicolons_inside_strings_do_not_split() -> None:
    assert statements("SELECT ';' AS mark") == ["SELECT ';' AS mark"]


def test_sensitive_tables_are_named() -> None:
    assert is_sensitive_table("api_tokens")
    assert is_sensitive_table("auth_sessions")
    assert not is_sensitive_table("users")
    assert not is_sensitive_table("issues")
