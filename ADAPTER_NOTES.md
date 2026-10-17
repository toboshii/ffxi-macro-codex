# Adapter notes: Macro Editor import format

Pinned from the player's own exports: the 40 files `book-NN-BookNN.ai.txt`
next to this project, exported for character `16b2734`. Books 1 and 2 had
real macros in them, so the format was seen with populated data, not only
empty slots.

## The format

- **Tool:** "Macro Editor" (named in each file's header). Format tag `"format": "macro-editor-ai-v1"`.
- **File layout:** a plain-text instruction block, then JSON between
  `<<<MACRO_JSON_BEGIN>>>` and `<<<MACRO_JSON_END>>>`.
- **Line endings:** CRLF.
- **JSON nesting:**
  `{format, character, scope: "book", books: [{book, name, pages: [{page, macros: [{slot, title, lines}]}]}]}`.
- **Indexing:** 1-based throughout. `book` is 1–40 and `page` is 1–10; a page is a canonical *set*.
- **Slot names:** `slot` is a name (`Ctrl1`…`Ctrl10`, `Alt1`…`Alt10`), always in that order, 20 per page.
- **Lines:** `lines` is always **exactly 6** strings, padded with `""`.
- **Escaping:** the exporter writes `<`, `>` and `'` as `<`, `>`, `'`, and `"` as `\"`.
  This is .NET's JSON encoder; the adapter escapes `& + \`` the same way.
  Re-serialising an unchanged export reproduces it byte for byte. All 40 exports
  are checked in `tests/test_build.py`.

## Answers to README Step 0

| Question | Answer | Evidence |
|---|---|---|
| Unit of import | **One book per file** (`scope: "book"`, one entry in `books`). | All 40 exports. |
| Whole book or single sets? | **Whole book.** The rules say not to add, remove or reorder pages, slots or keys, so every file carries all 10 pages × 20 slots. | Header rules. |
| Empty slot | `"title": ""` and `"lines": ["", "", "", "", "", ""]`. | Every empty slot in the exports. |
| Book titles | **Cannot be set.** The rules say to edit only `title` and `lines`, so `name` (`Book06`) is left as exported. Canonical book names are not written. | Header rules. |
| Stricter limits | Title ≤ 8 (same as 01 §1). Exactly 6 lines. **`{Name}` / `{!Name}` are tool variables**, so the validator rejects `{` and `}` in lines (rule `IMP`). No line-length limit is stated, so the 60-character rule from 01 §1 stands. | Header rules. |

## Consequences for the build

- **Whole-book replacement:** each emitted file is built on that book's export,
  which supplies the header, `character` and `name`. Only the managed pages are rewritten.
  - What happens to the other pages is set by `baseline` in `plan.json`:
    - `"blank"` (current setting, at the player's request): every non-managed page of an emitted book is emptied.
    - `"export"`: non-managed pages are kept byte-for-byte as exported (the 02 §3 merge).
- **Missing export:** if a book to be emitted has no export, the build stops with
  an explanation instead of inventing a header or blanking pages.
- **Output files:** each one has the same file name as its export, so it is
  clear which file replaces which book.

## Open items

- No link or documentation for Macro Editor was available. The format above
  comes from its exports and its own instruction block. If the tool ever
  rejects a file, compare it against a fresh export of the same book.
- The import mechanism is assumed to be the counterpart of the `.ai.txt` export.
