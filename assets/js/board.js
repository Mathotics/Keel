// Marks cards draggable and PATCHes status on drop. The per-card Move form
// stays in the markup and is hidden only after this script has run, so a card
// can still change column when JavaScript does not load.
(() => {
  document.documentElement.setAttribute("data-keel-board", "on");

  const board = document.querySelector("[data-keel-board-root]");
  if (!board) {
    return;
  }

  const banner = board.querySelector("[data-keel-board-error]");

  const showError = (message) => {
    if (!banner) {
      return;
    }
    banner.hidden = false;
    banner.textContent = message;
  };

  const clearError = () => {
    if (!banner) {
      return;
    }
    banner.hidden = true;
    banner.textContent = "";
  };

  const recount = () => {
    for (const column of board.querySelectorAll("[data-status]")) {
      const badge = column.querySelector("[data-keel-count]");
      if (badge) {
        badge.textContent = String(column.querySelectorAll("[data-issue-id]").length);
      }
    }
  };

  const messageFrom = async (response) => {
    try {
      const body = await response.json();
      if (body && body.detail && body.detail.message) {
        return body.detail.message;
      }
    } catch (_error) {
      // The server sometimes answers with an empty or non-JSON body.
    }
    return "That move could not be saved.";
  };

  for (const card of board.querySelectorAll("[data-issue-id]")) {
    card.setAttribute("draggable", "true");
    let dragged = false;
    card.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("text/plain", card.dataset.issueId);
      event.dataTransfer.effectAllowed = "move";
      card.classList.add("is-dragging");
      dragged = true;
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("is-dragging");
      window.setTimeout(() => {
        dragged = false;
      }, 0);
    });
    for (const link of card.querySelectorAll(
      ".keel-card__link, .keel-card__parent-link",
    )) {
      link.addEventListener("click", (event) => {
        if (dragged) {
          event.preventDefault();
        }
      });
    }
  }

  const nest = (list) => {
    if (!list) {
      return;
    }
    const cards = [...list.querySelectorAll(":scope > [data-issue-id]")];
    const byId = new Map(cards.map((item) => [item.dataset.issueId, item]));
    const children = new Map();
    for (const item of cards) {
      const parent = item.dataset.parentId ? byId.get(item.dataset.parentId) : null;
      const sameSprint =
        parent && (parent.dataset.cardSprint || "") === (item.dataset.cardSprint || "");
      const anchor = sameSprint ? item.dataset.parentId : "";
      const bucket = children.get(anchor) || [];
      bucket.push(item);
      children.set(anchor, bucket);
    }
    const rank = (item) => [
      item.dataset.project || "",
      Number(item.dataset.number || 0),
      Number(item.dataset.issueId || 0),
    ];
    for (const bucket of children.values()) {
      bucket.sort((left, right) => {
        const a = rank(left);
        const b = rank(right);
        if (a[0] !== b[0]) {
          return a[0] < b[0] ? -1 : 1;
        }
        return a[1] - b[1] || a[2] - b[2];
      });
    }
    const seen = new Set();
    const place = (anchor, depth) => {
      for (const item of children.get(anchor) || []) {
        if (seen.has(item)) {
          continue;
        }
        seen.add(item);
        if (depth) {
          item.dataset.depth = String(depth);
        } else {
          delete item.dataset.depth;
        }
        list.appendChild(item);
        place(item.dataset.issueId, depth + 1);
      }
    };
    place("", 0);
    for (const item of cards) {
      if (seen.has(item)) {
        continue;
      }
      seen.add(item);
      delete item.dataset.depth;
      list.appendChild(item);
      place(item.dataset.issueId, 1);
    }
  };

  for (const column of board.querySelectorAll("[data-status]")) {
    column.addEventListener("dragover", (event) => {
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      column.classList.add("is-drop-target");
    });
    column.addEventListener("dragleave", () => {
      column.classList.remove("is-drop-target");
    });
    column.addEventListener("drop", async (event) => {
      event.preventDefault();
      column.classList.remove("is-drop-target");
      const issueId = event.dataTransfer.getData("text/plain");
      const card = board.querySelector(`[data-issue-id="${issueId}"]`);
      if (!card) {
        return;
      }
      const home = card.closest("[data-status]");
      if (home === column) {
        return;
      }
      const destination = column.querySelector("[data-keel-cards]");
      if (column.dataset.sprintId !== undefined) {
        card.dataset.cardSprint = column.dataset.sprintId;
      }
      destination.appendChild(card);
      const homeCards = home.querySelector("[data-keel-cards]");
      nest(destination);
      nest(homeCards);
      try {
        const payload = { status: column.dataset.status };
        if (column.dataset.sprintId !== undefined) {
          payload.sprint_id = column.dataset.sprintId
            ? Number(column.dataset.sprintId)
            : null;
        }
        const response = await fetch(`/api/v1/issues/${issueId}`, {
          method: "PATCH",
          headers: keelCsrfHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          throw new Error(await messageFrom(response));
        }
        recount();
        clearError();
      } catch (error) {
        const homeCards = home.querySelector("[data-keel-cards]");
        homeCards.appendChild(card);
        if (home.dataset.sprintId !== undefined) {
          card.dataset.cardSprint = home.dataset.sprintId;
        }
        nest(homeCards);
        nest(destination);
        showError(error.message);
      }
    });
  }

  const filters = board.querySelector("[data-keel-board-filters]");
  if (filters) {
    filters.addEventListener("toggle", () => {
      const collapsed = filters.open ? "" : "filters";
      const next = `${window.location.pathname}${window.location.search}`;
      fetch("/web/board-filters", {
        method: "POST",
        headers: keelCsrfHeaders({
          "Content-Type": "application/x-www-form-urlencoded",
        }),
        body: new URLSearchParams({ collapsed, next }),
        redirect: "manual",
      });
    });
  }

  const lanes = [...board.querySelectorAll("[data-keel-board-lane]")];
  if (!lanes.length) {
    return;
  }

  const saveLanes = () => {
    const collapsed = lanes
      .filter((lane) => !lane.open)
      .map((lane) => lane.dataset.keelBoardLane)
      .filter(Boolean)
      .join(".");
    const present = lanes
      .map((lane) => lane.dataset.keelBoardLane)
      .filter(Boolean)
      .join(".");
    const next = `${window.location.pathname}${window.location.search}`;
    fetch("/web/board-lanes", {
      method: "POST",
      headers: keelCsrfHeaders({
        "Content-Type": "application/x-www-form-urlencoded",
      }),
      body: new URLSearchParams({ collapsed, present, next }),
      redirect: "manual",
    });
  };

  for (const lane of lanes) {
    lane.addEventListener("toggle", saveLanes);
  }
})();
