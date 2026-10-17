# ffxi-macros: Vana'diel Macro Codex builder

Turns the documented macro system in `spec/` into Macro Editor import files
(`*.ai.txt`). Python 3 standard library only.

```
./macros.py validate [--plan data/plan.json]
./macros.py build    [--plan data/plan.json] [--out out/] [--exports ..] [--books 6,23] [--dry-run]
./macros.py migrate-waits <data file>      # legacy "/wait n" lines -> inline "<wait n>"
./macros.py emulate  [--plan data/plan.json] [--windowed] [--no-browser] [--port 8765]
# build, validate and emulate also take --layout center (= --plan data/center/plan.json)
python3 -m unittest discover -s tests
```

`build` validates first and writes nothing if any rule fails. `--exports`
is the folder of Macro Editor exports (default: the folder that contains
this project). Every emitted book needs an export, which supplies the file
header and character id.

## Layout

| Path | What |
|---|---|
| `spec/` | The system spec (authoritative). |
| `data/plan.json` | 40-book plan: shared books, `jobMap` (book map, drives Hub jumps), `jobBooks` (jobs with data), flags. |
| `data/plan-20book.json` | 20-book variant: Hub/Chat/Emotes share book 19 (Sets 1-2 / 3-4 / 5), DNC in book 20, SCH unplaced. |
| `data/common.json` | Set 10, injected into every emitted book. |
| `data/books/*.json` | Canonical books, written against the 40-book numbering. Set 10 omitted. |
| `schema/canonical.schema.json` | JSON Schema for the canonical shapes and the plan. |
| `src/macrocodex/` | `load` → `transform` → `validate` → `adapter`, plus `cli`. |
| `tools/seed_data.py` | Re-extracts `data/` from the spec's JSON blocks. |
| `tools/render_spec.py` | Renders canonical sets as spec sections (table + JSON). Use it to keep `spec/` in sync when changing macros. |
| `out/` | Generated; wiped and rewritten by each build. Never edit it. |
| `src/macrocodex/emulator.py`, `web/` | The macro emulator (below): local server plus browser UI. |
| `data/center/` | Alternative "center" layout: its own plans, Common, Social and books. See `data/center/LAYOUT.md`. |
| `src/macrocodex/layouts.py` | What differs per layout (shared sets, shared books, skeletons). The plan's `layout` picks one. |
| `ADAPTER_NOTES.md` | How the Macro Editor format was pinned. |

## Layouts

A plan's `"layout"` picks the macro system. `classic` (the default, used
when the key is absent) is the system in `spec/`. `center` is an alternative
layout in `data/center/`: most used actions in the middle of each bar,
targeting on slot 10, a Travel button, and no Hub/Chat/Emotes books. Its
rules and rationale are in `data/center/LAYOUT.md`. A layout folder holds its
own `plan*.json`, `common.json` (plus `social.json` for center) and `books/`.

## Plan flags

- **`emitSkeletons`** (currently `true`): every job in `jobMap` without a data
  file gets a navigation-only book (slot 10 on Sets 1–9, plus Common). Hub
  jumps then never land in an unrelated old book.
- **`baseline`** (currently `"blank"`): non-managed sets in emitted books are emptied.
  `"export"` keeps them as exported.
- **`equipsetsSupported`**: `false` drops `/equipset` slots and lines, for era
  servers.

Spare books (26–40 in the 40-book layout) are never emitted.

## Adding a job

1. Copy the skeleton from `spec/08-new-job-template.md` to
   `data/books/NN-job.json`, using the 40-book number. Fill it in.
2. Add the job to `jobBooks` in `data/plan.json`. Its book number must match
   `jobMap`.
3. Run `./macros.py validate`, then `./macros.py build`.

No code changes are needed. The job's skeleton book is replaced by the real one.

## Switching to 20 books

Run `./macros.py build --plan data/plan-20book.json`, or copy its settings into
`plan.json`. Common's Hub/Chat/Emotes jumps, the Hub's job jumps and the
shared sections' own `>Set N` links are all regenerated from the plan.

## Macro emulator

`./macros.py emulate` lets you try the layout with a controller before
importing anything. It places the books exactly as `build` would (Common in
Set 10, plan remaps, skeleton books), then opens a full-screen browser window
showing FFXI-style macro palettes, a chat log, the current target, a nearby
target list and a party list. It reads `data/` only and writes nothing to
`out/` or the game.

- **Controls follow 01 §2.** Hold LT for the Ctrl palette and RT for Alt.
  While a palette is held, the d-pad moves the cursor (left/right) and changes
  set (up/down), and A fires. Press Y in the emulator for the full control list,
  including keyboard (Q/E hold palettes, 1-0 fire directly) and touch.
- **Macros run line by line.** `<wait n>` is timed, and sub-targets
  (`<stpt>`, `<stpc>`, ...) put an arrow on the party or nearby list.
  `/macro book|set` really switches the palette. Actions carry approximate
  action locks, so a `<wait>` that is too short fails in the log, as it would
  in game.
- **Input cost.** The target panel shows how many presses and how long the last
  macro took from opening the palette, plus the session average. Slots show
  how often they were fired.
- **Live editing.** Edit `data/`, then choose *Reload macros* in Options
  (Menu button). The plan can be switched there too. Validation errors and
  placeholders are listed in the chat log and the help screen. They don't
  stop the emulator.

The browser is picked automatically: native Chromium in app mode, else native
Firefox in kiosk mode. Flatpak browsers are a last resort because they can't
see controllers: browsers find gamepads through udev, which the Flatpak sandbox
hides. Use `--browser "cmd ..."` to
choose one, `--windowed` to skip full screen, or `--no-browser` and open the
printed URL yourself. With its own Chromium window, the command exits when the
window closes. To quit without a keyboard, hold **View + Menu** for a second, or
choose *Quit emulator* in Options. Both close the emulator's own window and stop
the server. In a terminal, Ctrl+C also works.

On a Steam Deck or Legion Go in Gaming Mode, add `macros.py` as a non-Steam
game with launch options `emulate`, and give it the *Gamepad* controller
template so the triggers and d-pad reach the browser as a standard pad. The
UI scales to the window and is sized for a 1920x1200 8" screen.

Game behaviour the spec doesn't pin down (lock times, log wording, the field
controls outside the palettes) is approximate. The constants are at the top
of `web/app.js`. Check `<wait>` timings that matter in game.
