# 02 — Canonical Data Model & Validation

The example macros (files 03–07) are written in a **canonical format** defined here. It is independent of the game's file format. The implementation keeps the canonical data as its source of truth and converts it to and from the game's macro files in a separate step (see `README.md` and `docs/GAMEFILES.md`).

## 1. Shapes

```jsonc
// Macro: an object, or null for an empty slot
{
  "title": "SATA",                       // 1-8 bytes as stored (ASCII; Japanese costs 2 each)
  "lines": [                             // 1-6 command lines
    "/ja \"Sneak Attack\" <me> <wait 1>",
    "/ja \"Trick Attack\" <me> <wait 1>",
    "/ws \"Rudra's Storm\" <t>"
  ],
  "placeholder": "optional note"         // present only when the user must edit before use
}

// Set
{
  "set": 1,                              // 1-10
  "name": "Live combat",                 // documentation only; not written to the game
  "purpose": "…",                        // documentation only
  "ctrl": [ /* exactly 10 macros-or-null, index 0 = Ctrl 1 */ ],
  "alt":  [ /* exactly 10 macros-or-null, index 0 = Alt 1 */ ]
}

// Book
{
  "book": 6,                             // 1-40
  "name": "THF",                         // can be written as the book name (mcr.ttl, 15 characters max)
  "sets": [ /* only the sets this system manages */ ]
}
```

A **plan** is the list of books to import, plus a config:

```jsonc
{
  "bookCount": 40,                       // 40 retail, 20 era (see 01 §8)
  "books": { "hub": 23, "chat": 24, "emotes": 25 },
  "jobBooks": { "THF": 6 },              // which job books exist; extend as jobs are added
  "equipsetsSupported": true,
  "emitSkeletons": false                 // see README §Skeleton books
}
```

## 2. Indexing

- `ctrl[0]` is Ctrl 1 and `ctrl[9]` is Ctrl 10. Same for `alt`.
- Book and set numbers are **1-based** in the canonical data. The game files are 0-based internally; convert only in `gamefile.py`.

## 3. Ownership: what an import may touch

- A book in the plan is **managed**. A set listed in a managed book is **managed**.
- Sets not listed in a managed book (e.g. Chat Sets 2–9) are **unmanaged** and must not be changed.
- Books not in the plan must not be changed at all.
- The game stores one set per file, so a push writes exactly the managed sets and leaves every other file alone. Unmanaged sets of a pushed book are emptied only when the plan's `baseline` is `blank`.

## 4. Validation rules (all must pass before anything is written)

| # | Rule |
|---|---|
| V1 | Every set has exactly 10 `ctrl` and 10 `alt` entries. |
| V2 | Title: 1–8 bytes as stored, printable ASCII or game characters (Japanese and accented letters cost 1–2 bytes, `<at:…>` codes 6). |
| V3 | 1–6 lines per macro. |
| V4 | Every line starts with `/`, is storable (printable ASCII, characters the game has a code for, or valid tokens) and is ≤ 60 bytes as stored. |
| V5 | No line matches `^/wait\b`. Waits are inline only. |
| V6 | `<wait n>` occurs at most once per line, is the final token, and `n` is an integer ≥ 1. |
| V7 | Quotes are balanced on every line. |
| V8 | Every `/macro book N` points at a book in the plan, and every `/macro set N` has 1 ≤ N ≤ 10. |
| V9 | Every `/equipset N` has 1 ≤ N ≤ 100. If `equipsetsSupported` is false, no macro may contain `/equipset`. |
| V10 | Set 10 of every managed book is exactly the Common set (`07-common-set.md`). |
| V11 | In each job book, Sets 1, 3, 4 and 5 share Ctrl 1–10 and Alt 5–10, and Set 1 equals Set 3. |
| V12 | Ctrl 10 and Alt 10 of every job-book set are navigation macros (rules in `01` §3.5). |
| V13 | Macros with a `placeholder` produce a warning listing each one. They are not an error. |

The reference generator that produced files 03–07 already enforces V1–V6. The implementation must enforce all thirteen.

## 5. Transformations applied on the way to the game

- **Wait migration:** for legacy input containing `/wait n` lines, merge each wait into the end of the previous line as `<wait n>` (rounding up to a whole second) and delete the wait line. If the previous line already has a wait, add the two together.
- **No-equipset mode:** replace each macro whose only line is `/equipset N` with `null`. Strip `/equipset` lines from multi-line macros, and drop the macro if no lines remain.
- **Book remap (20-book mode):** rewrite `/macro book N` and `/macro set N` targets in the Common set and Hub from the plan's `books` map.
