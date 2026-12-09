// Zoom and expand are extras. The outline and the chart are already in the
// page, and each branch opens and closes without this script.
(() => {
  const root = document.querySelector("[data-keel-wbs-tools]");
  const chart = document.querySelector("[data-keel-wbs-chart]");
  const scope = document.querySelector(".keel-wbs");
  if (!root || !scope) {
    return;
  }
  root.hidden = false;

  const branches = () => [...scope.querySelectorAll("details")];
  root.querySelector("[data-keel-wbs-expand]")?.addEventListener("click", () => {
    for (const branch of branches()) {
      branch.open = true;
    }
  });
  root.querySelector("[data-keel-wbs-collapse]")?.addEventListener("click", () => {
    for (const branch of branches()) {
      branch.open = false;
    }
  });

  if (!chart) {
    return;
  }
  let scale = 1;
  const apply = () => {
    chart.style.zoom = String(scale);
  };
  for (const button of root.querySelectorAll("[data-keel-wbs-zoom]")) {
    button.addEventListener("click", () => {
      const action = button.getAttribute("data-keel-wbs-zoom");
      if (action === "in") {
        scale = Math.min(2, Math.round((scale + 0.1) * 10) / 10);
      } else if (action === "out") {
        scale = Math.max(0.4, Math.round((scale - 0.1) * 10) / 10);
      } else {
        scale = 1;
      }
      apply();
    });
  }
})();
