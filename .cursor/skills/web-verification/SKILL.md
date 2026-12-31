---
name: web-verification
description: Verifies a Keel web page change by serving this worktree, signing in as keel / keel, exercising the changed page, checking the no-JavaScript path, and checking a phone-narrow viewport. Use when a Jinja page, form, or browser script changed, or when the user asks to verify the website.
---

# Web verification

A web page change is finished only after the changed page has been exercised on this worktree's server.

See [UI design](../../../docs/design/ui.md), [server-rendered pages](../../../docs/adr/server-rendered-jinja2.md), and [phone layout](../../../docs/adr/phone-layout.md).

## Serve this worktree

Work from this checkout's `.venv`. Confirm `.env` points `KEEL_DATABASE_URL` at this worktree's `.local/keel.db`. Do not serve the shared development database, `%LOCALAPPDATA%\Keel\keel.db`, or the Pi.

If `.local/keel.db` is missing, load sample data with `keel db sample --yes`. That command refuses every other database.

A second `keel serve` on the same database file exits. If this worktree is already serving, use that process.

```powershell
poe serve --reload
```

Open `http://127.0.0.1:8000/login` and sign in as `keel` / `keel`.

## Exercise the change

Open the changed page and follow the path a person would use: submit the form, follow the redirect, and read the result. Check every page that shares the state, data, or chrome you touched. Hunt for a change that works on one page and breaks another.

Check the empty, error, and refused states the change can reach, not only the happy path.

A single screenshot is not verification. Confirm behavior.

## No JavaScript

Every page is server-rendered and must work without JavaScript. Disable JavaScript and repeat the changed action. Forms, filters, Menu, Help, and Move must still work. JavaScript may enhance the page; it must not be the only way through.

## Phone-narrow viewport

The same URLs serve a phone. Check a viewport at or below `40rem` wide. Menu must open the section links. The footer must sit at the end of the page. Tables and board columns must stay usable by swiping sideways. Wide layout stays the desktop layout.

## Report

Say which pages you opened, whether the signed-in path, the no-JavaScript path, and the phone-narrow viewport passed, and any check you could not run. Do not declare the page done while a required path is red or skipped.
