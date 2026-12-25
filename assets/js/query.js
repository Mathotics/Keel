(function () {
  const root = document.querySelector("[data-keel-query]");
  if (!root) {
    return;
  }

  const sqlField = root.querySelector("[data-keel-sql]");
  const form = root.querySelector("[data-keel-query-form]");
  const gutter = root.querySelector("[data-keel-gutter]");
  const highlight = root.querySelector("[data-keel-highlight]");
  const suggest = root.querySelector("[data-keel-suggest]");
  const historySelect = root.querySelector("[data-keel-history]");
  const loading = root.querySelector("[data-keel-loading]");
  const results = root.querySelector("[data-keel-results]");
  const messages = root.querySelector("[data-keel-messages]");
  const pager = root.querySelector("[data-keel-pager]");
  const pageLabel = root.querySelector("[data-keel-page]");
  const csvButton = root.querySelector("[data-keel-csv]");
  const jsonButton = root.querySelector("[data-keel-json]");
  const HISTORY_KEY = "keel_query_history";
  const PAGE_SIZE = 50;
  const KEYWORDS = [
    "SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "OUTER",
    "ON", "AND", "OR", "NOT", "IN", "LIKE", "IS", "NULL", "AS", "ORDER",
    "BY", "GROUP", "HAVING", "LIMIT", "OFFSET", "WITH", "UNION", "ALL",
    "DISTINCT", "CASE", "WHEN", "THEN", "ELSE", "END", "EXPLAIN", "ASC",
    "DESC", "COUNT", "SUM", "AVG", "MIN", "MAX",
  ];

  let schema = { tables: [] };
  let lastResult = null;
  let page = 0;
  let running = false;
  let tableClickTimer = 0;

  document.documentElement.setAttribute("data-keel-js", "on");

  function csrfHeaders() {
    const headers = { "Content-Type": "application/json", Accept: "application/json" };
    if (typeof keelCsrfHeaders === "function") {
      return keelCsrfHeaders(headers);
    }
    return headers;
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function currentSql() {
    return sqlField.value;
  }

  function setSql(value) {
    sqlField.value = value;
    paint();
  }

  function paint() {
    const text = currentSql();
    const lines = text.split("\n");
    gutter.textContent = lines.map(function (_line, index) {
      return String(index + 1);
    }).join("\n");
    highlight.innerHTML = highlightSql(text) + "\n";
    highlight.scrollTop = sqlField.scrollTop;
    highlight.scrollLeft = sqlField.scrollLeft;
    gutter.scrollTop = sqlField.scrollTop;
  }

  function highlightSql(text) {
    let html = "";
    let index = 0;
    while (index < text.length) {
      const start = index;
      const char = text.charAt(index);
      if (char === "'" || char === '"') {
        index += 1;
        while (index < text.length) {
          if (text.charAt(index) === char) {
            if (text.charAt(index + 1) === char) {
              index += 2;
              continue;
            }
            index += 1;
            break;
          }
          index += 1;
        }
        html += '<span class="keel-sql-string">' + escapeHtml(text.slice(start, index)) + "</span>";
        continue;
      }
      if (char >= "0" && char <= "9") {
        index += 1;
        while (index < text.length && text.charAt(index) >= "0" && text.charAt(index) <= "9") {
          index += 1;
        }
        if (text.charAt(index) === "." && text.charAt(index + 1) >= "0" && text.charAt(index + 1) <= "9") {
          index += 1;
          while (index < text.length && text.charAt(index) >= "0" && text.charAt(index) <= "9") {
            index += 1;
          }
        }
        html += '<span class="keel-sql-number">' + escapeHtml(text.slice(start, index)) + "</span>";
        continue;
      }
      if ((char >= "A" && char <= "Z") || (char >= "a" && char <= "z") || char === "_") {
        index += 1;
        while (index < text.length) {
          const next = text.charAt(index);
          if (
            (next >= "A" && next <= "Z") ||
            (next >= "a" && next <= "z") ||
            (next >= "0" && next <= "9") ||
            next === "_"
          ) {
            index += 1;
            continue;
          }
          break;
        }
        const word = text.slice(start, index);
        if (KEYWORDS.indexOf(word.toUpperCase()) !== -1) {
          html += '<span class="keel-sql-keyword">' + escapeHtml(word) + "</span>";
        } else {
          html += escapeHtml(word);
        }
        continue;
      }
      html += escapeHtml(char);
      index += 1;
    }
    return html;
  }

  function names() {
    const found = KEYWORDS.slice();
    schema.tables.forEach(function (table) {
      found.push(table.name);
      table.columns.forEach(function (column) {
        found.push(column.name);
      });
    });
    return found;
  }

  function wordBeforeCursor() {
    const value = currentSql();
    const end = sqlField.selectionStart;
    const match = value.slice(0, end).match(/[A-Za-z_][A-Za-z0-9_]*$/);
    return match ? match[0] : "";
  }

  function showSuggest() {
    const prefix = wordBeforeCursor();
    if (!prefix) {
      suggest.hidden = true;
      return;
    }
    const upper = prefix.toUpperCase();
    const hits = names().filter(function (name, index, all) {
      return name.toUpperCase().indexOf(upper) === 0 && all.indexOf(name) === index;
    }).slice(0, 8);
    if (!hits.length) {
      suggest.hidden = true;
      return;
    }
    suggest.innerHTML = hits.map(function (name) {
      return '<li><button type="button" data-keel-complete="' + escapeHtml(name) + '">' + escapeHtml(name) + "</button></li>";
    }).join("");
    suggest.hidden = false;
  }

  function insertAtCursor(text) {
    const start = sqlField.selectionStart;
    const end = sqlField.selectionEnd;
    const value = currentSql();
    const prefix = wordBeforeCursor();
    const from = prefix && start === end ? start - prefix.length : start;
    sqlField.value = value.slice(0, from) + text + value.slice(end);
    const cursor = from + text.length;
    sqlField.setSelectionRange(cursor, cursor);
    sqlField.focus();
    paint();
    suggest.hidden = true;
  }

  function formatSql(text) {
    const spaced = text.replace(/\s+/g, " ").trim();
    return spaced
      .replace(/\b(SELECT|FROM|WHERE|JOIN|LEFT JOIN|RIGHT JOIN|INNER JOIN|GROUP BY|ORDER BY|HAVING|LIMIT|UNION|WITH)\b/gi, "\n$1")
      .replace(/^\n/, "")
      .split("\n")
      .map(function (line) {
        return line.replace(/\b(select|from|where|join|left|right|inner|outer|on|and|or|not|in|like|is|null|as|order|by|group|having|limit|offset|with|union|all|distinct|case|when|then|else|end|explain|asc|desc)\b/gi, function (word) {
          return word.toUpperCase();
        });
      })
      .join("\n");
  }

  function loadHistory() {
    try {
      const raw = window.localStorage.getItem(HISTORY_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_error) {
      return [];
    }
  }

  function saveHistory(sql) {
    const next = [{ sql: sql, at: new Date().toISOString() }].concat(
      loadHistory().filter(function (item) {
        return item && item.sql !== sql;
      }),
    ).slice(0, 10);
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
    fillHistory();
  }

  function fillHistory() {
    const items = loadHistory();
    historySelect.innerHTML = '<option value="">Last 10 queries</option>' + items.map(function (item, index) {
      const when = item.at ? new Date(item.at).toLocaleString() : "";
      const label = (item.sql || "").replace(/\s+/g, " ").slice(0, 60);
      return '<option value="' + index + '">' + escapeHtml(when + " — " + label) + "</option>";
    }).join("");
  }

  function setLoading(on) {
    running = on;
    loading.hidden = !on;
    root.querySelector("[data-keel-run]").disabled = on;
  }

  function showTab(name) {
    root.querySelectorAll("[data-keel-tab]").forEach(function (tab) {
      tab.setAttribute("aria-selected", tab.getAttribute("data-keel-tab") === name ? "true" : "false");
    });
    root.querySelectorAll("[data-keel-panel]").forEach(function (panel) {
      panel.hidden = panel.getAttribute("data-keel-panel") !== name;
    });
  }

  function renderMessages(info) {
    messages.innerHTML = Object.keys(info).map(function (key) {
      return "<div><dt>" + escapeHtml(key) + "</dt><dd>" + escapeHtml(info[key]) + "</dd></div>";
    }).join("");
  }

  function renderResults() {
    if (!lastResult) {
      return;
    }
    const rows = lastResult.rows || [];
    const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
    if (page >= pages) {
      page = pages - 1;
    }
    const start = page * PAGE_SIZE;
    const slice = rows.slice(start, start + PAGE_SIZE);
    let html = "<table><thead><tr>";
    (lastResult.columns || []).forEach(function (column) {
      html += "<th>" + escapeHtml(column) + "</th>";
    });
    html += "</tr></thead><tbody>";
    slice.forEach(function (row) {
      html += "<tr>";
      row.forEach(function (cell) {
        html += "<td>" + (cell === null || cell === undefined ? "" : escapeHtml(cell)) + "</td>";
      });
      html += "</tr>";
    });
    html += "</tbody></table>";
    if (!rows.length) {
      html += '<p class="keel-note">The query returned no rows.</p>';
    }
    results.innerHTML = html;
    pager.hidden = rows.length <= PAGE_SIZE;
    pageLabel.textContent = "Rows " + (rows.length ? start + 1 : 0) + "–" + Math.min(start + PAGE_SIZE, rows.length) + " of " + rows.length;
    csvButton.disabled = false;
    jsonButton.disabled = false;
  }

  function download(filename, type, body) {
    const blob = new Blob([body], { type: type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  function csvCell(value) {
    const text = value === null || value === undefined ? "" : String(value);
    if (/[",\n]/.test(text)) {
      return '"' + text.replace(/"/g, '""') + '"';
    }
    return text;
  }

  function runQuery() {
    const sql = currentSql().trim();
    if (!sql || running) {
      return;
    }
    setLoading(true);
    const started = performance.now();
    fetch("/api/v1/query", {
      method: "POST",
      headers: csrfHeaders(),
      body: JSON.stringify({ sql: sql }),
    }).then(function (response) {
      return response.json().then(function (body) {
        return { ok: response.ok, status: response.status, body: body };
      });
    }).then(function (payload) {
      const elapsed = Math.round(performance.now() - started);
      saveHistory(sql);
      if (!payload.ok) {
        lastResult = null;
        csvButton.disabled = true;
        jsonButton.disabled = true;
        results.innerHTML = '<p class="keel-note">The query did not return rows.</p>';
        pager.hidden = true;
        const detail = payload.body && payload.body.detail ? payload.body.detail : {};
        renderMessages({
          "Elapsed time": elapsed + " ms",
          Error: detail.message || "The query could not be run.",
        });
        showTab("messages");
        return;
      }
      lastResult = payload.body;
      page = 0;
      renderResults();
      renderMessages({
        "Elapsed time": elapsed + " ms",
        "Rows returned": String((payload.body.rows || []).length),
        "Rows left out": payload.body.omitted ? "Yes" : "No",
        "Listing cut short": payload.body.truncated ? "Yes" : "No",
      });
      showTab("results");
    }).catch(function () {
      renderMessages({ Error: "The query could not be run." });
      showTab("messages");
    }).finally(function () {
      setLoading(false);
    });
  }

  sqlField.addEventListener("input", function () {
    paint();
    showSuggest();
  });
  sqlField.addEventListener("scroll", paint);
  sqlField.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      runQuery();
      return;
    }
    if (event.key === "Tab") {
      event.preventDefault();
      insertAtCursor("  ");
      return;
    }
    if (event.key === "Enter") {
      const value = currentSql();
      const start = sqlField.selectionStart;
      const lineStart = value.lastIndexOf("\n", start - 1) + 1;
      const indent = (value.slice(lineStart, start).match(/^\s*/) || [""])[0];
      event.preventDefault();
      insertAtCursor("\n" + indent);
    }
    if (event.key === "Escape") {
      suggest.hidden = true;
    }
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    runQuery();
  });

  root.querySelector("[data-keel-clear]").addEventListener("click", function () {
    setSql("");
    sqlField.focus();
  });
  root.querySelector("[data-keel-format]").addEventListener("click", function () {
    setSql(formatSql(currentSql()));
  });
  root.querySelector("[data-keel-prev]").addEventListener("click", function () {
    if (page > 0) {
      page -= 1;
      renderResults();
    }
  });
  root.querySelector("[data-keel-next]").addEventListener("click", function () {
    if (!lastResult) {
      return;
    }
    const pages = Math.ceil((lastResult.rows || []).length / PAGE_SIZE);
    if (page + 1 < pages) {
      page += 1;
      renderResults();
    }
  });
  csvButton.addEventListener("click", function () {
    if (!lastResult) {
      return;
    }
    const lines = [lastResult.columns.map(csvCell).join(",")].concat(
      lastResult.rows.map(function (row) {
        return row.map(csvCell).join(",");
      }),
    );
    download("query.csv", "text/csv", lines.join("\n"));
  });
  jsonButton.addEventListener("click", function () {
    if (!lastResult) {
      return;
    }
    download("query.json", "application/json", JSON.stringify(lastResult, null, 2));
  });
  historySelect.addEventListener("change", function () {
    const items = loadHistory();
    const item = items[Number(historySelect.value)];
    if (item && item.sql) {
      setSql(item.sql);
    }
  });
  root.querySelectorAll("[data-keel-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      showTab(tab.getAttribute("data-keel-tab"));
    });
  });
  root.addEventListener("click", function (event) {
    const table = event.target.closest("[data-keel-table]");
    if (table) {
      event.preventDefault();
      const details = table.parentElement;
      window.clearTimeout(tableClickTimer);
      tableClickTimer = window.setTimeout(function () {
        details.open = !details.open;
      }, 250);
      return;
    }
    const insert = event.target.closest("[data-keel-insert]");
    if (insert) {
      event.preventDefault();
      if (event.detail > 1) {
        return;
      }
      insertAtCursor(insert.getAttribute("data-keel-insert"));
      return;
    }
    const complete = event.target.closest("[data-keel-complete]");
    if (complete) {
      insertAtCursor(complete.getAttribute("data-keel-complete"));
    }
  });
  root.addEventListener("dblclick", function (event) {
    const table = event.target.closest("[data-keel-table]");
    if (!table) {
      return;
    }
    event.preventDefault();
    window.clearTimeout(tableClickTimer);
    insertAtCursor(table.getAttribute("data-keel-table"));
    return;
  });
  root.addEventListener("dblclick", function (event) {
    const insert = event.target.closest("[data-keel-insert]");
    if (!insert) {
      return;
    }
    event.preventDefault();
    insertAtCursor(insert.getAttribute("data-keel-insert"));
  });

  fetch("/api/v1/query/schema", { headers: { Accept: "application/json" } })
    .then(function (response) {
      return response.ok ? response.json() : { tables: [] };
    })
    .then(function (body) {
      schema = body && body.tables ? body : { tables: [] };
    })
    .catch(function () {
      schema = { tables: [] };
    });

  fillHistory();
  paint();
})();
