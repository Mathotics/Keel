const assert = require("node:assert/strict");
const test = require("node:test");

const {
  prepareCreate,
  prepareUpdate,
  assignableSprints,
  createSeedForSprint,
  createOpening,
  defaultSprintId,
  openingSprints,
  sprintsForCreate,
} = require("./create");
const { applyRefresh, queueCreate, workView } = require("./offline");
const { uploadQueue } = require("./sync");

function store() {
  return applyRefresh(
    { projects: {}, people: [{ id: 2, display_name: "Jacob Hootman" }], labels: [], queue: [] },
    [
      {
        project: { id: 3, key: "KEEL", name: "Keel" },
        sprint: { id: 7, name: "This month", state: "active" },
        issues: [],
      },
    ],
    { people: [{ id: 2, display_name: "Jacob Hootman" }], labels: [] },
  );
}

test("a title is required and an epic cannot have a parent", () => {
  assert.equal(prepareCreate({ title: "  ", projectId: 3 }).error, "Enter a title.");
  assert.match(
    prepareCreate({
      title: "Too big",
      projectId: 3,
      type: "epic",
      parent: { id: 1, type: "epic", projectId: 3 },
    }).error,
    /epic/i,
  );
});

test("a story can sit under an epic and effort is read", () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    type: "story",
    parent: { id: 4, type: "epic", projectId: 3 },
    estimate: "1h 30m",
    spent: "30m",
    start: "2026-10-12 09:00",
    labels: "hull, deck",
  });
  assert.equal(prepared.error, null);
  assert.equal(prepared.draft.parent_id, 4);
  assert.equal(prepared.draft.estimate_minutes, 90);
  assert.equal(prepared.draft.spent_minutes, 30);
  assert.equal(prepared.draft.planned_value_cents, null);
  assert.deepEqual(prepared.draft.labels, ["hull", "deck"]);
  assert.equal(prepared.draft.start_at, "2026-10-12T09:00:00");
});

test("a new issue waits on the phone without a key", async () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    sprintId: 7,
    type: "story",
  });
  const filed = queueCreate(store(), prepared.draft);
  assert.equal(filed.error, null);
  const row = workView(filed.store)[0].issues[0];
  assert.equal(row.key, "");
  assert.equal(row.pending, true);
  assert.equal(filed.store.queue[0].kind, "create");
  assert.equal(filed.store.queue[0].method, "POST");

  const key = filed.store.queue[0].body.client_key;
  const uploaded = await uploadQueue(filed.store, {
    async read() {
      throw new Error("a new issue is not on the server");
    },
    async send() {
      return {
        id: 20,
        key: "KEEL-20",
        project_id: 3,
        title: "Paint",
        type: "story",
        status: "todo",
        priority: "p4",
        assignee_id: null,
        reporter_id: 2,
        labels: [],
        parent_id: null,
        sprint_id: 7,
        description: "",
        estimate_minutes: null,
        remaining_minutes: null,
        start_at: null,
        due_at: null,
        created_at: "2026-10-12T00:00:00",
        updated_at: "2026-10-12T00:00:00",
        rollup: null,
      };
    },
  });
  const saved = workView(uploaded)[0].issues[0];
  assert.equal(saved.key, "KEEL-20");
  assert.equal(saved.pending, false);
  assert.equal(uploaded.queue.length, 0);
  assert.equal(uploaded.projects[3].issues[20].raw.client_key, key);
});

const savedIssue = {
  id: 9,
  title: "Paint",
  type: "story",
  description: "",
  status: "todo",
  priority: "p4",
  assignee_id: null,
  parent_id: null,
  sprint_id: 7,
  estimate_minutes: 90,
  remaining_minutes: null,
  start_at: "2026-10-12T09:00:00",
  due_at: null,
  labels: ["hull"],
};

function updateInput(overrides) {
  return {
    issue: savedIssue,
    title: "Paint",
    projectId: 3,
    type: "story",
    description: "",
    status: "todo",
    priority: "p4",
    assigneeId: null,
    parent: null,
    sprintId: 7,
    activeSprintId: 7,
    online: false,
    estimate: "1h 30m",
    remaining: "",
    start: "2026-10-12 09:00",
    due: "",
    labels: "hull",
    childTypes: [],
    ...overrides,
  };
}

test("cost is read as cents and a bad amount is refused", () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    plannedValue: "$1,234.56",
    earnedValue: "10",
    actualCost: "0",
  });
  assert.equal(prepared.error, null);
  assert.equal(prepared.draft.planned_value_cents, 123456);
  assert.equal(prepared.draft.earned_value_cents, 1000);
  assert.equal(prepared.draft.actual_cost_cents, 0);
  assert.match(prepareCreate({ title: "Paint", projectId: 3, plannedValue: "-4" }).error, /Cost must look like/);
  const yen = prepareCreate({
    title: "Paint",
    projectId: 3,
    currency: "JPY",
    plannedValue: "¥12.40 JPY",
  });
  assert.equal(yen.draft.planned_value_cents, 1240);
  assert.match(
    prepareCreate({ title: "Paint", projectId: 3, plannedValue: "€12.50" }).error,
    /Cost must look like/,
  );
});

test("an unchanged issue sends no fields", () => {
  const prepared = prepareUpdate(updateInput());
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, {});
});

test("a blank cost shown as zero does not rewrite an unset amount", () => {
  const prepared = prepareUpdate(updateInput({
    plannedValue: "$0.00",
    earnedValue: "0.00",
    actualCost: "0",
  }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, {});
});

test("a planned value change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ plannedValue: "20" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { planned_value_cents: 2000 });
});

test("a story points change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ points: "8" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { story_points: 8 });
  assert.match(
    prepareUpdate(updateInput({ points: "1.5" })).error,
    /Story points must be a whole number/,
  );
});

test("an approver change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ approverId: 2 }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { approver_id: 2 });
});

test("an impact change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ impact: "high" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { impact: "high" });
  assert.match(
    prepareUpdate(updateInput({ impact: "urgent" })).error,
    /Impact must be Critical, High, Medium, or Low/,
  );
});

test("a risk assessment change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ riskAssessment: "high" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { risk_assessment: "high" });
  assert.match(
    prepareUpdate(updateInput({ riskAssessment: "urgent" })).error,
    /Risk assessment must be Critical, High, Medium, or Low/,
  );
});

test("a business value change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ businessValue: "13" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { business_value: 13 });
  assert.match(
    prepareUpdate(updateInput({ businessValue: "1.5" })).error,
    /Business value must be a whole number/,
  );
});

test("a time spent change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ spent: "45m" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { spent_minutes: 45 });
  assert.match(prepareUpdate(updateInput({ spent: "1h30" })).error, /Effort must look like/);
});

test("a title change is the only field sent", () => {
  const prepared = prepareUpdate(updateInput({ title: "Boat" }));
  assert.equal(prepared.error, null);
  assert.deepEqual(prepared.changes, { title: "Boat" });
});

test("a definition of done rides along on create and edit", () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    definitionOfDone: "Two even coats.",
  });
  assert.equal(prepared.draft.definition_of_done, "Two even coats.");

  const edited = prepareUpdate(updateInput({ definitionOfDone: "Two even coats." }));
  assert.equal(edited.error, null);
  assert.deepEqual(edited.changes, { definition_of_done: "Two even coats." });
});

test("a location rides along on create and edit", () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    location: "  Marina slip 2  ",
  });
  assert.equal(prepared.draft.location, "Marina slip 2");

  const edited = prepareUpdate(updateInput({ location: "The shed" }));
  assert.equal(edited.error, null);
  assert.deepEqual(edited.changes, { location: "The shed" });

  const cleared = prepareUpdate(
    updateInput({
      location: "   ",
      issue: { ...savedIssue, location: "The shed" },
    }),
  );
  assert.deepEqual(cleared.changes, { location: "" });
});

test("a target release rides along on create and edit", () => {
  const prepared = prepareCreate({
    title: "Paint",
    projectId: 3,
    targetRelease: "  2026.12  ",
  });
  assert.equal(prepared.draft.target_release, "2026.12");

  const edited = prepareUpdate(updateInput({ targetRelease: "Spring" }));
  assert.equal(edited.error, null);
  assert.deepEqual(edited.changes, { target_release: "Spring" });

  const cleared = prepareUpdate(
    updateInput({
      targetRelease: "   ",
      issue: { ...savedIssue, target_release: "Spring" },
    }),
  );
  assert.deepEqual(cleared.changes, { target_release: "" });
});

test("existing children block a type the server would refuse", () => {
  const prepared = prepareUpdate(updateInput({ type: "subtask", childTypes: ["story"] }));
  assert.match(prepared.error, /Existing story children/);
});

test("the backlog needs a connection and the active sprint does not", () => {
  const offline = prepareUpdate(updateInput({ sprintId: null }));
  assert.match(offline.error, /connection/);
  const online = prepareUpdate(updateInput({ sprintId: null, online: true }));
  assert.equal(online.error, null);
  assert.deepEqual(online.changes, { sprint_id: null });
});

test("a sprint page opens create on that project and sprint", () => {
  const projects = [
    { id: 1, key: "AUTO", sprint: { id: 2, name: "Garage", state: "active" } },
    { id: 3, key: "KEEL", sprint: { id: 7, name: "This month", state: "active" } },
  ];
  const planned = { id: 8, name: "Next", state: "planned" };
  const seed = createSeedForSprint(3, planned);
  const opening = createOpening(projects, seed);
  assert.equal(opening.project.id, 3);
  assert.equal(opening.sprintId, "8");
  assert.deepEqual(openingSprints(opening.project, seed).map((sprint) => sprint.id), [7, 8]);
  assert.equal(defaultSprintId(projects[0], seed), "2");
  assert.equal(createSeedForSprint(3, { id: 6, name: "Last", state: "completed" }).sprintId, undefined);
  assert.equal(createSeedForSprint(null, planned), null);
  assert.deepEqual(
    sprintsForCreate(null, opening.project, seed).map((sprint) => sprint.id),
    [7, 8],
  );
  assert.deepEqual(
    sprintsForCreate(
      [{ id: 7, name: "This month", state: "active" }],
      opening.project,
      seed,
    ).map((sprint) => sprint.id),
    [7, 8],
  );
});

test("sprint choices are the active sprint, planned sprints, and unscheduled", () => {
  assert.deepEqual(
    assignableSprints([
      { id: 7, name: "This month", state: "active" },
      { id: 8, name: "Next", state: "planned" },
      { id: 6, name: "Last", state: "completed" },
    ]),
    [
      { id: "", title: "Unscheduled" },
      { id: "7", title: "This month (Active)" },
      { id: "8", title: "Next (Planned)" },
    ],
  );
});
