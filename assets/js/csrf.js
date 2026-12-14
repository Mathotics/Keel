function keelCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

function keelCsrfHeaders(headers) {
  const next = new Headers(headers || {});
  const token = keelCsrfToken();
  if (token && !next.has("X-CSRF-Token")) {
    next.set("X-CSRF-Token", token);
  }
  return next;
}
