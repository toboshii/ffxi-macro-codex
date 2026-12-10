# Layouts and profiles

A **layout** is the set of structural rules a macro system follows. It is a JSON file in
`layouts/`; `classic.json` (the system in `spec/`) and `center.json` (`data/center/LAYOUT.md`)
ship with the codex. A **profile** is a data folder with plans and books: `data/` itself,
`data/center/`, or any `data/<name>/`. Its plan names the layout it follows, so many profiles can
share one layout:

```jsonc
// data/solo/plan.json
{"layout": "center", "bookCount": 40, "jobMap": {...}, "jobBooks": {"THF": 6}}
```

`"layout"` is a name (looked up as `layouts/<name>.json`) or a path ending in `.json`, relative to
the plan (`"./my-rules.json"`). Without it the layout is `classic`. Commands pick a profile with
`--profile <name>` (`data/<name>/plan.json`; `default` is `data/plan.json`) or `--plan <file>`.

A new layout needs no Python: write the file, point a plan at it, run `./macros.py validate`.

## The file

```jsonc
{
  "name": "center",
  "description": "What it is for.",
  "sharedSets":   [ ... ],
  "sharedBooks":  [ ... ],
  "copies":       [ ... ],
  "fixed":        [ ... ],
  "sharedChecks": [ ... ],
  "skeleton":     { ... }
}
```

Every key is optional. Unknown keys, bad set or slot names, and rules that refer to sets the layout
doesn't share are refused with an error naming the file and the key.

**Sets** are a list (`[1, 3, 4, 5]`), a string (`"1-9"`, `"1-7,9-10"`) or `"all"` (every set of the
book). **Slots** are `"Ctrl 10"`, `"Alt 1"`, or ranges such as `"Alt 5-10"`.

### `sharedSets` (rule V10)

Sets that are identical in every book. Each comes from a data file in the profile folder and is
injected into every book that doesn't define that set itself.

```json
"sharedSets": [{"set": 9, "file": "social.json", "label": "Social"},
               {"set": 10, "file": "common.json", "label": "Common"}]
```

A `/macro set N` line inside a shared book is never shifted when N is a shared set (Common is the same
set wherever you are).

Any set can be shared, and a layout may share none. The file's own `"set"` must match the layout's
`set`, or loading stops with an error.

### `sharedBooks`

Books shared by every job, like classic's Hub, Chat and Emotes. `book` is the canonical number (23-40;
1-22 are the job books) and `title` is the `"name"` of the book's data file. The plan places each one:

```json
"sharedBooks": [{"key": "hub", "book": 23, "title": "Hub"}]
```
```json
// plan.json
"books": {"hub": 23}                       // or {"hub": {"book": 19, "set": 1}} to share a book (20-book layout)
```

`/macro book 23` lines anywhere are rewritten to wherever the plan puts the book, and `/macro set N` lines
inside it are shifted with it.

### `copies` (rule V11, job books only)

A set that must repeat another set, wholly or in some slots. Classic's combat pages share everything but
the sub-job slots, and Set 1 is a copy of Set 3:

```json
"copies": [{"sets": [3, 4, 5], "of": 1, "slots": ["Ctrl 1-10", "Alt 5-10"]},
           {"sets": [1], "of": 3, "note": "Set 1 must be a copy of Set 3"}]
```

Without `slots`, every slot must match. `note` is added to the error message. `of` may also be a list:
the set must then equal any one of them, which is how center lets Set 1 be a copy of whichever sub-job
library is in use (`{"sets": [1], "of": [5, 6, 7]}`). Differences are reported against the closest one.

### `fixed` (rule V12, job books only)

Slots every set must hold, such as navigation or targeting. The macro is written out, or taken from a
shared set (after the plan's renumbering):

```json
"fixed": [{"sets": [1, 3, 4, 5], "slot": "Ctrl 10", "macro": {"title": ">Set 2", "lines": ["/macro set 2"]}},
          {"sets": "all", "slot": "Ctrl 10", "macro": {"from": 10, "slot": "Ctrl 10"}}]
```

Title and lines are compared; a `placeholder` note doesn't count.

### `sharedChecks` (rule V12)

A slot of a shared set that must hold certain lines, for consistency with the fixed slots:

```json
"sharedChecks": [{"set": 10, "slot": "Alt 1", "lines": ["/macro set 8"],
                  "message": "Common Alt 1 must be the Travel jump -> /macro set 8"}]
```

### `skeleton`

With the plan's `emitSkeletons`, every job without a data file gets a book holding only the fixed slots
on these sets (shared sets are added as always):

```json
"skeleton": {"sets": "1-8", "name": "Skeleton", "purpose": "Targeting and travel only."}
```

## The two shipped layouts

| | classic | center |
|---|---|---|
| Shared sets | 10 Common | 9 Social, 10 Common |
| Shared books | Hub 23, Chat 24, Emotes 25 | none |
| Copies | 3, 4, 5 copy Set 1 in Ctrl 1-10, Alt 5-10; Set 1 copies Set 3 | 6, 7 copy Set 5 except Alt 2-5; Set 1 copies one of 5, 6, 7 |
| Fixed | Ctrl 10 `>Set 2` / `>Set 1`, Alt 10 `Common` on Sets 1-9 | Ctrl 10 Battle from Common, Alt 1 Travel (Home on Set 8) |
| Skeleton | Sets 1-9 | Sets 1-8 |

`schema/layout.schema.json` describes the file for editors.
