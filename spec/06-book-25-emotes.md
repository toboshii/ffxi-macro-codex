# Book 25 — Emotes

Shared emotes book. Reached from Common Alt 8. Set 1 holds everyday emotes; Sets 2-9 are free and are not imported (leave untouched).

Every set below is listed twice: a readable table, then the canonical JSON (the authoritative copy — import from the JSON, not the table). `null` = empty slot.

Sets defined in this book: 1, 10. Any set number not listed is **not imported** and must be left as-is in the game.

## Set 1 — Emotes

Everyday emotes. Sets 2-9 free for more.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Wave` | `/wave` |
| Ctrl 2 | `Bow` | `/bow` |
| Ctrl 3 | `Cheer` | `/cheer` |
| Ctrl 4 | `Clap` | `/clap` |
| Ctrl 5 | `Laugh` | `/laugh` |
| Ctrl 6 | `Joy` | `/joy` |
| Ctrl 7 | `Salute` | `/salute` |
| Ctrl 8 | `Nod` | `/nod` |
| Ctrl 9 | `Point` | `/point` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | `Dance1` | `/dance1` |
| Alt 2 | `Dance2` | `/dance2` |
| Alt 3 | `Dance3` | `/dance3` |
| Alt 4 | `Dance4` | `/dance4` |
| Alt 5 | `Sit` | `/sit` |
| Alt 6 | `Kneel` | `/kneel` |
| Alt 7 | `Praise` | `/praise` |
| Alt 8 | `Think` | `/think` |
| Alt 9 | `Sigh` | `/sigh` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 1,
  "name": "Emotes",
  "purpose": "Everyday emotes. Sets 2-9 free for more.",
  "ctrl": [
    {"title": "Wave", "lines": ["/wave"]},
    {"title": "Bow", "lines": ["/bow"]},
    {"title": "Cheer", "lines": ["/cheer"]},
    {"title": "Clap", "lines": ["/clap"]},
    {"title": "Laugh", "lines": ["/laugh"]},
    {"title": "Joy", "lines": ["/joy"]},
    {"title": "Salute", "lines": ["/salute"]},
    {"title": "Nod", "lines": ["/nod"]},
    {"title": "Point", "lines": ["/point"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    {"title": "Dance1", "lines": ["/dance1"]},
    {"title": "Dance2", "lines": ["/dance2"]},
    {"title": "Dance3", "lines": ["/dance3"]},
    {"title": "Dance4", "lines": ["/dance4"]},
    {"title": "Sit", "lines": ["/sit"]},
    {"title": "Kneel", "lines": ["/kneel"]},
    {"title": "Praise", "lines": ["/praise"]},
    {"title": "Think", "lines": ["/think"]},
    {"title": "Sigh", "lines": ["/sigh"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 10 — Common

Identical to `07-common-set.md`. Import that set here unchanged.
