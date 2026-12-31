import pytest

from keel.domain.chart import chart_from_rows
from keel.web.chart import chart_svg


def test_chart_uses_the_first_column_as_labels_and_later_numbers() -> None:
    chart = chart_from_rows(
        "sql_bar",
        ["status", "open", "done"],
        (("To Do", 3, 1), ("Done", 0, 4)),
    )
    assert chart.labels == ("To Do", "Done")
    assert [series.name for series in chart.series] == ["open", "done"]
    assert chart.series[1].values == (1.0, 4.0)


def test_a_pie_keeps_the_first_numeric_series_and_needs_positive_values() -> None:
    chart = chart_from_rows(
        "sql_pie",
        ["project", "issues", "ignored"],
        (("KEEL", 2, 9), ("OPS", 1, 3)),
    )
    assert len(chart.series) == 1
    assert chart.series[0].name == "issues"
    with pytest.raises(ValueError, match="pie"):
        chart_from_rows("sql_pie", ["project", "issues"], (("KEEL", -1),))


def test_a_chart_without_a_numeric_column_is_refused() -> None:
    with pytest.raises(ValueError, match="chart"):
        chart_from_rows("sql_line", ["key", "title"], (("KEEL-1", "Paint"),))


def test_chart_svg_draws_each_kind() -> None:
    pie = chart_svg(
        chart_from_rows("sql_pie", ["name", "n"], (("A", 1), ("B", 1))),
        "Share",
    )
    bar = chart_svg(
        chart_from_rows("sql_bar", ["name", "n"], (("A", 2),)),
        "Counts",
    )
    line = chart_svg(
        chart_from_rows("sql_line", ["day", "n"], (("Mon", 1), ("Tue", 3))),
        "Trend",
    )
    assert 'aria-label="Share"' in pie
    assert "<path " in pie or "<circle " in pie
    assert "<rect " in bar
    assert "<polyline " in line
