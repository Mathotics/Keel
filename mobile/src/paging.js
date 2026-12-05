/** Walk a capped JSON collection until every row has been read. */

const PAGE_LIMIT = 200;

function withPage(path, limit, offset) {
  const join = path.includes("?") ? "&" : "?";
  return `${path}${join}limit=${limit}&offset=${offset}`;
}

function cardCount(board) {
  if (!board || !Array.isArray(board.columns)) {
    return 0;
  }
  return board.columns.reduce(
    (sum, column) => sum + (Array.isArray(column.issues) ? column.issues.length : 0),
    0,
  );
}

function mergeColumns(left, right) {
  const order = [];
  const byStatus = new Map();
  for (const column of [...(left || []), ...(right || [])]) {
    const key = column.status;
    if (!byStatus.has(key)) {
      byStatus.set(key, { ...column, issues: [] });
      order.push(key);
    }
    byStatus.get(key).issues.push(...(column.issues || []));
  }
  return order.map((key) => byStatus.get(key));
}

function mergeLanes(left, right) {
  const order = [];
  const byLane = new Map();
  for (const lane of [...(left || []), ...(right || [])]) {
    const key = lane.sprint_id == null ? "none" : String(lane.sprint_id);
    if (!byLane.has(key)) {
      byLane.set(key, { ...lane, columns: [] });
      order.push(key);
    }
    const target = byLane.get(key);
    target.columns = mergeColumns(target.columns, lane.columns);
  }
  return order.map((key) => byLane.get(key));
}

function mergeBoard(current, page) {
  if (!current) {
    return page;
  }
  if (!page) {
    return current;
  }
  return {
    ...page,
    columns: mergeColumns(current.columns, page.columns),
    lanes: mergeLanes(current.lanes, page.lanes),
  };
}

function nextList(state, chunk, total, limit) {
  if (!Number.isFinite(total)) {
    return { rows: Array.isArray(chunk) ? chunk : [], offset: 0, done: true };
  }
  const rows = state.rows.concat(Array.isArray(chunk) ? chunk : []);
  const offset = state.offset + limit;
  const size = Array.isArray(chunk) ? chunk.length : 0;
  const done = size === 0 || offset >= total || size < limit;
  return { rows, offset, done };
}

function nextBoard(state, page, total, limit) {
  if (!Number.isFinite(total)) {
    return { board: page, offset: 0, done: true };
  }
  const board = mergeBoard(state.board, page);
  const offset = state.offset + limit;
  const size = cardCount(page);
  const done = size === 0 || offset >= total || size < limit;
  return { board, offset, done };
}

module.exports = {
  PAGE_LIMIT,
  cardCount,
  mergeBoard,
  nextBoard,
  nextList,
  withPage,
};
