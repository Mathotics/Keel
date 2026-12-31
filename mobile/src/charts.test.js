const assert = require("node:assert/strict");
const test = require("node:test");

const { chartFromRows, isChartType, pieSlices } = require("./charts");

test("chart rows use the first column as labels and later numbers as series", () => {
  const chart = chartFromRows(
    "sql_bar",
    ["status", "open", "done"],
    [["To Do", 3, 1], ["Done", 0, 4]],
  );
  assert.equal(isChartType("sql_line"), true);
  assert.deepEqual(chart.labels, ["To Do", "Done"]);
  assert.deepEqual(chart.series.map((series) => series.name), ["open", "done"]);
  assert.deepEqual(chart.series[1].values, [1, 4]);
});

test("a pie keeps the first numeric series and reports a bad value", () => {
  const chart = chartFromRows("sql_pie", ["project", "issues"], [["KEEL", 2], ["OPS", 1]]);
  assert.equal(chart.series.length, 1);
  assert.equal(pieSlices(chart).length, 2);
  assert.equal(chartFromRows("sql_pie", ["project", "issues"], [["KEEL", -1]]).error, "A pie chart needs positive values.");
  assert.equal(chartFromRows("sql_line", ["key", "title"], [["KEEL-1", "Paint"]]).error, "The chart needs a numeric column after the label.");
});
