# Book 23 — Hub

Shared navigation book. Reached from Common (Set 10) Ctrl 10 in every book. Set 1-2 jump to any job's book; Set 2 Alt holds general targeting.

Every set below is listed twice: a readable table, then the canonical JSON (the authoritative copy — import from the JSON, not the table). `null` = empty slot.

Sets defined in this book: 1, 2, 10. Any set number not listed is **not imported** and must be left as-is in the game.

## Set 1 — Job jump

Each slot opens that job's book at Set 1. Ctrl 1-10 = books 1-10, Alt 1-9 = books 11-19, Alt 10 = Set 2.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `WAR` | `/macro book 1`<br>`/macro set 1` |
| Ctrl 2 | `MNK` | `/macro book 2`<br>`/macro set 1` |
| Ctrl 3 | `WHM` | `/macro book 3`<br>`/macro set 1` |
| Ctrl 4 | `BLM` | `/macro book 4`<br>`/macro set 1` |
| Ctrl 5 | `RDM` | `/macro book 5`<br>`/macro set 1` |
| Ctrl 6 | `THF` | `/macro book 6`<br>`/macro set 1` |
| Ctrl 7 | `PLD` | `/macro book 7`<br>`/macro set 1` |
| Ctrl 8 | `DRK` | `/macro book 8`<br>`/macro set 1` |
| Ctrl 9 | `BST` | `/macro book 9`<br>`/macro set 1` |
| Ctrl 10 | `BRD` | `/macro book 10`<br>`/macro set 1` |
| Alt 1 | `RNG` | `/macro book 11`<br>`/macro set 1` |
| Alt 2 | `SAM` | `/macro book 12`<br>`/macro set 1` |
| Alt 3 | `NIN` | `/macro book 13`<br>`/macro set 1` |
| Alt 4 | `DRG` | `/macro book 14`<br>`/macro set 1` |
| Alt 5 | `SMN` | `/macro book 15`<br>`/macro set 1` |
| Alt 6 | `BLU` | `/macro book 16`<br>`/macro set 1` |
| Alt 7 | `COR` | `/macro book 17`<br>`/macro set 1` |
| Alt 8 | `PUP` | `/macro book 18`<br>`/macro set 1` |
| Alt 9 | `DNC` | `/macro book 19`<br>`/macro set 1` |
| Alt 10 | `>Set 2` | `/macro set 2` |

```json
{
  "set": 1,
  "name": "Job jump",
  "purpose": "Each slot opens that job's book at Set 1. Ctrl 1-10 = books 1-10, Alt 1-9 = books 11-19, Alt 10 = Set 2.",
  "ctrl": [
    {"title": "WAR", "lines": ["/macro book 1", "/macro set 1"]},
    {"title": "MNK", "lines": ["/macro book 2", "/macro set 1"]},
    {"title": "WHM", "lines": ["/macro book 3", "/macro set 1"]},
    {"title": "BLM", "lines": ["/macro book 4", "/macro set 1"]},
    {"title": "RDM", "lines": ["/macro book 5", "/macro set 1"]},
    {"title": "THF", "lines": ["/macro book 6", "/macro set 1"]},
    {"title": "PLD", "lines": ["/macro book 7", "/macro set 1"]},
    {"title": "DRK", "lines": ["/macro book 8", "/macro set 1"]},
    {"title": "BST", "lines": ["/macro book 9", "/macro set 1"]},
    {"title": "BRD", "lines": ["/macro book 10", "/macro set 1"]}
  ],
  "alt": [
    {"title": "RNG", "lines": ["/macro book 11", "/macro set 1"]},
    {"title": "SAM", "lines": ["/macro book 12", "/macro set 1"]},
    {"title": "NIN", "lines": ["/macro book 13", "/macro set 1"]},
    {"title": "DRG", "lines": ["/macro book 14", "/macro set 1"]},
    {"title": "SMN", "lines": ["/macro book 15", "/macro set 1"]},
    {"title": "BLU", "lines": ["/macro book 16", "/macro set 1"]},
    {"title": "COR", "lines": ["/macro book 17", "/macro set 1"]},
    {"title": "PUP", "lines": ["/macro book 18", "/macro set 1"]},
    {"title": "DNC", "lines": ["/macro book 19", "/macro set 1"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ]
}
```

## Set 2 — Job jump 2 + targeting

Remaining jobs (books 20-22) on Ctrl, general targeting on Alt.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `SCH` | `/macro book 20`<br>`/macro set 1` |
| Ctrl 2 | `GEO` | `/macro book 21`<br>`/macro set 1` |
| Ctrl 3 | `RUN` | `/macro book 22`<br>`/macro set 1` |
| Ctrl 4 | — | *(empty)* |
| Ctrl 5 | — | *(empty)* |
| Ctrl 6 | — | *(empty)* |
| Ctrl 7 | — | *(empty)* |
| Ctrl 8 | — | *(empty)* |
| Ctrl 9 | — | *(empty)* |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Battle` | `/target <bt>` |
| Alt 2 | `Assist` | `/assist <stpt>` |
| Alt 3 | `Lock` | `/lockon` |
| Alt 4 | `Check` | `/check <t>` |
| Alt 5 | `Follow` | `/follow <stpc>` |
| Alt 6 | `Attack` | `/attack <t>` |
| Alt 7 | `AtkOff` | `/attackoff` |
| Alt 8 | `Heal` | `/heal` |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 2,
  "name": "Job jump 2 + targeting",
  "purpose": "Remaining jobs (books 20-22) on Ctrl, general targeting on Alt.",
  "ctrl": [
    {"title": "SCH", "lines": ["/macro book 20", "/macro set 1"]},
    {"title": "GEO", "lines": ["/macro book 21", "/macro set 1"]},
    {"title": "RUN", "lines": ["/macro book 22", "/macro set 1"]},
    null,
    null,
    null,
    null,
    null,
    null,
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Battle", "lines": ["/target <bt>"]},
    {"title": "Assist", "lines": ["/assist <stpt>"]},
    {"title": "Lock", "lines": ["/lockon"]},
    {"title": "Check", "lines": ["/check <t>"]},
    {"title": "Follow", "lines": ["/follow <stpc>"]},
    {"title": "Attack", "lines": ["/attack <t>"]},
    {"title": "AtkOff", "lines": ["/attackoff"]},
    {"title": "Heal", "lines": ["/heal"]},
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 10 — Common

Identical to `07-common-set.md`. Import that set here unchanged.
