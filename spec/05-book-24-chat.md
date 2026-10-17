# Book 24 — Chat

Shared chat book. Reached from Common Alt 9. Set 1 holds party/linkshell/tell lines and Set 2 holds party management (reached directly from Common Alt 7). Sets 3-9 are reserved for scripted callouts and are not imported (leave untouched).

Every set below is listed twice: a readable table, then the canonical JSON (the authoritative copy — import from the JSON, not the table). `null` = empty slot.

Sets defined in this book: 1, 2, 10. Any set number not listed is **not imported** and must be left as-is in the game.

## Set 1 — Party & tells

Party lines on Ctrl, linkshell and tells on Alt. Ctrl 10 goes to Set 2 (party management).

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Hi` | `/p Hi all, thanks for the invite` |
| Ctrl 2 | `brb` | `/p brb` |
| Ctrl 3 | `back` | `/p back` |
| Ctrl 4 | `Ready` | `/p Ready <call14>` |
| Ctrl 5 | `Pulling` | `/p Pulling <t>` |
| Ctrl 6 | `Need hp` | `/p Could use a heal please` |
| Ctrl 7 | `Moving` | `/p Moving, one sec` |
| Ctrl 8 | `Thanks` | `/p Thanks for the party!` |
| Ctrl 9 | `Status` | `/p HP <hpp>% TP <tp>` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | `LS hi` | `/l Hello all` |
| Alt 2 | `LS gn` | `/l Good night all` |
| Alt 3 | `LS2 hi` | `/l2 Hello all` |
| Alt 4 | `Tell sec` | `/t <r> One sec, brb` |
| Alt 5 | `Tell ty` | `/t <r> Thanks!` |
| Alt 6 | `Tell yes` | `/t <r> Sure, on my way` |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 1,
  "name": "Party & tells",
  "purpose": "Party lines on Ctrl, linkshell and tells on Alt. Ctrl 10 goes to Set 2 (party management).",
  "ctrl": [
    {"title": "Hi", "lines": ["/p Hi all, thanks for the invite"]},
    {"title": "brb", "lines": ["/p brb"]},
    {"title": "back", "lines": ["/p back"]},
    {"title": "Ready", "lines": ["/p Ready <call14>"]},
    {"title": "Pulling", "lines": ["/p Pulling <t>"]},
    {"title": "Need hp", "lines": ["/p Could use a heal please"]},
    {"title": "Moving", "lines": ["/p Moving, one sec"]},
    {"title": "Thanks", "lines": ["/p Thanks for the party!"]},
    {"title": "Status", "lines": ["/p HP <hpp>% TP <tp>"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    {"title": "LS hi", "lines": ["/l Hello all"]},
    {"title": "LS gn", "lines": ["/l Good night all"]},
    {"title": "LS2 hi", "lines": ["/l2 Hello all"]},
    {"title": "Tell sec", "lines": ["/t <r> One sec, brb"]},
    {"title": "Tell ty", "lines": ["/t <r> Thanks!"]},
    {"title": "Tell yes", "lines": ["/t <r> Sure, on my way"]},
    null,
    null,
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 2 — Party management

Invite, kick, leader, alliance and party votes on Ctrl/Alt. Reached from Common Alt 7 (Party) in every book.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Invite` | `/pcmd add <t>` |
| Ctrl 2 | `Kick` | `/pcmd kick <stpt>` |
| Ctrl 3 | `Leader` | `/pcmd leader <stpt>` |
| Ctrl 4 | `Leave` | `/pcmd leave` |
| Ctrl 5 | `Disband` | `/pcmd breakup` |
| Ctrl 6 | `AllyAdd` | `/acmd add <t>` |
| Ctrl 7 | `AllyLv` | `/acmd leave` |
| Ctrl 8 | `Join` | `/join` |
| Ctrl 9 | `Decline` | `/decline` |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Recruit` | `/t <t> Want to join our party? Inviting you now` |
| Alt 2 | `Ready?` | `/p Everyone ready? <call14>` |
| Alt 3 | `LeadTo` | `/p Passing leader to <stpt>` |
| Alt 4 | `MoveCamp` | `/p Moving camp, follow me <call14>` |
| Alt 5 | `Pos` | `/p I'm at <pos>` |
| Alt 6 | `Keep?` | `/nominate party "Keep going?" "Yes" "No"` |
| Alt 7 | `Vote Y` | `/vote 1` |
| Alt 8 | `Vote N` | `/vote 2` |
| Alt 9 | `LastRun` | `/p Last fight for me, heading out after this` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 2,
  "name": "Party management",
  "purpose": "Invite, kick, leader, alliance and party votes on Ctrl/Alt. Reached from Common Alt 7 (Party) in every book.",
  "ctrl": [
    {"title": "Invite", "lines": ["/pcmd add <t>"]},
    {"title": "Kick", "lines": ["/pcmd kick <stpt>"]},
    {"title": "Leader", "lines": ["/pcmd leader <stpt>"]},
    {"title": "Leave", "lines": ["/pcmd leave"]},
    {"title": "Disband", "lines": ["/pcmd breakup"]},
    {"title": "AllyAdd", "lines": ["/acmd add <t>"]},
    {"title": "AllyLv", "lines": ["/acmd leave"]},
    {"title": "Join", "lines": ["/join"]},
    {"title": "Decline", "lines": ["/decline"]},
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Recruit", "lines": ["/t <t> Want to join our party? Inviting you now"]},
    {"title": "Ready?", "lines": ["/p Everyone ready? <call14>"]},
    {"title": "LeadTo", "lines": ["/p Passing leader to <stpt>"]},
    {"title": "MoveCamp", "lines": ["/p Moving camp, follow me <call14>"]},
    {"title": "Pos", "lines": ["/p I'm at <pos>"]},
    {"title": "Keep?", "lines": ["/nominate party \"Keep going?\" \"Yes\" \"No\""]},
    {"title": "Vote Y", "lines": ["/vote 1"]},
    {"title": "Vote N", "lines": ["/vote 2"]},
    {"title": "LastRun", "lines": ["/p Last fight for me, heading out after this"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 10 — Common

Identical to `07-common-set.md`. Import that set here unchanged.
