const test = require("node:test");
const assert = require("node:assert/strict");
const { blankFilter } = require("./filters");
const { linkMap, NODE_HEIGHT, GAP_Y } = require("./linkmap");

function issue(id, number, title, extra = {}) {
  return {
    id,
    number,
    title,
    key: `KEEL-${number}`,
    type: extra.type || "story",
    parent_id: extra.parent_id == null ? null : extra.parent_id,
    assignee_id: 4,
    project_id: 1,
    status: "todo",
    priority: "p4",
    labels: [],
  };
}

test("a child sits under its parent and each link is named", () => {
  const view = linkMap({
    library: { projects: { 1: { id: 1, key: "KEEL", enabled: true, issues: {} } } },
    remote: [
      issue(1, 1, "Hull", { type: "epic" }),
      issue(2, 2, "Paint"),
      issue(3, 3, "Frame", { parent_id: 1 }),
    ],
    links: [
      { source_id: 2, target_id: 3, kind: "blocks" },
      { source_id: 1, target_id: 2, kind: "relates_to" },
    ],
    projectId: 1,
    userId: 4,
    filter: blankFilter(),
  });
  const boxes = Object.fromEntries(view.nodes.map((node) => [node.key, node]));
  assert.ok(boxes["KEEL-3"].y > boxes["KEEL-1"].y);
  assert.equal(boxes["KEEL-3"].x, boxes["KEEL-1"].x);
  assert.equal(boxes["KEEL-3"].y, NODE_HEIGHT + GAP_Y);
  assert.deepEqual(view.edges.map((edge) => edge.text), [
    "KEEL-1 contains KEEL-3",
    "KEEL-2 blocks KEEL-3",
    "KEEL-1 relates to KEEL-2",
  ]);
  assert.equal(view.banner, "");
});

test("a saved copy keeps the parent line and waits on dependency lines", () => {
  const view = linkMap({
    library: {
      projects: {
        1: {
          id: 1,
          key: "KEEL",
          enabled: true,
          issues: {
            1: { raw: issue(1, 1, "Hull", { type: "epic" }) },
            3: { raw: issue(3, 3, "Frame", { parent_id: 1 }) },
          },
        },
      },
    },
    remote: null,
    links: [{ source_id: 1, target_id: 3, kind: "blocks" }],
    projectId: null,
    userId: 4,
    filter: blankFilter(),
  });
  assert.deepEqual(view.edges.map((edge) => edge.kind), ["parent"]);
  assert.match(view.banner, /saved copy/);
  assert.match(view.banner, /Dependency lines wait/);
});
