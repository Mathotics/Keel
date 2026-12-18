function prepareNoteTitle(title, blank) {
  const cleaned = String(title || "").trim();
  if (!cleaned) {
    return { error: blank };
  }
  return { body: { title: cleaned.slice(0, 200) } };
}

function prepareNoteSection(title) {
  return prepareNoteTitle(title, "A section needs a title.");
}

function prepareNotePage(title, body) {
  const prepared = prepareNoteTitle(title, "A page needs a title.");
  if (prepared.error) {
    return prepared;
  }
  return {
    body: {
      title: prepared.body.title,
      body: String(body || "").trim(),
    },
  };
}

function prepareNoteComment(body) {
  const cleaned = String(body || "").trim();
  if (!cleaned) {
    return { error: "A comment needs a body." };
  }
  return { body: { body: cleaned } };
}

function pagesOf(tree) {
  const pages = [];
  for (const section of (tree && tree.sections) || []) {
    for (const page of section.pages || []) {
      pages.push({ section, page });
    }
  }
  return pages;
}

function selectedPage(tree, pageId) {
  const pages = pagesOf(tree);
  if (!pages.length) {
    return null;
  }
  const match = pages.find((item) => item.page.id === pageId);
  return match || pages[0];
}

module.exports = {
  pagesOf,
  prepareNoteComment,
  prepareNotePage,
  prepareNoteSection,
  selectedPage,
};
