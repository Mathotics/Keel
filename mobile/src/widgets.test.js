const assert = require("node:assert/strict");
const test = require("node:test");

const {
  NO_WIDGETS,
  defaultWidgets,
  foldId,
  homeCards,
  missingInbox,
  movedIds,
  nextSort,
  parseWidgets,
  resizedLayout,
  sortInboxRows,
} = require("./widgets");

function widget(overrides) {
  return {
    id: 1,
    widget_type: "assigned",
    title: "Assigned to me",
    sql: "",
    row_limit: null,
    refresh_seconds: 0,
    position: 0,
    layout: { width: 2, height: 1 },
    ...overrides,
  };
}

test("a missing widget list falls back to the ten inbox defaults", () => {
  const cards = homeCards({
    widgets: null,
    inbox: { sections: [{ key: "assigned", rows: [{ id: 1, title: "Paint" }] }] },
    folded: [],
    sorts: {},
    sqlResults: {},
    online: true,
  });
  assert.equal(cards.length, 10);
  assert.equal(cards[0].widget.widget_type, "now");
  assert.equal(cards[5].count, 1);
  assert.equal(cards[1].count, 0);
  assert.equal(parseWidgets(null), null);
  assert.equal(defaultWidgets()[9].widget_type, "completed");
});

test("deleted inbox widgets stay off the page and can be added back", () => {
  const widgets = [widget({ id: 4, widget_type: "due", title: "Due or overdue" })];
  assert.deepEqual(
    missingInbox(widgets).map((item) => item.key),
    ["now", "week", "month", "starting", "assigned", "blocked", "sprint", "waiting", "completed"],
  );
  const cards = homeCards({
    widgets,
    inbox: { sections: [] },
    folded: ["due"],
    sorts: {},
    sqlResults: {},
    online: true,
  });
  assert.equal(cards.length, 1);
  assert.equal(cards[0].collapsed, true);
  assert.equal(cards[0].count, 0);
});

test("inbox rows sort by the chosen column and reverse on the next tap", () => {
  const rows = [
    { key: "KEEL-2", number: 2, projectKey: "KEEL", title: "Beta", type: "story", priority: "p4", status: "todo" },
    { key: "KEEL-1", number: 1, projectKey: "KEEL", title: "Alpha", type: "epic", priority: "p1", status: "blocked" },
  ];
  assert.deepEqual(sortInboxRows(rows, { column: "title", direction: "asc" }).map((row) => row.title), ["Alpha", "Beta"]);
  assert.deepEqual(sortInboxRows(rows, { column: "title", direction: "desc" }).map((row) => row.title), ["Beta", "Alpha"]);
  assert.deepEqual(nextSort({ column: "title", direction: "asc" }, "title"), { column: "title", direction: "desc" });
  assert.deepEqual(nextSort({ column: "title", direction: "desc" }, "title"), { column: "title", direction: "asc" });
});

test("up and down swap widget ids and resize toggles a span", () => {
  const widgets = [widget({ id: 3 }), widget({ id: 8, widget_type: "blocked", title: "Blocked" })];
  assert.deepEqual(movedIds(widgets, 8, "up"), [8, 3]);
  assert.deepEqual(movedIds(widgets, 3, "up"), [3, 8]);
  assert.deepEqual(resizedLayout({ width: 2, height: 1 }, "width"), { width: 1, height: 1 });
  assert.deepEqual(resizedLayout({ width: 2, height: 1 }, "height"), { width: 2, height: 2 });
});

test("a SQL widget uses the saved fold key and cached rows", () => {
  const sql = widget({
    id: 12,
    widget_type: "sql_table",
    title: "Project keys",
    sql: "select key from projects",
    row_limit: 1,
    layout: { width: 1, height: 1 },
  });
  assert.equal(foldId(sql), "w12");
  const cards = homeCards({
    widgets: [sql],
    inbox: { sections: [] },
    folded: [],
    sorts: { w12: { column: 0, direction: "asc" } },
    sqlResults: { 12: { columns: ["key"], rows: [["OPS"], ["GRID"]] } },
    online: true,
  });
  assert.equal(cards[0].count, 1);
  assert.deepEqual(cards[0].rows, [["OPS"]]);
  assert.equal(cards[0].truncated, true);
  assert.equal(homeCards({ widgets: [], inbox: null, folded: [], sorts: {}, sqlResults: {}, online: true }).length, 0);
  assert.equal(NO_WIDGETS, "No widgets yet.");
});
