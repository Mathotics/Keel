const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const root = path.resolve(__dirname, "../..");

function jsonResponse(body, ok = true) {
  return {
    ok,
    json: async () => body,
  };
}

function boot(fetchImpl) {
  const dom = new JSDOM(
    `<!doctype html><body>
      <section data-keel-widgets>
        <article data-keel-widget="12" data-keel-row-limit="10">
          <details class="keel-inbox" open>
            <summary>
              <h2>Project keys</h2>
              <span class="keel-inbox__count">1</span>
            </summary>
            <a href="/" data-keel-widget-refresh="12">Refresh</a>
            <div data-keel-widget-body>
              <table><tbody><tr><td>KEEL</td></tr></tbody></table>
            </div>
          </details>
        </article>
      </section>
    </body>`,
    { url: "http://127.0.0.1/", pretendToBeVisual: true, runScripts: "dangerously" },
  );
  const { window } = dom;
  window.fetch = fetchImpl;
  const script = window.document.createElement("script");
  script.textContent = fs.readFileSync(path.join(root, "assets/js/widgets.js"), "utf8");
  window.document.body.appendChild(script);
  return window;
}

async function refresh(window) {
  window.document.querySelector("[data-keel-widget-refresh]").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  await new Promise((resolve) => setTimeout(resolve, 0));
}

test("refresh writes the heading count from the new rows", async () => {
  const window = boot(async (url) => {
    if (String(url).includes("/api/v1/widgets/12")) {
      return jsonResponse({ sql: "SELECT key FROM projects", title: "Project keys", row_limit: 10 });
    }
    return jsonResponse({
      columns: ["key"],
      rows: [["KEEL"], ["HOUSE"], ["BOAT"]],
    });
  });
  await refresh(window);
  assert.equal(window.document.querySelector(".keel-inbox__count").textContent, "3");
  assert.equal(window.document.querySelectorAll("[data-keel-widget-body] tbody tr").length, 3);
});

test("refresh applies the row limit to the heading count", async () => {
  const window = boot(async (url) => {
    if (String(url).includes("/api/v1/widgets/12")) {
      return jsonResponse({ sql: "SELECT key FROM projects", title: "Project keys", row_limit: 10 });
    }
    return jsonResponse({
      columns: ["key"],
      rows: [["A"], ["B"], ["C"], ["D"]],
    });
  });
  window.document.querySelector("[data-keel-widget]").setAttribute("data-keel-row-limit", "2");
  await refresh(window);
  assert.equal(window.document.querySelector(".keel-inbox__count").textContent, "2");
});

test("a failed refresh sets the heading count to zero", async () => {
  const window = boot(async (url) => {
    if (String(url).includes("/api/v1/widgets/12")) {
      return jsonResponse({ sql: "SELECT key FROM projects", title: "Project keys" });
    }
    return jsonResponse({ detail: { message: "The query failed." } }, false);
  });
  await refresh(window);
  assert.equal(window.document.querySelector(".keel-inbox__count").textContent, "0");
  assert.match(window.document.querySelector("[data-keel-widget-body]").textContent, /The query failed/);
});
