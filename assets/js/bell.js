// Refreshes the unread dot when the page opens and about every 30 seconds.
(() => {
  const dot = document.querySelector("[data-keel-bell-dot]");
  if (!dot) {
    return;
  }
  const bell = dot.closest("a");
  const pollMs = 30000;

  const refresh = () => {
    fetch("/api/v1/notifications?limit=1", { headers: { Accept: "application/json" } })
      .then((response) => {
        if (!response.ok) {
          return null;
        }
        const flag = response.headers.get("X-Has-Unread");
        if (flag === "0" || flag === "1") {
          return flag === "1";
        }
        return response.json().then((notices) => (
          Array.isArray(notices) && notices.some((notice) => !notice.read_at)
        ));
      })
      .then((unread) => {
        if (typeof unread !== "boolean") {
          return;
        }
        dot.hidden = !unread;
        if (bell) {
          bell.setAttribute(
            "aria-label",
            unread ? "Notifications, unread" : "Notifications",
          );
        }
      })
      .catch(() => {});
  };

  refresh();
  setInterval(refresh, pollMs);
})();
