const { parseAmount } = require("./issue");

const PARENT = {
  epic: null,
  story: "epic",
  subtask: "story",
};

const EFFORT = "Effort must look like 2h, 90m, 1h 30m, or 1d.";
const MINUTES_PER_HOUR = 60;
const MINUTES_PER_DAY = 8 * MINUTES_PER_HOUR;

function parseDuration(raw) {
  const cleaned = String(raw || "").trim().replace(/\s+/g, " ");
  if (!cleaned) {
    return { value: null };
  }
  const seen = new Set();
  let total = 0;
  for (const part of cleaned.split(" ")) {
    const matched = /^(\d+)([dhm])$/i.exec(part);
    if (!matched) {
      return { error: EFFORT };
    }
    const unit = matched[2].toLowerCase();
    if (seen.has(unit)) {
      return { error: EFFORT };
    }
    seen.add(unit);
    const amount = Number(matched[1]);
    if (unit === "d") {
      total += amount * MINUTES_PER_DAY;
    } else if (unit === "h") {
      total += amount * MINUTES_PER_HOUR;
    } else {
      total += amount;
    }
  }
  return { value: total };
}

function parseCost(raw, currency) {
  return parseAmount(raw, currency || "USD");
}

function parsePoints(raw) {
  const text = String(raw ?? "").trim();
  if (!text) {
    return { value: null };
  }
  if (!/^\d+$/.test(text)) {
    return { error: "Story points must be a whole number." };
  }
  return { value: Number(text) };
}

const IMPACTS = new Set(["critical", "high", "medium", "low"]);

function parseImpact(raw) {
  const text = String(raw ?? "").trim();
  if (!text) {
    return { value: null };
  }
  if (!IMPACTS.has(text)) {
    return { error: "Impact must be Critical, High, Medium, or Low." };
  }
  return { value: text };
}

const RISK_ASSESSMENTS = new Set(["critical", "high", "medium", "low"]);

function parseRiskAssessment(raw) {
  const text = String(raw ?? "").trim();
  if (!text) {
    return { value: null };
  }
  if (!RISK_ASSESSMENTS.has(text)) {
    return { error: "Risk assessment must be Critical, High, Medium, or Low." };
  }
  return { value: text };
}

function parseBusinessValue(raw) {
  const text = String(raw ?? "").trim();
  if (!text) {
    return { value: null };
  }
  if (!/^\d+$/.test(text)) {
    return { error: "Business value must be a whole number." };
  }
  return { value: Number(text) };
}

function parseWhen(raw) {
  const trimmed = String(raw || "").trim();
  if (!trimmed) {
    return { value: null };
  }
  // eslint-disable-next-line security/detect-unsafe-regex -- fixed-length date; the optional time cannot backtrack
  const matched = /^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}):(\d{2}))?$/.exec(trimmed);
  if (!matched) {
    return { error: "Use a date like 2026-10-12 or 2026-10-12 09:00." };
  }
  const time = matched[2] ? `${matched[2]}:${matched[3]}:00` : "00:00:00";
  return { value: `${matched[1]}T${time}` };
}

function inputWhen(value) {
  if (!value) {
    return "";
  }
  const matched = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})/.exec(String(value));
  if (!matched) {
    return "";
  }
  if (matched[2] === "00" && matched[3] === "00") {
    return matched[1];
  }
  return `${matched[1]} ${matched[2]}:${matched[3]}`;
}

function sameWhen(left, right) {
  return inputWhen(left) === inputWhen(right);
}

function sameLabels(left, right) {
  const first = left || [];
  const second = right || [];
  return first.length === second.length && first.every((label, index) => label === second[index]);
}

function article(word) {
  return "aeiou".includes(word[0]) ? `an ${word}` : `a ${word}`;
}

function invalidChildren(newType, childTypes) {
  for (const childType of childTypes || []) {
    if (PARENT[childType] !== newType) {
      return `Existing ${childType} children cannot sit under ${article(newType)}.`;
    }
  }
  return null;
}

function prepareCreate(input) {
  const title = String(input.title || "").trim();
  if (!title) {
    return { error: "Enter a title." };
  }
  const type = input.type || "story";
  const parent = input.parent || null;
  if (parent && parent.projectId !== input.projectId) {
    return { error: "A parent must belong to the same project." };
  }
  if (parent) {
    const expected = PARENT[type];
    if (!expected) {
      return { error: "An epic never has a parent." };
    }
    if (parent.type !== expected) {
      return {
        error: expected === "epic"
          ? "A story may only sit under an epic."
          : "A subtask may only sit under a story.",
      };
    }
  }
  const estimate = parseDuration(input.estimate);
  if (estimate.error) {
    return estimate;
  }
  const remaining = parseDuration(input.remaining);
  if (remaining.error) {
    return remaining;
  }
  const spent = parseDuration(input.spent);
  if (spent.error) {
    return spent;
  }
  const points = parsePoints(input.points);
  if (points.error) {
    return points;
  }
  const businessValue = parseBusinessValue(input.businessValue);
  if (businessValue.error) {
    return businessValue;
  }
  const impact = parseImpact(input.impact);
  if (impact.error) {
    return impact;
  }
  const riskAssessment = parseRiskAssessment(input.riskAssessment);
  if (riskAssessment.error) {
    return riskAssessment;
  }
  const currency = input.currency || "USD";
  const planned = parseCost(input.plannedValue, currency);
  if (planned.error) {
    return planned;
  }
  const earned = parseCost(input.earnedValue, currency);
  if (earned.error) {
    return earned;
  }
  const actual = parseCost(input.actualCost, currency);
  if (actual.error) {
    return actual;
  }
  const start = parseWhen(input.start);
  if (start.error) {
    return start;
  }
  const due = parseWhen(input.due);
  if (due.error) {
    return due;
  }
  if (start.value && due.value && due.value < start.value) {
    return { error: "Due must be after the start." };
  }
  const labels = String(input.labels || "")
    .split(",")
    .map((label) => label.trim())
    .filter(Boolean);
  const location = String(input.location || "").trim().slice(0, 300);
  const targetRelease = String(input.targetRelease || "").trim().slice(0, 300);
  return {
    error: null,
    draft: {
      projectId: input.projectId,
      title,
      type,
      description: String(input.description || ""),
      definition_of_done: String(input.definitionOfDone || ""),
      location,
      target_release: targetRelease,
      status: input.status || "todo",
      priority: input.priority || "p4",
      impact: impact.value,
      risk_assessment: riskAssessment.value,
      assignee_id: input.assigneeId || null,
      approver_id: input.approverId || null,
      parent_id: parent ? parent.id : null,
      sprint_id: input.sprintId || null,
      estimate_minutes: estimate.value,
      remaining_minutes: remaining.value,
      spent_minutes: spent.value,
      story_points: points.value,
      business_value: businessValue.value,
      planned_value_cents: planned.value,
      earned_value_cents: earned.value,
      actual_cost_cents: actual.value,
      start_at: start.value,
      due_at: due.value,
      labels,
    },
  };
}

function prepareUpdate(input) {
  const issue = input.issue;
  const prepared = prepareCreate({
    title: input.title,
    projectId: input.projectId,
    type: input.type,
    description: input.description,
    definitionOfDone: input.definitionOfDone,
    location: input.location,
    targetRelease: input.targetRelease,
    status: input.status,
    priority: input.priority,
    impact: input.impact,
    riskAssessment: input.riskAssessment,
    assigneeId: input.assigneeId,
    approverId: input.approverId,
    parent: input.parent,
    sprintId: input.sprintId,
    estimate: input.estimate,
    remaining: input.remaining,
    spent: input.spent,
    points: input.points,
    businessValue: input.businessValue,
    plannedValue: input.plannedValue,
    earnedValue: input.earnedValue,
    actualCost: input.actualCost,
    currency: input.currency,
    start: input.start,
    due: input.due,
    labels: input.labels,
  });
  if (prepared.error) {
    return prepared;
  }
  const draft = prepared.draft;
  if (input.parent && (input.parent.id === issue.id || (input.ancestorIds || []).includes(issue.id))) {
    return { error: "That parent would make the issue its own ancestor." };
  }
  const childError = invalidChildren(draft.type, input.childTypes);
  if (childError) {
    return { error: childError };
  }
  const nextSprint = draft.sprint_id ?? null;
  const currentSprint = issue.sprint_id ?? null;
  const activeSprint = input.activeSprintId ?? null;
  if (nextSprint !== currentSprint && nextSprint !== activeSprint && !input.online) {
    return { error: "Moving an issue off this sprint needs a connection." };
  }
  const changes = {};
  if (draft.title !== issue.title) {
    changes.title = draft.title;
  }
  if (draft.type !== issue.type) {
    changes.type = draft.type;
  }
  if ((draft.description || "") !== (issue.description || "")) {
    changes.description = draft.description;
  }
  if ((draft.definition_of_done || "") !== (issue.definition_of_done || "")) {
    changes.definition_of_done = draft.definition_of_done;
  }
  if ((draft.location || "") !== (issue.location || "")) {
    changes.location = draft.location;
  }
  if ((draft.target_release || "") !== (issue.target_release || "")) {
    changes.target_release = draft.target_release;
  }
  if (draft.status !== issue.status) {
    changes.status = draft.status;
  }
  if (draft.priority !== issue.priority) {
    changes.priority = draft.priority;
  }
  if ((draft.impact ?? null) !== (issue.impact ?? null)) {
    changes.impact = draft.impact;
  }
  if ((draft.risk_assessment ?? null) !== (issue.risk_assessment ?? null)) {
    changes.risk_assessment = draft.risk_assessment;
  }
  if ((draft.assignee_id ?? null) !== (issue.assignee_id ?? null)) {
    changes.assignee_id = draft.assignee_id;
  }
  if ((draft.approver_id ?? null) !== (issue.approver_id ?? null)) {
    changes.approver_id = draft.approver_id;
  }
  if ((draft.parent_id ?? null) !== (issue.parent_id ?? null)) {
    changes.parent_id = draft.parent_id;
  }
  if (nextSprint !== currentSprint) {
    changes.sprint_id = nextSprint;
  }
  if ((draft.estimate_minutes ?? null) !== (issue.estimate_minutes ?? null)) {
    changes.estimate_minutes = draft.estimate_minutes;
  }
  if ((draft.remaining_minutes ?? null) !== (issue.remaining_minutes ?? null)) {
    changes.remaining_minutes = draft.remaining_minutes;
  }
  if ((draft.spent_minutes ?? null) !== (issue.spent_minutes ?? null)) {
    changes.spent_minutes = draft.spent_minutes;
  }
  if ((draft.story_points ?? null) !== (issue.story_points ?? null)) {
    changes.story_points = draft.story_points;
  }
  if ((draft.business_value ?? null) !== (issue.business_value ?? null)) {
    changes.business_value = draft.business_value;
  }
  if ((draft.planned_value_cents ?? 0) !== (issue.planned_value_cents ?? 0)) {
    changes.planned_value_cents = draft.planned_value_cents;
  }
  if ((draft.earned_value_cents ?? 0) !== (issue.earned_value_cents ?? 0)) {
    changes.earned_value_cents = draft.earned_value_cents;
  }
  if ((draft.actual_cost_cents ?? 0) !== (issue.actual_cost_cents ?? 0)) {
    changes.actual_cost_cents = draft.actual_cost_cents;
  }
  if (!sameWhen(draft.start_at, issue.start_at)) {
    changes.start_at = draft.start_at;
  }
  if (!sameWhen(draft.due_at, issue.due_at)) {
    changes.due_at = draft.due_at;
  }
  if (!sameLabels(draft.labels, issue.labels)) {
    changes.labels = draft.labels;
  }
  return { error: null, changes };
}

function assignableSprints(sprints) {
  const labels = { active: "Active", planned: "Planned" };
  const choices = (sprints || []).filter(
    (sprint) => sprint.state === "active" || sprint.state === "planned",
  );
  return [
    { id: "", title: "Unscheduled" },
    ...choices.map((sprint) => ({
      id: String(sprint.id),
      title: `${sprint.name} (${labels[sprint.state]})`,
    })),
  ];
}

function sameId(left, right) {
  return left != null && right != null && String(left) === String(right);
}

function createSeedForSprint(projectId, sprint) {
  if (projectId == null) {
    return null;
  }
  const assignable = sprint
    && sprint.id != null
    && (sprint.state === "active" || sprint.state === "planned");
  if (!assignable) {
    return { projectId };
  }
  return { projectId, sprintId: sprint.id, sprint };
}

function createOpening(projects, seed) {
  const list = projects || [];
  const seeded = seed && seed.projectId != null
    ? list.find((project) => sameId(project.id, seed.projectId))
    : null;
  const project = seeded || list[0] || null;
  return { project, sprintId: defaultSprintId(project, seed) };
}

function defaultSprintId(project, seed) {
  if (!project) {
    return "";
  }
  if (seed && sameId(seed.projectId, project.id) && seed.sprintId != null && seed.sprintId !== "") {
    return String(seed.sprintId);
  }
  return project.sprint && project.sprint.id != null ? String(project.sprint.id) : "";
}

function sprintsForCreate(rows, project, seed) {
  const fromServer = Array.isArray(rows);
  const open = fromServer
    ? rows.filter((row) => row.state === "active" || row.state === "planned")
    : [];
  const base = fromServer && open.length ? open : openingSprints(project, seed);
  const sprint = seed && seed.sprint;
  if (
    !project
    || !sprint
    || !sameId(seed.projectId, project.id)
    || sprint.id == null
    || (sprint.state !== "active" && sprint.state !== "planned")
    || base.some((row) => sameId(row.id, sprint.id))
  ) {
    return base;
  }
  return base.concat(sprint);
}

function openingSprints(project, seed) {
  const rows = [];
  if (project && project.sprint) {
    rows.push(project.sprint);
  }
  const sprint = seed && seed.sprint;
  if (
    project
    && sprint
    && sameId(seed.projectId, project.id)
    && sprint.id != null
    && (sprint.state === "active" || sprint.state === "planned")
    && !rows.some((row) => sameId(row.id, sprint.id))
  ) {
    rows.push(sprint);
  }
  return rows;
}

function untouchedCost(value) {
  const cleaned = String(value || "").trim();
  if (!cleaned) {
    return true;
  }
  let body = cleaned;
  const suffix = body.slice(-3);
  if (/^[A-Za-z]{3}$/.test(suffix)) {
    body = body.slice(0, -3).trim();
  }
  const symbols = ["R$", "Fr", "kr", "₩", "₹", "¥", "€", "£", "$", "R"];
  for (const symbol of symbols) {
    if (body.startsWith(symbol)) {
      body = body.slice(symbol.length).trim();
      break;
    }
  }
  return body === "0" || body === "0.00";
}

module.exports = {
  inputWhen,
  prepareCreate,
  prepareUpdate,
  untouchedCost,
  assignableSprints,
  createSeedForSprint,
  createOpening,
  defaultSprintId,
  openingSprints,
  sprintsForCreate,
};
