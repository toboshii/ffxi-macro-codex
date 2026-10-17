# Vana'diel Macro Codex — Implementation Brief

**Audience:** Claude Code, plus the player who will review the output.
**Goal:** turn this documented FFXI macro system into JSON files that the player's macro import tool can load directly. Make it repeatable, validated, and easy to extend to new jobs.

## Files in this package

| File | What it is |
|---|---|
| `README.md` | This brief: the task, architecture, safety rules, acceptance criteria. |
| `01-system-spec.md` | The rulebook: game limits, the `<wait n>` rule, controller model, book map, set template, slot meanings, equipset numbering, 20-book variant. |
| `02-data-model.md` | Canonical JSON shapes, ownership rules, the full validation list (V1–V13), and adapter transformations. |
| `03-book-06-thief.md` | Thief book, Sets 1–10: tables plus canonical JSON. |
| `04-book-23-hub.md` | Hub book (job jumps, targeting). |
| `05-book-24-chat.md` | Chat book. |
| `06-book-25-emotes.md` | Emotes book. |
| `07-common-set.md` | The Common set, which is Set 10 in every managed book. |
| `08-new-job-template.md` | How to add the next job, plus a blank skeleton. |

In files 03–07, the fenced `json` blocks are authoritative. The tables are for human reading.

## Step 0 — Pin the importer's format (do this first)

The importer's JSON schema is **not documented here**. Do not guess field names, nesting or indexing. Before writing the adapter:

1. Ask the player for the import tool's name and link, plus any format documentation.
2. Ask for a **sample file exported from their own game**, with at least one populated book. It shows the real field names, whether indexes are 0- or 1-based, how titles and lines are stored, and whether files are per book, per set or per character.
3. From these, answer and record in `ADAPTER_NOTES.md`:
   - Is the unit of import a book, a set, or everything?
   - Does an import replace whole books, or can it patch single sets? This decides the merge behaviour in `02` §3.
   - How are empty slots represented?
   - Can book titles be set?
   - Is there a line-length or title-length limit stricter than the ones in `01` §1?

If any of these can't be answered, stop and ask the player. Don't ship an adapter built on assumptions.

## Architecture

```
ffxi-macros/
├── data/
│   ├── plan.json                 # config from 02 §1 (book count, book map, jobBooks, flags)
│   ├── common.json               # Set 10, from 07
│   └── books/
│       ├── 06-thf.json           # from 03 (Set 10 omitted, injected at build)
│       ├── 23-hub.json
│       ├── 24-chat.json
│       └── 25-emotes.json
├── schema/canonical.schema.json  # JSON Schema for the canonical shapes in 02 §1
├── src/
│   ├── load        # read plan + books, inject Common into Set 10 of every managed book
│   ├── validate    # V1–V13 from 02 §4; print every error with book/set/slot; non-zero exit on error
│   ├── transform   # wait migration, no-equipset mode, 20-book remap (02 §5)
│   └── adapter     # canonical → importer JSON (the only importer-specific code)
├── out/            # generated importer files; never hand-edited
├── tests/
└── ADAPTER_NOTES.md
```

Use any language. Python with only the standard library is a good default. The CLI should look like:

```
build [--plan data/plan.json] [--out out/] [--books 6,23] [--dry-run]
validate
migrate-waits <file>   # rewrites legacy /wait lines into inline <wait n>
```

`--dry-run` prints a per-book, per-set summary of what would be written and touches nothing.

### Seeding the data

Extract each fenced `json` block from files 03–07 into `data/` as is. Don't retype the macros. The Common set's navigation targets (`/macro book 23/24/25`) must be **generated from `plan.json`** at build time, so the 20-book variant works.

### Skeleton books (optional, off by default)

With `emitSkeletons: true`, the build also emits a book for every job in the book map that has no data file yet. Each contains only navigation slots (Ctrl 10 / Alt 10 on Sets 1–9) plus the Common set, so Hub jumps never land in an unrelated old book. This overwrites those books, so it stays off unless the player turns it on.

## Safety rules

1. **Back up first.** The player's macros live client-side in the game's `USER` folder. The README in `out/` must tell the player to copy that folder before importing.
2. **Only write managed books and sets** (`02` §3). Never emit spare books 26–40, and never emit unmanaged sets.
3. **Validate before writing.** The build refuses to write `out/` if any V-rule fails.
4. **Report placeholders** (V13). The Thief book has none now: Set 8 Alt 4 `Food` was `FOOD_NAME` and is set to Squid Sushi.

## Correction applied in this revision: inline waits

The first draft used standalone `/wait n` lines, which waste one of the six lines per macro. In the current game a wait is appended to the end of a line as `<wait n>`. All examples now follow that rule (`01` §1). The macros that changed:

| Book / Set / Slot | Macro | Before | After |
|---|---|---|---|
| 6 / 1,3,4,5 / Ctrl 3 | SATA | 5 lines (2 bare waits) | 3 lines |
| 6 / 7 / Ctrl 1 | TH tag | 5 lines (2 bare waits) | 3 lines |
| 6 / 7 / Ctrl 2 | TH AoE | 4 lines (1 bare wait) | 3 lines |
| 6 / 8 / Ctrl 1 | Warp | 3 lines (1 bare wait) | 2 lines |
| 6 / 8 / Ctrl 2 | Holla | 3 lines (1 bare wait) | 2 lines |

Other fixes from the same review:
- Navigation titles used a Unicode arrow (`→Set 2`), which can't be typed in game. They are now `>Set 2` / `>Set 1`.
- `Hate call` (9 characters) was over the 8-character title limit. It is now `HateCall`.
- `/mount "Chocobo"` is now `/mount Chocobo`.
- The food placeholder `<your food>` looked like a target token. It is now `FOOD_NAME` and flagged with `placeholder`.

## Acceptance criteria

- [ ] `ADAPTER_NOTES.md` records the importer format, based on a real sample export.
- [ ] `data/` matches the JSON blocks in 03–07 exactly (a test diffs them).
- [ ] `validate` passes on the shipped data. Tests prove each V-rule fails on a crafted bad input, especially V5/V6 (bare `/wait`, a misplaced `<wait>`, a non-integer wait).
- [ ] `migrate-waits` turns `["/ja \"A\" <me>", "/wait 1", "/ja \"B\" <me>"]` into `["/ja \"A\" <me> <wait 1>", "/ja \"B\" <me>"]`.
- [ ] `build` emits importer files for books 6, 23, 24 and 25 only, each with Common in Set 10, and no unmanaged sets.
- [ ] Changing `plan.json` to the 20-book layout rewrites every Common/Hub jump correctly, and validation still passes.
- [ ] Adding a job takes only a new file in `data/books/` and an entry in `plan.json`, with no code changes.
- [ ] `out/README.md` tells the player how to back up and import, and lists any placeholders to edit.
