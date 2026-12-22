# ADR 017: Render issue descriptions and comments as Markdown

* **Status:** Accepted
* **Date:** 2026-10-28

> **Amendment.** [Issue definition of done](issue-definition-of-done.md) adds a second plain-text body to the issue, `definition_of_done`, and renders it through this same filter and sanitizer. Everywhere this record says "description", read "description and definition of done".

> **Amendment (2026-12-14).** KEEL-121. A project README is Markdown on the project homepage, edited with this same renderer and the shared Write / Preview editor. The short project description stays plain text. [Project README homepage](project-readme.md) is the behavior record.

> **Amendment (2026-12-22).** KEEL-253. While Preview is open, completing Markdown syntax replaces that text with the formatted element. Typing `# ` starts a heading, typing `> ` starts a quote, and `*italic*` or `_italic_` becomes italic. Text typed after a closed code span stays plain. Preview does not become a second source field. Write still does not live-preview. [Markdown editor behavior](markdown-editor-behavior.md) is the behavior record.

> **Amendment (2026-12-14).** KEEL-120. A project note page is Markdown, edited with this same renderer and the shared Write / Preview editor. [Project notes](project-notes.md) is the behavior record.

> **Amendment (2026-11-18).** KEEL-222. On the issue page, description, definition of done, and the new-comment box rest on the rendered text. Clicking that text opens the Write / Preview editor. Check and Cancel close it. A link in the text still opens. The rendered text does not sit above the open editor, and the Edit and Add disclosures stay retired. Create leaves description and definition of done in the editor, because they post with the rest of the form. Without JavaScript the textarea remains the field. Behavior is catalogued in [Markdown editor behavior](markdown-editor-behavior.md).

> **Amendment (2026-11-16).** KEEL-216. Description, definition of done, and the comment box share one Write / Preview field. The toolbar inserts Markdown this renderer already accepts, and a button stays highlighted while the caret is in that formatting so a second click removes it. Write shows the source. Preview shows that source rendered through the same sanitizer and still accepts edits, which are written back into the source. Preview matches that source one to one: a heading is not bold unless the source also marks it with `**`, and removing bold in Preview stays removed after a return to Write. It is not a second parser, and it still loads nothing from another origin. A preview that updates on each keystroke in Write stays out of scope. Titles and the other plain fields stay plain. On the issue page that editor is the only display of description and definition of done; posted comments still render in the thread. The check button saves that editor and stays inactive until the text differs from what was loaded. The button beside it restores that loaded text. Leaving the editor does not save. Create still posts description and definition of done with the rest of the form, so those two fields have no check or cancel of their own. Without JavaScript the textarea, the note, and those two buttons remain, and the toolbar stays hidden. Editor behavior is catalogued in [Markdown editor behavior](markdown-editor-behavior.md). This record stays the rendering and sanitizer decision.

## Background

Issue descriptions and comments are stored as plain text and shown as-is. That is enough to capture a sentence, and it is a bottleneck for notes: lists, links, and emphasis have to be faked in wrapping paragraphs. [ADR 009](server-rendered-jinja2.md) already forbids loading assets from a content delivery network, so any rendering must run in process. The JSON API and the create form still exchange the stored source; only HTML pages need a rendered view.

## Problem Statement

The owner writes notes in descriptions and comments, but the issue page cannot show structure — a list, a link, or a code span — without leaving the text raw. Client-side Markdown from a CDN would contradict [ADR 009](server-rendered-jinja2.md). Raw HTML in those fields would be an injection hazard even on a trusted local tool.

## Objective(s)

- Show Markdown structure in issue descriptions and comments on the HTML issue page.
- Keep the stored source as plain text so the API, Create, find, and edits are unchanged.
- Render entirely on the server, with no remote scripts or styles.
- Preserve existing line breaks so notes written before this change still read as notes.
- Strip dangerous HTML so a pasted tag cannot run script.

## Scope and Deliverables

### In-Scope

- Server-side Markdown rendering of issue descriptions and of comment bodies on the issue page.
- A Jinja filter over a small allowed-tag sanitizer.
- An editable source field for the description that still works without JavaScript.
- Styling for the rendered block using the existing brand tokens.

### Out-of-Scope

- Markdown in titles, the short project description, sprint goals, or find snippets. A project README is Markdown; see [Project README homepage](project-readme.md).
- Syntax highlighting, math, diagrams, or embedded images.
- A live preview while typing.
- Changing the JSON API or the stored text format.
- Loading fonts, highlighters, or Markdown scripts from a CDN.

### Deliverables

- A renderer in `keel.web` and a Jinja `markdown` filter.
- Issue-page markup that shows rendered description and comments.
- This ADR.

## Technical Requirements

* **Must** render issue descriptions and comment bodies as Markdown on the HTML issue page.
* **Must** store and accept the same plain-text source as today on the API and on Create.
* **Must** convert CommonMark-style emphasis, links, lists, headings, fenced code, and tables.
* **Must** keep hard line breaks so existing plain-text notes do not collapse into one paragraph.
* **Must** sanitize the HTML after conversion: no script, no event handlers, no `javascript:` links.
* **Must** keep the description source editable from the issue page without JavaScript.
* **May** autolink bare `http`/`https`/`mailto` URLs.
* **Must Not** load Markdown, fonts, or highlighters from a remote origin.
* **Must Not** render Markdown in the JSON API responses.
* **Must Not** introduce a new brand color.

## Consequences

* **Good:** Notes can use lists, links, and code without leaving the issue page, and old single-line-break comments still wrap visibly.
* **Good:** Source remains searchable and editable as text; find and the API do not need to parse HTML.
* **Bad:** What you type is not what you see until save, because there is no live preview.
* **Bad:** A heading or table in a comment is visually heavier than a plain paragraph.
* **Risk:** Sanitizer and parser updates can change which tags survive. Mitigated by pinning both libraries and covering strip/keep cases in tests.

## System Design

### Technical Stack and Architecture

Rendering is a web concern. `keel.web.markdown` turns stored text into sanitized HTML; the Jinja environment in `keel.web.context` exposes it as the `markdown` filter. The issue template shows the rendered description and comment bodies and keeps the existing description form for the source. Python-Markdown and Bleach run in process; nothing is fetched from a CDN.

### UML Diagrams

```mermaid
flowchart LR
  source[Stored plain text]
  md[Markdown to HTML]
  bleach[Allowlisted tags]
  page[Issue page]

  source --> md
  md --> bleach
  bleach --> page
```

## Supporting Documentation

* [ADR 009: Server-rendered Jinja2 pages with vanilla JavaScript](server-rendered-jinja2.md)
* [UI design](../design/ui.md)
