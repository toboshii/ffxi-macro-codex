# 01 — System Specification

The Vana'diel Macro Codex is a macro layout for Final Fantasy XI built for **gamepad play**. Its rules make every job book look and behave the same, so muscle memory carries over from job to job. This file is the rulebook. The example macros live in files 03–07.

## 1. Game constraints the system is built around

| Constraint | Value | Notes |
|---|---|---|
| Macro books | 40 (retail) | Era/private servers often have 20. See §8. |
| Sets per book | 10 | Sets are numbered 1–10. |
| Macros per set | 20 | 10 on the **Ctrl** row, 10 on the **Alt** row. |
| Lines per macro | 6 max | Lines are scarce. Never spend one on a bare wait. |
| Title length | 8 characters max | ASCII only. |
| Line length | Keep ≤ 60 characters | Treat as a hard limit. The game file stores at most 60 bytes per line (an auto-translate token costs 6). |
| Equipment sets | 100 | Used via `/equipset N`. |

### The wait rule (important)

Delays are written **inline at the end of the line that should be followed by the pause**, as `<wait n>` where `n` is a whole number of seconds:

```
/ja "Sneak Attack" <me> <wait 1>
/ja "Trick Attack" <me> <wait 1>
/ws "Rudra's Storm" <t>
```

- Never write a standalone `/wait n` line. It wastes one of the six lines.
- `<wait n>` appears at most once per line and is always the last token.
- `n` is an integer of 1 or more. No decimals.
- The last line of a macro never needs a wait.

### Other syntax conventions

- Names that contain spaces or apostrophes are double-quoted: `/ja "Sneak Attack" <me>`, `/ws "Rudra's Storm" <t>`. Single-word names are quoted too, for consistency (`/ja "Feint" <me>`). The exceptions are commands that take a bare argument, like `/equipset 31`, `/macro set 2` and `/mount Chocobo`.
- All text is plain ASCII. No auto-translate tokens and no Unicode arrows. Navigation titles use `>`, as in `>Set 2`.
- Targets used: `<t>` current target, `<me>` self, `<bt>` party's battle target, `<stpt>` sub-target a party member, `<stpc>` sub-target a player character, `<r>` last tell sender.
- Chat placeholders used: `<hpp>`, `<tp>`, `<call14>`.

## 2. Controller model

- In the game's gamepad config, **L2/LT opens the Ctrl palette** and **R2/RT opens the Alt palette**. Both are set to *hold* mode, not toggle.
- While a palette is held, the d-pad moves through it: up/down changes set, left/right moves the cursor, and confirm fires the selected macro.
- Every slot costs cursor travel, so **lower slot numbers hold the most-used actions**. Slot 10 is always navigation.
- Optional: the Windower addon XIVCrossbar fires trigger + face/d-pad combos with no cursor travel. This layout maps onto it unchanged. It is out of scope for the codex.

## 3. The five rules

1. **Book = job number.** Each job's book number is its position in the job list (§4). Thief is book 6.
2. **Same shape everywhere.** Every job book uses the same set template (§5). Set 1 is always live combat, and Set 10 is always Common.
3. **Ctrl row = main job.** It holds weapon skills and main-job abilities, aimed outward.
4. **Alt row = everything else.** It holds sub-job tools, gear swaps, items and party callouts.
5. **Slot 10 always navigates.** Ctrl 10 flips between Set 1 and Set 2 (on other sets it returns to Set 1). Alt 10 goes to Common (on Common it returns to Set 1).

## 4. Book map (40-book layout)

| Book | Contents | Book | Contents |
|---|---|---|---|
| 1 | WAR | 12 | SAM |
| 2 | MNK | 13 | NIN |
| 3 | WHM | 14 | DRG |
| 4 | BLM | 15 | SMN |
| 5 | RDM | 16 | BLU |
| **6** | **THF (implemented)** | 17 | COR |
| 7 | PLD | 18 | PUP |
| 8 | DRK | 19 | DNC |
| 9 | BST | 20 | SCH |
| 10 | BRD | 21 | GEO |
| 11 | RNG | 22 | RUN |
| **23** | **Hub (implemented)** | 26 | Crafting (reserved) |
| **24** | **Chat (implemented)** | 27 | Fishing (reserved) |
| **25** | **Emotes (implemented)** | 28–40 | Spare (never touched) |

## 5. Set template (every job book)

| Set | Name | Purpose |
|---|---|---|
| 1 | Live combat | Home page. A copy of the sub-job library set currently in use. |
| 2 | Job extras | Situational abilities and alternate weapon skills. |
| 3 | Sub-job library A | Full combat page for the most-used sub job. |
| 4 | Sub-job library B | Full combat page for the second sub job. |
| 5 | Sub-job library C | Full combat page for the third sub job. |
| 6 | Gear | Equipset swaps: the job's own sets on Ctrl, shared sets on Alt. |
| 7 | Role tactics | Job-specific procedures (TH tagging for THF, cure rotations for WHM, ...). |
| 8 | Travel & items | Warps, sneak/invisible, medicines, food. |
| 9 | Content | Empty except navigation. Filled per event. |
| 10 | Common | Identical in every book (`07-common-set.md`). |

**Sub-job swap workflow:** Sets 3–5 are the stored copies. When the player changes sub job, they use the in-game *Copy Macro Set* to paste the matching library set onto Set 1. The codex ships Set 1 as a copy of Set 3.

## 6. Slot meanings (every combat page: Sets 1, 3, 4, 5)

| Slot | Ctrl (main job) | Alt (support) |
|---|---|---|
| 1 | Main weapon skill | Sub job: heal or defensive tool |
| 2 | Second weapon skill | Sub job: buff |
| 3 | Opener / combo macro | Sub job: tool |
| 4 | Core job ability (most used) | Sub job: tool |
| 5 | Core job ability | TP gear (`/equipset` job+0) |
| 6 | Core job ability | DT gear (`/equipset` job+3) |
| 7 | Pull / ranged attack | Status remedy item |
| 8 | Utility job ability | Job special gear (`/equipset` job+2) |
| 9 | SP ability / emergency | Party callout |
| 10 | `/macro set 2` | `/macro set 10` |

Only Alt 1–4 differ between the sub-job library sets. Ctrl 1–10 and Alt 5–10 are identical across Sets 1, 3, 4 and 5.

If a job has nothing for a slot, **leave the slot empty**. Don't reuse it for something else.

## 7. Equipment set numbering

- **1–10: shared.** 1 Idle, 2 Movement, 3 Fishing, 4 Crafting, 5 Digging, 6–10 free.
- **Job blocks:** job *N* owns four sets starting at `10 + (N−1)×4 + 1`, in the fixed order **+0 TP, +1 WS, +2 Special, +3 DT**.
- **99–100:** free.

| Job | N | TP | WS | Special | DT |
|---|---|---|---|---|---|
| WAR | 1 | 11 | 12 | 13 | 14 |
| MNK | 2 | 15 | 16 | 17 | 18 |
| WHM | 3 | 19 | 20 | 21 | 22 |
| BLM | 4 | 23 | 24 | 25 | 26 |
| RDM | 5 | 27 | 28 | 29 | 30 |
| **THF** | **6** | **31** | **32** | **33 (TH)** | **34** |
| PLD | 7 | 35 | 36 | 37 | 38 |
| DRK | 8 | 39 | 40 | 41 | 42 |
| BST | 9 | 43 | 44 | 45 | 46 |
| BRD | 10 | 47 | 48 | 49 | 50 |
| RNG | 11 | 51 | 52 | 53 | 54 |
| SAM | 12 | 55 | 56 | 57 | 58 |
| NIN | 13 | 59 | 60 | 61 | 62 |
| DRG | 14 | 63 | 64 | 65 | 66 |
| SMN | 15 | 67 | 68 | 69 | 70 |
| BLU | 16 | 71 | 72 | 73 | 74 |
| COR | 17 | 75 | 76 | 77 | 78 |
| PUP | 18 | 79 | 80 | 81 | 82 |
| DNC | 19 | 83 | 84 | 85 | 86 |
| SCH | 20 | 87 | 88 | 89 | 90 |
| GEO | 21 | 91 | 92 | 93 | 94 |
| RUN | 22 | 95 | 96 | 97 | 98 |

For casters, "TP" means the job's main idle/engaged set and "WS" its nuke or cure-potency set. The order stays the same.

The macros only *call* equipsets. Creating the equipment sets themselves is done in game and is out of scope for the codex.

## 8. 20-book variant (era/private servers)

If the client has only 20 books:

- Books 1–18 stay as job books (WAR through PUP, the 75-era jobs plus PUP). DNC and SCH move to whichever books the player chooses. Make this a config value.
- **Book 19:** Hub in Sets 1–2, Chat in Sets 3–4, Emotes in Set 5, Sets 6–9 free, Set 10 Common.
- **Book 20:** free.
- Common's navigation lines then point at book 19 and the matching sets. The codex must generate Common's jump lines from the book map config, not hard-code 23/24/25.
- Era servers may not support `/equipset`. Gear slots are then left empty (see `02-data-model.md` §5).
