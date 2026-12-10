# ffxi-macros: Vana'diel Macro Codex builder

![The macro emulator: the THF book's Set 2 on the Ctrl palette, with target, macro preview, nearby list, party and battle log](docs/emulator.png)

Keeps your FFXI macros as JSON (the macro system in `spec/`) and syncs them with
the game's own macro files, in both directions, with no other tool in between.
Python 3 standard library only.

```
./macros.py where                                   # find your character folder (USER/<id>)
./macros.py gamedata --user-dir USER/<id>           # optional: names for auto-translate codes and items
./macros.py pull     --user-dir USER/<id>           # game files -> data/*.json
./macros.py validate                                # check data/ against the rules
./macros.py push     --user-dir USER/<id>           # data/*.json -> game files (backs up first)
./macros.py restore  --user-dir USER/<id> --latest  # undo a push
./macros.py emulate                                 # try the layout with a controller
./macros.py migrate-waits <data file>               # legacy "/wait n" lines -> inline "<wait n>"
python3 -m unittest discover -s tests
```

`pull`, `push`, `validate` and `emulate` take `--plan` or `--profile center`
(= `--plan data/center/plan.json`; `--layout` still works as the old name), and `--user-dir` can be replaced by
`FFXI_USER_DIR`. `pull` and `push` take `--books` and `--dry-run`.

## Workflow: game -> JSON -> edit -> game

1. **Pull.** Close the game (it saves macros on logout). `./macros.py pull --dry-run`
   shows what would change in `data/`; drop `--dry-run` to write it. Slots that match
   what the plan would have pushed are left exactly as they are, so a pull only
   touches what you changed in game. Set names, purposes and placeholders are kept.
   To start from a job's existing in-game macros, add `--add-books N` (the game book
   number of a job that has no data file yet).
2. **Edit** `data/books/*.json` by hand, or with AI. `./macros.py validate` lists what
   breaks a rule, and `./macros.py emulate` lets you feel the layout first.
3. **Push.** Log out of the game, then `./macros.py push --dry-run` and `./macros.py push`.
   It only rewrites sets that changed, after copying every `mcr*` file to
   `USER/<id>/macrocodex-backups/`. It refuses while the game is running, and on damaged
   files. `restore` puts a backup back. `--set-book-names` also writes book names.

**Pulling with the wrong plan.** `pull` writes into the plan it is given, and the default is the classic one. If the
game clearly holds a different plan (another plan matches it at 60%+ and beats this one by 25 points), `pull` says so
and asks `Pull into data/plan.json anyway? [y/N]` before writing anything. It names the better plan
(`pull --profile center`). `--yes` answers for you, `--dry-run` just warns, and without a terminal the answer is no.

Common (and Social in the center layout) are shared definitions. If you edit one in
game, `pull` reports it, and `--update-common` takes it when every book got the same
edit. See `docs/GAMEFILES.md` for the file format and the text tokens.

**Japanese and auto-translate.** Japanese and accented text appear as real characters in the JSON.
Auto-translate phrases appear as `<at:02020101|Nice to meet you.>` once you have built the names file
(`./macros.py gamedata`, from your game install; it is not committed). You can write
`<at:Nice to meet you.>`, `<item:Potion>` or `<ki:Name>` yourself, and icons as `<ico:fire>`.
Without the names file everything still round-trips; codes just stay hex. Titles and lines are limited in
bytes (a Japanese character costs 2, an auto-translate code 6).

## Mirror mode: your macros as files, no system

If you only want to edit your macros as JSON instead of in game, without the macro system in
`spec/`, make a profile whose plan is just `{"mode": "mirror"}`:

```
mkdir data/mine && echo '{"mode": "mirror"}' > data/mine/plan.json
./macros.py pull --profile mine      # every game book with macros -> data/mine/books/NN-name.json
# edit the files
./macros.py push --profile mine      # back into the game (backs up first)
```

- Each file is one game book. `"book"` is the game book number (1-40), and `"name"` is free. Pull
  takes it from the game's book titles, and `push --set-book-names` writes it back.
- Nothing is renumbered. `/macro book 30` means game book 30.
- `pull` takes every book that holds macros, with no `--add-books`. Later pulls bring back
  in-game edits and new sets. `--books` and `--dry-run` work as usual.
- `push` writes only the sets in your files. `baseline` defaults to `"keep"`, so other sets and
  books are left alone.
- Validation keeps only what the game file needs as errors: title of 8 bytes or less (it may be
  empty), 6 lines or fewer, line of 60 bytes or less, and text the game can store. The codex's
  own style rules are warnings: bare `/wait` lines (V5), wait placement (V6), quotes (V7),
  `/macro` targets (V8), and lines that don't start with `/`.
- There's no layout unless you want one. `"layout": "./rules.json"` (format in `docs/LAYOUTS.md`)
  adds shared sets, copy rules and fixed slots. Layouts with shared books don't apply here.
  `jobMap`, `jobBooks`, `books` and `emitSkeletons` belong to layout mode and are refused.

## Layout

| Path | What |
|---|---|
| `spec/` | The system spec (authoritative). |
| `data/plan.json` | 40-book plan: shared books, `jobMap` (book map, drives Hub jumps), `jobBooks` (jobs with data), flags. |
| `data/plan-20book.json` | 20-book variant: Hub/Chat/Emotes share book 19 (Sets 1-2 / 3-4 / 5), DNC in book 20, SCH unplaced. |
| `data/common.json` | Set 10, injected into every pushed book. |
| `data/books/*.json` | Canonical books, written against the 40-book numbering. Set 10 omitted. |
| `schema/canonical.schema.json` | JSON Schema for the canonical shapes and the plan. |
| `src/macrocodex/` | `load` → `transform` → `validate`, `gamefile` / `gametext` / `gamesync` (game files), plus `cli`. |
| `tools/seed_data.py` | Re-extracts `data/` from the spec's JSON blocks. |
| `tools/render_spec.py` | Renders canonical sets as spec sections (table + JSON). Use it to keep `spec/` in sync when changing macros. |
| `src/macrocodex/emulator.py`, `web/` | The macro emulator (below): local server plus browser UI. |
| `data/center/` | Alternative "center" layout: its own plans, Common, Social and books. See `data/center/LAYOUT.md`. |
| `layouts/` | Layout files: the rules of each macro system (`classic.json`, `center.json`). See `docs/LAYOUTS.md`. |
| `src/macrocodex/layouts.py` | Reads and checks layout files. |
| `docs/GAMEFILES.md` | The game's macro file format, how the codex reads and writes it, and the text tokens. |

## Layouts

A **layout** is a rules file in `layouts/`: shared sets, shared books, which sets copy which,
fixed slots and skeletons. A **profile** is a data folder (`data/`, `data/center/`, any
`data/<name>/`) with its own `plan*.json`, shared set files and `books/`; its plan's `"layout"`
names the rules it follows, so several profiles can share one layout. `classic` (the default)
is the system in `spec/`. `center` puts the most used actions in the middle of each bar, with
targeting on slot 10, a Travel button and no Hub/Chat/Emotes books (rationale in
`data/center/LAYOUT.md`).

To make a profile, copy one: `cp -r data/center data/solo`, edit its books, and use
`--profile solo`. To make a new layout, write a file in `layouts/` (format in `docs/LAYOUTS.md`); no
code changes are needed.

## Plan flags

- **`emitSkeletons`** (currently `true`): every job in `jobMap` without a data
  file gets a navigation-only book (slot 10 on Sets 1–9, plus Common). Hub
  jumps then never land in an unrelated old book. **A push replaces those
  books' macros**, so pull them first (`--add-books`) if you want to keep them.
- **`baseline`** (currently `"blank"`): non-managed sets in pushed books are emptied.
  `"keep"` leaves them as they are in the game.
- **`equipsetsSupported`**: `false` drops `/equipset` slots and lines, for era
  servers.

Spare books (26–40 in the 40-book layout) are never touched.

## Adding a job

1. Copy the skeleton from `spec/08-new-job-template.md` to
   `data/books/NN-job.json`, using the 40-book number. Fill it in.
2. Add the job to `jobBooks` in `data/plan.json`. Its book number must match
   `jobMap`.
3. Run `./macros.py validate`, then `./macros.py push`.

No code changes are needed. The job's skeleton book is replaced by the real one.

## Switching to 20 books

Run `./macros.py push --plan data/plan-20book.json`, or copy its settings into
`plan.json`. Common's Hub/Chat/Emotes jumps, the Hub's job jumps and the
shared sections' own `>Set N` links are all regenerated from the plan.

## Macro emulator

`./macros.py emulate` lets you try the layout with a controller before
pushing anything. It places the books exactly as `push` would (Common in
Set 10, plan remaps, skeleton books), then opens a full-screen browser window
showing FFXI-style macro palettes, a chat log, the current target, a nearby
target list and a party list. It reads `data/` only and never touches the
game folder.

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
