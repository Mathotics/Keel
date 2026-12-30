const { activeSprint, workSection } = require("./work");
const { issuePage } = require("./issue");
const { forcedOffline, setReachable } = require("./reach");
const { PAGE_LIMIT, nextBoard, nextList, withPage } = require("./paging");

const FAILED = "Could not connect.";
const LOCKED = "Offline is locked.";

function refuseLocked() {
  if (!forcedOffline()) {
    return;
  }
  const error = new Error(LOCKED);
  error.status = 0;
  error.locked = true;
  throw error;
}

function detailMessage(body, fallback) {
  const detail = body && body.detail;
  if (typeof detail === "string" && detail) {
    return detail;
  }
  if (detail && typeof detail.message === "string" && detail.message) {
    return detail.message;
  }
  return fallback;
}

async function readBody(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function request(url, options) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    setReachable(true);
    return response;
  } catch (error) {
    setReachable(false);
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

async function postPublic(origin, path, payload) {
  let response;
  try {
    response = await request(`${origin}${path}`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
  } catch {
    const error = new Error(FAILED);
    error.status = 0;
    throw error;
  }
  const body = await readBody(response);
  if (!response.ok) {
    const error = new Error(detailMessage(body, FAILED));
    error.status = response.status;
    throw error;
  }
  return body;
}

async function requestPasswordReset(origin, username) {
  return postPublic(origin, "/api/v1/password-resets", { username });
}

async function requestUsername(origin, email) {
  return postPublic(origin, "/api/v1/username-lookups", { email });
}

async function login(origin, username, password, label) {
  let response;
  try {
    response = await request(`${origin}/api/v1/login`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ username, password, label }),
    });
  } catch {
    const error = new Error(FAILED);
    error.status = 0;
    throw error;
  }
  const body = await readBody(response);
  if (!response.ok) {
    const error = new Error(detailMessage(body, FAILED));
    error.status = response.status;
    throw error;
  }
  return body;
}

async function renameLabel(origin, token, tokenId, label) {
  return send(origin, token, "PATCH", `/api/v1/profile/tokens/${tokenId}`, {
    label,
  });
}

async function revokeToken(origin, token, tokenId) {
  return send(origin, token, "DELETE", `/api/v1/profile/tokens/${tokenId}`);
}

async function readResponse(origin, token, path) {
  refuseLocked();
  let response;
  try {
    response = await request(`${origin}${path}`, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`,
      },
    });
  } catch {
    const error = new Error(FAILED);
    error.status = 0;
    throw error;
  }
  const body = await readBody(response);
  if (response.status === 401) {
    const error = new Error("Sign in.");
    error.status = 401;
    throw error;
  }
  if (!response.ok) {
    const error = new Error(detailMessage(body, FAILED));
    error.status = response.status;
    throw error;
  }
  return { body, total: Number(response.headers.get("X-Total-Count")) };
}

async function read(origin, token, path) {
  const result = await readResponse(origin, token, path);
  return result.body;
}

async function readAll(origin, token, path) {
  let state = { rows: [], offset: 0, done: false };
  while (!state.done) {
    const result = await readResponse(origin, token, withPage(path, PAGE_LIMIT, state.offset));
    state = nextList(state, result.body, result.total, PAGE_LIMIT);
  }
  return state.rows;
}

async function readBoard(origin, token, path) {
  let state = { board: null, offset: 0, done: false };
  while (!state.done) {
    const result = await readResponse(origin, token, withPage(path, PAGE_LIMIT, state.offset));
    state = nextBoard(state, result.body, result.total, PAGE_LIMIT);
  }
  return state.board;
}

async function loadWork(origin, token) {
  const projects = await read(origin, token, "/api/v1/projects");
  return Promise.all(
    projects.map(async (project) => {
      const sprints = await readAll(
        origin,
        token,
        `/api/v1/projects/${project.id}/sprints?state=active`,
      );
      const sprint = activeSprint(sprints);
      const detail = sprint
        ? await read(origin, token, `/api/v1/sprints/${sprint.id}`)
        : null;
      return workSection(project, sprints, detail);
    }),
  );
}

async function loadSnapshots(origin, token) {
  const projects = await read(origin, token, "/api/v1/projects");
  return Promise.all(
    projects.map(async (project) => {
      const sprints = await readAll(
        origin,
        token,
        `/api/v1/projects/${project.id}/sprints?state=active`,
      );
      const sprint = activeSprint(sprints);
      const detail = sprint
        ? await read(origin, token, `/api/v1/sprints/${sprint.id}`)
        : null;
      const active =
        sprint && detail && detail.id === sprint.id && detail.state === "active"
          ? sprint
          : null;
      return {
        project: {
          id: project.id,
          key: project.key,
          name: project.name,
          currency: project.currency || "USD",
        },
        sprint: active ? { id: active.id, name: active.name, state: active.state } : null,
        issues: active ? detail.issues || [] : [],
      };
    }),
  );
}

async function loadCatalog(origin, token) {
  const [people, labels] = await Promise.all([
    readAll(origin, token, "/api/v1/users"),
    read(origin, token, "/api/v1/labels"),
  ]);
  return { people, labels };
}

async function loadProfile(origin, token) {
  return read(origin, token, "/api/v1/profile");
}

async function loadWidgets(origin, token) {
  return read(origin, token, "/api/v1/widgets");
}

async function canRunQuery(origin, token) {
  try {
    await read(origin, token, "/api/v1/query/schema");
    return true;
  } catch (error) {
    if (error.status === 401) {
      throw error;
    }
    return false;
  }
}

async function runQuery(origin, token, sql) {
  return send(origin, token, "POST", "/api/v1/query", { sql });
}

async function loadBoards(origin, token, projects) {
  return Promise.all(
    (projects || []).map(async (project) => {
      const board = await readBoard(origin, token, `/api/v1/projects/${project.id}/board`);
      return { ...board, projectKey: project.key };
    }),
  );
}

async function loadProjectSprints(origin, token, project) {
  const sprints = await readAll(origin, token, `/api/v1/projects/${project.id}/sprints`);
  return sprints || [];
}

async function loadBacklog(origin, token, project) {
  const [issues, sprints] = await Promise.all([
    readAll(origin, token, `/api/v1/projects/${project.id}/backlog`),
    readAll(origin, token, `/api/v1/projects/${project.id}/sprints`),
  ]);
  return {
    issues: (issues || []).map((issue) => ({ ...issue, projectKey: project.key })),
    sprints: sprints || [],
  };
}

async function loadCalendarIssues(origin, token, projects, userId, projectId) {
  if (projectId != null) {
    const project = (projects || []).find((item) => item.id === projectId);
    if (!project) {
      return [];
    }
    const issues = await readAll(origin, token, `/api/v1/projects/${project.id}/issues`);
    return (issues || []).map((issue) => ({ ...issue, projectKey: project.key }));
  }
  return loadInboxIssues(origin, token, projects, userId);
}

async function loadInboxIssues(origin, token, projects, userId) {
  const lists = await Promise.all(
    (projects || []).map(async (project) => {
      const issues = await readAll(
        origin,
        token,
        `/api/v1/projects/${project.id}/issues?assignee_id=${userId}`,
      );
      return (issues || []).map((issue) => ({ ...issue, projectKey: project.key }));
    }),
  );
  return lists.flat();
}

async function loadGanttLinks(origin, token, issues) {
  const ids = [
    ...new Set(
      (issues || []).map((issue) => Number(issue.id)).filter((id) => id > 0),
    ),
  ];
  if (ids.length < 2) {
    return [];
  }
  const query = ids.map((id) => `issue_id=${encodeURIComponent(String(id))}`).join("&");
  const rows = await read(origin, token, `/api/v1/dependencies?${query}`);
  return Array.isArray(rows) ? rows : [];
}

async function loadCompletedAt(origin, token, issues) {
  const projectIds = [
    ...new Set(
      (issues || [])
        .filter((issue) => issue.status === "done" && issue.project_id != null)
        .map((issue) => issue.project_id),
    ),
  ];
  const times = {};
  await Promise.all(
    projectIds.map(async (projectId) => {
      const rows = await readAll(
        origin,
        token,
        `/api/v1/projects/${projectId}/completion-times`,
      );
      for (const row of rows || []) {
        times[row.issue_id] = row.completed_at;
      }
    }),
  );
  return times;
}

async function loadIssueDetail(origin, token, issueId) {
  const [issue, children, dependencies, users, comments] = await Promise.all([
    read(origin, token, `/api/v1/issues/${issueId}`),
    read(origin, token, `/api/v1/issues/${issueId}/children`),
    read(origin, token, `/api/v1/issues/${issueId}/dependencies`),
    readAll(origin, token, "/api/v1/users"),
    readAll(origin, token, `/api/v1/issues/${issueId}/comments`),
  ]);
  const parent = issue.parent_id
    ? await read(origin, token, `/api/v1/issues/${issue.parent_id}`)
    : null;
  let history = [];
  let historyAvailable = true;
  try {
    history = await readAll(origin, token, `/api/v1/issues/${issueId}/history`);
  } catch (error) {
    if (error.status !== 404) {
      throw error;
    }
    historyAvailable = false;
  }
  const sprint = issue.sprint_id
    ? await read(origin, token, `/api/v1/sprints/${issue.sprint_id}`)
    : null;
  let currency = "USD";
  try {
    const project = await read(origin, token, `/api/v1/projects/${issue.project_id}`);
    currency = (project && project.currency) || "USD";
  } catch (error) {
    if (error.status === 401) {
      throw error;
    }
  }
  return {
    issue,
    page: issuePage({
      issue,
      users,
      parent,
      children,
      dependencies,
      history,
      historyAvailable,
      sprint,
      comments,
      currency,
    }),
  };
}

async function loadIssue(origin, token, issueId) {
  const detail = await loadIssueDetail(origin, token, issueId);
  return detail.page;
}

async function send(origin, token, method, path, payload) {
  refuseLocked();
  let response;
  try {
    response = await request(`${origin}${path}`, {
      method,
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`,
        ...(payload ? { "Content-Type": "application/json" } : {}),
      },
      body: payload ? JSON.stringify(payload) : undefined,
    });
  } catch {
    const error = new Error(FAILED);
    error.status = 0;
    throw error;
  }
  const body = await readBody(response);
  if (response.status === 401) {
    const error = new Error("Sign in.");
    error.status = 401;
    error.body = body;
    throw error;
  }
  if (!response.ok && response.status !== 204) {
    const error = new Error(detailMessage(body, FAILED));
    error.status = response.status;
    error.body = body;
    throw error;
  }
  if (response.status === 204) {
    return null;
  }
  return body;
}

module.exports = {
  loadBacklog,
  loadBoards,
  loadCalendarIssues,
  loadCatalog,
  loadCompletedAt,
  loadGanttLinks,
  loadInboxIssues,
  loadIssue,
  loadIssueDetail,
  loadProfile,
  loadWidgets,
  canRunQuery,
  runQuery,
  loadProjectSprints,
  loadSnapshots,
  loadWork,
  login,
  read,
  readAll,
  requestPasswordReset,
  requestUsername,
  renameLabel,
  revokeToken,
  send,
};
