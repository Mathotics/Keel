const { statusLabel } = require("./work");
const { PRIORITIES } = require("./filters");
const { matchesIssue } = require("./filters");
const { NEEDS_CONNECTION, enabledProjects, calendarDay } = require("./calendar");

const FIELDS = [
  ["type", "Type"],
  ["status", "Status"],
  ["priority", "Priority"],
  ["assignee", "Assignee"],
  ["sprint", "Sprint"],
  ["labels", "Labels"],
  ["points", "Story points"],
  ["effort", "Effort"],
  ["cost", "Cost"],
  ["dates", "Dates"],
  ["progress", "Progress"],
];
const DEFAULT_FIELDS = ["type", "status"];
const TYPE_LABELS = { epic: "Epic", story: "Story", subtask: "Subtask" };
const PRIORITY_LABELS = Object.fromEntries(PRIORITIES);
const NONE = "none";
const DAY = 8 * 60;

function parseLayout(value) {
  return value === "chart" ? "chart" : "outline";
}

function chosenFields(show, explicit) {
  if (!explicit) {
    return DEFAULT_FIELDS.slice();
  }
  const known = new Set(FIELDS.map(([key]) => key));
  return (show || []).filter((key) => known.has(key));
}

function effortLabel(minutes) {
  if (minutes == null) {
    return NONE;
  }
  const days = Math.floor(minutes / DAY);
  const hours = Math.floor((minutes % DAY) / 60);
  const rest = minutes % 60;
  const parts = [];
  if (days) {
    parts.push(`${days}d`);
  }
  if (hours) {
    parts.push(`${hours}h`);
  }
  if (rest || !parts.length) {
    parts.push(`${rest}m`);
  }
  return parts.join(" ");
}

function moneyLabel(cents, currency) {
  if (cents == null) {
    return NONE;
  }
  const code = currency || "USD";
  const sign = cents < 0 ? "-" : "";
  const absolute = Math.abs(cents);
  const major = Math.floor(absolute / 100);
  const rest = String(absolute % 100).padStart(2, "0");
  return `${sign}${major.toLocaleString("en-US")}.${rest} ${code}`;
}

function sumPresent(values) {
  const present = values.filter((value) => value != null);
  if (!present.length) {
    return null;
  }
  return present.reduce((total, value) => total + value, 0);
}

function numberFrom(raw) {
  if (Number.isInteger(raw.number)) {
    return raw.number;
  }
  const matched = /-(\d+)$/.exec(raw.key || "");
  return matched ? Number(matched[1]) : 0;
}

function personName(people, assigneeId) {
  if (assigneeId == null) {
    return "Unassigned";
  }
  const found = (people || []).find((person) => person.id === assigneeId);
  return found && found.display_name ? found.display_name : "Unknown";
}

function sprintName(sprints, sprintId) {
  if (sprintId == null) {
    return "Unscheduled";
  }
  const found = (sprints || []).find((sprint) => sprint.id === sprintId);
  return found && found.name ? found.name : "Scheduled";
}

function present(raw, project, pending) {
  return {
    id: raw.id,
    parentId: raw.parent_id == null ? null : raw.parent_id,
    projectId: project.id,
    projectKey: project.key || raw.projectKey || "",
    projectName: project.name || project.key || "",
    currency: project.currency || "USD",
    number: numberFrom(raw),
    key: raw.key || "",
    title: raw.title || "",
    type: raw.type || "story",
    status: raw.status || "todo",
    priority: raw.priority || "",
    assigneeId: raw.assignee_id,
    sprintId: raw.sprint_id,
    labels: Array.isArray(raw.labels) ? raw.labels.slice() : [],
    points: raw.story_points == null ? null : raw.story_points,
    estimate: raw.estimate_minutes == null ? null : raw.estimate_minutes,
    remaining: raw.remaining_minutes == null ? null : raw.remaining_minutes,
    spent: raw.spent_minutes == null ? null : raw.spent_minutes,
    planned: raw.planned_value_cents == null ? null : raw.planned_value_cents,
    earned: raw.earned_value_cents == null ? null : raw.earned_value_cents,
    actual: raw.actual_cost_cents == null ? null : raw.actual_cost_cents,
    start: calendarDay(raw.start_at),
    due: calendarDay(raw.due_at),
    pending: Boolean(pending),
  };
}

function collect(library, remote, projectId, userId, filter) {
  const online = Array.isArray(remote);
  const rows = [];
  if (online) {
    const projects = (library && library.projects) || {};
    for (const raw of remote) {
      const project = projects[raw.project_id] || {
        id: raw.project_id,
        key: raw.projectKey || "",
        name: raw.projectKey || "",
        enabled: true,
        currency: "USD",
      };
      if (project.enabled === false) {
        continue;
      }
      if (projectId == null && Number(raw.assignee_id) !== Number(userId)) {
        continue;
      }
      if (projectId != null && raw.project_id !== projectId && project.id !== projectId) {
        continue;
      }
      if (!matchesIssue(raw, filter, { projectId: raw.project_id || project.id, ignoreProject: projectId != null })) {
        continue;
      }
      rows.push(present(raw, project, false));
    }
    return rows;
  }
  for (const project of enabledProjects(library)) {
    if (projectId != null && project.id !== projectId) {
      continue;
    }
    for (const record of Object.values(project.issues || {})) {
      const raw = record.raw || {};
      if (projectId == null && Number(raw.assignee_id) !== Number(userId)) {
        continue;
      }
      if (!matchesIssue(raw, filter, { projectId: project.id, ignoreProject: projectId != null })) {
        continue;
      }
      rows.push(present(raw, project, record.pending || record.conflict));
    }
  }
  return rows;
}

function descendantsOf(parentId, children) {
  const found = [];
  const waiting = (children.get(parentId) || []).slice();
  const visited = new Set();
  while (waiting.length) {
    const item = waiting.shift();
    if (visited.has(item.id)) {
      continue;
    }
    visited.add(item.id);
    found.push(item);
    waiting.push(...(children.get(item.id) || []));
  }
  return found;
}

function rollup(own, descendants) {
  const openRemaining = descendants
    .filter((item) => item.status !== "cancelled")
    .map((item) => item.remaining);
  const done = descendants.filter((item) => item.status === "done").length;
  const cancelled = descendants.filter((item) => item.status === "cancelled").length;
  return {
    estimate: sumPresent([own && own.estimate, ...descendants.map((item) => item.estimate)]),
    remaining: sumPresent([own && own.remaining, ...openRemaining]),
    spent: sumPresent([own && own.spent, ...descendants.map((item) => item.spent)]),
    planned: sumPresent([own && own.planned, ...descendants.map((item) => item.planned)]),
    earned: sumPresent([own && own.earned, ...descendants.map((item) => item.earned)]),
    actual: sumPresent([own && own.actual, ...descendants.map((item) => item.actual)]),
    descendants: descendants.length,
    done,
    cancelled,
  };
}

function progressSentence(totals) {
  const text = `${totals.done} of ${totals.descendants} done`;
  if (totals.cancelled) {
    return `${text}, ${totals.cancelled} cancelled`;
  }
  return text;
}

function effortFacts(totals, own) {
  const facts = [];
  if (own) {
    facts.push(["Estimate", effortLabel(own.estimate)]);
    facts.push(["Remaining", effortLabel(own.remaining)]);
    facts.push(["Spent", effortLabel(own.spent)]);
  }
  if (totals.descendants || !own) {
    const prefix = own ? " rollup" : "";
    facts.push([`Estimate${prefix}`, effortLabel(totals.estimate)]);
    facts.push([`Remaining${prefix}`, effortLabel(totals.remaining)]);
    facts.push([`Spent${prefix}`, effortLabel(totals.spent)]);
  }
  return facts;
}

function costFacts(totals, currency, own) {
  const facts = [];
  if (own) {
    facts.push(["Planned", moneyLabel(own.planned, currency)]);
    facts.push(["Earned", moneyLabel(own.earned, currency)]);
    facts.push(["Actual", moneyLabel(own.actual, currency)]);
  }
  if (totals.descendants || !own) {
    const prefix = own ? " rollup" : "";
    facts.push([`Planned${prefix}`, moneyLabel(totals.planned, currency)]);
    facts.push([`Earned${prefix}`, moneyLabel(totals.earned, currency)]);
    facts.push([`Actual${prefix}`, moneyLabel(totals.actual, currency)]);
  }
  return facts;
}

function issueFacts(item, totals, fields, people, sprints) {
  const on = new Set(fields);
  const facts = [];
  if (on.has("type")) {
    facts.push(["Type", TYPE_LABELS[item.type] || item.type]);
  }
  if (on.has("status")) {
    facts.push(["Status", statusLabel(item.status)]);
  }
  if (on.has("priority")) {
    facts.push(["Priority", PRIORITY_LABELS[item.priority] || item.priority || NONE]);
  }
  if (on.has("assignee")) {
    facts.push(["Assignee", personName(people, item.assigneeId)]);
  }
  if (on.has("sprint")) {
    facts.push(["Sprint", sprintName(sprints, item.sprintId)]);
  }
  if (on.has("labels")) {
    facts.push(["Labels", item.labels.length ? item.labels.join(", ") : NONE]);
  }
  if (on.has("points")) {
    facts.push(["Story points", item.points == null ? NONE : String(item.points)]);
  }
  if (on.has("effort")) {
    facts.push(...effortFacts(totals, item));
  }
  if (on.has("cost")) {
    facts.push(...costFacts(totals, item.currency, item));
  }
  if (on.has("dates")) {
    facts.push(["Start", item.start || NONE]);
    facts.push(["Due", item.due || NONE]);
  }
  if (on.has("progress")) {
    facts.push(["Progress", totals.descendants ? progressSentence(totals) : NONE]);
  }
  return facts.map(([label, value]) => ({ label, value }));
}

function projectFacts(items, fields, currency) {
  const totals = rollup(null, items);
  const on = new Set(fields);
  const facts = [];
  if (on.has("type")) {
    facts.push(["Type", "Project"]);
  }
  if (on.has("effort")) {
    facts.push(...effortFacts(totals, null));
  }
  if (on.has("cost")) {
    facts.push(...costFacts(totals, currency, null));
  }
  if (on.has("progress")) {
    facts.push(["Progress", progressSentence(totals)]);
  }
  return facts.map(([label, value]) => ({ label, value }));
}

function issueNodes(children, parentId, prefix, depth, fields, seen, people, sprints, projectId) {
  const group = (children.get(parentId) || []).filter(
    (item) => projectId == null || item.projectId === projectId,
  );
  const nodes = [];
  let index = 0;
  for (const item of group) {
    if (seen.has(item.id)) {
      continue;
    }
    seen.add(item.id);
    index += 1;
    const code = prefix ? `${prefix}.${index}` : String(index);
    const nested = issueNodes(
      children,
      item.id,
      code,
      depth + 1,
      fields,
      seen,
      people,
      sprints,
      null,
    );
    const totals = rollup(item, descendantsOf(item.id, children));
    nodes.push({
      id: `issue-${item.id}`,
      issueId: item.id,
      code,
      key: item.key,
      title: item.title,
      kind: item.type,
      depth,
      pending: item.pending,
      facts: issueFacts(item, totals, fields, people, sprints),
      children: nested,
    });
  }
  return nodes;
}

function breakDown(items, { grouped, fields, people, sprints }) {
  const presentIds = new Set(items.map((item) => item.id));
  const children = new Map();
  for (const item of items) {
    const parent = item.parentId != null && presentIds.has(item.parentId) ? item.parentId : null;
    const group = children.get(parent) || [];
    group.push(item);
    children.set(parent, group);
  }
  for (const group of children.values()) {
    group.sort((left, right) => left.number - right.number || left.id - right.id);
  }
  if (!grouped) {
    return issueNodes(children, null, "", 0, fields, new Set(), people, sprints, null);
  }
  const roots = children.get(null) || [];
  const byProject = new Map();
  for (const item of roots) {
    const group = byProject.get(item.projectId) || [];
    group.push(item);
    byProject.set(item.projectId, group);
  }
  const projects = [...byProject.values()].sort((left, right) => (
    left[0].projectKey < right[0].projectKey ? -1 : left[0].projectKey > right[0].projectKey ? 1 : 0
  ));
  return projects.map((group, index) => {
    const code = String(index + 1);
    const sample = group[0];
    const nodes = issueNodes(
      children,
      null,
      code,
      1,
      fields,
      new Set(),
      people,
      sprints,
      sample.projectId,
    );
    const covered = [];
    for (const root of group) {
      covered.push(root, ...descendantsOf(root.id, children));
    }
    return {
      id: `project-${sample.projectId}`,
      issueId: null,
      code,
      key: sample.projectKey,
      title: sample.projectName,
      kind: "project",
      depth: 0,
      pending: false,
      facts: projectFacts(covered, fields, sample.currency),
      children: nodes,
    };
  });
}

function flatten(nodes, rows = []) {
  for (const node of nodes) {
    rows.push(node);
    flatten(node.children, rows);
  }
  return rows;
}

function wbsView({
  library,
  remote,
  projectId = null,
  userId,
  filter,
  people = [],
  sprints = [],
  layout = "outline",
  show,
  explicit = false,
}) {
  const shownLayout = parseLayout(layout);
  const fields = chosenFields(show, explicit);
  const online = Array.isArray(remote);
  const grouped = projectId == null;
  const items = collect(library, online ? remote : null, projectId, userId, filter);
  const nodes = breakDown(items, { grouped, fields, people, sprints });
  return {
    layout: shownLayout,
    banner: online ? "" : NEEDS_CONNECTION,
    empty: nodes.length ? "" : (
      grouped
        ? "Nothing assigned to you matches this breakdown."
        : "Nothing in this project matches this breakdown."
    ),
    intro: grouped
      ? "Each project sits above its issue tree. A child whose parent is not listed starts a branch of its own."
      : "A child sits under its parent. A child whose parent is not listed starts a branch of its own.",
    nodes,
    rows: flatten(nodes),
    projects: enabledProjects(library).map((project) => ({ id: project.id, key: project.key })),
    fields: FIELDS.map(([key, label]) => ({ key, label, on: fields.includes(key) })),
  };
}

module.exports = {
  FIELDS,
  wbsView,
  parseLayout,
  chosenFields,
};
