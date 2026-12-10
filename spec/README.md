# Vana'diel Macro Codex — Implementation Brief

**Audience:** Claude Code, plus the player who will review the output.
**Goal:** keep this documented FFXI macro system as JSON and sync it with the player's game macro files in both directions (`pull` and `push`). Make it repeatable, validated, and easy to extend to new jobs.

## Files in this package

| File | What it is |
|---|---|
| `README.md` | This brief: the task, architecture, safety rules, acceptance criteria. |
| `01-system-spec.md` | The rulebook: game limits, the `<wait n>` rule, controller model, book map, set template, slot meanings, equipset numbering, 20-book variant. |
| `02-data-model.md` | Canonical JSON shapes, ownership rules, the full validation list (V1–V13), and the transformations applied on the way to the game files. |
| `03-book-06-thief.md` | Thief book, Sets 1–10: tables plus canonical JSON. |
| `04-book-23-hub.md` | Hub book (job jumps, targeting). |
| `05-book-24-chat.md` | Chat book. |
| `06-book-25-emotes.md` | Emotes book. |
| `07-common-set.md` | The Common set, which is Set 10 in every managed book. |
| `08-new-job-template.md` | How to add the next job, plus a blank skeleton. |

In files 03–07, the fenced `json` blocks are authoritative. The tables are for human reading.

## Step 0 — The game's file format (settled)

The codex reads and writes the game's own macro files (`mcr*.dat`) directly, so no import
tool and no importer format are involved. The format, the answers to the questions an
importer would have raised (unit, merge behaviour, empty slots, book titles, limits) and the
text tokens are recorded in `docs/GAMEFILES.md`. The short version: the unit is one set per file,
single sets can be patched, an empty slot is all zeros, book names live in `mcr.ttl`, and
titles and lines are limited to 8 and 60 bytes.

## Architecture

```
ffxi-macros/
├── data/
│   ├── plan.json                 # config from 02 §1 (book count, book map, jobBooks, flags)
│   ├── common.json               # Set 10, from 07
│   └── books/
│       ├── 06-thf.json           # from 03 (Set 10 omitted, injected when loaded)
│       ├── 23-hub.json
│       ├── 24-chat.json
│       └── 25-emotes.json
├── schema/canonical.schema.json  # JSON Schema for the canonical shapes in 02 §1
├── src/
│   ├── load        # read plan + books, inject Common into Set 10 of every managed book
│   ├── validate    # V1–V13 from 02 §4; print every error with book/set/slot; non-zero exit on error
│   ├── transform   # wait migration, no-equipset mode, 20-book remap (02 §5)
│   └── gamefile / gametext / gamesync   # game macro files <-> canonical (the only game-specific code)
├── tests/
└── docs/
    └── GAMEFILES.md
```

Use any language. Python with only the standard library is a good default. The CLI should look like:

```
pull  --user-dir USER/<id> [--plan data/plan.json] [--books 6,23] [--dry-run]   # game files -> data/
push  --user-dir USER/<id> [--plan data/plan.json] [--books 6,23] [--dry-run]   # data/ -> game files
restore --user-dir USER/<id> [--latest | NAME]
validate
migrate-waits <file>   # rewrites legacy /wait lines into inline <wait n>
```

`--dry-run` prints a per-book, per-set summary of what would be written and touches nothing.

### Seeding the data

Extract each fenced `json` block from files 03–07 into `data/` as is. Don't retype the macros. The Common set's navigation targets (`/macro book 23/24/25`) must be **generated from `plan.json`** when the plan is loaded, so the 20-book variant works.

### Skeleton books (optional, off by default)

With `emitSkeletons: true`, a push also writes a book for every job in the book map that has no data file yet. Each contains only navigation slots (Ctrl 10 / Alt 10 on Sets 1–9) plus the Common set, so Hub jumps never land in an unrelated old book. This overwrites those books, so it stays off unless the player turns it on.

## Safety rules

1. **Back up first.** The player's macros live client-side in the game's `USER` folder. `push` copies every `mcr*` file to a timestamped backup before writing, refuses while the game is running, and `restore` undoes it.
2. **Only write managed books and sets** (`02` §3). Never touch spare books 26–40, and never touch unmanaged sets (unless `baseline` is `blank`, which empties the unmanaged sets of pushed books).
3. **Validate before writing.** `push` refuses to write if any V-rule fails.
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

- [ ] `docs/GAMEFILES.md` records the game file format, checked against real game files.
- [ ] `data/` matches the JSON blocks in 03–07 exactly (a test diffs them).
- [ ] `validate` passes on the shipped data. Tests prove each V-rule fails on a crafted bad input, especially V5/V6 (bare `/wait`, a misplaced `<wait>`, a non-integer wait).
- [ ] `migrate-waits` turns `["/ja \"A\" <me>", "/wait 1", "/ja \"B\" <me>"]` into `["/ja \"A\" <me> <wait 1>", "/ja \"B\" <me>"]`.
- [ ] `push` writes books 6, 23, 24 and 25 only (plus skeleton books when enabled), each with Common in Set 10, and leaves every other file in the game folder byte for byte as it was.
- [ ] `pull` then `push` returns the same game files, and `push` then `pull` leaves `data/` unchanged.
- [ ] Changing `plan.json` to the 20-book layout rewrites every Common/Hub jump correctly, and validation still passes.
- [ ] Adding a job takes only a new file in `data/books/` and an entry in `plan.json`, with no code changes.
- [ ] `push` prints a per-set summary and the placeholders to edit, and the backup can be restored.
