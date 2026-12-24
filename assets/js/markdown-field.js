// Write / Preview for the Markdown fields. Write keeps the source. Preview
// shows that source rendered and still accepts edits, which are written back
// into the source. After a Preview edit, completed Markdown is replaced with
// the formatted element. Typing "# " starts a heading, typing "> " starts a
// quote, and "*italic*" or "_italic_" becomes italic. The rest of Preview stays in place.
// The toolbar toggles the same syntax the server renders,
// and a button stays highlighted while the caret is in that formatting.
// A field with Check and Cancel rests on the rendered text. Clicking that
// text opens this editor, and Check or Cancel closes it. The rendered text
// is not shown above the open editor. Without this script the textarea and
// the "Markdown is supported" note stay, and the bar and the resting text
// stay hidden.
(() => {
  const editors = document.querySelectorAll("[data-keel-markdown]");
  if (!editors.length) {
    return;
  }
  document.documentElement.setAttribute("data-keel-md", "on");
  for (const editor of editors) {
    bindEditor(editor);
  }
  document.addEventListener("selectionchange", () => {
    for (const editor of editors) {
      refreshState(editor);
    }
  });

  function bindEditor(editor) {
    const textarea = editor.querySelector("textarea");
    const preview = editor.querySelector(".keel-md__preview");
    const writeTab = editor.querySelector("[data-keel-md-tab='write']");
    const previewTab = editor.querySelector("[data-keel-md-tab='preview']");
    if (!textarea || !preview || !writeTab || !previewTab) {
      return;
    }
    const label = textarea.id && document.querySelector(`label[for="${CSS.escape(textarea.id)}"]`);
    preview.setAttribute("role", "textbox");
    preview.setAttribute("aria-multiline", "true");
    if (label) {
      preview.setAttribute("aria-label", label.textContent.trim());
    }
    if (textarea.getAttribute("placeholder")) {
      preview.dataset.placeholder = textarea.getAttribute("placeholder");
    }
    const bar = editor.querySelector(".keel-md__bar");
    let caret = null;
    if (bar) {
      bar.addEventListener("mousedown", (event) => {
        event.preventDefault();
        caret = null;
        const selection = window.getSelection();
        if (document.activeElement === textarea) {
          caret = { kind: "write", start: textarea.selectionStart, end: textarea.selectionEnd };
        } else if (selection && selection.rangeCount && preview.contains(selection.anchorNode)) {
          caret = { kind: "preview", range: selection.getRangeAt(0).cloneRange() };
        }
      });
    }
    const face = editor.querySelector("[data-keel-md-face]");
    if (face) {
      face.addEventListener("click", (event) => {
        if (event.target.closest && event.target.closest("a")) {
          return;
        }
        openEditor(editor, textarea);
      });
      face.addEventListener("keydown", (event) => {
        if (event.target !== face || (event.key !== "Enter" && event.key !== " ")) {
          return;
        }
        event.preventDefault();
        openEditor(editor, textarea);
      });
    }
    const form = editor.closest("form");
    if (form && editor.querySelector(".keel-md__save")) {
      form.addEventListener("submit", () => {
        if (editor.classList.contains("is-preview")) {
          syncPreview(textarea, preview);
        }
      });
      form.addEventListener("reset", () => {
        window.setTimeout(() => {
          if (editor.hasAttribute("data-keel-md-rest")) {
            closeEditor(editor);
          } else if (editor.classList.contains("is-preview")) {
            showPreview(editor, textarea, preview);
          }
          refreshSave(editor, textarea);
        }, 0);
      });
      textarea.addEventListener("invalid", () => showWrite(editor, textarea));
    }
    textarea.addEventListener("input", () => refreshSave(editor, textarea));
    writeTab.addEventListener("click", () => showWrite(editor, textarea));
    previewTab.addEventListener("click", () => showPreview(editor, textarea, preview));
    preview.addEventListener("compositionstart", () => {
      editor.dataset.keelMdCompose = "on";
    });
    preview.addEventListener("compositionend", () => {
      editor.dataset.keelMdCompose = "";
      promoteCompletedSyntax(preview);
      syncPreview(textarea, preview);
      refreshState(editor);
    });
    preview.addEventListener("input", () => {
      if (editor.dataset.keelMdCompose !== "on") {
        promoteCompletedSyntax(preview);
      }
      syncPreview(textarea, preview);
      refreshState(editor);
    });
    preview.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight" && !event.shiftKey && !event.altKey && !event.ctrlKey && !event.metaKey) {
        leaveTrailingFence(preview, event);
        return;
      }
      if (event.key !== "Enter" || event.shiftKey) {
        return;
      }
      const selection = window.getSelection();
      const node = selection && selection.anchorNode;
      if (!selection || !selection.isCollapsed || !node || !preview.contains(node)) {
        return;
      }
      const heading = closestTag(node, "h1,h2,h3,h4,h5,h6");
      if (heading && preview.contains(heading)) {
        event.preventDefault();
        splitAfterCaret(heading, "p");
        syncPreview(textarea, preview);
        refreshSave(editor, textarea);
        return;
      }
      const item = closestTag(node, "li");
      if (item && preview.contains(item)) {
        event.preventDefault();
        if (atBlockStart(item)) {
          liftListItem(item);
        } else {
          splitAfterCaret(item, "li");
        }
        syncPreview(textarea, preview);
        refreshSave(editor, textarea);
        return;
      }
      const quote = closestTag(node, "blockquote");
      if (quote && preview.contains(quote)) {
        event.preventDefault();
        enterInQuote(quote);
        syncPreview(textarea, preview);
        refreshSave(editor, textarea);
        return;
      }
      if (closestTag(node, "pre")) {
        return;
      }
      event.preventDefault();
      document.execCommand("insertLineBreak");
    });
    preview.addEventListener("click", (event) => {
      const anchor = event.target.closest && event.target.closest("a");
      if (anchor && preview.contains(anchor)) {
        event.preventDefault();
      }
    });
    preview.addEventListener("change", (event) => {
      const box = event.target;
      if (!box || box.tagName !== "INPUT" || box.type !== "checkbox" || !preview.contains(box)) {
        return;
      }
      syncPreview(textarea, preview);
      refreshState(editor);
    });
    for (const button of editor.querySelectorAll("[data-keel-md]")) {
      button.addEventListener("click", () => {
        const action = button.getAttribute("data-keel-md");
        if (editor.classList.contains("is-preview")) {
          const opened = applyPreview(preview, action, caret);
          syncPreview(textarea, preview);
          if (opened !== "dialog") {
            preview.focus();
          }
        } else {
          restoreCaret(caret, textarea);
          applyWrite(textarea, action);
          textarea.focus();
        }
        refreshState(editor);
      });
    }
    refreshState(editor);
  }

  function openEditor(editor, textarea) {
    editor.classList.add("is-editing");
    showWrite(editor, textarea);
  }

  function closeEditor(editor) {
    editor.classList.remove("is-editing", "is-preview");
    const preview = editor.querySelector(".keel-md__preview");
    if (preview) {
      preview.hidden = true;
      preview.contentEditable = "false";
    }
    markTabs(editor, "write");
  }

  function showWrite(editor, textarea) {
    editor.dataset.keelMdRender = String(Number(editor.dataset.keelMdRender || "0") + 1);
    editor.classList.remove("is-preview");
    const preview = editor.querySelector(".keel-md__preview");
    if (preview) {
      preview.hidden = true;
      preview.contentEditable = "false";
    }
    markTabs(editor, "write");
    textarea.focus();
    refreshState(editor);
  }

  function showPreview(editor, textarea, preview) {
    editor.dataset.keelMdHold = "on";
    editor.dataset.keelMdRender = String(Number(editor.dataset.keelMdRender || "0") + 1);
    editor.classList.add("is-preview");
    markTabs(editor, "preview");
    preview.hidden = false;
    preview.contentEditable = "true";
    preview.classList.remove("is-blank");
    preview.textContent = "Preview…";
    const seq = editor.dataset.keelMdRender;
    requestPreview(textarea.value)
      .then((html) => {
        if (html === null || seq !== editor.dataset.keelMdRender || !editor.classList.contains("is-preview")) {
          if (html === null && seq === editor.dataset.keelMdRender) {
            preview.textContent = "Preview is unavailable.";
            preview.contentEditable = "false";
          }
          return;
        }
        paintPreview(preview, textarea.value, html);
        preview.focus();
      })
      .catch(() => {
        if (seq !== editor.dataset.keelMdRender) {
          return;
        }
        preview.textContent = "Preview is unavailable.";
        preview.contentEditable = "false";
      })
      .finally(() => {
        if (seq === editor.dataset.keelMdRender) {
          editor.dataset.keelMdHold = "";
          refreshState(editor);
        }
      });
  }

  function requestPreview(source) {
    if (typeof fetch !== "function") {
      return Promise.resolve(null);
    }
    const body = new FormData();
    body.set("body", source);
    return fetch("/web/markdown/preview", {
      method: "POST",
      body,
      credentials: "same-origin",
      headers: keelCsrfHeaders(),
    }).then((response) => {
      if (!response.ok || response.headers.get("X-Keel-Markdown") !== "preview") {
        return null;
      }
      return response.text();
    });
  }

  function paintPreview(preview, source, html) {
    if (!source.trim()) {
      preview.innerHTML = "";
    } else {
      preview.innerHTML = html;
    }
    armTaskBoxes(preview);
    markBlank(preview);
  }

  // Completed Markdown in the current text becomes the formatted element.
  // The rest of Preview stays as it is, so Enter and ordinary typing stay
  // inside the rendered field instead of reloading it as a second source box.
  function promoteCompletedSyntax(preview) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount || !selection.isCollapsed || !selection.anchorNode) {
      return;
    }
    const node = selection.anchorNode;
    if (!preview.contains(node) || node.nodeType !== Node.TEXT_NODE) {
      return;
    }
    normalizeCaretText(node);
    if (closestTag(node, "code, pre, a")) {
      return;
    }
    if (promoteFence(preview, selection)) {
      return;
    }
    if (insideOpenFence(preview, selection) || (node.textContent || "").includes("```")) {
      return;
    }
    if (promoteTable(preview, selection) || appendTableRow(preview, selection)) {
      return;
    }
    if (promoteCheckbox(node, selection.anchorOffset)) {
      return;
    }
    if (promoteInline(node, selection.anchorOffset)) {
      return;
    }
    promoteBlock(node, preview);
  }

  function normalizeCaretText(node) {
    if (!node.textContent.includes("\u200b")) {
      return;
    }
    const selection = node.ownerDocument.defaultView.getSelection();
    const offset = selection.anchorNode === node ? selection.anchorOffset : node.textContent.length;
    const removed = (node.textContent.slice(0, offset).match(/\u200b/g) || []).length;
    node.textContent = node.textContent.replace(/\u200b/g, "");
    if (selection.anchorNode !== node) {
      return;
    }
    const range = node.ownerDocument.createRange();
    range.setStart(node, Math.max(0, Math.min(node.textContent.length, offset - removed)));
    range.collapse(true);
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function promoteInline(node, caret) {
    const text = node.textContent.replace(/\u200b/g, "");
    const patterns = [
      { re: /`([^`\n]+)`/g, tag: "code" },
      { re: /\*\*([^*\n]+)\*\*/g, tag: "strong" },
      { re: /(^|[^*])\*([^*\n]+)\*(?!\*)/g, tag: "em", group: 2 },
      { re: /(^|[^_])_([^_\n]+)_(?!_)/g, tag: "em", group: 2 },
      { re: /\[([^\]\n]+)\]\(([^)\n]+)\)/g, tag: "a" },
    ];
    for (const pattern of patterns) {
      const match = matchAtCaret(text, caret, pattern.re);
      if (!match) {
        continue;
      }
      const start = match.index + (pattern.group ? match[1].length : 0);
      const end = match.index + match[0].length;
      const inner = pattern.group ? match[pattern.group] : match[1];
      const element = node.ownerDocument.createElement(pattern.tag);
      if (pattern.tag === "a") {
        element.setAttribute("href", match[2]);
        element.textContent = match[1];
      } else {
        element.textContent = inner;
      }
      replaceTextRange(node, start, end, element);
      return true;
    }
    return false;
  }

  function matchAtCaret(text, caret, pattern) {
    pattern.lastIndex = 0;
    let match = pattern.exec(text);
    while (match) {
      const start = match.index;
      const end = start + match[0].length;
      if (caret >= start && caret <= end) {
        return match;
      }
      if (pattern.lastIndex === match.index) {
        pattern.lastIndex += 1;
      }
      match = pattern.exec(text);
    }
    return null;
  }

  function replaceTextRange(node, start, end, element) {
    const before = node.textContent.slice(0, start);
    const after = node.textContent.slice(end);
    const parent = node.parentNode;
    const fragment = node.ownerDocument.createDocumentFragment();
    if (before) {
      fragment.appendChild(node.ownerDocument.createTextNode(before));
    }
    fragment.appendChild(element);
    if (after) {
      fragment.appendChild(node.ownerDocument.createTextNode(after));
    }
    if (parent.classList && parent.classList.contains("keel-md__preview")) {
      const paragraph = node.ownerDocument.createElement("p");
      paragraph.appendChild(fragment);
      parent.replaceChild(paragraph, node);
    } else {
      parent.replaceChild(fragment, node);
    }
    placeCaretAfter(element);
  }

  function promoteBlock(node, preview) {
    if (closestTag(node, "h1,h2,h3,h4,h5,h6,blockquote,li,pre")) {
      return;
    }
    const parent = node.parentNode;
    if (!parent || (parent !== preview && !/^(P|DIV)$/.test(parent.tagName))) {
      return;
    }
    const bounds = lineBounds(node);
    if (lineHasMarkup(bounds.start, bounds.end)) {
      return;
    }
    const raw = lineText(bounds.start, bounds.end);
    const built = blockFromLine(preview, raw);
    if (!built) {
      return;
    }
    replaceLine(preview, bounds, built.element);
    placeCaretAtEnd(built.caret);
  }

  function lineBounds(node) {
    let start = node;
    while (start.previousSibling && start.previousSibling.nodeName !== "BR") {
      start = start.previousSibling;
    }
    let end = node.nextSibling;
    while (end && end.nodeName !== "BR") {
      end = end.nextSibling;
    }
    return { start, end };
  }

  function lineHasMarkup(start, end) {
    let node = start;
    while (node && node !== end) {
      if (node.nodeType === Node.ELEMENT_NODE && node.nodeName !== "BR") {
        return true;
      }
      node = node.nextSibling;
    }
    return false;
  }

  function lineText(start, end) {
    let text = "";
    let node = start;
    while (node && node !== end) {
      text += node.textContent || "";
      node = node.nextSibling;
    }
    return text.replace(/\u200b/g, "").replace(/\u00a0/g, " ").replace(/\n/g, "");
  }

  function blockFromLine(preview, raw) {
    const heading = raw.match(/^(#{1,6})[ \t]+(.*)$/);
    if (heading) {
      const element = preview.ownerDocument.createElement("h" + heading[1].length);
      setBlockText(element, heading[2]);
      return { element, caret: element };
    }
    const quote = raw.match(/^>[ \t]+(.*)$/);
    if (quote) {
      const element = preview.ownerDocument.createElement("blockquote");
      const paragraph = preview.ownerDocument.createElement("p");
      setBlockText(paragraph, quote[1]);
      element.appendChild(paragraph);
      return { element, caret: paragraph };
    }
    const bullet = raw.match(/^[-*][ \t]+(.*)$/);
    if (bullet) {
      const list = listBlock(preview, "ul", bullet[1].trim());
      return { element: list, caret: list.querySelector("li") };
    }
    const numbered = raw.match(/^\d+\.[ \t]+(.*)$/);
    if (numbered) {
      const list = listBlock(preview, "ol", numbered[1].trim());
      return { element: list, caret: list.querySelector("li") };
    }
    return null;
  }

  function replaceLine(preview, bounds, element) {
    const parent = bounds.start.parentNode;
    const doc = preview.ownerDocument;
    const leadBreak = bounds.start.previousSibling && bounds.start.previousSibling.nodeName === "BR" ? bounds.start.previousSibling : null;
    const trailBreak = bounds.end && bounds.end.nodeName === "BR" ? bounds.end : null;
    const before = doc.createDocumentFragment();
    let cursor = parent.firstChild;
    const beforeStop = leadBreak || bounds.start;
    while (cursor && cursor !== beforeStop) {
      const next = cursor.nextSibling;
      before.appendChild(cursor);
      cursor = next;
    }
    const after = doc.createDocumentFragment();
    cursor = trailBreak ? trailBreak.nextSibling : bounds.end;
    while (cursor) {
      const next = cursor.nextSibling;
      after.appendChild(cursor);
      cursor = next;
    }
    while (parent.firstChild) {
      parent.firstChild.remove();
    }
    const beforeHas = fragmentHasContent(before);
    const afterHas = fragmentHasContent(after);
    if (parent === preview) {
      parent.appendChild(before);
      if (leadBreak && beforeHas) {
        parent.appendChild(doc.createElement("br"));
      }
      parent.appendChild(element);
      if (trailBreak && afterHas) {
        parent.appendChild(doc.createElement("br"));
      }
      parent.appendChild(after);
      return;
    }
    const tag = parent.tagName.toLowerCase();
    if (!beforeHas && !afterHas) {
      parent.replaceWith(element);
      return;
    }
    if (beforeHas) {
      parent.appendChild(before);
      parent.after(element);
    } else {
      parent.replaceWith(element);
    }
    if (afterHas) {
      const rest = doc.createElement(tag);
      rest.appendChild(after);
      element.after(rest);
    }
  }

  function fragmentHasContent(fragment) {
    const probe = fragment.ownerDocument.createElement("div");
    probe.appendChild(fragment.cloneNode(true));
    return !!probe.textContent.replace(/\u200b/g, "").trim() || !!probe.querySelector("br, img, ul, ol, blockquote, pre, hr, table");
  }

  function setBlockText(element, text) {
    const value = text.replace(/\s+$/, "");
    if (value) {
      element.textContent = value;
      return;
    }
    element.appendChild(element.ownerDocument.createTextNode("\u200b"));
  }

  function listBlock(preview, tag, text) {
    const list = preview.ownerDocument.createElement(tag);
    const item = preview.ownerDocument.createElement("li");
    setBlockText(item, text);
    list.appendChild(item);
    return list;
  }

  function promoteCheckbox(node, caret) {
    const text = (node.textContent || "").replace(/\u200b/g, "").replace(/\u00a0/g, " ");
    const pattern = /\[([ xX])\][ \t]+/g;
    let match = pattern.exec(text);
    while (match) {
      const start = match.index;
      const end = start + match[0].length;
      if (caret >= start && caret <= end) {
        const box = node.ownerDocument.createElement("input");
        box.type = "checkbox";
        box.checked = match[1] !== " ";
        box.contentEditable = "false";
        replaceTextRange(node, start, end, box);
        return true;
      }
      match = pattern.exec(text);
    }
    return false;
  }

  function armTaskBoxes(root) {
    for (const box of root.querySelectorAll("input[type=checkbox]")) {
      box.contentEditable = "false";
    }
  }

  function leaveTrailingFence(preview, event) {
    const selection = window.getSelection();
    const node = selection && selection.anchorNode;
    if (!selection || !selection.isCollapsed || !node || !preview.contains(node)) {
      return;
    }
    const pre = closestTag(node, "pre");
    if (!pre || !preview.contains(pre) || !caretAtEndOfPre(pre, selection) || contentAfter(preview, pre)) {
      return;
    }
    event.preventDefault();
    placeCaretAfter(pre);
  }

  function caretAtEndOfPre(pre, selection) {
    const range = selection.getRangeAt(0);
    const rest = pre.ownerDocument.createRange();
    rest.selectNodeContents(pre);
    rest.setStart(range.endContainer, range.endOffset);
    const leftover = rest.toString().replace(/\u200b/g, "");
    return leftover === "" || leftover === "\n";
  }

  function contentAfter(preview, element) {
    const range = preview.ownerDocument.createRange();
    range.setStartAfter(element);
    range.setEnd(preview, preview.childNodes.length);
    const holder = preview.ownerDocument.createElement("div");
    holder.appendChild(range.cloneContents());
    return !!holder.textContent.replace(/\u200b/g, "").trim() || !!holder.querySelector("br, img, ul, ol, pre, blockquote, hr, table, h1, h2, h3, h4, h5, h6");
  }

  function placeCaretAfter(node) {
    let holder = node.nextSibling;
    if (!holder || holder.nodeType !== Node.TEXT_NODE) {
      holder = node.ownerDocument.createTextNode("\u200b");
      node.parentNode.insertBefore(holder, node.nextSibling);
    }
    const range = node.ownerDocument.createRange();
    const offset = holder.textContent.startsWith("\u200b") ? 1 : 0;
    range.setStart(holder, Math.min(offset, holder.textContent.length));
    range.collapse(true);
    const selection = node.ownerDocument.defaultView.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function placeCaretAtEnd(element) {
    const range = element.ownerDocument.createRange();
    range.selectNodeContents(element);
    range.collapse(false);
    const selection = element.ownerDocument.defaultView.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function markTabs(editor, mode) {
    for (const tab of editor.querySelectorAll("[data-keel-md-tab]")) {
      const selected = tab.getAttribute("data-keel-md-tab") === mode;
      tab.classList.toggle("is-selected", selected);
      tab.setAttribute("aria-selected", selected ? "true" : "false");
    }
  }

  function refreshState(editor) {
    const textarea = editor.querySelector("textarea");
    const state = editor.classList.contains("is-preview") ? previewState(editor) : writeState(textarea);
    for (const button of editor.querySelectorAll("[data-keel-md]")) {
      const on = !!state[button.getAttribute("data-keel-md")];
      button.setAttribute("aria-pressed", on ? "true" : "false");
    }
    if (textarea) {
      refreshSave(editor, textarea);
    }
  }

  function refreshSave(editor, textarea) {
    const save = editor.querySelector(".keel-md__save");
    if (!save) {
      return;
    }
    save.disabled = textarea.value === textarea.defaultValue;
  }

  function writeState(textarea) {
    if (!textarea || document.activeElement !== textarea || !window.KeelMarkdownSource) {
      return {};
    }
    return window.KeelMarkdownSource.state(textarea.value, textarea.selectionStart, textarea.selectionEnd);
  }

  function previewState(editor) {
    const preview = editor.querySelector(".keel-md__preview");
    const selection = window.getSelection();
    if (!preview || !selection || !selection.anchorNode || !preview.contains(selection.anchorNode)) {
      return {};
    }
    const node = selection.anchorNode;
    return {
      heading: !!closestTag(node, "h1,h2,h3,h4,h5,h6"),
      bold: !!closestTag(node, "strong, b"),
      italic: !!closestTag(node, "em, i"),
      quote: !!closestTag(node, "blockquote"),
      code: !!closestTag(node, "code,pre"),
      link: !!closestTag(node, "a"),
      bullet: !!closestTag(node, "ul"),
      number: !!closestTag(node, "ol"),
      table: !!closestTag(node, "table"),
      checkbox: !!(node.parentElement && node.parentElement.querySelector("input[type=checkbox]")),
    };
  }

  function applyWrite(textarea, action) {
    if (!window.KeelMarkdownSource) {
      return;
    }
    const next = window.KeelMarkdownSource.edit(textarea.value, textarea.selectionStart, textarea.selectionEnd, action);
    textarea.value = next.value;
    textarea.setSelectionRange(next.start, next.end);
  }

  function applyPreview(preview, action, caret) {
    preview.focus();
    if (caret && caret.kind === "preview") {
      const saved = window.getSelection();
      saved.removeAllRanges();
      saved.addRange(caret.range);
    }
    const selection = window.getSelection();
    const node = selection && selection.anchorNode;
    document.execCommand("styleWithCSS", false, false);
    if (action === "bold") {
      togglePreviewMark("bold", "strong, b", "strong");
    } else if (action === "italic") {
      togglePreviewMark("italic", "em, i", "em");
    } else if (action === "bullet") {
      togglePreviewList(preview, false);
    } else if (action === "number") {
      togglePreviewList(preview, true);
    } else if (action === "heading") {
      const heading = closestTag(node, "h1,h2,h3,h4,h5,h6");
      if (heading && preview.contains(heading)) {
        replaceWithParagraph(heading);
      } else {
        document.execCommand("formatBlock", false, "h2");
      }
    } else if (action === "quote") {
      togglePreviewQuote(preview);
    } else if (action === "code") {
      togglePreviewCode(preview);
    } else if (action === "link") {
      const opened = togglePreviewLink(preview);
      markBlank(preview);
      return opened ? "dialog" : undefined;
    } else if (action === "table") {
      insertPreviewTable(preview);
    } else if (action === "checkbox") {
      insertPreviewCheckbox(preview);
    }
    markBlank(preview);
  }

  // Bold and italic follow the tags the markdown source can store. A heading's
  // own weight is not bold: the browser would report it as bold and a click
  // would only change a style the source cannot keep.
  function togglePreviewMark(command, selector, tag) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount) {
      return;
    }
    const range = selection.getRangeAt(0);
    const existing = selectedMark(selection, selector);
    if (selection.isCollapsed) {
      if (existing) {
        leaveMark(existing);
      } else {
        insertEmptyMark(tag);
      }
      return;
    }
    const marks = marksInRange(range, selector);
    const sole = marks.length === 1 && rangeInside(range, marks[0]) ? marks[0] : null;
    if (sole) {
      removeMarkFromRange(sole, range);
      return;
    }
    wrapRangeUnifying(range, tag, selector);
  }

  function selectedMark(selection, selector) {
    const direct = closestTag(selection.anchorNode, selector);
    if (direct) {
      return direct;
    }
    if (selection.isCollapsed) {
      return null;
    }
    const range = selection.getRangeAt(0);
    const root = range.commonAncestorContainer;
    const scope = root.nodeType === Node.ELEMENT_NODE ? root : root.parentElement;
    if (!scope) {
      return null;
    }
    return [...scope.querySelectorAll(selector)].find((mark) => range.intersectsNode(mark)) || null;
  }

  function togglePreviewCode(preview) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount) {
      return;
    }
    const code = closestTag(selection.anchorNode, "code");
    const pre = closestTag(selection.anchorNode, "pre");
    if (code && (!pre || code.parentElement !== pre)) {
      if (selection.isCollapsed) {
        unwrapKeepCaret(code);
      } else if (rangeInside(selection.getRangeAt(0), code)) {
        removeMarkFromRange(code, selection.getRangeAt(0));
      } else {
        unwrap(code);
      }
      return;
    }
    if (pre && preview.contains(pre)) {
      unwrapKeepCaret(pre);
      return;
    }
    if (selection.isCollapsed) {
      insertEmptyMark("code");
      return;
    }
    const text = selectedPreviewText(selection);
    if (selectionHasLineBreak(selection, text)) {
      replaceSelectionWithFence(preview, selection, text);
      return;
    }
    document.execCommand("insertHTML", false, "<code>" + escapeHtml(text) + "</code>");
  }

  function selectedPreviewText(selection) {
    const range = selection.getRangeAt(0);
    return plainTextFromNode(range.cloneContents(), null, 0).replace(/\n$/, "");
  }

  function selectionHasLineBreak(selection, text) {
    if (text.indexOf("\n") !== -1) {
      return true;
    }
    const holder = selection.anchorNode.ownerDocument.createElement("div");
    holder.appendChild(selection.getRangeAt(0).cloneContents());
    return !!holder.querySelector("br, p, div, li, pre, blockquote, h1, h2, h3, h4, h5, h6");
  }

  function replaceSelectionWithFence(preview, selection, text) {
    const range = selection.getRangeAt(0);
    range.deleteContents();
    const pre = fenceElement(preview, text);
    range.insertNode(pre);
    liftFence(preview, pre);
    placeCaretAfter(pre);
  }

  function fenceElement(preview, text) {
    const pre = preview.ownerDocument.createElement("pre");
    const code = preview.ownerDocument.createElement("code");
    if (text) {
      code.textContent = text;
    } else {
      code.appendChild(preview.ownerDocument.createTextNode("\u200b"));
    }
    pre.appendChild(code);
    return pre;
  }

  function liftFence(preview, pre) {
    const parent = pre.parentNode;
    if (!parent || parent === preview) {
      return;
    }
    const leftover = parent.textContent.replace(pre.textContent, "").replace(/\u200b/g, "").trim();
    if (!leftover) {
      parent.replaceWith(pre);
    }
  }

  function isFenceOpen(text) {
    return /^```[^`]*$/.test(String(text || "").trim());
  }

  function isFenceClose(text) {
    return String(text || "").trim() === "```";
  }

  function fenceScan(lines, until) {
    let open = false;
    let openIndex = -1;
    for (let index = 0; index < until; index += 1) {
      const line = lines[index];
      if (line === "\u0000") {
        open = false;
        openIndex = -1;
        continue;
      }
      if (!open && isFenceOpen(line)) {
        open = true;
        openIndex = index;
      } else if (open && isFenceClose(line)) {
        open = false;
        openIndex = -1;
      }
    }
    return { open, openIndex };
  }

  function insideOpenFence(preview, selection) {
    const before = plainTextFromNode(preview, selection.anchorNode, selection.anchorOffset);
    const lines = before.split("\n");
    return fenceScan(lines, Math.max(0, lines.length - 1)).open;
  }

  function promoteFence(preview, selection) {
    const full = plainTextFromNode(preview, null, 0);
    const before = plainTextFromNode(preview, selection.anchorNode, selection.anchorOffset);
    const lines = full.split("\n");
    const caretLine = before.split("\n").length - 1;
    if (caretLine < 0 || caretLine >= lines.length || !isFenceClose(lines[caretLine])) {
      return false;
    }
    const scan = fenceScan(lines, caretLine);
    if (!scan.open || scan.openIndex < 0) {
      return false;
    }
    const body = lines.slice(scan.openIndex + 1, caretLine).join("\n").replace(/\u0000/g, "");
    const start = plainOffsetOfLine(full, scan.openIndex);
    const end = plainOffsetOfLine(full, caretLine) + lines[caretLine].length;
    const startPoint = pointAtPlainOffset(preview, start);
    const endPoint = pointAtPlainOffset(preview, end);
    if (!startPoint || !endPoint) {
      return false;
    }
    const range = preview.ownerDocument.createRange();
    range.setStart(startPoint.node, startPoint.offset);
    range.setEnd(endPoint.node, endPoint.offset);
    range.deleteContents();
    const pre = fenceElement(preview, body);
    range.insertNode(pre);
    liftFence(preview, pre);
    placeCaretAfter(pre);
    return true;
  }

  function plainOffsetOfLine(text, lineIndex) {
    const lines = text.split("\n");
    let offset = 0;
    for (let index = 0; index < lineIndex; index += 1) {
      offset += lines[index].length + 1;
    }
    return offset;
  }

  function plainTextFromNode(root, stopNode, stopOffset) {
    let text = "";
    let stopped = false;
    function emitBreak() {
      if (!stopped) {
        text += "\n";
      }
    }
    function walk(node, isRoot) {
      if (stopped || !node) {
        return;
      }
      if (node.nodeType === Node.TEXT_NODE) {
        const raw = node.nodeValue || "";
        if (stopNode === node) {
          text += raw.slice(0, stopOffset).replace(/\u200b/g, "").replace(/\u00a0/g, " ").replace(/\n/g, "");
          stopped = true;
          return;
        }
        text += raw.replace(/\u200b/g, "").replace(/\u00a0/g, " ").replace(/\n/g, "");
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE && node.nodeType !== Node.DOCUMENT_FRAGMENT_NODE) {
        return;
      }
      if (stopNode === node) {
        const children = [...node.childNodes];
        for (let index = 0; index < stopOffset && index < children.length; index += 1) {
          walk(children[index], false);
        }
        stopped = true;
        return;
      }
      if (node.nodeName === "BR") {
        emitBreak();
        return;
      }
      if (node.nodeName === "PRE" || node.nodeName === "TABLE") {
        if (text && !text.endsWith("\n")) {
          emitBreak();
        }
        text += "\u0000";
        emitBreak();
        return;
      }
      const block = !isRoot && /^(P|DIV|LI|H[1-6]|BLOCKQUOTE|UL|OL)$/.test(node.nodeName);
      if (block && text && !text.endsWith("\n")) {
        emitBreak();
      }
      for (const child of node.childNodes) {
        walk(child, false);
      }
      if (block) {
        emitBreak();
      }
    }
    walk(root, true);
    return text;
  }

  function pointAtPlainOffset(root, target) {
    let seen = 0;
    let found = null;
    function walk(node, isRoot) {
      if (found || !node) {
        return;
      }
      if (node.nodeType === Node.TEXT_NODE) {
        const raw = node.nodeValue || "";
        const clean = raw.replace(/\u200b/g, "").replace(/\u00a0/g, " ").replace(/\n/g, "");
        if (seen + clean.length >= target) {
          let cleanSeen = 0;
          let rawOffset = 0;
          while (rawOffset < raw.length && seen + cleanSeen < target) {
            if (raw.charAt(rawOffset) !== "\u200b" && raw.charAt(rawOffset) !== "\n") {
              cleanSeen += 1;
            }
            rawOffset += 1;
          }
          found = { node, offset: rawOffset };
          return;
        }
        seen += clean.length;
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) {
        return;
      }
      if (node.nodeName === "BR") {
        if (seen + 1 >= target && target > seen) {
          found = { node: node.parentNode, offset: [...node.parentNode.childNodes].indexOf(node) + 1 };
          seen += 1;
          return;
        }
        seen += 1;
        return;
      }
      if (node.nodeName === "PRE" || node.nodeName === "TABLE") {
        if (textWouldBreak(seen)) {
          seen += 1;
        }
        seen += 1;
        if (seen >= target) {
          found = { node: node.parentNode, offset: [...node.parentNode.childNodes].indexOf(node) + 1 };
          return;
        }
        seen += 1;
        return;
      }
      const block = !isRoot && /^(P|DIV|LI|H[1-6]|BLOCKQUOTE|UL|OL)$/.test(node.nodeName);
      if (block && seen && !endsWithBreak(root, seen)) {
        seen += 1;
      }
      for (const child of node.childNodes) {
        walk(child, false);
      }
      if (block) {
        if (seen >= target && !found) {
          found = { node, offset: node.childNodes.length };
        }
        seen += 1;
      }
    }
    walk(root, true);
    if (found) {
      return found;
    }
    return { node: root, offset: root.childNodes.length };
  }

  function textWouldBreak(seen) {
    return seen > 0;
  }

  function promoteTable(preview, selection) {
    if (closestTag(selection.anchorNode, "table, pre, code, a")) {
      return false;
    }
    const full = plainTextFromNode(preview, null, 0);
    const before = plainTextFromNode(preview, selection.anchorNode, selection.anchorOffset);
    const lines = full.split("\n");
    const caretLine = before.split("\n").length - 1;
    const found = tableAround(lines, caretLine);
    if (!found) {
      return false;
    }
    const start = plainOffsetOfLine(full, found.start);
    const end = plainOffsetOfLine(full, found.end - 1) + lines[found.end - 1].length;
    const startPoint = pointAtPlainOffset(preview, start);
    const endPoint = pointAtPlainOffset(preview, end);
    if (!startPoint || !endPoint) {
      return false;
    }
    const range = preview.ownerDocument.createRange();
    range.setStart(startPoint.node, startPoint.offset);
    range.setEnd(endPoint.node, endPoint.offset);
    range.deleteContents();
    const table = tableFromLines(preview.ownerDocument, lines.slice(found.start, found.end));
    range.insertNode(table);
    liftTable(preview, table);
    placeCaretAtEnd(table.querySelector("th, td") || table);
    return true;
  }

  function appendTableRow(preview, selection) {
    if (closestTag(selection.anchorNode, "table, pre, code, a")) {
      return false;
    }
    const full = plainTextFromNode(preview, null, 0);
    const before = plainTextFromNode(preview, selection.anchorNode, selection.anchorOffset);
    const lines = full.split("\n");
    const caretLine = before.split("\n").length - 1;
    if (caretLine < 1 || caretLine >= lines.length) {
      return false;
    }
    const cells = tableCells(lines[caretLine]);
    if (!cells || lines[caretLine - 1] !== "\u0000") {
      return false;
    }
    const tables = preview.querySelectorAll("table");
    const table = tables[tables.length - 1];
    if (!table) {
      return false;
    }
    const columns = table.querySelectorAll("tr")[0].children.length;
    const body = table.tBodies[0] || table.appendChild(preview.ownerDocument.createElement("tbody"));
    body.appendChild(tableRow(preview.ownerDocument, padCells(cells, columns), "td", alignmentsOf(table)));
    const start = plainOffsetOfLine(full, caretLine);
    const end = start + lines[caretLine].length;
    const startPoint = pointAtPlainOffset(preview, start);
    const endPoint = pointAtPlainOffset(preview, end);
    if (startPoint && endPoint) {
      const range = preview.ownerDocument.createRange();
      range.setStart(startPoint.node, startPoint.offset);
      range.setEnd(endPoint.node, endPoint.offset);
      range.deleteContents();
    }
    placeCaretAtEnd(body.lastElementChild.lastElementChild || table);
    return true;
  }

  function tableAround(lines, caretLine) {
    for (let start = 0; start < lines.length - 1; start += 1) {
      const header = tableCells(lines[start]);
      if (!header || !validDelimiter(lines[start + 1], header.length)) {
        continue;
      }
      if (start > 0 && lines[start - 1].trim() !== "") {
        continue;
      }
      let end = start + 2;
      while (end < lines.length && lines[end].trim() && tableCells(lines[end])) {
        end += 1;
      }
      if (caretLine >= start && caretLine < end) {
        return { start: start, end: end };
      }
    }
    return null;
  }

  function tableFromLines(doc, lines) {
    const header = tableCells(lines[0]) || [];
    const aligns = delimiterAligns(lines[1], header.length);
    const table = doc.createElement("table");
    const head = doc.createElement("thead");
    head.appendChild(tableRow(doc, header, "th", aligns));
    table.appendChild(head);
    const body = doc.createElement("tbody");
    for (const line of lines.slice(2)) {
      body.appendChild(tableRow(doc, padCells(tableCells(line) || [], header.length), "td", aligns));
    }
    table.appendChild(body);
    return table;
  }

  function tableRow(doc, cells, tag, aligns) {
    const row = doc.createElement("tr");
    cells.forEach((text, index) => {
      const cell = doc.createElement(tag);
      if (aligns[index] === "center" || aligns[index] === "right") {
        cell.setAttribute("align", aligns[index]);
      }
      fillTableCell(cell, text);
      row.appendChild(cell);
    });
    return row;
  }

  function fillTableCell(cell, text) {
    const value = text.replace(/\\\|/g, "|").trim();
    if (!value) {
      cell.appendChild(cell.ownerDocument.createElement("br"));
      return;
    }
    cell.textContent = value;
    formatCellMarkdown(cell);
  }

  function formatCellMarkdown(cell) {
    const patterns = [
      { re: /`([^`\n]+)`/, tag: "code" },
      { re: /\*\*([^*\n]+)\*\*/, tag: "strong" },
      { re: /(^|[^*])\*([^*\n]+)\*(?!\*)/, tag: "em", group: 2 },
      { re: /(^|[^_])_([^_\n]+)_(?!_)/, tag: "em", group: 2 },
      { re: /\[([^\]\n]+)\]\(([^)\n]+)\)/, tag: "a" },
    ];
    let guard = 0;
    while (guard < 20) {
      guard += 1;
      const textNode = firstTextNode(cell);
      if (!textNode) {
        return;
      }
      const text = textNode.textContent;
      let matched = false;
      for (const pattern of patterns) {
        const match = text.match(pattern.re);
        if (!match) {
          continue;
        }
        const start = match.index + (pattern.group ? match[1].length : 0);
        const end = match.index + match[0].length;
        const inner = pattern.group ? match[pattern.group] : match[1];
        const element = cell.ownerDocument.createElement(pattern.tag);
        if (pattern.tag === "a") {
          element.setAttribute("href", match[2]);
          element.textContent = match[1];
        } else {
          element.textContent = inner;
        }
        replaceTextRange(textNode, start, end, element);
        matched = true;
        break;
      }
      if (!matched) {
        return;
      }
    }
  }

  function firstTextNode(root) {
    const walker = root.ownerDocument.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    return walker.nextNode();
  }

  function liftTable(preview, table) {
    const parent = table.parentNode;
    if (!parent || parent === preview || !/^(P|DIV)$/.test(parent.tagName)) {
      return;
    }
    if (!parent.textContent.replace(/\u200b/g, "").trim() && parent.childNodes.length === 1) {
      parent.replaceWith(table);
      return;
    }
    parent.after(table);
    if (!parent.textContent.replace(/\u200b/g, "").trim()) {
      parent.remove();
    }
  }

  function insertPreviewTable(preview) {
    const selection = window.getSelection();
    const node = selection && selection.anchorNode;
    if (node && closestTag(node, "table")) {
      return;
    }
    const table = tableFromLines(preview.ownerDocument, [
      "| Header | Header |",
      "| --- | --- |",
      "|  |  |",
    ]);
    if (!preview.textContent.replace(/\u200b/g, "").trim() && !preview.querySelector("table, ul, ol, pre, blockquote")) {
      preview.replaceChildren(table);
    } else if (node && preview.contains(node)) {
      const block = closestTag(node, "p,div,h1,h2,h3,h4,h5,h6,blockquote,ul,ol,pre,table") || preview;
      if (block === preview) {
        preview.appendChild(table);
      } else {
        block.after(table);
      }
    } else {
      preview.appendChild(table);
    }
    const header = table.querySelector("th");
    const range = preview.ownerDocument.createRange();
    range.selectNodeContents(header);
    if (selection) {
      selection.removeAllRanges();
      selection.addRange(range);
    }
  }

  function insertPreviewCheckbox(preview) {
    const selection = window.getSelection();
    const box = preview.ownerDocument.createElement("input");
    box.type = "checkbox";
    box.contentEditable = "false";
    let range = null;
    if (selection && selection.rangeCount && preview.contains(selection.anchorNode)) {
      range = selection.getRangeAt(0);
      range.deleteContents();
    }
    const host = checkboxHost(preview, range);
    if (range && host.contains(range.startContainer) && range.startContainer !== preview) {
      range.insertNode(box);
    } else {
      host.appendChild(box);
    }
    placeCaretAfter(box);
  }

  function checkboxHost(preview, range) {
    const node = range ? range.startContainer : preview;
    const block = closestTag(node, "p,div,li,h1,h2,h3,h4,h5,h6,td,th");
    if (block && preview.contains(block) && block !== preview) {
      return block;
    }
    if (node && node.parentNode === preview && node.nodeType === Node.TEXT_NODE) {
      const paragraph = preview.ownerDocument.createElement("p");
      node.parentNode.insertBefore(paragraph, node);
      paragraph.appendChild(node);
      return paragraph;
    }
    const blank = !preview.textContent.replace(/\u200b/g, "").trim()
      && !preview.querySelector("ul, ol, pre, blockquote, table, h1, h2, h3, h4, h5, h6, input[type=checkbox]");
    if (blank) {
      preview.replaceChildren();
    }
    const paragraph = preview.ownerDocument.createElement("p");
    preview.appendChild(paragraph);
    return paragraph;
  }

  function tableCells(line) {
    if (!line || line === "\u0000" || line.search(/\S/) > 3) {
      return null;
    }
    const stripped = line.trim();
    if (stripped.indexOf("|") === -1) {
      return null;
    }
    const cells = [];
    let current = "";
    let inCode = false;
    for (let index = 0; index < stripped.length; index += 1) {
      const char = stripped.charAt(index);
      if (char === "\\" && index + 1 < stripped.length) {
        current += char + stripped.charAt(index + 1);
        index += 1;
        continue;
      }
      if (char === "`") {
        inCode = !inCode;
        current += char;
        continue;
      }
      if (char === "|" && !inCode) {
        cells.push(current);
        current = "";
        continue;
      }
      current += char;
    }
    cells.push(current);
    if (stripped.charAt(0) === "|") {
      cells.shift();
    }
    if (stripped.charAt(stripped.length - 1) === "|" && stripped.slice(-2) !== "\\|" && cells.length && cells[cells.length - 1] === "") {
      cells.pop();
    }
    return cells.length ? cells : null;
  }

  function validDelimiter(line, columns) {
    const cells = delimiterCells(line);
    if (!cells || cells.length !== columns) {
      return false;
    }
    return cells.every((cell) => /^:?-{3,}:?$/.test(cell.trim()));
  }

  function delimiterCells(line) {
    const cells = tableCells(line);
    if (cells) {
      return cells;
    }
    const stripped = (line || "").trim();
    return /^:?-+:?$/.test(stripped) ? [stripped] : null;
  }

  function delimiterAligns(line, columns) {
    const cells = delimiterCells(line) || [];
    const aligns = [];
    for (let index = 0; index < columns; index += 1) {
      const cell = (cells[index] || "").trim();
      if (cell.startsWith(":") && cell.endsWith(":")) {
        aligns.push("center");
      } else if (cell.endsWith(":")) {
        aligns.push("right");
      } else if (cell.startsWith(":")) {
        aligns.push("left");
      } else {
        aligns.push("");
      }
    }
    return aligns;
  }

  function alignmentsOf(table) {
    const header = table.querySelector("tr");
    return [...header.children].map((cell) => cellAlign(cell));
  }

  function padCells(cells, columns) {
    const next = cells.slice(0, columns);
    while (next.length < columns) {
      next.push("");
    }
    return next;
  }

  function endsWithBreak(root, seen) {
    const text = plainTextFromNode(root, null, 0);
    return text.charAt(seen - 1) === "\n";
  }

  function togglePreviewLink(preview) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount || !preview.contains(selection.anchorNode)) {
      return false;
    }
    const anchors = anchorsInSelection(preview, selection);
    if (anchors.length >= 2) {
      return false;
    }
    const anchor = anchors[0] || null;
    const range = selection.getRangeAt(0).cloneRange();
    const dialog = linkDialog();
    const text = dialog.querySelector("[name='text']");
    const href = dialog.querySelector("[name='link']");
    text.value = anchor ? anchor.textContent : selection.toString() || "text";
    href.value = anchor ? anchor.getAttribute("href") || "" : "url";
    dialog.returnValue = "";
    dialog.showModal();
    href.focus();
    href.select();
    dialog.addEventListener(
      "close",
      () => {
        if (dialog.returnValue === "remove") {
          if (anchor) {
            anchor.replaceWith(document.createTextNode(anchor.textContent));
          }
        } else if (dialog.returnValue === "ok") {
          if (anchor) {
            anchor.textContent = text.value;
            anchor.setAttribute("href", href.value);
          } else {
            const link = document.createElement("a");
            link.setAttribute("href", href.value);
            link.textContent = text.value;
            range.deleteContents();
            range.insertNode(link);
          }
        } else {
          return;
        }
        preview.dispatchEvent(new Event("input", { bubbles: true }));
        preview.focus();
      },
      { once: true },
    );
    return true;
  }

  function linkDialog() {
    let dialog = document.querySelector(".keel-md__link-dialog");
    if (dialog) {
      return dialog;
    }
    dialog = document.createElement("dialog");
    dialog.className = "keel-md__link-dialog";
    dialog.innerHTML =
      "<form method='dialog' class='keel-md__link-form'>" +
      "<label>Text <input name='text' type='text'></label>" +
      "<label>Link <input name='link' type='text'></label>" +
      "<span class='keel-md__link-actions'>" +
      "<button type='submit' value='ok'>OK</button>" +
      "<button type='button' value='remove'>Remove link</button>" +
      "<button type='submit' value='cancel'>Cancel</button>" +
      "</span></form>";
    dialog.querySelector("[value='remove']").addEventListener("click", () => {
      dialog.close("remove");
    });
    document.body.appendChild(dialog);
    return dialog;
  }

  function anchorsInSelection(preview, selection) {
    const range = selection.getRangeAt(0);
    const found = [];
    const direct = closestTag(selection.anchorNode, "a");
    if (direct && preview.contains(direct)) {
      found.push(direct);
    }
    const root = range.commonAncestorContainer;
    const scope = root.nodeType === Node.ELEMENT_NODE ? root : root.parentElement;
    if (!scope) {
      return found;
    }
    for (const anchor of scope.querySelectorAll("a")) {
      if (preview.contains(anchor) && range.intersectsNode(anchor) && !found.includes(anchor)) {
        found.push(anchor);
      }
    }
    return found;
  }

  function togglePreviewQuote(preview) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount || !selection.anchorNode || !preview.contains(selection.anchorNode)) {
      insertEmptyQuote(preview);
      return;
    }
    const blocks = blocksInRange(preview, selection);
    if (!blocks.length) {
      insertEmptyQuote(preview);
      return;
    }
    const quotes = [];
    const plain = [];
    for (const block of blocks) {
      const quote = block.tagName === "BLOCKQUOTE" ? block : closestTag(block, "blockquote");
      if (quote && preview.contains(quote)) {
        if (!quotes.includes(quote)) {
          quotes.push(quote);
        }
      } else {
        plain.push(block);
      }
    }
    if (quotes.length) {
      for (const quote of quotes) {
        unwrap(quote);
      }
      return;
    }
    for (const block of plain) {
      const quote = document.createElement("blockquote");
      block.replaceWith(quote);
      quote.appendChild(block);
    }
  }

  function insertEmptyQuote(preview) {
    const quote = document.createElement("blockquote");
    const paragraph = document.createElement("p");
    paragraph.appendChild(document.createElement("br"));
    quote.appendChild(paragraph);
    preview.appendChild(quote);
    const point = document.createRange();
    point.setStart(paragraph, 0);
    point.collapse(true);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function enterInQuote(quote) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount) {
      return;
    }
    const caret = selection.getRangeAt(0);
    const host = quoteHost(caret.startContainer, quote);
    if (host && emptyQuoteSegment(host, caret) && textBeforeQuoteSegment(quote, host, caret).trim()) {
      leaveEmptyQuoteLine(quote, host, caret);
      return;
    }
    if (atBlockStart(quote)) {
      unwrap(quote);
      return;
    }
    continueQuoteLine(host, caret);
  }

  function quoteHost(node, quote) {
    const element = node && (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);
    if (!element) {
      return null;
    }
    const paragraph = element.closest("p");
    if (paragraph && quote.contains(paragraph)) {
      return paragraph;
    }
    return quote.contains(element) ? quote : null;
  }

  function quoteSegments(host) {
    const segments = [];
    let start = 0;
    let seen = false;
    for (let index = 0; index < host.childNodes.length; index += 1) {
      const child = host.childNodes[index];
      if (child.nodeName === "BR") {
        if (seen) {
          segments.push({ start, end: index });
          start = index + 1;
          seen = false;
        }
        continue;
      }
      if (child.nodeType === Node.TEXT_NODE && !child.textContent.replace(/\u200b/g, "")) {
        continue;
      }
      seen = true;
    }
    segments.push({ start, end: host.childNodes.length });
    return segments;
  }

  function caretIndex(host, caret) {
    if (caret.startContainer === host) {
      return caret.startOffset;
    }
    let node = caret.startContainer;
    while (node.parentNode && node.parentNode !== host) {
      node = node.parentNode;
    }
    if (node.parentNode !== host) {
      return 0;
    }
    return [...host.childNodes].indexOf(node);
  }

  function segmentAt(host, caret) {
    const segments = quoteSegments(host);
    const index = caretIndex(host, caret);
    for (let position = 0; position < segments.length; position += 1) {
      const segment = segments[position];
      const last = position === segments.length - 1;
      if (index === segment.start || (index > segment.start && index < segment.end)) {
        return segment;
      }
      if (last && index >= segment.end) {
        return segment;
      }
    }
    return segments[segments.length - 1];
  }

  function segmentText(host, segment) {
    const range = document.createRange();
    range.setStart(host, segment.start);
    range.setEnd(host, Math.min(segment.end, host.childNodes.length));
    return range.toString().replace(/\u200b/g, "");
  }

  function emptyQuoteSegment(host, caret) {
    return segmentText(host, segmentAt(host, caret)).trim().length === 0;
  }

  function textBeforeQuoteSegment(quote, host, caret) {
    const range = document.createRange();
    range.setStart(quote, 0);
    range.setEnd(host, segmentAt(host, caret).start);
    return range.toString().replace(/\u200b/g, "");
  }

  function leaveEmptyQuoteLine(quote, host, caret) {
    const segment = segmentAt(host, caret);
    const breakBefore = segment.start > 0 ? host.childNodes[segment.start - 1] : null;
    const removeFrom = breakBefore && breakBefore.nodeName === "BR" ? segment.start - 1 : segment.start;
    for (let index = Math.min(segment.end, host.childNodes.length) - 1; index >= removeFrom; index -= 1) {
      host.childNodes[index].remove();
    }
    const rest = document.createElement("blockquote");
    let sibling = host.nextSibling;
    while (sibling) {
      const next = sibling.nextSibling;
      rest.appendChild(sibling);
      sibling = next;
    }
    if (!host.textContent.replace(/\u200b/g, "").trim() && !host.querySelector("br")) {
      host.remove();
    }
    const fresh = document.createElement("p");
    fresh.appendChild(document.createElement("br"));
    quote.after(fresh);
    if (rest.textContent.replace(/\u200b/g, "").trim() || rest.querySelector("br")) {
      fresh.after(rest);
    }
    if (!quote.textContent.replace(/\u200b/g, "").trim() && !quote.querySelector("br")) {
      quote.remove();
    }
    placeCaretAtStart(fresh);
  }

  function continueQuoteLine(host, caret) {
    const target = host && host.tagName === "P" ? host : host;
    const next = document.createElement("p");
    if (target && caret.startContainer && target.contains(caret.startContainer)) {
      const tail = document.createRange();
      tail.setStart(caret.startContainer, caret.startOffset);
      tail.setEnd(target, target.childNodes.length);
      next.appendChild(tail.extractContents());
    }
    while (next.firstChild && next.firstChild.nodeName === "BR") {
      next.firstChild.remove();
    }
    if (!next.childNodes.length) {
      next.appendChild(document.createElement("br"));
    }
    if (target && !target.childNodes.length) {
      target.appendChild(document.createElement("br"));
    }
    if (target.lastChild && target.lastChild.nodeName === "BR" && next.textContent.replace(/\u200b/g, "").trim()) {
      target.lastChild.remove();
    }
    if (target) {
      target.after(next);
    }
    placeCaretAtStart(next);
  }

  function placeCaretAtStart(element) {
    const point = document.createRange();
    point.setStart(element, 0);
    point.collapse(true);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function atBlockStart(block) {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount || !block.contains(selection.anchorNode)) {
      return false;
    }
    const range = selection.getRangeAt(0);
    const before = document.createRange();
    before.selectNodeContents(block);
    before.setEnd(range.startContainer, range.startOffset);
    return before.toString().replace(/\u200b/g, "").trim().length === 0;
  }

  function splitAfterCaret(block, tagName) {
    const selection = window.getSelection();
    const range = selection.getRangeAt(0);
    const tail = document.createRange();
    tail.setStart(range.startContainer, range.startOffset);
    tail.setEnd(block, block.childNodes.length);
    const extracted = tail.extractContents();
    const next = document.createElement(tagName);
    if (extracted.textContent.replace(/\u200b/g, "")) {
      next.appendChild(extracted);
    } else {
      next.appendChild(document.createElement("br"));
    }
    if (!block.textContent.replace(/\u200b/g, "")) {
      block.appendChild(document.createElement("br"));
    }
    block.after(next);
    const point = document.createRange();
    point.setStart(next, 0);
    point.collapse(true);
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function insertEmptyMark(tag) {
    const selection = window.getSelection();
    const range = selection.getRangeAt(0);
    const mark = document.createElement(tag);
    mark.appendChild(document.createTextNode("\u200b"));
    range.insertNode(mark);
    const point = document.createRange();
    point.setStart(mark.firstChild, 1);
    point.collapse(true);
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function marksInRange(range, selector) {
    const root = range.commonAncestorContainer;
    const scope = root.nodeType === Node.ELEMENT_NODE ? root : root.parentElement;
    if (!scope || !scope.querySelectorAll) {
      return [];
    }
    return [...scope.querySelectorAll(selector)].filter((mark) => range.intersectsNode(mark));
  }

  function rangeInside(range, element) {
    const probe = document.createRange();
    probe.selectNodeContents(element);
    return (
      range.compareBoundaryPoints(Range.START_TO_START, probe) >= 0 &&
      range.compareBoundaryPoints(Range.END_TO_END, probe) <= 0
    );
  }

  function removeMarkFromRange(element, range) {
    const before = document.createRange();
    before.selectNodeContents(element);
    before.setEnd(range.startContainer, range.startOffset);
    const after = document.createRange();
    after.selectNodeContents(element);
    after.setStart(range.endContainer, range.endOffset);
    const lead = before.cloneContents();
    const trail = after.cloneContents();
    const middle = range.extractContents();
    const leadSpace = peelEdge(lead, false);
    const trailSpace = peelEdge(trail, true);
    const fragment = document.createDocumentFragment();
    if (lead.textContent) {
      const opening = element.cloneNode(false);
      opening.appendChild(lead);
      fragment.appendChild(opening);
    }
    if (leadSpace) {
      fragment.appendChild(leadSpace);
    }
    fragment.appendChild(middle);
    if (trailSpace) {
      fragment.appendChild(trailSpace);
    }
    if (trail.textContent) {
      const closing = element.cloneNode(false);
      closing.appendChild(trail);
      fragment.appendChild(closing);
    }
    element.replaceWith(fragment);
  }

  function peelEdge(fragment, leading) {
    const node = leading ? fragment.firstChild : fragment.lastChild;
    if (!node || node.nodeType !== Node.TEXT_NODE) {
      return null;
    }
    const match = leading ? node.textContent.match(/^\s+/) : node.textContent.match(/\s+$/);
    if (!match) {
      return null;
    }
    const space = match[0];
    node.textContent = leading ? node.textContent.slice(space.length) : node.textContent.slice(0, -space.length);
    if (!node.textContent) {
      node.remove();
    }
    return document.createTextNode(space);
  }

  function wrapRangeUnifying(range, tag, selector) {
    const contents = range.extractContents();
    const nested = contents.querySelectorAll ? [...contents.querySelectorAll(selector)] : [];
    for (const mark of nested) {
      unwrap(mark);
    }
    const wrapper = document.createElement(tag);
    wrapper.appendChild(contents);
    range.insertNode(wrapper);
    const selection = window.getSelection();
    const next = document.createRange();
    next.selectNodeContents(wrapper);
    selection.removeAllRanges();
    selection.addRange(next);
  }

  function unwrapKeepCaret(element) {
    const selection = window.getSelection();
    const range = selection.getRangeAt(0);
    const before = document.createRange();
    before.setStart(element, 0);
    before.setEnd(range.startContainer, range.startOffset);
    const offset = before.toString().length;
    const text = element.textContent.replace(/\u200b/g, "");
    const node = document.createTextNode(text);
    element.replaceWith(node);
    const point = document.createRange();
    point.setStart(node, Math.min(offset, text.length));
    point.collapse(true);
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function syncPreview(textarea, preview) {
    if (preview.querySelector(".keel-empty") && !preview.textContent.replace("Nothing to preview.", "").trim()) {
      textarea.value = "";
      markBlank(preview);
      return;
    }
    textarea.value = htmlToMarkdown(preview);
    markBlank(preview);
  }

  function markBlank(preview) {
    const text = preview.textContent.replace(/\u200b/g, "").trim();
    const structure = preview.querySelector(
      "ul, ol, blockquote, pre, hr, table, h1, h2, h3, h4, h5, h6, input[type=checkbox]",
    );
    preview.classList.toggle("is-blank", !text && !structure);
  }

  function htmlToMarkdown(root) {
    const parts = [];
    let inline = "";
    const flushInline = () => {
      const text = inline.replace(/[ \t]+\n/g, "\n").trim();
      if (text) {
        parts.push(text);
      }
      inline = "";
    };
    for (const node of root.childNodes) {
      if (isInlineMarkdownNode(node)) {
        inline += inlineNode(node);
        continue;
      }
      flushInline();
      const block = blockToMarkdown(node);
      if (block) {
        parts.push(block);
      }
    }
    flushInline();
    let result = "";
    for (const part of parts) {
      if (!result) {
        result = part;
        continue;
      }
      const previous = result.split("\n").pop();
      result += (/^#{1,6} /.test(previous) ? "\n" : "\n\n") + part;
    }
    return result.replace(/\n{3,}/g, "\n\n").trim();
  }

  function blockToMarkdown(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = node.textContent.replace(/\u200b/g, "").replace(/\u00a0/g, " ").trim();
      return text || null;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) {
      return null;
    }
    const tag = node.tagName;
    if (tag === "SCRIPT" || tag === "STYLE") {
      return null;
    }
    if ((tag === "STRONG" || tag === "B" || tag === "EM" || tag === "I" || tag === "CODE" || tag === "A") && hasBlock(node)) {
      const inner = htmlToMarkdown(node);
      if (!inner) {
        return null;
      }
      if (tag === "A") {
        return "[" + inner + "](" + (node.getAttribute("href") || "") + ")";
      }
      if (tag === "CODE") {
        return "`" + inner + "`";
      }
      const mark = tag === "EM" || tag === "I" ? "*" : "**";
      return mark + inner + mark;
    }
    if (node.classList && node.classList.contains("keel-empty")) {
      return null;
    }
    if (tag === "P" || tag === "DIV") {
      if (hasBlock(node)) {
        return htmlToMarkdown(node);
      }
      const text = inlineMarkdown(node).replace(/[ \t]+\n/g, "\n").trim();
      return text || null;
    }
    if (/^H[1-6]$/.test(tag)) {
      return "#".repeat(Number(tag.charAt(1))) + " " + inlineMarkdown(node).trim();
    }
    if (tag === "BLOCKQUOTE") {
      const inner = quoteInner(node);
      if (inner == null) {
        return null;
      }
      return inner
        .split("\n")
        .map((line) => "> " + line)
        .join("\n");
    }
    if (tag === "UL") {
      return [...node.children]
        .filter((child) => child.tagName === "LI")
        .map((item) => "- " + itemMarkdown(item))
        .join("\n");
    }
    if (tag === "OL") {
      return [...node.children]
        .filter((child) => child.tagName === "LI")
        .map((item, index) => String(index + 1) + ". " + itemMarkdown(item))
        .join("\n");
    }
    if (tag === "PRE") {
      const code = node.querySelector("code");
      const text = (code || node).textContent.replace(/\n$/, "");
      return "```\n" + text + "\n```";
    }
    if (tag === "HR") {
      return "---";
    }
    if (tag === "TABLE") {
      return tableToMarkdown(node);
    }
    if (tag === "CODE") {
      return "`" + node.textContent.replace(/\u200b/g, "") + "`";
    }
    if (tag === "STRONG" || tag === "B") {
      return "**" + inlineMarkdown(node) + "**";
    }
    if (tag === "EM" || tag === "I") {
      return "*" + inlineMarkdown(node) + "*";
    }
    if (tag === "A") {
      return "[" + inlineMarkdown(node) + "](" + (node.getAttribute("href") || "") + ")";
    }
    if (tag === "INPUT" && node.type === "checkbox") {
      return node.checked ? "[x] " : "[ ] ";
    }
    return inlineMarkdown(node).trim() || null;
  }

  function isInlineMarkdownNode(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return true;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) {
      return false;
    }
    return /^(INPUT|BR|STRONG|B|EM|I|CODE|A|SPAN)$/.test(node.tagName);
  }

  function quoteInner(node) {
    const lines = [];
    let any = false;
    for (const child of node.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        const text = child.textContent.replace(/\u200b/g, "");
        if (!text.trim()) {
          continue;
        }
        lines.push(...text.replace(/\n$/, "").split("\n"));
        any = true;
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) {
        continue;
      }
      if (child.tagName === "BR") {
        lines.push("");
        any = true;
        continue;
      }
      if (child.tagName === "P" || child.tagName === "DIV") {
        const onlyBreak = [...child.childNodes].every((part) => {
          return part.nodeName === "BR" || (part.nodeType === Node.TEXT_NODE && !part.textContent.replace(/\u200b/g, "").trim());
        });
        if (onlyBreak) {
          lines.push("");
          any = true;
          continue;
        }
        let text = inlineMarkdown(child).replace(/\u200b/g, "").replace(/[ \t]+\n/g, "\n");
        const endsWithBreak = child.lastChild && child.lastChild.nodeName === "BR";
        if (!endsWithBreak) {
          text = text.replace(/\n$/, "");
        }
        lines.push(...text.split("\n"));
        any = true;
        continue;
      }
      const block = blockToMarkdown(child);
      if (block) {
        lines.push(...block.split("\n"));
        any = true;
      }
    }
    return any ? lines.join("\n") : null;
  }

  function itemMarkdown(item) {
    const parts = [];
    let inline = "";
    function flush() {
      const text = inline.replace(/\u200b/g, "").replace(/[ \t]+\n/g, "\n").trim();
      if (text) {
        parts.push(text);
      }
      inline = "";
    }
    for (const child of item.childNodes) {
      if (child.nodeType === Node.ELEMENT_NODE && (child.tagName === "UL" || child.tagName === "OL")) {
        flush();
        const nested = blockToMarkdown(child);
        if (nested) {
          parts.push(nested.replace(/^/gm, "    "));
        }
        continue;
      }
      inline += inlineNode(child);
    }
    flush();
    return parts.join("\n");
  }

  function hasBlock(node) {
    return !!node.querySelector("p,div,ul,ol,blockquote,pre,table,h1,h2,h3,h4,h5,h6");
  }

  function inlineMarkdown(node) {
    let text = "";
    for (const child of node.childNodes) {
      text += inlineNode(child);
    }
    return text.replace(/\u00a0/g, " ");
  }

  function inlineNode(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return node.textContent.replace(/\u200b/g, "");
    }
    if (node.nodeType !== Node.ELEMENT_NODE) {
      return "";
    }
    const tag = node.tagName;
    if (tag === "BR") {
      return "\n";
    }
    if (tag === "STRONG" || tag === "B") {
      return "**" + inlineMarkdown(node) + "**";
    }
    if (tag === "EM" || tag === "I") {
      return "*" + inlineMarkdown(node) + "*";
    }
    if (tag === "CODE") {
      return "`" + node.textContent + "`";
    }
    if (tag === "A") {
      return "[" + inlineMarkdown(node) + "](" + (node.getAttribute("href") || "") + ")";
    }
    if (tag === "UL" || tag === "OL" || tag === "PRE" || tag === "BLOCKQUOTE" || tag === "TABLE") {
      return blockToMarkdown(node) || "";
    }
    if (tag === "INPUT") {
      if (node.type === "checkbox") {
        return node.checked ? "[x] " : "[ ] ";
      }
      return "";
    }
    return inlineMarkdown(node);
  }

  function tableToMarkdown(table) {
    const rows = [...table.querySelectorAll("tr")];
    if (!rows.length) {
      return null;
    }
    const cells = (row) =>
      [...row.children].map((cell) => inlineMarkdown(cell).replace(/\|/g, "\\|").replace(/\n/g, " ").trim());
    const header = cells(rows[0]);
    const aligns = [...rows[0].children].map((cell, index) => delimiterForAlign(cellAlign(cell) || cellAlign(rows[1] && rows[1].children[index])));
    const lines = [
      "| " + header.join(" | ") + " |",
      "| " + aligns.join(" | ") + " |",
    ];
    for (const row of rows.slice(1)) {
      const rowCells = cells(row);
      while (rowCells.length < header.length) {
        rowCells.push("");
      }
      lines.push("| " + rowCells.slice(0, header.length).join(" | ") + " |");
    }
    return lines.join("\n");
  }

  function cellAlign(cell) {
    if (!cell) {
      return "";
    }
    const align = (cell.getAttribute("align") || "").toLowerCase();
    if (align === "center" || align === "right" || align === "left") {
      return align;
    }
    const styled = ((cell.style && cell.style.textAlign) || "").toLowerCase();
    if (styled === "center" || styled === "right" || styled === "left") {
      return styled;
    }
    return "";
  }

  function delimiterForAlign(align) {
    if (align === "center") {
      return ":---:";
    }
    if (align === "right") {
      return "---:";
    }
    if (align === "left") {
      return ":---";
    }
    return "---";
  }

  function restoreCaret(caret, textarea) {
    if (!caret || caret.kind !== "write") {
      return;
    }
    textarea.focus();
    textarea.setSelectionRange(caret.start, caret.end);
  }

  function placeRange(range) {
    const selection = window.getSelection();
    if (!range || !range.startContainer.isConnected) {
      return;
    }
    selection.removeAllRanges();
    selection.addRange(range);
  }

  // A collapsed caret turns the mark off for text typed next. Text already
  // inside the mark stays formatted.
  function leaveMark(element) {
    const selection = window.getSelection();
    if (!selection.rangeCount) {
      return;
    }
    const range = selection.getRangeAt(0);
    const tail = document.createRange();
    tail.setStart(range.startContainer, range.startOffset);
    tail.setEnd(element, element.childNodes.length);
    const extracted = tail.extractContents();
    const parent = element.parentNode;
    const following = element.nextSibling;
    const restHasContent = [...extracted.childNodes].some((node) => {
      return node.nodeType !== Node.TEXT_NODE || node.textContent.length > 0;
    });
    let rest = null;
    if (restHasContent) {
      rest = document.createElement(element.tagName.toLowerCase());
      if (element.hasAttribute("href")) {
        rest.setAttribute("href", element.getAttribute("href"));
      }
      rest.appendChild(extracted);
      parent.insertBefore(rest, following);
    }
    const point = document.createRange();
    if (!element.textContent) {
      const anchor = rest || following;
      parent.removeChild(element);
      if (anchor && anchor.isConnected) {
        point.setStartBefore(anchor);
      } else {
        point.selectNodeContents(parent);
        point.collapse(false);
      }
    } else {
      const holder = document.createTextNode("\u200b");
      parent.insertBefore(holder, element.nextSibling);
      point.setStart(holder, 1);
    }
    point.collapse(true);
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function togglePreviewList(preview, ordered) {
    const selection = window.getSelection();
    const tag = ordered ? "OL" : "UL";
    if (!selection || !selection.rangeCount || !preview.contains(selection.anchorNode)) {
      insertEmptyList(preview, tag);
      return;
    }
    const range = selection.getRangeAt(0).cloneRange();
    const anchorItem = closestTag(selection.anchorNode, "li");
    const anchorList = anchorItem && preview.contains(anchorItem) ? anchorItem.closest("ul, ol") : null;
    if (selection.isCollapsed && anchorList) {
      if (anchorList.tagName === tag) {
        liftListItem(anchorItem);
      } else {
        renameList(anchorList, tag);
      }
      if (range.startContainer.isConnected) {
        placeRange(range);
      }
      return;
    }
    const blocks = blocksInRange(preview, selection);
    if (!blocks.length) {
      insertEmptyList(preview, tag);
      return;
    }
    const onlyList = blocks.length === 1 && blocks[0].nodeType === Node.ELEMENT_NODE && (blocks[0].tagName === "UL" || blocks[0].tagName === "OL");
    if (onlyList && blocks[0].tagName === tag) {
      const items = [...blocks[0].children].filter((item) => item.tagName === "LI" && range.intersectsNode(item));
      const targets = items.length ? items : [...blocks[0].querySelectorAll(":scope > li")];
      for (const item of targets.reverse()) {
        liftListItem(item);
      }
      if (range.startContainer.isConnected) {
        placeRange(range);
      }
      return;
    }
    if (onlyList) {
      renameList(blocks[0], tag);
      if (range.startContainer.isConnected) {
        placeRange(range);
      }
      return;
    }
    wrapBlocksAsList(blocks, tag);
    if (range.startContainer.isConnected) {
      placeRange(range);
    }
  }

  function insertEmptyList(preview, tag) {
    const list = document.createElement(tag.toLowerCase());
    const item = document.createElement("li");
    item.appendChild(document.createElement("br"));
    list.appendChild(item);
    preview.appendChild(list);
    const point = document.createRange();
    point.setStart(item, 0);
    point.collapse(true);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(point);
  }

  function renameList(list, tag) {
    if (list.tagName === tag) {
      return list;
    }
    const next = document.createElement(tag.toLowerCase());
    while (list.firstChild) {
      next.appendChild(list.firstChild);
    }
    list.replaceWith(next);
    return next;
  }

  function liftListItem(item) {
    const list = item.parentElement;
    const paragraph = document.createElement("p");
    while (item.firstChild) {
      paragraph.appendChild(item.firstChild);
    }
    if (!paragraph.childNodes.length || !paragraph.textContent.replace(/\u200b/g, "").trim()) {
      paragraph.replaceChildren(document.createElement("br"));
    }
    const after = document.createElement(list.tagName.toLowerCase());
    let sibling = item.nextSibling;
    while (sibling) {
      const next = sibling.nextSibling;
      if (sibling.nodeType === Node.ELEMENT_NODE && sibling.tagName === "LI") {
        after.appendChild(sibling);
      } else {
        sibling.remove();
      }
      sibling = next;
    }
    const parent = list.parentNode;
    item.remove();
    parent.insertBefore(paragraph, list.nextSibling);
    if (after.querySelector("li")) {
      parent.insertBefore(after, paragraph.nextSibling);
    }
    if (!list.querySelector("li")) {
      list.remove();
    }
    placeCaretAtStart(paragraph);
    return paragraph;
  }

  function wrapBlocksAsList(blocks, tag) {
    const list = document.createElement(tag.toLowerCase());
    blocks[0].parentNode.insertBefore(list, blocks[0]);
    for (const block of blocks) {
      if (block.nodeType === Node.ELEMENT_NODE && (block.tagName === "UL" || block.tagName === "OL")) {
        while (block.firstChild) {
          const child = block.firstChild;
          if (child.tagName === "LI") {
            list.appendChild(child);
          } else {
            const item = document.createElement("li");
            item.appendChild(child);
            list.appendChild(item);
          }
        }
        block.remove();
        continue;
      }
      const item = document.createElement("li");
      if (block.nodeType === Node.TEXT_NODE) {
        item.appendChild(block);
      } else {
        while (block.firstChild) {
          item.appendChild(block.firstChild);
        }
        block.remove();
      }
      if (!item.childNodes.length) {
        item.appendChild(document.createElement("br"));
      }
      list.appendChild(item);
    }
    return list;
  }

  function blocksInRange(preview, selection) {
    const range = selection.getRangeAt(0);
    if (range.startContainer === preview || range.endContainer === preview) {
      const children = [...preview.childNodes];
      const from = range.startContainer === preview ? range.startOffset : 0;
      const to = range.endContainer === preview ? range.endOffset : children.length;
      return children.slice(from, to).filter((node) => node.nodeType === Node.ELEMENT_NODE || node.textContent.trim());
    }
    const start = topBlock(preview, range.startContainer);
    const end = topBlock(preview, range.endContainer);
    if (!start) {
      return [];
    }
    if (!end || start === end) {
      return [start];
    }
    const nodes = [...preview.childNodes];
    let from = nodes.indexOf(start);
    let to = nodes.indexOf(end);
    if (from < 0 || to < 0) {
      return [start];
    }
    if (from > to) {
      const swap = from;
      from = to;
      to = swap;
    }
    return nodes.slice(from, to + 1).filter((node) => node.nodeType === Node.ELEMENT_NODE || node.textContent.trim());
  }

  function topBlock(preview, node) {
    if (!node || node === preview || !preview.contains(node)) {
      return null;
    }
    let element = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
    if (!element || element === preview) {
      return node.nodeType === Node.TEXT_NODE ? node : null;
    }
    while (element.parentElement && element.parentElement !== preview) {
      element = element.parentElement;
    }
    return element.parentElement === preview ? element : null;
  }

  function replaceWithParagraph(heading) {
    const selection = window.getSelection();
    const range = selection.rangeCount ? selection.getRangeAt(0).cloneRange() : null;
    const paragraph = document.createElement("p");
    while (heading.firstChild) {
      paragraph.appendChild(heading.firstChild);
    }
    heading.replaceWith(paragraph);
    if (range && range.startContainer.isConnected) {
      placeRange(range);
    }
  }

  function closestTag(node, selector) {
    const element = node && (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);
    return element && element.closest(selector);
  }

  function unwrap(element) {
    const parent = element.parentNode;
    while (element.firstChild) {
      parent.insertBefore(element.firstChild, element);
    }
    parent.removeChild(element);
  }

  function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
})();
