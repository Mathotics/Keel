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
const BREAKDOWNS = [
  ["parent", "Parent"],
  ["series", "Series"],
  ["sprint", "Sprint"],
  ["label", "Label"],
  ["assignee", "Assignee"],
];
const STATE_LABELS = { active: "Active", paused: "Paused", stopped: "Stopped" };
const TYPE_LABELS = { epic: "Epic", story: "Story", subtask: "Subtask" };
const PRIORITY_LABELS = Object.fromEntries(PRIORITIES);
const NONE = "none";
const DAY = 8 * 60;

function parseLayout(value) {
  return value === "chart" ? "chart" : "outline";
}

function parseBreakdown(value) {
  return BREAKDOWNS.some(([key]) => key === value) ? value : "parent";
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

function memberships(item, breakdown, people, sprints) {
  if (breakdown === "sprint") {
    if (item.sprintId == null) {
      return [[[1, "", ""], "Unscheduled"]];
    }
    const name = sprintName(sprints, item.sprintId);
    return [[[0, name.toLowerCase(), item.sprintId], name]];
  }
  if (breakdown === "assignee") {
    if (item.assigneeId == null) {
      return [[[1, "", ""], "Unassigned"]];
    }
    const name = personName(people, item.assigneeId);
    return [[[0, name.toLowerCase(), item.assigneeId], name]];
  }
  if (!item.labels.length) {
    return [[[1, "", ""], "Unlabeled"]];
  }
  return item.labels.map((name) => [[0, name.toLowerCase(), name], name]);
}

function leafNode(item, code, depth, fields, people, sprints) {
  return {
    id: `issue-${item.id}-${code}`,
    issueId: item.id,
    code,
    key: item.key,
    title: item.title,
    kind: item.type,
    depth,
    pending: item.pending,
    facts: issueFacts(item, rollup(item, []), fields, people, sprints),
    children: [],
  };
}

function groupNodes(items, breakdown, prefix, depth, fields, people, sprints) {
  const kind = { sprint: "Sprint", label: "Label", assignee: "Assignee" }[breakdown];
  const buckets = new Map();
  for (const item of items) {
    for (const [sortKey, name] of memberships(item, breakdown, people, sprints)) {
      const id = JSON.stringify(sortKey);
      const bucket = buckets.get(id) || { sortKey, name, items: [] };
      bucket.items.push(item);
      buckets.set(id, bucket);
    }
  }
  const ordered = [...buckets.values()].sort((left, right) => {
    const a = left.sortKey;
    const b = right.sortKey;
    if (a[0] !== b[0]) {
      return a[0] - b[0];
    }
    if (a[1] !== b[1]) {
      return String(a[1]).localeCompare(String(b[1]));
    }
    if (typeof a[2] === "number" && typeof b[2] === "number") {
      return a[2] - b[2];
    }
    return String(a[2]).localeCompare(String(b[2]));
  });
  return ordered.map((bucket, index) => {
    const code = prefix ? `${prefix}.${index + 1}` : String(index + 1);
    const members = bucket.items.slice().sort((left, right) => left.number - right.number || left.id - right.id);
    return {
      id: `group-${breakdown}-${items[0].projectId}-${code}`,
      issueId: null,
      code,
      key: bucket.name,
      title: "",
      kind: "group",
      depth,
      pending: false,
      facts: projectFacts(members, fields, members[0].currency).map((fact) => (
        fact.label === "Type" ? { label: "Type", value: kind } : fact
      )),
      children: members.map((item, place) => leafNode(
        item,
        `${code}.${place + 1}`,
        depth + 1,
        fields,
        people,
        sprints,
      )),
    };
  });
}

function groupedIssues(items, { breakdown, grouped, fields, people, sprints }) {
  if (!items.length) {
    return [];
  }
  if (!grouped) {
    return groupNodes(items, breakdown, "", 0, fields, people, sprints);
  }
  const byProject = new Map();
  for (const item of items) {
    const group = byProject.get(item.projectId) || [];
    group.push(item);
    byProject.set(item.projectId, group);
  }
  const projects = [...byProject.values()].sort((left, right) => (
    left[0].projectKey < right[0].projectKey ? -1 : left[0].projectKey > right[0].projectKey ? 1 : 0
  ));
  return projects.map((members, index) => {
    const code = String(index + 1);
    const sample = members[0];
    return {
      id: `project-${sample.projectId}`,
      issueId: null,
      code,
      key: sample.projectKey,
      title: sample.projectName,
      kind: "project",
      depth: 0,
      pending: false,
      facts: projectFacts(members, fields, sample.currency),
      children: groupNodes(members, breakdown, code, 1, fields, people, sprints),
    };
  });
}

function recipeFacts(node, fields, people) {
  const on = new Set(fields);
  const facts = [];
  if (on.has("type")) {
    facts.push(["Type", TYPE_LABELS[node.type] || node.type]);
  }
  if (on.has("status")) {
    facts.push(["Status", node.status]);
  }
  if (on.has("priority")) {
    facts.push(["Priority", PRIORITY_LABELS[node.priority] || node.priority || NONE]);
  }
  if (on.has("assignee")) {
    facts.push(["Assignee", personName(people, node.assigneeId)]);
  }
  if (on.has("sprint")) {
    facts.push(["Sprint", NONE]);
  }
  if (on.has("labels")) {
    facts.push(["Labels", node.labels.length ? node.labels.join(", ") : NONE]);
  }
  if (on.has("points")) {
    facts.push(["Story points", NONE]);
  }
  if (on.has("effort")) {
    facts.push(["Estimate", NONE], ["Remaining", NONE], ["Spent", NONE]);
  }
  if (on.has("cost")) {
    facts.push(["Planned", NONE], ["Earned", NONE], ["Actual", NONE]);
  }
  if (on.has("dates")) {
    facts.push(["Start", node.start || NONE], ["Due", node.due || NONE]);
  }
  if (on.has("progress")) {
    facts.push(["Progress", NONE]);
  }
  return facts.map(([label, value]) => ({ label, value }));
}

function seriesNodeMatches(node, filter) {
  const types = (filter && filter.types) || [];
  if (types.length && !types.includes(node.type)) {
    return false;
  }
  const priorities = (filter && filter.priorities) || [];
  if (priorities.length && !priorities.includes(node.priority)) {
    return false;
  }
  const labels = (filter && filter.labels) || [];
  if (labels.length) {
    const names = node.labels || [];
    const named = names.some((name) => labels.includes(name));
    const unlabeled = labels.includes("unlabeled") && !names.length;
    if (!named && !unlabeled) {
      return false;
    }
  }
  const assignees = (filter && filter.assignees) || [];
  if (assignees.length) {
    const token = node.assigneeId == null ? "unassigned" : String(node.assigneeId);
    if (!assignees.includes(token)) {
      return false;
    }
  }
  return true;
}

function collectSeries(library, remote, projectId, userId, filter) {
  const online = Array.isArray(remote);
  const source = [];
  if (online) {
    source.push(...remote);
  } else {
    for (const project of enabledProjects(library)) {
      if (projectId != null && project.id !== projectId) {
        continue;
      }
      for (const record of Object.values(project.series || {})) {
        source.push({
          ...(record.raw || {}),
          pending: Boolean(record.pending),
          projectKey: project.key,
          projectName: project.name,
          currency: project.currency,
        });
      }
    }
  }
  const recipes = [];
  for (const raw of source) {
    const items = (raw.items || []).map((item, index) => ({
      id: item.id,
      parentId: item.parent_item_id == null ? null : item.parent_item_id,
      position: Number.isInteger(item.position) ? item.position : index,
      title: item.title || "",
      type: item.type || "story",
      priority: item.priority || "p4",
      assigneeId: item.assignee_id == null ? null : item.assignee_id,
      labels: Array.isArray(item.labels) ? item.labels.slice() : [],
    }));
    const root = {
      type: raw.type || "story",
      priority: raw.priority || "p4",
      assigneeId: raw.assignee_id == null ? null : raw.assignee_id,
      labels: Array.isArray(raw.labels) ? raw.labels.slice() : [],
    };
    const nodes = [root, ...items];
    if (projectId == null && !nodes.some((node) => Number(node.assigneeId) === Number(userId))) {
      continue;
    }
    if (!nodes.some((node) => seriesNodeMatches(node, filter))) {
      continue;
    }
    recipes.push({
      id: raw.id,
      projectId: raw.project_id,
      projectKey: raw.projectKey || "",
      projectName: raw.projectName || raw.projectKey || "",
      title: raw.title || "",
      type: root.type,
      priority: root.priority,
      state: STATE_LABELS[raw.state] || raw.state || "Active",
      assigneeId: root.assigneeId,
      labels: root.labels,
      start: raw.starts_on || null,
      due: raw.ends_on || null,
      pending: Boolean(raw.pending),
      items,
    });
  }
  recipes.sort((left, right) => (
    left.projectKey.localeCompare(right.projectKey)
    || left.title.localeCompare(right.title)
    || left.id - right.id
  ));
  return recipes;
}

function recipeItemNodes(children, parentId, prefix, depth, fields, people) {
  const group = (children.get(parentId) || []).slice().sort(
    (left, right) => left.position - right.position || left.id - right.id,
  );
  return group.map((item, index) => {
    const code = `${prefix}.${index + 1}`;
    return {
      id: `series-item-${item.id}`,
      issueId: null,
      code,
      key: item.title,
      title: "",
      kind: item.type,
      depth,
      pending: false,
      facts: recipeFacts({
        type: item.type,
        priority: item.priority,
        assigneeId: item.assigneeId,
        labels: item.labels,
        status: NONE,
        start: null,
        due: null,
      }, fields, people),
      children: recipeItemNodes(children, item.id, code, depth + 1, fields, people),
    };
  });
}

function recipeNode(recipe, code, depth, fields, people) {
  const present = new Set(recipe.items.map((item) => item.id));
  const children = new Map();
  for (const item of recipe.items) {
    const parent = item.parentId != null && present.has(item.parentId) ? item.parentId : null;
    const group = children.get(parent) || [];
    group.push(item);
    children.set(parent, group);
  }
  return {
    id: `series-${recipe.id}`,
    issueId: null,
    code,
    key: recipe.title,
    title: "",
    kind: recipe.type,
    depth,
    pending: recipe.pending,
    facts: recipeFacts({
      type: recipe.type,
      priority: recipe.priority,
      assigneeId: recipe.assigneeId,
      labels: recipe.labels,
      status: recipe.state,
      start: recipe.start,
      due: recipe.due,
    }, fields, people),
    children: recipeItemNodes(children, null, code, depth + 1, fields, people),
  };
}

function seriesTree(recipes, { grouped, fields, people }) {
  if (!recipes.length) {
    return [];
  }
  if (!grouped) {
    return recipes.map((recipe, index) => recipeNode(recipe, String(index + 1), 0, fields, people));
  }
  const byProject = new Map();
  for (const recipe of recipes) {
    const group = byProject.get(recipe.projectId) || [];
    group.push(recipe);
    byProject.set(recipe.projectId, group);
  }
  const projects = [...byProject.values()].sort((left, right) => (
    left[0].projectKey < right[0].projectKey ? -1 : 1
  ));
  return projects.map((group, index) => {
    const code = String(index + 1);
    const sample = group[0];
    return {
      id: `project-${sample.projectId}`,
      issueId: null,
      code,
      key: sample.projectKey,
      title: sample.projectName,
      kind: "project",
      depth: 0,
      pending: false,
      facts: projectFacts([], fields, "USD").map((fact) => (
        fact.label === "Type" ? fact : { label: fact.label, value: NONE }
      )),
      children: group.map((recipe, place) => recipeNode(recipe, `${code}.${place + 1}`, 1, fields, people)),
    };
  });
}

function introFor(grouped, breakdown) {
  if (breakdown === "series") {
    return grouped
      ? "Each project sits above its schedules. A recipe stays whole, and each item sits under its parent item."
      : "Each schedule is a recipe. An item sits under its parent item.";
  }
  if (breakdown === "sprint") {
    const lead = grouped ? "Each project sits above its sprints. " : "";
    return `${lead}Issues are grouped by sprint. Unscheduled issues sit in their own group.`;
  }
  if (breakdown === "label") {
    const lead = grouped ? "Each project sits above its labels. " : "";
    return `${lead}Issues are grouped by label. An issue with several labels appears under each one. Unlabeled issues sit in their own group.`;
  }
  if (breakdown === "assignee") {
    const lead = grouped ? "Each project sits above its assignees. " : "";
    return `${lead}Issues are grouped by assignee. Unassigned issues sit in their own group.`;
  }
  return grouped
    ? "Each project sits above its issue tree. A child whose parent is not listed starts a branch of its own."
    : "A child sits under its parent. A child whose parent is not listed starts a branch of its own.";
}

function emptyFor(grouped, breakdown, nodes) {
  if (nodes.length) {
    return "";
  }
  if (breakdown === "series") {
    return grouped
      ? "No schedule assigned to you matches this breakdown."
      : "No schedule in this project matches this breakdown.";
  }
  return grouped
    ? "Nothing assigned to you matches this breakdown."
    : "Nothing in this project matches this breakdown.";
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
  breakdown = "parent",
  series = null,
  show,
  explicit = false,
}) {
  const shownLayout = parseLayout(layout);
  const shownBreakdown = parseBreakdown(breakdown);
  const fields = chosenFields(show, explicit);
  const online = Array.isArray(remote);
  const grouped = projectId == null;
  const nodes = shownBreakdown === "series"
    ? seriesTree(collectSeries(library, series, projectId, userId, filter), { grouped, fields, people })
    : shownBreakdown === "parent"
      ? breakDown(collect(library, online ? remote : null, projectId, userId, filter), {
        grouped, fields, people, sprints,
      })
      : groupedIssues(collect(library, online ? remote : null, projectId, userId, filter), {
        breakdown: shownBreakdown, grouped, fields, people, sprints,
      });
  return {
    layout: shownLayout,
    breakdown: shownBreakdown,
    modes: BREAKDOWNS.map(([key, label]) => ({ key, label, on: key === shownBreakdown })),
    banner: online ? "" : NEEDS_CONNECTION,
    empty: emptyFor(grouped, shownBreakdown, nodes),
    intro: introFor(grouped, shownBreakdown),
    nodes,
    rows: flatten(nodes),
    projects: enabledProjects(library).map((project) => ({ id: project.id, key: project.key })),
    fields: FIELDS.map(([key, label]) => ({ key, label, on: fields.includes(key) })),
  };
}

module.exports = {
  FIELDS,
  BREAKDOWNS,
  wbsView,
  parseLayout,
  parseBreakdown,
  chosenFields,
};
