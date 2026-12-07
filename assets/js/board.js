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
      destination.appendChild(card);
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
        home.querySelector("[data-keel-cards]").appendChild(card);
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
