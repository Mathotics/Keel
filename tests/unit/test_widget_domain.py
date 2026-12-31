import pytest

from keel.domain.widget import (
    INBOX_WIDGET_TYPES,
    clean_layout,
    clean_refresh_seconds,
    clean_row_limit,
    clean_sql,
    clean_title,
    clean_widget_type,
    is_chart_widget,
    is_inbox_widget,
    is_sql_widget,
    parse_configuration,
    parse_layout,
)


def test_title_and_sql_are_required() -> None:
    assert clean_title("  Open   work ") == "Open work"
    with pytest.raises(ValueError, match="title"):
        clean_title("   ")
    with pytest.raises(ValueError, match="sql"):
        clean_sql("  ")


def test_row_limit_and_refresh_bounds() -> None:
    assert clean_row_limit(None) is None
    assert clean_row_limit(25) == 25
    with pytest.raises(ValueError, match="row_limit"):
        clean_row_limit(0)
    assert clean_refresh_seconds(0) == 0
    assert clean_refresh_seconds(15) == 15
    with pytest.raises(ValueError, match="refresh"):
        clean_refresh_seconds(5)


def test_layout_and_configuration_round_trip() -> None:
    assert clean_layout({"width": 2, "height": 1}) == {"width": 2, "height": 1}
    with pytest.raises(ValueError, match="layout"):
        clean_layout({"width": 3, "height": 1})
    parsed = parse_configuration('{"row_limit":10,"refresh_seconds":30}')
    assert parsed == {"row_limit": 10, "refresh_seconds": 30}
    assert parse_layout('{"width":1,"height":2}') == {"width": 1, "height": 2}
    with pytest.raises(ValueError, match="configuration"):
        parse_configuration("[]")
    with pytest.raises(ValueError, match="layout"):
        parse_layout("[]")
    with pytest.raises(ValueError, match="title"):
        clean_title("x" * 201)
    with pytest.raises(ValueError, match="sql"):
        clean_sql("x" * 20_001)
    with pytest.raises(ValueError, match="row_limit"):
        clean_row_limit(501)
    with pytest.raises(ValueError, match="refresh"):
        clean_refresh_seconds(3601)


def test_inbox_widget_types_are_supported() -> None:
    assert clean_widget_type("assigned") == "assigned"
    assert is_inbox_widget("now")
    assert not is_inbox_widget("sql_table")
    assert is_sql_widget("sql_pie")
    assert is_chart_widget("sql_bar")
    assert clean_widget_type("sql_line") == "sql_line"
    assert INBOX_WIDGET_TYPES[0] == "now"
    with pytest.raises(ValueError, match="type"):
        clean_widget_type("chart")
