const assert = require("node:assert/strict");
const test = require("node:test");

const { mergeBoard, nextBoard, nextList, withPage } = require("./paging");

test("withPage keeps an existing query", () => {
  assert.equal(
    withPage("/api/v1/projects/3/issues?assignee_id=4", 200, 400),
    "/api/v1/projects/3/issues?assignee_id=4&limit=200&offset=400",
  );
});

test("nextList stops when the server is not paging", () => {
  const done = nextList({ rows: [], offset: 0 }, [{ id: 1 }, { id: 2 }], NaN, 200);
  assert.deepEqual(done.rows, [{ id: 1 }, { id: 2 }]);
  assert.equal(done.done, true);
});

test("nextList walks until the total is covered", () => {
  const first = nextList({ rows: [], offset: 0 }, [{ id: 1 }, { id: 2 }], 3, 2);
  assert.equal(first.done, false);
  const second = nextList(first, [{ id: 3 }], 3, 2);
  assert.equal(second.done, true);
  assert.deepEqual(
    second.rows.map((row) => row.id),
    [1, 2, 3],
  );
});

test("nextBoard appends cards into the same columns and lanes", () => {
  const first = nextBoard(
    { board: null, offset: 0 },
    {
      project_id: 3,
      columns: [{ status: "todo", issues: [{ id: 1 }] }],
      lanes: [{ sprint_id: null, name: "Unscheduled", columns: [{ status: "todo", issues: [{ id: 1 }] }] }],
    },
    2,
    1,
  );
  assert.equal(first.done, false);
  const second = nextBoard(
    first,
    {
      project_id: 3,
      columns: [{ status: "todo", issues: [{ id: 2 }] }],
      lanes: [{ sprint_id: null, name: "Unscheduled", columns: [{ status: "todo", issues: [{ id: 2 }] }] }],
    },
    2,
    1,
  );
  assert.equal(second.done, true);
  assert.deepEqual(
    second.board.columns[0].issues.map((issue) => issue.id),
    [1, 2],
  );
  assert.deepEqual(
    second.board.lanes[0].columns[0].issues.map((issue) => issue.id),
    [1, 2],
  );
});

test("mergeBoard keeps a later lane the first page did not have", () => {
  const board = mergeBoard(
    { project_id: 1, columns: [{ status: "todo", issues: [{ id: 1 }] }], lanes: [] },
    {
      project_id: 1,
      columns: [{ status: "done", issues: [{ id: 2 }] }],
      lanes: [{ sprint_id: 9, name: "Sprint", columns: [{ status: "done", issues: [{ id: 2 }] }] }],
    },
  );
  assert.deepEqual(
    board.columns.map((column) => column.status),
    ["todo", "done"],
  );
  assert.equal(board.lanes[0].sprint_id, 9);
});
