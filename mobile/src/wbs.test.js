const test = require("node:test");
const assert = require("node:assert/strict");

const { blankFilter } = require("./filters");
const { wbsView } = require("./wbs");

function issue(raw) {
  return { pending: false, raw };
}

function library() {
  return {
    projects: {
      3: {
        id: 3,
        key: "KEEL",
        name: "Keel",
        enabled: true,
        currency: "USD",
        issues: {
          1: issue({
            id: 1,
            key: "KEEL-1",
            number: 1,
            title: "Hull",
            type: "epic",
            status: "todo",
            assignee_id: 4,
            parent_id: null,
            estimate_minutes: 60,
            remaining_minutes: 60,
          }),
          2: issue({
            id: 2,
            key: "KEEL-2",
            number: 2,
            title: "Frame",
            type: "story",
            status: "todo",
            assignee_id: 4,
            parent_id: 1,
            estimate_minutes: 30,
            remaining_minutes: 30,
          }),
          3: issue({
            id: 3,
            key: "KEEL-3",
            number: 3,
            title: "Dropped",
            type: "subtask",
            status: "cancelled",
            assignee_id: 4,
            parent_id: 2,
            remaining_minutes: 15,
          }),
          4: issue({
            id: 4,
            key: "KEEL-4",
            number: 4,
            title: "Loose",
            type: "story",
            status: "done",
            assignee_id: 9,
            parent_id: null,
          }),
        },
      },
      8: {
        id: 8,
        key: "SITE",
        name: "Site",
        enabled: true,
        currency: "USD",
        issues: {
          5: issue({
            id: 5,
            key: "SITE-1",
            number: 1,
            title: "Elsewhere",
            type: "story",
            status: "todo",
            assignee_id: 4,
            parent_id: null,
          }),
        },
      },
    },
    people: [{ id: 4, display_name: "Ada" }],
  };
}

function fact(node, label) {
  const found = node.facts.find((item) => item.label === label);
  assert.ok(found, label);
  return found.value;
}

test("a saved copy nests a child and rolls effort up without the cancelled remaining", () => {
  const view = wbsView({
    library: library(),
    remote: null,
    userId: 4,
    filter: blankFilter(),
    people: library().people,
    show: ["effort", "progress"],
    explicit: true,
  });
  assert.equal(view.banner, "Showing the saved copy.");
  assert.deepEqual(view.nodes.map((node) => node.key), ["KEEL", "SITE"]);
  const hull = view.rows.find((node) => node.key === "KEEL-1");
  assert.equal(hull.code, "1.1");
  assert.equal(hull.children[0].code, "1.1.1");
  assert.equal(hull.children[0].title, "Frame");
  assert.equal(fact(hull, "Estimate"), "1h");
  assert.equal(fact(hull, "Estimate rollup"), "1h 30m");
  assert.equal(fact(hull, "Remaining rollup"), "1h 30m");
  assert.equal(fact(hull, "Progress"), "0 of 2 done, 1 cancelled");
  assert.equal(view.rows.find((node) => node.title === "Loose"), undefined);
});

test("a project chart includes unassigned work and drops the other project", () => {
  const view = wbsView({
    library: library(),
    remote: null,
    projectId: 3,
    userId: 4,
    filter: blankFilter(),
  });
  assert.deepEqual(view.nodes.map((node) => node.title), ["Hull", "Loose"]);
  assert.equal(view.nodes[0].facts.find((item) => item.label === "Type").value, "Epic");
  assert.equal(view.rows.some((node) => node.key === "SITE-1"), false);
});

test("online issues use the same tree and a cleared field list leaves the title", () => {
  const remote = [
    {
      id: 1,
      project_id: 3,
      key: "KEEL-1",
      number: 1,
      title: "Hull",
      type: "epic",
      status: "todo",
      assignee_id: 4,
      parent_id: null,
    },
  ];
  const view = wbsView({
    library: library(),
    remote,
    userId: 4,
    filter: blankFilter(),
    show: [],
    explicit: true,
  });
  assert.equal(view.banner, "");
  assert.equal(view.rows.find((node) => node.key === "KEEL-1").title, "Hull");
  assert.deepEqual(view.rows.find((node) => node.key === "KEEL-1").facts, []);
  assert.equal(view.fields.every((field) => !field.on), true);
});

test("sprint and label group issues instead of nesting the parent", () => {
  const remote = [
    {
      id: 1,
      project_id: 3,
      key: "KEEL-1",
      number: 1,
      title: "Hull",
      type: "epic",
      status: "todo",
      assignee_id: 4,
      parent_id: null,
      labels: [],
    },
    {
      id: 2,
      project_id: 3,
      key: "KEEL-2",
      number: 2,
      title: "Frame",
      type: "story",
      status: "todo",
      assignee_id: 4,
      parent_id: 1,
      sprint_id: 7,
      labels: ["Deck", "Paint"],
    },
  ];
  const sprint = wbsView({
    library: library(),
    remote,
    userId: 4,
    filter: blankFilter(),
    sprints: [{ id: 7, name: "Spring" }],
    breakdown: "sprint",
  });
  assert.deepEqual(sprint.nodes[0].children.map((node) => node.key), ["Spring", "Unscheduled"]);
  assert.equal(sprint.nodes[0].children[0].children[0].key, "KEEL-2");
  assert.deepEqual(sprint.nodes[0].children[0].children[0].children, []);
  const labels = wbsView({
    library: library(),
    remote,
    userId: 4,
    filter: blankFilter(),
    breakdown: "label",
  });
  assert.deepEqual(labels.nodes[0].children.map((node) => node.key), ["Deck", "Paint", "Unlabeled"]);
});

test("a saved series keeps the item under its parent", () => {
  const store = library();
  store.projects[3].series = {
    9: {
      id: 9,
      pending: false,
      raw: {
        id: 9,
        project_id: 3,
        title: "Spring chores",
        type: "epic",
        priority: "p4",
        state: "active",
        assignee_id: 4,
        labels: [],
        starts_on: "2026-09-14",
        ends_on: null,
        items: [
          { id: 1, parent_item_id: null, title: "Porch", type: "story", priority: "p4", assignee_id: 4, labels: [] },
          { id: 2, parent_item_id: 1, title: "Bulb", type: "subtask", priority: "p4", assignee_id: null, labels: [] },
        ],
      },
    },
  };
  const view = wbsView({
    library: store,
    remote: null,
    series: null,
    userId: 4,
    filter: blankFilter(),
    breakdown: "series",
  });
  assert.equal(view.rows.find((node) => node.key === "Spring chores").code, "1.1");
  assert.equal(view.rows.find((node) => node.key === "Porch").code, "1.1.1");
  assert.equal(view.rows.find((node) => node.key === "Bulb").code, "1.1.1.1");
  assert.equal(view.rows.find((node) => node.key === "Spring chores").issueId, null);
});
