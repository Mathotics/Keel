const assert = require("node:assert/strict");
const test = require("node:test");

const {
  prepareNoteComment,
  prepareNotePage,
  prepareNoteSection,
  selectedPage,
} = require("./notes");

test("a blank section title is refused", () => {
  assert.equal(prepareNoteSection("  ").error, "A section needs a title.");
  assert.deepEqual(prepareNoteSection("  Design  ").body, { title: "Design" });
});

test("a page keeps a trimmed title and body", () => {
  assert.equal(prepareNotePage("", "notes").error, "A page needs a title.");
  assert.deepEqual(prepareNotePage("  Setup  ", "  Read this  ").body, {
    title: "Setup",
    body: "Read this",
  });
});

test("a blank note comment is refused", () => {
  assert.equal(prepareNoteComment("  ").error, "A comment needs a body.");
  assert.deepEqual(prepareNoteComment("  Keep it dim.  ").body, {
    body: "Keep it dim.",
  });
});

test("the notes tree opens the requested page, or the first page", () => {
  const tree = {
    sections: [
      {
        id: 1,
        title: "Design",
        pages: [
          { id: 4, title: "Colors", body: "" },
          { id: 5, title: "Type", body: "Sans" },
        ],
      },
    ],
  };
  assert.equal(selectedPage(tree, 5).page.title, "Type");
  assert.equal(selectedPage(tree, 99).page.title, "Colors");
  assert.equal(selectedPage({ sections: [] }, 1), null);
});
