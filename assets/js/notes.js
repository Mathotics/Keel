// Persists which note sections are folded. Hide and Show stay in the markup
// and are hidden only after this script has run, so the choice can still be
// saved when JavaScript does not load.
(() => {
  const sections = [...document.querySelectorAll("[data-keel-notes-section]")];
  if (!sections.length) {
    return;
  }
  document.documentElement.setAttribute("data-keel-notes", "on");

  const save = () => {
    const collapsed = sections
      .filter((section) => !section.open)
      .map((section) => section.dataset.keelNotesSection)
      .filter(Boolean)
      .join(".");
    const present = sections
      .map((section) => section.dataset.keelNotesSection)
      .filter(Boolean)
      .join(".");
    const next = window.location.pathname + window.location.search;
    fetch("/web/notes/sections/folded", {
      method: "POST",
      headers: keelCsrfHeaders({
        "Content-Type": "application/x-www-form-urlencoded",
      }),
      body: new URLSearchParams({ collapsed, present, next }),
      redirect: "manual",
    });
  };

  for (const section of sections) {
    section.addEventListener("toggle", save);
  }
})();
