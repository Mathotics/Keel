const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const root = path.resolve(__dirname, "../..");

function boot(value) {
  const dom = new JSDOM(
    `<!doctype html><body><form>
      <span class="keel-md" data-keel-markdown>
        <span class="keel-md__bar">
          <button type="button" data-keel-md-tab="write">Write</button>
          <button type="button" data-keel-md-tab="preview">Preview</button>
          <button type="button" data-keel-md="heading">H</button>
          <button type="button" data-keel-md="bold">B</button>
          <button type="button" data-keel-md="italic">I</button>
          <button type="button" data-keel-md="quote">Q</button>
          <button type="button" data-keel-md="code">C</button>
          <button type="button" data-keel-md="link">Link</button>
          <button type="button" data-keel-md="bullet">•</button>
          <button type="button" data-keel-md="number">1.</button>
          <button type="button" data-keel-md="checkbox" aria-label="Checkbox"></button>
          <button type="button" data-keel-md="table" aria-label="Table"></button>
        </span>
        <textarea>${value}</textarea>
        <span class="keel-md__preview keel-markdown" hidden></span>
        <button class="keel-md__cancel" type="reset">Cancel</button>
        <button class="keel-md__save" type="submit">Save</button>
      </span>
    </form></body>`,
    { url: "http://127.0.0.1/", pretendToBeVisual: true, runScripts: "dangerously" },
  );
  const { window } = dom;
  window.document.execCommand = () => false;
  window.fetch = () => Promise.reject(new Error("preview is not mocked"));
  const dialogs = window.HTMLDialogElement.prototype;
  dialogs.showModal = function showModal() {
    this.open = true;
  };
  dialogs.close = function close(value) {
    this.returnValue = value == null ? "" : String(value);
    this.open = false;
    this.dispatchEvent(new window.Event("close"));
  };
  for (const file of ["assets/js/csrf.js", "assets/js/markdown-source.js", "assets/js/markdown-field.js"]) {
    const script = window.document.createElement("script");
    script.textContent = fs.readFileSync(path.join(root, file), "utf8");
    window.document.body.appendChild(script);
  }
  const editor = window.document.querySelector("[data-keel-markdown]");
  const textarea = editor.querySelector("textarea");
  const preview = editor.querySelector(".keel-md__preview");
  return { window, editor, textarea, preview };
}

function press(editor, action) {
  const button = editor.querySelector(`[data-keel-md="${action}"]`);
  button.dispatchEvent(new editor.ownerDocument.defaultView.MouseEvent("mousedown", { bubbles: true, cancelable: true }));
  button.click();
}

function caretIn(preview, offset) {
  const window = preview.ownerDocument.defaultView;
  preview.focus();
  const walker = preview.ownerDocument.createTreeWalker(preview, window.NodeFilter.SHOW_TEXT);
  let seen = 0;
  let node = walker.nextNode();
  while (node) {
    const next = seen + node.textContent.length;
    if (offset <= next) {
      const range = preview.ownerDocument.createRange();
      range.setStart(node, offset - seen);
      range.collapse(true);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      preview.ownerDocument.dispatchEvent(new window.Event("selectionchange"));
      return;
    }
    seen = next;
    node = walker.nextNode();
  }
  throw new Error(`no caret at ${offset} in ${preview.textContent}`);
}

function selectContents(preview) {
  const window = preview.ownerDocument.defaultView;
  const range = preview.ownerDocument.createRange();
  range.selectNodeContents(preview);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  preview.ownerDocument.dispatchEvent(new window.Event("selectionchange"));
}

function enter(preview) {
  const window = preview.ownerDocument.defaultView;
  preview.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
}

function arrowRight(preview) {
  const window = preview.ownerDocument.defaultView;
  preview.dispatchEvent(new window.KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
}

function previewFrom(value, html) {
  const box = boot(value);
  box.editor.classList.add("is-preview");
  box.preview.hidden = false;
  box.preview.innerHTML = html;
  return box;
}

test("preview enter splits a heading and leaves the new line unheaded", () => {
  const { preview, textarea } = previewFrom("## I am a heading", "<h2>I am a heading</h2>");
  caretIn(preview, "I am a ".length);
  enter(preview);
  assert.equal(textarea.value, "## I am a\nheading");
});

test("preview enter continues a quote and the next enter leaves that empty quote", () => {
  const box = previewFrom("> I am a quote", "<blockquote><p>I am a quote</p></blockquote>");
  caretIn(box.preview, "I am a quote".length);
  enter(box.preview);
  assert.equal(box.textarea.value, "> I am a quote\n>");
  enter(box.preview);
  assert.equal(box.textarea.value, "> I am a quote");
  const caret = box.window.getSelection().anchorNode;
  assert.equal(Boolean(caret && box.preview.querySelector("blockquote") && box.preview.querySelector("blockquote").contains(caret)), false);
});

test("preview keeps a blank line between quotes as two quotes", () => {
  const box = previewFrom(
    "> I am a quote\n\n> I am a quote too",
    "<blockquote><p>I am a quote</p></blockquote><blockquote><p>I am a quote too</p></blockquote>",
  );
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "> I am a quote\n\n> I am a quote too");
});

test("preview enter at the start of a quote or list removes that marker", () => {
  const sentence = "There is no text to the left of the caret";
  const quote = previewFrom("> " + sentence, "<blockquote><p>" + sentence + "</p></blockquote>");
  caretIn(quote.preview, 0);
  enter(quote.preview);
  assert.equal(quote.textarea.value, sentence);

  const bullet = previewFrom("- " + sentence, "<ul><li>" + sentence + "</li></ul>");
  caretIn(bullet.preview, 0);
  enter(bullet.preview);
  assert.equal(bullet.textarea.value, sentence);

  const numbered = previewFrom("1. " + sentence, "<ol><li>" + sentence + "</li></ol>");
  caretIn(numbered.preview, 0);
  enter(numbered.preview);
  assert.equal(numbered.textarea.value, sentence);
});

test("preview enter continues a numbered list and a bullet list", () => {
  const numbered = previewFrom("1. Hello World", "<ol><li>Hello World</li></ol>");
  caretIn(numbered.preview, "Hello ".length);
  enter(numbered.preview);
  assert.equal(numbered.textarea.value, "1. Hello\n2. World");

  const bullets = previewFrom("- Hello World", "<ul><li>Hello World</li></ul>");
  caretIn(bullets.preview, "Hello ".length);
  enter(bullets.preview);
  assert.equal(bullets.textarea.value, "- Hello\n- World");
});

test("preview enter on an empty bullet leaves the list and keeps the caret below it", () => {
  const box = previewFrom("- Hello World", "<ul>\n<li>Hello World</li>\n</ul>");
  const item = box.preview.querySelector("li");
  const range = box.preview.ownerDocument.createRange();
  range.selectNodeContents(item);
  range.collapse(false);
  const selection = box.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  enter(box.preview);
  assert.equal(box.preview.querySelectorAll("li").length, 2);
  enter(box.preview);
  assert.equal(box.textarea.value, "- Hello World");
  assert.equal(box.preview.querySelectorAll("li").length, 1);
  assert.equal(box.preview.querySelectorAll("ul").length, 1);
  const caret = box.window.getSelection().anchorNode;
  const paragraph = box.preview.querySelector("p");
  assert.equal(Boolean(paragraph && caret && paragraph.contains(caret)), true);
  assert.equal(box.preview.querySelector("li").contains(caret), false);
});

test("preview heading is not bold, and clicking it again keeps bold text", () => {
  const box = previewFrom("## Paint the **door**", "<h2>Paint the <strong>door</strong></h2>");
  caretIn(box.preview, 1);
  assert.equal(box.editor.querySelector('[data-keel-md="bold"]').getAttribute("aria-pressed"), "false");
  assert.equal(box.editor.querySelector('[data-keel-md="heading"]').getAttribute("aria-pressed"), "true");
  press(box.editor, "heading");
  assert.equal(box.textarea.value, "Paint the **door**");
});

test("preview code removes the whole mark for a caret and only the highlight for a selection", () => {
  const caret = previewFrom("`hello world`", "<p><code>hello world</code></p>");
  caretIn(caret.preview, 6);
  press(caret.editor, "code");
  assert.equal(caret.textarea.value, "hello world");

  const partial = previewFrom("`Paint the door`", "<p><code>Paint the door</code></p>");
  const text = partial.preview.querySelector("code").firstChild;
  const range = partial.preview.ownerDocument.createRange();
  range.setStart(text, "Paint ".length);
  range.setEnd(text, "Paint the".length);
  const selection = partial.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  press(partial.editor, "code");
  assert.equal(partial.textarea.value, "`Paint` the `door`");
});

test("preview bold makes a mixed highlight one bold span", () => {
  const box = previewFrom("hello **world**", "<p>hello <strong>world</strong></p>");
  const paragraph = box.preview.querySelector("p");
  const range = box.preview.ownerDocument.createRange();
  range.setStart(paragraph, 0);
  range.setEnd(paragraph, paragraph.childNodes.length);
  const selection = box.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  press(box.editor, "bold");
  assert.equal(box.textarea.value, "**hello world**");
});

test("preview quote removes quotes and leaves plain lines plain", () => {
  const box = previewFrom("Paint the door\n\n> Sand the frame", "<p>Paint the door</p><blockquote><p>Sand the frame</p></blockquote>");
  selectContents(box.preview);
  press(box.editor, "quote");
  assert.equal(box.textarea.value, "Paint the door\n\nSand the frame");
});

test("preview link edits the whole link, and two links do nothing", () => {
  const one = previewFrom("See [the door](url) today", "<p>See <a href=\"url\">the door</a> today</p>");
  selectContents(one.preview);
  press(one.editor, "link");
  const dialog = one.window.document.querySelector(".keel-md__link-dialog");
  assert.equal(dialog.open, true);
  assert.equal(dialog.querySelector("[name='text']").value, "the door");
  assert.equal(dialog.querySelector("[name='link']").value, "url");
  dialog.close("cancel");
  assert.equal(one.textarea.value, "See [the door](url) today");
  selectContents(one.preview);
  press(one.editor, "link");
  dialog.querySelector("[name='text']").value = "the frame";
  dialog.querySelector("[name='link']").value = "https://example.test";
  dialog.close("ok");
  assert.equal(one.textarea.value, "See [the frame](https://example.test) today");

  const removed = previewFrom("See [the door](url) today", "<p>See <a href=\"url\">the door</a> today</p>");
  selectContents(removed.preview);
  press(removed.editor, "link");
  removed.window.document.querySelector(".keel-md__link-dialog").close("remove");
  assert.equal(removed.textarea.value, "See the door today");

  const partial = previewFrom("[Paint the door](url)", "<p><a href=\"url\">Paint the door</a></p>");
  const text = partial.preview.querySelector("a").firstChild;
  const range = partial.preview.ownerDocument.createRange();
  range.setStart(text, "Paint ".length);
  range.setEnd(text, "Paint the".length);
  const selection = partial.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  press(partial.editor, "link");
  const partialDialog = partial.window.document.querySelector(".keel-md__link-dialog");
  assert.equal(partialDialog.querySelector("[name='text']").value, "Paint the door");
  partialDialog.close("cancel");

  const two = previewFrom(
    "See [the door](url) and [the frame](url)",
    "<p>See <a href=\"url\">the door</a> and <a href=\"url\">the frame</a></p>",
  );
  selectContents(two.preview);
  press(two.editor, "link");
  const twoDialog = two.window.document.querySelector(".keel-md__link-dialog");
  assert.equal(twoDialog, null);
  assert.equal(two.textarea.value, "See [the door](url) and [the frame](url)");
});

test("preview unbold leaves text already written and only turns the mark off afterward", () => {
  const box = previewFrom("hello **world**", "<p>hello <strong>world</strong></p>");
  caretIn(box.preview, "hello world".length);
  press(box.editor, "bold");
  assert.equal(box.textarea.value, "hello **world**");
});

test("a resting field opens the editor on the text and closes it from cancel", async () => {
  const dom = new JSDOM(
    `<!doctype html><body><form>
      <span class="keel-md" data-keel-markdown data-keel-md-rest>
        <div class="keel-md__face keel-markdown" data-keel-md-face tabindex="0"><p>See <a href="https://example.com/docs">docs</a></p></div>
        <span class="keel-md__bar">
          <button type="button" data-keel-md-tab="write">Write</button>
          <button type="button" data-keel-md-tab="preview">Preview</button>
          <button type="button" data-keel-md="bold">B</button>
        </span>
        <textarea>See [docs](https://example.com/docs)</textarea>
        <span class="keel-md__preview keel-markdown" hidden></span>
        <button class="keel-md__cancel" type="reset">Cancel</button>
        <button class="keel-md__save" type="submit">Save</button>
      </span>
    </form></body>`,
    { url: "http://127.0.0.1/", pretendToBeVisual: true, runScripts: "dangerously" },
  );
  const { window } = dom;
  for (const file of ["assets/js/csrf.js", "assets/js/markdown-source.js", "assets/js/markdown-field.js"]) {
    const script = window.document.createElement("script");
    script.textContent = fs.readFileSync(path.join(root, file), "utf8");
    window.document.body.appendChild(script);
  }
  const editor = window.document.querySelector("[data-keel-markdown]");
  const face = editor.querySelector("[data-keel-md-face]");
  assert.equal(editor.classList.contains("is-editing"), false);
  face.querySelector("a").click();
  assert.equal(editor.classList.contains("is-editing"), false);
  face.click();
  assert.equal(editor.classList.contains("is-editing"), true);
  editor.querySelector(".keel-md__cancel").click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(editor.classList.contains("is-editing"), false);
  face.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  assert.equal(editor.classList.contains("is-editing"), true);
});

function editingPreview(html) {
  const box = previewFrom("", html);
  box.preview.contentEditable = "true";
  return box;
}

test("preview renders a heading as soon as the typed Markdown is a heading", () => {
  const box = editingPreview("");
  box.preview.textContent = "# Hello World";
  caretIn(box.preview, "# Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "# Hello World");
  assert.equal(box.preview.querySelector("h1").textContent, "Hello World");
  assert.equal(box.preview.querySelector("p"), null);
});

test("preview starts a heading when the space after the marker is typed", () => {
  const box = editingPreview("");
  box.preview.textContent = "# ";
  caretIn(box.preview, "# ".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(Boolean(box.preview.querySelector("h1")), true);
  assert.equal(box.textarea.value, "#");
  box.preview.querySelector("h1").textContent = "Hello World";
  caretIn(box.preview, "Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("h1").textContent, "Hello World");
  assert.equal(box.textarea.value, "# Hello World");
});

test("preview starts a quote when the space after the marker is typed", () => {
  const box = editingPreview("");
  box.preview.textContent = "> ";
  caretIn(box.preview, "> ".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(Boolean(box.preview.querySelector("blockquote")), true);
  box.preview.querySelector("blockquote p").textContent = "I am a quote";
  caretIn(box.preview, "I am a quote".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "> I am a quote");
});

test("preview starts a bullet when the space after the marker is typed", () => {
  const box = editingPreview("");
  box.preview.textContent = "-";
  caretIn(box.preview, 1);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("ul"), null);
  box.preview.textContent = "- ";
  caretIn(box.preview, "- ".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(Boolean(box.preview.querySelector("ul li")), true);
  assert.equal(box.textarea.value, "-");
  box.preview.querySelector("li").textContent = "Hello World";
  caretIn(box.preview, "Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("li").textContent, "Hello World");
  assert.equal(box.textarea.value, "- Hello World");
});

test("preview starts a numbered item when the space after the marker is typed", () => {
  const box = editingPreview("");
  box.preview.textContent = "1.";
  caretIn(box.preview, 2);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("ol"), null);
  box.preview.textContent = "1. ";
  caretIn(box.preview, "1. ".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(Boolean(box.preview.querySelector("ol li")), true);
  assert.equal(box.textarea.value, "1.");
  box.preview.querySelector("li").textContent = "Hello World";
  caretIn(box.preview, "Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("li").textContent, "Hello World");
  assert.equal(box.textarea.value, "1. Hello World");
});

test("preview renders italic from a single asterisk or an underscore", () => {
  const starred = editingPreview("<p>*hello*</p>");
  caretIn(starred.preview, "*hello*".length);
  starred.preview.dispatchEvent(new starred.window.Event("input", { bubbles: true }));
  assert.equal(starred.preview.querySelector("em").textContent, "hello");
  assert.equal(starred.textarea.value, "*hello*");

  const box = editingPreview("<p>_hello_</p>");
  caretIn(box.preview, "_hello_".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("em").textContent, "hello");
  assert.equal(box.textarea.value, "*hello*");
});

test("preview renders a code span when the closing backtick completes it", () => {
  const box = editingPreview("<p>`code</p>");
  caretIn(box.preview, "`code".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("code"), null);
  box.preview.querySelector("p").textContent = "`code`";
  caretIn(box.preview, "`code`".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "`code`");
  assert.equal(box.preview.querySelector("code").textContent, "code");
});

test("preview keeps the code mark in the source when the span is typed on its own", () => {
  const box = editingPreview("");
  box.preview.textContent = "`code`";
  caretIn(box.preview, "`code`".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "`code`");
  assert.equal(box.preview.querySelector("code").textContent, "code");
});

test("preview keeps text after a closed code span outside the code", () => {
  const box = editingPreview("<p>`code`</p>");
  caretIn(box.preview, "`code`".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  const code = box.preview.querySelector("code");
  const selection = box.window.getSelection();
  assert.equal(code.contains(selection.anchorNode), false);
  const after = code.nextSibling;
  assert.equal(after.nodeType, box.window.Node.TEXT_NODE);
  after.textContent = " more";
  caretIn(box.preview, "code more".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("code").textContent, "code");
  assert.equal(box.textarea.value, "`code` more");
});

test("preview renders a heading typed on its own line after a paragraph", () => {
  const box = editingPreview("<p>faweff<br># Hello World</p>");
  caretIn(box.preview, "faweff# Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("h1").textContent, "Hello World");
  assert.equal(box.preview.querySelector("p").textContent, "faweff");
  assert.equal(box.textarea.value, "faweff\n\n# Hello World");
});

test("preview renders a heading when the space after the marker is a non-breaking space", () => {
  const box = editingPreview("<p>faweff<br>#\u00a0Hello World</p>");
  caretIn(box.preview, "faweff#\u00a0Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("h1").textContent, "Hello World");
  assert.equal(box.textarea.value, "faweff\n\n# Hello World");
});

test("preview enter still splits a heading after typed Markdown becomes one", () => {
  const box = editingPreview("");
  box.preview.textContent = "# Hello World";
  caretIn(box.preview, "# Hello World".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  caretIn(box.preview, "Hello ".length);
  enter(box.preview);
  assert.equal(box.textarea.value, "# Hello\nWorld");
  assert.equal(box.preview.querySelector("h1").textContent.trim(), "Hello");
  assert.equal(box.preview.querySelector("p").textContent, "World");
});

test("preview renders a fenced code block when the closing fence is typed", () => {
  const box = editingPreview("<p>```<br># Hello<br>- item<br>```</p>");
  caretIn(box.preview, "```# Hello- item```".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(Boolean(box.preview.querySelector("pre code")), true);
  assert.equal(box.preview.querySelector("pre code").textContent, "# Hello\n- item");
  assert.equal(box.preview.querySelector("h1"), null);
  assert.equal(box.preview.querySelector("ul"), null);
  assert.equal(box.textarea.value, "```\n# Hello\n- item\n```");
});

test("preview leaves heading and list markers alone inside an open fence", () => {
  const box = editingPreview("<p>```<br># Hello</p>");
  caretIn(box.preview, "```# Hello".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("h1"), null);
  assert.equal(box.preview.querySelector("pre"), null);
  assert.match(box.preview.textContent, /# Hello/);
});

test("preview right arrow leaves a trailing code block from its end", () => {
  const box = previewFrom("```\none\ntwo\n```", "<pre><code>one\ntwo\n</code></pre>");
  const text = box.preview.querySelector("code").firstChild;
  const range = box.preview.ownerDocument.createRange();
  range.setStart(text, text.textContent.length);
  range.collapse(true);
  const selection = box.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  arrowRight(box.preview);
  const caret = box.window.getSelection().anchorNode;
  assert.equal(box.preview.querySelector("pre").contains(caret), false);
  assert.equal(box.preview.contains(caret), true);
});

test("preview right arrow stays in a code block when the caret is not at the end", () => {
  const box = previewFrom("```\none\ntwo\n```", "<pre><code>one\ntwo\n</code></pre>");
  const text = box.preview.querySelector("code").firstChild;
  const range = box.preview.ownerDocument.createRange();
  range.setStart(text, 1);
  range.collapse(true);
  const selection = box.window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  arrowRight(box.preview);
  const caret = box.window.getSelection().anchorNode;
  assert.equal(box.preview.querySelector("pre").contains(caret), true);
});

test("preview code fences a highlight that covers more than one line", () => {
  const box = previewFrom("one\ntwo", "<p>one<br>\ntwo</p>");
  selectContents(box.preview);
  press(box.editor, "code");
  assert.equal(box.preview.querySelector("pre code").textContent, "one\ntwo");
  assert.equal(box.preview.querySelectorAll("code").length, 1);
  assert.equal(box.textarea.value, "```\none\ntwo\n```");
});

test("preview leaves ordinary typing in the current paragraph", () => {
  const box = editingPreview("<p>Hello</p>");
  box.preview.querySelector("p").textContent = "Hello there";
  caretIn(box.preview, "Hello there".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "Hello there");
  assert.equal(box.preview.querySelectorAll("p").length, 1);
  assert.equal(box.preview.querySelector("h1"), null);
});

test("preview table button inserts a table and writes the source", () => {
  const box = previewFrom("", "<p><br></p>");
  box.preview.contentEditable = "true";
  press(box.editor, "table");
  assert.equal(box.preview.querySelectorAll("th").length, 2);
  assert.equal(box.preview.querySelector("table td") !== null, true);
  assert.match(box.textarea.value, /\| Header \| Header \|/);
  assert.match(box.textarea.value, /\| --- \| --- \|/);
});

test("preview keeps table alignment and escaped pipes in the source", () => {
  const box = previewFrom(
    "| L | C | R |\n| :--- | :---: | ---: |\n| a \\| b | c | d |",
    '<table><thead><tr><th align="left">L</th><th align="center">C</th><th align="right">R</th></tr></thead><tbody><tr><td align="left">a | b</td><td align="center">c</td><td align="right">d</td></tr></tbody></table>',
  );
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.match(box.textarea.value, /\| :--- \| :---: \| ---: \|/);
  assert.match(box.textarea.value, /a \\| b/);
});

test("preview renders a table when the delimiter row is finished", () => {
  const box = editingPreview("");
  box.preview.innerHTML = "<p>| a | b |<br>| --- | --- |</p>";
  caretIn(box.preview, "| a | b || --- | --- |".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("table th").textContent, "a");
  assert.equal(box.textarea.value, "| a | b |\n| --- | --- |");
});

test("preview keeps task markers and toggles the checkbox into the source", () => {
  const box = previewFrom(
    "- [ ] Paint\n- [x] Sand",
    '<ul><li><input type="checkbox">Paint</li><li><input type="checkbox" checked>Sand</li></ul>',
  );
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "- [ ] Paint\n- [x] Sand");
  const first = box.preview.querySelector("input");
  first.checked = true;
  first.dispatchEvent(new box.window.Event("change", { bubbles: true }));
  assert.equal(box.textarea.value, "- [x] Paint\n- [x] Sand");
});

test("preview keeps a nested task under its parent item", () => {
  const box = previewFrom(
    "- parent\n    - [ ] child",
    '<ul><li>parent<ul><li><input type="checkbox">child</li></ul></li></ul>',
  );
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "- parent\n    - [ ] child");
});

test("preview turns a finished checkbox marker into a checkbox", () => {
  const box = editingPreview("<p>Please [ ] Paint</p>");
  caretIn(box.preview, "Please [ ] ".length);
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.preview.querySelector("input").checked, false);
  assert.equal(box.textarea.value, "Please [ ] Paint");
  const tight = editingPreview("<p>[ ]Paint</p>");
  caretIn(tight.preview, "[ ]Paint".length);
  tight.preview.dispatchEvent(new tight.window.Event("input", { bubbles: true }));
  assert.equal(tight.preview.querySelector("input"), null);
  assert.equal(tight.textarea.value, "[ ]Paint");
});

test("preview checkbox button inserts an unchecked marker", () => {
  const box = previewFrom("", "<p><br></p>");
  box.preview.contentEditable = "true";
  press(box.editor, "checkbox");
  assert.equal(box.preview.querySelector("input").checked, false);
  assert.match(box.textarea.value, /\[ \]/);
});

test("preview checkbox button writes the marker from an empty preview", () => {
  const box = previewFrom("", "");
  box.preview.contentEditable = "true";
  press(box.editor, "checkbox");
  assert.equal(box.preview.querySelector("p input").checked, false);
  assert.equal(box.textarea.value, "[ ]");
  box.preview.querySelector("p").appendChild(box.window.document.createTextNode("Paint"));
  box.preview.dispatchEvent(new box.window.Event("input", { bubbles: true }));
  assert.equal(box.textarea.value, "[ ] Paint");
});

test("check stays inactive until the text differs from what was loaded", () => {
  const { editor, textarea } = boot("Saved coats");
  const save = editor.querySelector(".keel-md__save");
  assert.equal(save.disabled, true);
  textarea.value = "Changed coats";
  textarea.dispatchEvent(new editor.ownerDocument.defaultView.Event("input", { bubbles: true }));
  assert.equal(save.disabled, false);
  textarea.value = "Saved coats";
  textarea.dispatchEvent(new editor.ownerDocument.defaultView.Event("input", { bubbles: true }));
  assert.equal(save.disabled, true);
});
