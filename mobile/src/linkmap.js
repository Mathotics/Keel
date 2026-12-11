const { matchesIssue } = require("./filters");
const { NEEDS_CONNECTION, enabledProjects } = require("./calendar");

const NODE_WIDTH = 168;
const NODE_HEIGHT = 72;
const GAP_X = 32;
const GAP_Y = 48;
const PAD = 24;
const SLOT = NODE_WIDTH + GAP_X;
const INTRO = "Each issue sits under its parent. A gray line is that parent link. An arrow runs from the issue that blocks to the one it blocks. A dashed line relates two issues. A link is drawn only when both issues are on this chart.";

function round1(value) {
  return Math.round(value * 10) / 10;
}

function rank(item) {
  return [item.projectKey, item.number, item.id];
}

function byRank(left, right) {
  const a = rank(left);
  const b = rank(right);
  if (a[0] !== b[0]) {
    return a[0] < b[0] ? -1 : 1;
  }
  return a[1] - b[1] || a[2] - b[2];
}

function shortTitle(title) {
  const text = String(title || "").split(/\s+/).filter(Boolean).join(" ");
  if (text.length <= 28) {
    return text;
  }
  return `${text.slice(0, 27).trimEnd()}…`;
}

function arrange(items, dependencies) {
  const byId = new Map(items.map((item) => [item.id, item]));
  const children = new Map();
  for (const item of items) {
    const parentHere = item.parentId != null && byId.has(item.parentId) && item.parentId !== item.id;
    const anchor = parentHere ? item.parentId : null;
    const bucket = children.get(anchor) || [];
    bucket.push(item);
    children.set(anchor, bucket);
  }
  for (const bucket of children.values()) {
    bucket.sort(byRank);
  }
  const width = new Map();
  const measure = (item, stack) => {
    if (stack.has(item.id)) {
      return 1;
    }
    stack.add(item.id);
    const kids = children.get(item.id) || [];
    const total = kids.reduce((sum, kid) => sum + measure(kid, stack), 0) || 1;
    stack.delete(item.id);
    width.set(item.id, total);
    return total;
  };
  for (const root of children.get(null) || []) {
    measure(root, new Set());
  }
  const columns = new Map();
  const seen = new Set();
  const place = (item, column, row) => {
    if (seen.has(item.id)) {
      return;
    }
    seen.add(item.id);
    const kids = (children.get(item.id) || []).filter((kid) => !seen.has(kid.id));
    const span = width.get(item.id) || 1;
    columns.set(item.id, [kids.length ? column + (span - 1) / 2 : column, row]);
    let cursor = column;
    for (const kid of kids) {
      place(kid, cursor, row + 1);
      cursor += width.get(kid.id) || 1;
    }
  };
  let cursor = 0;
  for (const root of children.get(null) || []) {
    place(root, cursor, 0);
    cursor += width.get(root.id) || 1;
  }
  for (const item of [...items].sort(byRank)) {
    if (columns.has(item.id)) {
      continue;
    }
    measure(item, new Set());
    place(item, cursor, 0);
    cursor += width.get(item.id) || 1;
  }
  const nodes = [...items].sort(byRank).filter((item) => columns.has(item.id)).map((item) => {
    const [column, row] = columns.get(item.id);
    return {
      id: item.id,
      key: item.key,
      title: item.title,
      shortTitle: shortTitle(item.title),
      type: item.type,
      x: round1(column * SLOT),
      y: round1(row * (NODE_HEIGHT + GAP_Y)),
    };
  });
  const placed = new Map(nodes.map((node) => [node.id, node]));
  const edges = [];
  for (const item of items) {
    if (item.parentId == null || !placed.has(item.parentId) || !placed.has(item.id)) {
      continue;
    }
    const parent = byId.get(item.parentId);
    edges.push(edge("parent", `${parent.key} contains ${item.key}`, placed.get(item.parentId), placed.get(item.id)));
  }
  for (const link of dependencies || []) {
    if (!placed.has(link.source_id) || !placed.has(link.target_id)) {
      continue;
    }
    const source = byId.get(link.source_id);
    const target = byId.get(link.target_id);
    const kind = link.kind === "blocks" ? "blocks" : "relates_to";
    const verb = kind === "blocks" ? "blocks" : "relates to";
    edges.push(edge(kind, `${source.key} ${verb} ${target.key}`, placed.get(link.source_id), placed.get(link.target_id)));
  }
  edges.sort((left, right) => kindOrder(left.kind) - kindOrder(right.kind) || (left.text < right.text ? -1 : left.text > right.text ? 1 : 0));
  const widthPx = nodes.length ? round1(Math.max(...nodes.map((node) => node.x)) + NODE_WIDTH + PAD) : 0;
  const heightPx = nodes.length ? round1(Math.max(...nodes.map((node) => node.y)) + NODE_HEIGHT + PAD) : 0;
  return { nodes, edges, width: widthPx, height: heightPx };
}

function edge(kind, text, source, target) {
  const [x1, y1, x2, y2] = anchors(source, target);
  return { kind, text, x1, y1, x2, y2 };
}

function anchors(source, target) {
  const sx = round1(source.x + NODE_WIDTH / 2);
  const tx = round1(target.x + NODE_WIDTH / 2);
  const sourceBottom = round1(source.y + NODE_HEIGHT);
  const targetBottom = round1(target.y + NODE_HEIGHT);
  if (sourceBottom <= target.y) {
    return [sx, sourceBottom, tx, target.y];
  }
  if (targetBottom <= source.y) {
    return [sx, source.y, tx, targetBottom];
  }
  if (source.x <= target.x) {
    return [round1(source.x + NODE_WIDTH), round1(source.y + NODE_HEIGHT / 2), target.x, round1(target.y + NODE_HEIGHT / 2)];
  }
  return [source.x, round1(source.y + NODE_HEIGHT / 2), round1(target.x + NODE_WIDTH), round1(target.y + NODE_HEIGHT / 2)];
}

function kindOrder(kind) {
  if (kind === "parent") {
    return 0;
  }
  if (kind === "blocks") {
    return 1;
  }
  return 2;
}

function present(raw, project) {
  return {
    id: raw.id,
    parentId: raw.parent_id == null ? null : raw.parent_id,
    projectKey: project.key || raw.projectKey || "",
    number: raw.number,
    key: raw.key || "",
    title: raw.title || "",
    type: raw.type || "story",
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
        enabled: true,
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
      rows.push(present(raw, project));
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
      rows.push(present(raw, project));
    }
  }
  return rows;
}

function linkMap({ library, remote, links, projectId = null, userId, filter }) {
  const online = Array.isArray(remote);
  const grouped = projectId == null;
  const items = collect(library, online ? remote : null, projectId, userId, filter);
  const chart = arrange(items, online ? links || [] : []);
  return {
    ...chart,
    nodeWidth: NODE_WIDTH,
    nodeHeight: NODE_HEIGHT,
    intro: INTRO,
    banner: online ? "" : `${NEEDS_CONNECTION} Dependency lines wait until the phone can reach the server.`,
    empty: chart.nodes.length ? "" : (grouped ? "Nothing assigned to you is on this chart." : "Nothing in this project is on this chart."),
    lonely: chart.nodes.length && !chart.edges.length ? "These issues do not join each other by a parent link or a dependency." : "",
    projects: enabledProjects(library).map((project) => ({ id: project.id, key: project.key })),
  };
}

module.exports = {
  NODE_WIDTH,
  NODE_HEIGHT,
  GAP_Y,
  linkMap,
  arrange,
};
