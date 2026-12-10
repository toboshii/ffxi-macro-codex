# Center layout

An alternative to the layout in `spec/`, which stays the default and is not
changed by anything here. Pick this one with:

```
./macros.py validate --profile center
./macros.py push     --profile center           # or --plan data/center/plan-20book.json
./macros.py emulate  --profile center           # or Options > Layout / plan in the emulator
```

The JSON files in this folder are the source of truth for the macros; the rules below are
`layouts/center.json` (format in `docs/LAYOUTS.md`), which other profiles can use too. Line rules, equipset
numbering, wait rules and the game file format are the same as in `spec/`.

## What it assumes about the controller

- LT/RT hold the Ctrl/Alt palette. While a palette is held, d-pad left/right
  moves the cursor and up/down changes set, as in `spec/01` §2.
- **Each bar's cursor stays where it was**, separately for Ctrl and Alt, across
  palette opens and set changes. So the cost of a macro is the distance from
  wherever that bar's cursor already sits, not from slot 1.
- The cursor is assumed to wrap (10 next to 1). The layout also works without
  wrapping. The emulator can test both (Options > Cursor at the ends).

## Design rules

1. **Most used in the middle.** Each row is ranked from the center outwards:
   slot 5, 6, 4, 7, 3, 8, 2, 9, 1. The cursor spends its time near the middle,
   so common actions are 0 to 2 presses away and nothing is more than 4 or 5
   away.
2. **The edges are utility.** Ctrl 10 is *Battle* (`/target <bt>`) on every page.
   Alt 1 is *Travel* (`/macro set 8`) on every page, and *Home* (`/macro set 1`)
   on the Travel page. Alt 10 is an edge-of-page utility that fits each page
   (gear on combat pages, a callout on Role tactics, *Assist* in Common). With
   wrapping, Alt 1 and Alt 10 sit next to each other.
3. **No navigation slots.** The d-pad already changes set in one press per set,
   so `>Set 2` / `Common` slots are gone. Sets are ordered so the busy ones
   are closest to Set 1 going both ways (up from 1 reaches 10, then 9).
4. **Never leave the job book.** There are no Hub, Chat or Emotes books. Social
   macros live in Sets 9-10 of every book, so there is nothing to jump back
   from. Change jobs with the in-game macro book menu.

## Sets

| Set | Name | Presses from Set 1 | Notes |
|---|---|---|---|
| 1 | Live combat | 0 | Copy of the library set in use (THF ships with /DNC, Set 6). |
| 2 | Job extras | 1 (down) | Combos, alternate weapon skills, medicine. |
| 10 | Common | 1 (up) | Shared. Party chat, rest, follow, check, leader callouts. |
| 3 | Role tactics | 2 | Pulling, TH tagging, camp callouts. |
| 9 | Social | 2 | Shared. Emotes, linkshell, tells, party management. |
| 4 | Content | 3 | Per event; THF keeps Trust / UnTrust here. |
| 8 | Travel & gear | 3, or Alt 1 from any page | Warps, sneak/invis, mount, utility gear, items. |
| 5, 6, 7 | Library A, B, C | 4-5 | Sub-job pages (THF: /WAR, /DNC, spare), only visited to *Copy Macro Set* onto Set 1. |

The old Gear set is merged into Travel & gear. The combat gear sets (TP, DT,
special, WS) are already on Sets 1-2. Idle, Move, Fish, Craft and Dig moved to
Travel.

## Slots on combat pages (Sets 1, 5, 6, 7)

| Slot | Ctrl (main job) | Alt (support) |
|---|---|---|
| 5 | Main weapon skill | Sub job: main ability or buff |
| 6 | Opener / combo | TP gear (`/equipset` job+0) |
| 4 | Core job ability (most used) | Sub job: second ability |
| 7 | Second weapon skill | DT gear (job+3) |
| 3 | Core job ability | Sub job: heal or defensive tool |
| 8 | Pull / ranged | Special gear (job+2) |
| 2 | Core job ability | Sub job: tool |
| 9 | Utility job ability | Status remedy item |
| 1 | SP ability / emergency | **Travel** |
| 10 | **Battle** target | Utility for the page (THF: WS gear) |

Rows are listed in rank order. The sub-job slots are Alt 2-5, one contiguous
block next to the center. Only they differ between Sets 5, 6 and 7. Set 1 must
equal one of them: whichever sub job is in use (rule V11 below). To switch sub
job in game, *Copy Macro Set* that library onto Set 1.

## Validation

V1-V9 and V13 are unchanged. The layout-specific rules, as written in `layouts/center.json`:

| # | Rule |
|---|---|
| V10 | Set 9 is exactly `social.json` and Set 10 exactly `common.json`, in every book. |
| V11 | Sets 5, 6, 7 are identical except Alt 2-5; Set 1 equals one of them completely. |
| V12 | Every set of every book has Battle on Ctrl 10 and Travel on Alt 1 (Home on Set 8). Common's Travel must be `/macro set 8`. |

Skeleton books for jobs without data contain only those fixed slots, plus
Social and Common.

## Compared with the spec layout

- **Removed:** Hub, Chat and Emotes books; `>Set N` and `Common` navigation slots;
  the Gear set; Battle/Assist/Check/Lock duplicates in Role tactics; the
  `TP call` callout (Common's *Status* covers it).
- **Dropped as rarely used, so type them if needed:** LS2 hi, Tell yes, Kick,
  Disband, alliance commands, Join/Decline (the game prompts for these), vote
  and nominate, Dance 2-4, Salute, Nod, Point, Praise, Think, Sigh, Attack/AtkOff.
- **Books:** only job books are used. The 20-book plan places DNC in 19 and SCH
  in 20, because no books are spent on shared sections. GEO and RUN stay
  unplaced.

## Adding a job

Copy the shape of `books/06-thf.json` to `books/NN-job.json`, following the
slot table above. Keep Ctrl 10 and Alt 1 exactly as in Common, and make Set 1 a
copy of one of the library sets 5-7. Then add the job to `jobBooks` in both
plans here and run `./macros.py validate --profile center`.
