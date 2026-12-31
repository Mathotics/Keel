const SQL_PIE = "sql_pie";
const SQL_BAR = "sql_bar";
const SQL_LINE = "sql_line";
const CHART_TYPES = [SQL_PIE, SQL_BAR, SQL_LINE];
const CHART_CHOICES = [
  ["sql_table", "SQL Query Table"],
  [SQL_PIE, "Pie Chart"],
  [SQL_BAR, "Bar Chart"],
  [SQL_LINE, "Line Chart"],
];
const CHART_COLORS = [
  "#0068B0",
  "#0F7A73",
  "#B86A00",
  "#8B3A62",
  "#3D6B2F",
  "#5B4B8A",
  "#A33B32",
  "#2F5F8A",
];
const CHART_NEEDS_NUMBER = "The chart needs a numeric column after the label.";
const PIE_NEEDS_POSITIVE = "A pie chart needs positive values.";

function isChartType(widgetType) {
  return CHART_TYPES.includes(widgetType);
}

function chartNumber(value) {
  if (value == null || value === "") {
    return 0;
  }
  if (typeof value === "boolean") {
    return null;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function chartFromRows(kind, columns, rows) {
  if (!isChartType(kind) || !Array.isArray(columns) || !columns.length) {
    return { error: CHART_NEEDS_NUMBER };
  }
  const list = Array.isArray(rows) ? rows : [];
  const labels = list.map((row) => (row && row[0] != null ? String(row[0]) : ""));
  const series = [];
  columns.slice(1).forEach((name, offset) => {
    const index = offset + 1;
    const values = [];
    for (const row of list) {
      const parsed = chartNumber(row ? row[index] : null);
      if (parsed == null) {
        values.length = 0;
        break;
      }
      values.push(parsed);
    }
    if (values.length === list.length) {
      series.push({ name: String(name), values });
    }
  });
  if (list.length && !series.length) {
    return { error: CHART_NEEDS_NUMBER };
  }
  if (kind === SQL_PIE && series.length) {
    const values = series[0].values;
    const total = values.reduce((sum, value) => sum + value, 0);
    if (values.some((value) => value < 0) || (list.length && total <= 0)) {
      return { error: PIE_NEEDS_POSITIVE };
    }
    return { kind, labels, series: [series[0]], colors: CHART_COLORS };
  }
  return { kind, labels, series, colors: CHART_COLORS };
}

function pieSlices(chart) {
  if (!chart || !chart.series || !chart.series[0]) {
    return [];
  }
  const values = chart.series[0].values;
  const total = values.reduce((sum, value) => sum + value, 0);
  if (total <= 0) {
    return [];
  }
  let start = 0;
  return values.map((value, index) => {
    const portion = value / total;
    const slice = {
      label: chart.labels[index],
      value,
      start,
      portion,
      color: CHART_COLORS[index % CHART_COLORS.length],
    };
    start += portion;
    return slice;
  });
}

module.exports = {
  CHART_CHOICES,
  CHART_COLORS,
  CHART_NEEDS_NUMBER,
  CHART_TYPES,
  PIE_NEEDS_POSITIVE,
  SQL_BAR,
  SQL_LINE,
  SQL_PIE,
  chartFromRows,
  isChartType,
  pieSlices,
};
