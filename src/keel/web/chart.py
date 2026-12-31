"""Server-drawn SVG for a home chart widget."""

from __future__ import annotations

import math
from html import escape

from keel.domain.chart import ChartData
from keel.domain.widget import WIDGET_SQL_BAR, WIDGET_SQL_LINE, WIDGET_SQL_PIE

_COLORS = (
    "#0068b0",
    "#0f7a73",
    "#b86a00",
    "#8b3a62",
    "#3d6b2f",
    "#5b4b8a",
    "#a33b32",
    "#2f5f8a",
)
_WIDTH = 480
_HEIGHT = 240


def chart_svg(chart: ChartData, title: str) -> str:
    if not chart.labels:
        return ""
    if chart.kind == WIDGET_SQL_PIE:
        body = _pie(chart)
    elif chart.kind == WIDGET_SQL_BAR:
        body = _bars(chart)
    elif chart.kind == WIDGET_SQL_LINE:
        body = _lines(chart)
    else:
        return ""
    label = escape(title or "Chart")
    return (
        f'<svg class="keel-chart" viewBox="0 0 {_WIDTH} {_HEIGHT}" '
        f'role="img" aria-label="{label}">{body}</svg>'
        f"{_legend(chart)}"
    )


def _legend(chart: ChartData) -> str:
    items: list[str] = []
    if chart.kind == WIDGET_SQL_PIE and chart.series:
        for index, label in enumerate(chart.labels):
            color = _COLORS[index % len(_COLORS)]
            value = chart.series[0].values[index]
            items.append(_legend_item(color, f"{label}: {_format(value)}"))
    else:
        for index, series in enumerate(chart.series):
            color = _COLORS[index % len(_COLORS)]
            items.append(_legend_item(color, series.name))
    if not items:
        return ""
    return '<ul class="keel-chart__legend">' + "".join(items) + "</ul>"


def _legend_item(color: str, text: str) -> str:
    return (
        f'<li><span class="keel-chart__swatch" style="background:{color}"></span>'
        f"{escape(text)}</li>"
    )


def _pie(chart: ChartData) -> str:
    values = chart.series[0].values if chart.series else ()
    total = sum(values)
    cx, cy, radius = 120, 120, 88
    if total <= 0:
        return ""
    parts: list[str] = []
    angle = -math.pi / 2
    for index, value in enumerate(values):
        sweep = (value / total) * math.tau
        color = _COLORS[index % len(_COLORS)]
        parts.append(_slice(cx, cy, radius, angle, angle + sweep, color))
        angle += sweep
    return "".join(parts)


def _slice(
    cx: float,
    cy: float,
    radius: float,
    start: float,
    end: float,
    color: str,
) -> str:
    if end - start >= math.tau - 1e-9:
        return f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{color}"/>'
    x1 = cx + radius * math.cos(start)
    y1 = cy + radius * math.sin(start)
    x2 = cx + radius * math.cos(end)
    y2 = cy + radius * math.sin(end)
    large = 1 if end - start > math.pi else 0
    return (
        f'<path d="M {cx:.2f} {cy:.2f} L {x1:.2f} {y1:.2f} '
        f'A {radius} {radius} 0 {large} 1 {x2:.2f} {y2:.2f} Z" fill="{color}"/>'
    )


def _bars(chart: ChartData) -> str:
    left, top, right, bottom = 36, 16, 464, 200
    plot_w = right - left
    plot_h = bottom - top
    peak = _peak(chart)
    groups = max(len(chart.labels), 1)
    series_count = max(len(chart.series), 1)
    group_w = plot_w / groups
    bar_w = max(group_w / (series_count + 1), 4)
    parts = [
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" '
        'stroke="#8aa0ad"/>',
        f'<text x="4" y="{top + 8}" class="keel-chart__tick">{_format(peak)}</text>',
    ]
    for group, label in enumerate(chart.labels):
        origin = left + group * group_w
        for index, series in enumerate(chart.series):
            value = series.values[group]
            height = 0 if peak <= 0 else (value / peak) * plot_h
            x = origin + (index + 0.5) * bar_w
            y = bottom - height
            color = _COLORS[index % len(_COLORS)]
            parts.append(
                f'<rect x="{x:.2f}" y="{y:.2f}" width="{bar_w:.2f}" '
                f'height="{height:.2f}" fill="{color}"/>'
            )
        parts.append(
            f'<text x="{origin + group_w / 2:.2f}" y="220" '
            f'text-anchor="middle" class="keel-chart__tick">'
            f"{escape(_short(label))}</text>"
        )
    return "".join(parts)


def _lines(chart: ChartData) -> str:
    left, top, right, bottom = 36, 16, 464, 200
    plot_w = right - left
    plot_h = bottom - top
    peak = _peak(chart)
    count = max(len(chart.labels) - 1, 1)
    parts = [
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" '
        'stroke="#8aa0ad"/>',
        f'<text x="4" y="{top + 8}" class="keel-chart__tick">{_format(peak)}</text>',
    ]
    for index, series in enumerate(chart.series):
        color = _COLORS[index % len(_COLORS)]
        points: list[str] = []
        for offset, value in enumerate(series.values):
            x = left + (
                plot_w * offset / count if len(chart.labels) > 1 else plot_w / 2
            )
            y = bottom - (0 if peak <= 0 else (value / peak) * plot_h)
            points.append(f"{x:.2f},{y:.2f}")
            parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{color}"/>')
        if points:
            parts.append(
                f'<polyline fill="none" stroke="{color}" stroke-width="2" '
                f'points="{" ".join(points)}"/>'
            )
    for offset, label in enumerate(chart.labels):
        x = left + (plot_w * offset / count if len(chart.labels) > 1 else plot_w / 2)
        parts.append(
            f'<text x="{x:.2f}" y="220" text-anchor="middle" '
            f'class="keel-chart__tick">{escape(_short(label))}</text>'
        )
    return "".join(parts)


def _peak(chart: ChartData) -> float:
    values = [value for series in chart.series for value in series.values]
    peak = max(values, default=0.0)
    return peak if peak > 0 else 1.0


def _short(label: str) -> str:
    return label if len(label) <= 10 else label[:9] + "…"


def _format(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")
