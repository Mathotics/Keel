// Home widgets: refresh through the existing query call, sort a table, drag to
// reorder, and auto-refresh. Up and Down stay in the markup and hide after this
// script has run. Other forms stay when this script does not run.
(() => {
  const root = document.querySelector("[data-keel-widgets]");
  if (!(root instanceof HTMLElement)) {
    return;
  }
  document.documentElement.setAttribute("data-keel-widgets", "on");

  const dialog = root.querySelector("[data-keel-widget-dialog]");
  const opener = root.querySelector("[data-keel-widget-open]");
  if (dialog instanceof HTMLDialogElement && typeof dialog.showModal === "function") {
    if (!dialog.open) {
      dialog.showModal();
    }
    if (opener instanceof HTMLAnchorElement) {
      opener.addEventListener("click", (event) => {
        if (dialog.open) {
          return;
        }
        event.preventDefault();
        dialog.showModal();
      });
    }
  }

  const csrfHeaders = () => {
    const headers = { Accept: "application/json", "Content-Type": "application/json" };
    if (typeof keelCsrfHeaders === "function") {
      return keelCsrfHeaders(headers);
    }
    return headers;
  };

  const chartColors = ["#0068b0", "#0f7a73", "#b86a00", "#8b3a62", "#3d6b2f", "#5b4b8a", "#a33b32", "#2f5f8a"];

  const chartNumber = (value) => {
    if (value == null || value === "") {
      return 0;
    }
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  };

  const chartSeries = (kind, columns, rows) => {
    if (!columns.length) {
      return { error: "The chart needs a numeric column after the label." };
    }
    const labels = rows.map((row) => (row[0] == null ? "" : String(row[0])));
    const series = [];
    columns.slice(1).forEach((name, offset) => {
      const index = offset + 1;
      const values = [];
      for (const row of rows) {
        const parsed = chartNumber(row[index]);
        if (parsed == null) {
          values.length = 0;
          break;
        }
        values.push(parsed);
      }
      if (values.length === rows.length) {
        series.push({ name, values });
      }
    });
    if (rows.length && !series.length) {
      return { error: "The chart needs a numeric column after the label." };
    }
    if (kind === "sql_pie" && series.length) {
      const values = series[0].values;
      if (values.some((value) => value < 0) || values.reduce((sum, value) => sum + value, 0) <= 0) {
        return { error: "A pie chart needs positive values." };
      }
      return { labels, series: [series[0]] };
    }
    return { labels, series };
  };

  const escapeChart = (value) =>
    String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");

  const renderChart = (body, kind, columns, rows, title) => {
    if (!rows.length) {
      body.innerHTML = '<p class="keel-note">No rows.</p>';
      return;
    }
    const chart = chartSeries(kind, columns, rows);
    if (chart.error) {
      body.innerHTML = "";
      const alert = document.createElement("p");
      alert.className = "keel-error";
      alert.setAttribute("role", "alert");
      alert.textContent = chart.error;
      body.appendChild(alert);
      return;
    }
    const width = 480;
    const height = 240;
    let drawing = "";
    if (kind === "sql_pie") {
      const values = chart.series[0].values;
      const total = values.reduce((sum, value) => sum + value, 0);
      let angle = -Math.PI / 2;
      values.forEach((value, index) => {
        const sweep = (value / total) * Math.PI * 2;
        const color = chartColors[index % chartColors.length];
        if (sweep >= Math.PI * 2 - 1e-9) {
          drawing += `<circle cx="120" cy="120" r="88" fill="${color}"/>`;
        } else {
          const x1 = 120 + 88 * Math.cos(angle);
          const y1 = 120 + 88 * Math.sin(angle);
          const x2 = 120 + 88 * Math.cos(angle + sweep);
          const y2 = 120 + 88 * Math.sin(angle + sweep);
          const large = sweep > Math.PI ? 1 : 0;
          drawing += `<path d="M 120 120 L ${x1} ${y1} A 88 88 0 ${large} 1 ${x2} ${y2} Z" fill="${color}"/>`;
        }
        angle += sweep;
      });
    } else {
      const left = 36;
      const top = 16;
      const right = 464;
      const bottom = 200;
      const peak = Math.max(1, ...chart.series.flatMap((series) => series.values));
      drawing += `<line x1="${left}" y1="${bottom}" x2="${right}" y2="${bottom}" stroke="#8aa0ad"/>`;
      drawing += `<text x="4" y="${top + 8}" class="keel-chart__tick">${peak}</text>`;
      if (kind === "sql_bar") {
        const groupW = (right - left) / Math.max(chart.labels.length, 1);
        const barW = Math.max(groupW / (chart.series.length + 1), 4);
        chart.labels.forEach((label, group) => {
          chart.series.forEach((series, index) => {
            const value = series.values[group];
            const barH = (value / peak) * (bottom - top);
            const x = left + group * groupW + (index + 0.5) * barW;
            drawing += `<rect x="${x}" y="${bottom - barH}" width="${barW}" height="${barH}" fill="${chartColors[index % chartColors.length]}"/>`;
          });
          drawing += `<text x="${left + group * groupW + groupW / 2}" y="220" text-anchor="middle" class="keel-chart__tick">${escapeChart(label.length > 10 ? label.slice(0, 9) + "…" : label)}</text>`;
        });
      } else {
        const count = Math.max(chart.labels.length - 1, 1);
        chart.series.forEach((series, index) => {
          const color = chartColors[index % chartColors.length];
          const points = series.values.map((value, offset) => {
            const x = left + (chart.labels.length > 1 ? ((right - left) * offset) / count : (right - left) / 2);
            const y = bottom - (value / peak) * (bottom - top);
            drawing += `<circle cx="${x}" cy="${y}" r="3" fill="${color}"/>`;
            return `${x},${y}`;
          });
          drawing += `<polyline fill="none" stroke="${color}" stroke-width="2" points="${points.join(" ")}"/>`;
        });
        chart.labels.forEach((label, offset) => {
          const x = left + (chart.labels.length > 1 ? ((right - left) * offset) / count : (right - left) / 2);
          drawing += `<text x="${x}" y="220" text-anchor="middle" class="keel-chart__tick">${escapeChart(label.length > 10 ? label.slice(0, 9) + "…" : label)}</text>`;
        });
      }
    }
    const legendItems =
      kind === "sql_pie"
        ? chart.labels.map((label, index) => ({
            color: chartColors[index % chartColors.length],
            text: `${label}: ${chart.series[0].values[index]}`,
          }))
        : chart.series.map((series, index) => ({
            color: chartColors[index % chartColors.length],
            text: series.name,
          }));
    const legend = legendItems
      .map(
        (item) =>
          `<li><span class="keel-chart__swatch" style="background:${item.color}"></span>${escapeChart(item.text)}</li>`,
      )
      .join("");
    body.innerHTML =
      `<svg class="keel-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeChart(title)}">${drawing}</svg>` +
      `<ul class="keel-chart__legend">${legend}</ul>`;
  };

  const renderTable = (body, columns, rows) => {
    if (!columns.length) {
      body.innerHTML = '<p class="keel-note">No rows.</p>';
      return;
    }
    const table = document.createElement("table");
    table.className = "keel-table";
    table.setAttribute("data-keel-widget-table", "");
    const head = document.createElement("thead");
    const headRow = document.createElement("tr");
    columns.forEach((column, index) => {
      const th = document.createElement("th");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "keel-table__sort";
      button.dataset.keelSort = String(index);
      button.textContent = column;
      th.appendChild(button);
      headRow.appendChild(th);
    });
    head.appendChild(headRow);
    table.appendChild(head);
    const tbody = document.createElement("tbody");
    if (!rows.length) {
      const empty = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = columns.length;
      cell.textContent = "No rows.";
      empty.appendChild(cell);
      tbody.appendChild(empty);
    } else {
      rows.forEach((row) => {
        const tr = document.createElement("tr");
        row.forEach((value) => {
          const td = document.createElement("td");
          td.textContent = value == null ? "" : String(value);
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
    }
    table.appendChild(tbody);
    const wrap = document.createElement("div");
    wrap.className = "keel-table-scroll";
    wrap.appendChild(table);
    body.replaceChildren(wrap);
  };

  const setCount = (card, count) => {
    const badge = card.querySelector(".keel-inbox__count");
    if (badge instanceof HTMLElement) {
      badge.textContent = String(count);
    }
  };

  const refreshWidget = async (card) => {
    const id = card.getAttribute("data-keel-widget");
    const body = card.querySelector("[data-keel-widget-body]");
    if (!id || !(body instanceof HTMLElement)) {
      return;
    }
    body.innerHTML = '<p class="keel-note">Loading…</p>';
    try {
      const widgetResponse = await fetch("/api/v1/widgets/" + id, {
        headers: csrfHeaders(),
      });
      if (!widgetResponse.ok) {
        throw new Error("The widget could not be loaded.");
      }
      const widget = await widgetResponse.json();
      const queryResponse = await fetch("/api/v1/query", {
        method: "POST",
        headers: csrfHeaders(),
        body: JSON.stringify({ sql: widget.sql }),
      });
      const payload = await queryResponse.json();
      if (!queryResponse.ok) {
        const message =
          payload && payload.detail && payload.detail.message
            ? payload.detail.message
            : "The query failed.";
        body.innerHTML = "";
        const alert = document.createElement("p");
        alert.className = "keel-error";
        alert.setAttribute("role", "alert");
        alert.textContent = message;
        body.appendChild(alert);
        setCount(card, 0);
        return;
      }
      const limit = Number(card.getAttribute("data-keel-row-limit") || widget.row_limit || 0);
      const rows = limit > 0 ? payload.rows.slice(0, limit) : payload.rows;
      const chart = card.getAttribute("data-keel-chart");
      if (chart) {
        renderChart(body, chart, payload.columns || [], rows || [], widget.title || "Chart");
      } else {
        renderTable(body, payload.columns || [], rows || []);
      }
      setCount(card, (rows || []).length);
    } catch (error) {
      body.innerHTML = "";
      const alert = document.createElement("p");
      alert.className = "keel-error";
      alert.setAttribute("role", "alert");
      alert.textContent = error instanceof Error ? error.message : "The query failed.";
      body.appendChild(alert);
      setCount(card, 0);
    }
  };

  root.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const refresh = target.closest("[data-keel-widget-refresh]");
    if (refresh instanceof HTMLElement) {
      const card = refresh.closest("[data-keel-widget]");
      if (card instanceof HTMLElement) {
        event.preventDefault();
        refreshWidget(card);
      }
      return;
    }
    const sort = target.closest("[data-keel-sort]");
    if (!(sort instanceof HTMLElement)) {
      return;
    }
    const table = sort.closest("[data-keel-widget-table]");
    if (!(table instanceof HTMLTableElement)) {
      return;
    }
    const index = Number(sort.getAttribute("data-keel-sort"));
    const tbody = table.tBodies[0];
    if (!tbody) {
      return;
    }
    const rows = Array.from(tbody.rows);
    const descending = sort.getAttribute("data-keel-sort-dir") === "asc";
    rows.sort((left, right) => {
      const a = left.cells[index] ? left.cells[index].textContent || "" : "";
      const b = right.cells[index] ? right.cells[index].textContent || "" : "";
      return descending ? b.localeCompare(a, undefined, { numeric: true }) : a.localeCompare(b, undefined, { numeric: true });
    });
    sort.setAttribute("data-keel-sort-dir", descending ? "desc" : "asc");
    const header = sort.closest("th");
    if (header instanceof HTMLElement) {
      table.querySelectorAll("th[aria-sort]").forEach((cell) => {
        cell.removeAttribute("aria-sort");
      });
      header.setAttribute("aria-sort", descending ? "descending" : "ascending");
    }
    rows.forEach((row) => tbody.appendChild(row));
  });

  const grid = root.querySelector("[data-keel-widget-grid]");
  if (grid instanceof HTMLElement) {
    let dragged = null;
    grid.querySelectorAll("[data-keel-widget]").forEach((card) => {
      const handle = card.querySelector("[data-keel-widget-handle]");
      if (!(handle instanceof HTMLElement) || !(card instanceof HTMLElement)) {
        return;
      }
      handle.draggable = true;
      handle.addEventListener("dragstart", () => {
        dragged = card;
        card.classList.add("is-dragging");
      });
      handle.addEventListener("dragend", () => {
        card.classList.remove("is-dragging");
        dragged = null;
      });
      card.addEventListener("dragover", (event) => {
        event.preventDefault();
      });
      card.addEventListener("drop", async (event) => {
        event.preventDefault();
        if (!(dragged instanceof HTMLElement) || dragged === card) {
          return;
        }
        const cards = Array.from(grid.querySelectorAll("[data-keel-widget]"));
        const from = cards.indexOf(dragged);
        const to = cards.indexOf(card);
        if (from < 0 || to < 0) {
          return;
        }
        if (from < to) {
          card.after(dragged);
        } else {
          card.before(dragged);
        }
        const ids = Array.from(grid.querySelectorAll("[data-keel-widget]")).map((item) =>
          item.getAttribute("data-keel-widget"),
        );
        await fetch("/api/v1/widgets/order", {
          method: "PUT",
          headers: csrfHeaders(),
          body: JSON.stringify({ ids: ids.map((value) => Number(value)) }),
        });
      });
    });
  }

  root.querySelectorAll("[data-keel-widget]").forEach((card) => {
    if (!(card instanceof HTMLElement)) {
      return;
    }
    const seconds = Number(card.getAttribute("data-keel-refresh") || "0");
    if (seconds >= 15) {
      window.setInterval(() => {
        refreshWidget(card);
      }, seconds * 1000);
    }
  });
})();
