"""Turn a query listing into pie, bar, or line chart series.

The first column is the label. Later numeric columns are the values.
A pie uses the first numeric series. Nothing here draws the chart.
"""

from __future__ import annotations

from dataclasses import dataclass

from keel.domain.widget import WIDGET_SQL_BAR, WIDGET_SQL_LINE, WIDGET_SQL_PIE

CHART_NEEDS_NUMBER = "The chart needs a numeric column after the label."
PIE_NEEDS_POSITIVE = "A pie chart needs positive values."


@dataclass(frozen=True)
class ChartSeries:
    name: str
    values: tuple[float, ...]


@dataclass(frozen=True)
class ChartData:
    kind: str
    labels: tuple[str, ...]
    series: tuple[ChartSeries, ...]


def chart_from_rows(
    kind: str,
    columns: list[str] | tuple[str, ...],
    rows: tuple[tuple[object, ...], ...] | list[list[object]],
) -> ChartData:
    if kind not in {WIDGET_SQL_PIE, WIDGET_SQL_BAR, WIDGET_SQL_LINE}:
        raise ValueError("chart")
    if not columns:
        raise ValueError("chart")
    labels = tuple(_label(row[0] if row else None) for row in rows)
    series: list[ChartSeries] = []
    for index, name in enumerate(columns[1:], start=1):
        values: list[float] = []
        numeric = True
        for row in rows:
            raw = row[index] if index < len(row) else None
            parsed = _number(raw)
            if parsed is None and raw not in (None, ""):
                numeric = False
                break
            values.append(0.0 if parsed is None else parsed)
        if numeric:
            series.append(ChartSeries(str(name), tuple(values)))
    if rows and not series:
        raise ValueError("chart")
    if kind == WIDGET_SQL_PIE and series:
        series = series[:1]
        if any(value < 0 for value in series[0].values):
            raise ValueError("pie")
        if rows and sum(series[0].values) <= 0:
            raise ValueError("pie")
    return ChartData(kind=kind, labels=labels, series=tuple(series))


def chart_error(kind: str) -> str:
    if kind == "pie":
        return PIE_NEEDS_POSITIVE
    return CHART_NEEDS_NUMBER


def _label(value: object) -> str:
    if value is None:
        return ""
    return str(value)


def _number(value: object) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None
