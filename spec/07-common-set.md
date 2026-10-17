# Set 10 — Common (shared by every book)

This set is written to **Set 10 of every book the system manages**: each implemented job book, books 23–25, and any skeleton job book. It must be byte-identical everywhere, so the importer should generate it from this one definition rather than copying text per book.

Its navigation slots assume the book map in `01-system-spec.md`: Ctrl 10 → Hub (book 23), Alt 9 → Chat (book 24), Alt 7 → Party management (book 24 Set 2), Alt 8 → Emotes (book 25), Alt 10 → Set 1 of the current book.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `brb` | `/p brb` |
| Ctrl 2 | `back` | `/p back` |
| Ctrl 3 | `ty` | `/p ty!` |
| Ctrl 4 | `Wave` | `/wave` |
| Ctrl 5 | `Bow` | `/bow` |
| Ctrl 6 | `Cheer` | `/cheer` |
| Ctrl 7 | `Clap` | `/clap` |
| Ctrl 8 | `Heal` | `/heal` |
| Ctrl 9 | `Status` | `/p HP <hpp>% TP <tp>` |
| Ctrl 10 | `Hub` | `/macro book 23`<br>`/macro set 1` |
| Alt 1 | `LS hi` | `/l Hello all` |
| Alt 2 | `LS gn` | `/l Good night all` |
| Alt 3 | `Tell sec` | `/t <r> One sec, brb` |
| Alt 4 | `Tell ty` | `/t <r> Thanks!` |
| Alt 5 | `Dance` | `/dance1` |
| Alt 6 | `Laugh` | `/laugh` |
| Alt 7 | `Party` | `/macro book 24`<br>`/macro set 2` |
| Alt 8 | `Emotes` | `/macro book 25`<br>`/macro set 1` |
| Alt 9 | `Chat` | `/macro book 24`<br>`/macro set 1` |
| Alt 10 | `>Set 1` | `/macro set 1` |

```json
{
  "set": 10,
  "name": "Common",
  "purpose": "Identical in every book. Quick chat and emotes on Ctrl, jumps to the shared books (Hub, Party, Emotes, Chat) on Alt.",
  "ctrl": [
    {"title": "brb", "lines": ["/p brb"]},
    {"title": "back", "lines": ["/p back"]},
    {"title": "ty", "lines": ["/p ty!"]},
    {"title": "Wave", "lines": ["/wave"]},
    {"title": "Bow", "lines": ["/bow"]},
    {"title": "Cheer", "lines": ["/cheer"]},
    {"title": "Clap", "lines": ["/clap"]},
    {"title": "Heal", "lines": ["/heal"]},
    {"title": "Status", "lines": ["/p HP <hpp>% TP <tp>"]},
    {"title": "Hub", "lines": ["/macro book 23", "/macro set 1"]}
  ],
  "alt": [
    {"title": "LS hi", "lines": ["/l Hello all"]},
    {"title": "LS gn", "lines": ["/l Good night all"]},
    {"title": "Tell sec", "lines": ["/t <r> One sec, brb"]},
    {"title": "Tell ty", "lines": ["/t <r> Thanks!"]},
    {"title": "Dance", "lines": ["/dance1"]},
    {"title": "Laugh", "lines": ["/laugh"]},
    {"title": "Party", "lines": ["/macro book 24", "/macro set 2"]},
    {"title": "Emotes", "lines": ["/macro book 25", "/macro set 1"]},
    {"title": "Chat", "lines": ["/macro book 24", "/macro set 1"]},
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ]
}
```
