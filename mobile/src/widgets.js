const { SECTIONS } = require("./inbox");

const SQL_TABLE = "sql_table";
const NO_WIDGETS = "No widgets yet.";
const NEEDS_CONNECTION = "This widget needs a connection.";
const QUERY_DENIED = "Run SQL queries is required to refresh this widget.";
const INBOX_TYPES = SECTIONS.map(([key]) => key);
const TITLES = Object.fromEntries(SECTIONS.map(([key, title]) => [key, title]));
const EXTRAS = {
  now: "due",
  due: "due",
  week: "due",
  month: "due",
  starting: null,
  assigned: null,
  blocked: null,
  sprint: "sprint",
  waiting: "occurrence",
  completed: "completed",
};
const TYPE_ORDER = { epic: 0, story: 1, subtask: 2 };
const PRIORITY_ORDER = { p1: 0, p2: 1, p3: 2, p4: 3, p5: 4 };
const STATUS_ORDER = {
  todo: 0,
  in_progress: 1,
  in_review: 2,
  blocked: 3,
  done: 4,
  cancelled: 5,
};
const SORT_COLUMNS = new Set([
  "key",
  "type",
  "priority",
  "title",
  "project",
  "start",
  "due",
  "sprint",
  "occurrence",
  "completed",
  "status",
]);

function widgetsKey(userId) {
  return `keel.widgets.${userId}`;
}

function foldStoreKey(userId) {
  return `keel.inbox.${userId}`;
}

function sqlCacheKey(userId) {
  return `keel.widget-sql.${userId}`;
}

function defaultWidgets() {
  return INBOX_TYPES.map((widgetType, index) => ({
    id: 0,
    widget_type: widgetType,
    title: TITLES[widgetType],
    sql: "",
    row_limit: null,
    refresh_seconds: 0,
    position: index,
    layout: { width: 2, height: 1 },
  }));
}

function cleanWidget(raw) {
  if (!raw || typeof raw !== "object") {
    return null;
  }
  const widgetType = String(raw.widget_type || "");
  if (widgetType !== SQL_TABLE && !INBOX_TYPES.includes(widgetType)) {
    return null;
  }
  const layout = raw.layout && typeof raw.layout === "object" ? raw.layout : {};
  return {
    id: Number(raw.id) || 0,
    widget_type: widgetType,
    title: String(raw.title || TITLES[widgetType] || "Widget"),
    sql: String(raw.sql || ""),
    row_limit: Number.isInteger(raw.row_limit) ? raw.row_limit : null,
    refresh_seconds: Number.isInteger(raw.refresh_seconds) ? raw.refresh_seconds : 0,
    position: Number.isInteger(raw.position) ? raw.position : 0,
    layout: {
      width: layout.width === 2 ? 2 : 1,
      height: layout.height === 2 ? 2 : 1,
    },
  };
}

function parseWidgets(raw) {
  if (!raw) {
    return null;
  }
  try {
    const loaded = JSON.parse(raw);
    if (!Array.isArray(loaded)) {
      return null;
    }
    return loaded.map(cleanWidget).filter(Boolean);
  } catch {
    return null;
  }
}

function parseFolded(raw) {
  if (!raw) {
    return [];
  }
  try {
    const loaded = JSON.parse(raw);
    if (!Array.isArray(loaded)) {
      return [];
    }
    return loaded.map((item) => String(item)).filter(Boolean);
  } catch {
    return [];
  }
}

function parseSqlCache(raw) {
  if (!raw) {
    return {};
  }
  try {
    const loaded = JSON.parse(raw);
    return loaded && typeof loaded === "object" && !Array.isArray(loaded) ? loaded : {};
  } catch {
    return {};
  }
}

function foldId(widget) {
  if (!widget) {
    return "";
  }
  return widget.widget_type === SQL_TABLE ? `w${widget.id}` : widget.widget_type;
}

function missingInbox(widgets) {
  const have = new Set(
    (widgets || [])
      .filter((widget) => widget.widget_type !== SQL_TABLE)
      .map((widget) => widget.widget_type),
  );
  return SECTIONS.filter(([key]) => !have.has(key)).map(([key, title]) => ({
    key,
    title,
  }));
}

function sortColumns(extra) {
  const columns = [
    ["key", "Key"],
    ["type", "Type"],
    ["priority", "Priority"],
    ["title", "Title"],
    ["project", "Project"],
    ["start", "Start"],
  ];
  if (extra === "due") {
    columns.push(["due", "Due"]);
  }
  if (extra === "sprint") {
    columns.push(["sprint", "Sprint"]);
  }
  if (extra === "occurrence") {
    columns.push(["occurrence", "Occurrence"]);
  }
  if (extra === "completed") {
    columns.push(["completed", "Completed"]);
  }
  columns.push(["status", "Status"]);
  return columns;
}

function nextSort(current, column) {
  if (current && current.column === column && current.direction === "asc") {
    return { column, direction: "desc" };
  }
  return { column, direction: "asc" };
}

function issueNumber(row) {
  if (Number.isInteger(row.number)) {
    return row.number;
  }
  const matched = /-(\d+)$/.exec(row.key || "");
  return matched ? Number(matched[1]) : 0;
}

function whenKey(value) {
  return value ? [0, String(value)] : [1, ""];
}

function comparePair(left, right) {
  if (left[0] !== right[0]) {
    return left[0] < right[0] ? -1 : 1;
  }
  if (left[1] === right[1]) {
    return 0;
  }
  return left[1] < right[1] ? -1 : 1;
}

function sortValue(row, column) {
  if (column === "key") {
    return [row.projectKey || "", issueNumber(row)];
  }
  if (column === "type") {
    return [TYPE_ORDER[row.type] ?? 99, ""];
  }
  if (column === "priority") {
    return [PRIORITY_ORDER[row.priority] ?? 99, ""];
  }
  if (column === "title") {
    return [0, String(row.title || "").toLowerCase()];
  }
  if (column === "project") {
    return [0, row.projectKey || ""];
  }
  if (column === "start") {
    return whenKey(row.startOn);
  }
  if (column === "due") {
    return whenKey(row.dueOn);
  }
  if (column === "sprint") {
    return [0, String(row.sprintName || "").toLowerCase()];
  }
  if (column === "occurrence") {
    return whenKey(row.occurrenceOn);
  }
  if (column === "completed") {
    return whenKey(row.completedOn);
  }
  return [STATUS_ORDER[row.status] ?? 99, ""];
}

function sortInboxRows(rows, sort) {
  const list = Array.isArray(rows) ? rows.slice() : [];
  if (!sort || !SORT_COLUMNS.has(sort.column)) {
    return list;
  }
  const reverse = sort.direction === "desc" ? -1 : 1;
  return list.sort((left, right) => reverse * comparePair(sortValue(left, sort.column), sortValue(right, sort.column)));
}

function sortSqlRows(rows, sort) {
  const list = Array.isArray(rows) ? rows.slice() : [];
  if (!sort || !Number.isInteger(sort.column)) {
    return list;
  }
  const reverse = sort.direction === "desc" ? -1 : 1;
  return list.sort((left, right) => {
    const a = left[sort.column] == null ? "" : String(left[sort.column]);
    const b = right[sort.column] == null ? "" : String(right[sort.column]);
    return reverse * a.localeCompare(b, undefined, { numeric: true });
  });
}

function movedIds(widgets, id, direction) {
  const ids = (widgets || []).map((widget) => widget.id);
  const index = ids.indexOf(id);
  const neighbour = direction === "up" ? index - 1 : direction === "down" ? index + 1 : -1;
  if (index < 0 || neighbour < 0 || neighbour >= ids.length) {
    return ids;
  }
  const next = ids.slice();
  const held = next[index];
  next[index] = next[neighbour];
  next[neighbour] = held;
  return next;
}

function resizedLayout(layout, field) {
  const current = layout && typeof layout === "object" ? layout : { width: 1, height: 1 };
  const width = current.width === 2 ? 2 : 1;
  const height = current.height === 2 ? 2 : 1;
  if (field === "width") {
    return { width: width === 1 ? 2 : 1, height };
  }
  if (field === "height") {
    return { width, height: height === 1 ? 2 : 1 };
  }
  return { width, height };
}

function limitedRows(result, rowLimit) {
  const rows = result && Array.isArray(result.rows) ? result.rows : [];
  if (rowLimit == null) {
    return rows;
  }
  return rows.slice(0, rowLimit);
}

function homeCards({ widgets, inbox, folded, sorts, sqlResults, online }) {
  const saved = Array.isArray(widgets) ? widgets : defaultWidgets();
  const closed = new Set(folded || []);
  const byKey = new Map(((inbox && inbox.sections) || []).map((section) => [section.key, section]));
  return saved.map((widget) => {
    const id = foldId(widget);
    const collapsed = closed.has(id);
    if (widget.widget_type === SQL_TABLE) {
      const cached = (sqlResults && sqlResults[widget.id]) || null;
      const rows = sortSqlRows(limitedRows(cached, widget.row_limit), sorts && sorts[id]);
      let error = "";
      if (!cached && !online) {
        error = NEEDS_CONNECTION;
      } else if (cached && cached.error) {
        error = cached.error;
      }
      return {
        widget,
        inbox: false,
        foldKey: id,
        collapsed,
        count: rows.length,
        extra: null,
        columns: cached && Array.isArray(cached.columns) ? cached.columns : [],
        rows,
        error,
        needsConnection: !online,
        omitted: Boolean(cached && cached.omitted),
        truncated: Boolean(cached && (cached.truncated || (widget.row_limit && cached.rows && cached.rows.length > widget.row_limit))),
        sorts: sortColumns(null),
        sort: (sorts && sorts[id]) || null,
      };
    }
    const section = byKey.get(widget.widget_type) || { rows: [], needsConnection: false };
    const rows = sortInboxRows(section.rows, sorts && sorts[id]);
    return {
      widget,
      inbox: true,
      foldKey: id,
      collapsed,
      count: rows.length,
      extra: EXTRAS[widget.widget_type],
      columns: sortColumns(EXTRAS[widget.widget_type]),
      rows,
      error: "",
      needsConnection: Boolean(section.needsConnection),
      omitted: false,
      truncated: false,
      sorts: sortColumns(EXTRAS[widget.widget_type]),
      sort: (sorts && sorts[id]) || null,
    };
  });
}

module.exports = {
  EXTRAS,
  INBOX_TYPES,
  NEEDS_CONNECTION,
  NO_WIDGETS,
  QUERY_DENIED,
  SQL_TABLE,
  TITLES,
  defaultWidgets,
  foldId,
  foldStoreKey,
  homeCards,
  missingInbox,
  movedIds,
  nextSort,
  parseFolded,
  parseSqlCache,
  parseWidgets,
  resizedLayout,
  sortColumns,
  sortInboxRows,
  sortSqlRows,
  sqlCacheKey,
  widgetsKey,
};
