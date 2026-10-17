# Book 06 — THF

Thief's job book, tuned for **leveling at THF 40 / WAR 20**. Only abilities and weapon skills available at that level are used:

- THF 40: Steal, Sneak Attack, Flee, Trick Attack and Mug, plus Perfect Dodge (SP ability). Hide, Feint, Despoil and Bully come later.
- WAR 20 sub: Provoke and Berserk. Defender and Warcry come later.
- Dagger weapon skills: Viper Bite (main), Gust Slash, Shadowstitch, Wasp Sting, and Cyclone (AoE).

Sets 1, 3, 4 and 5 share the same Ctrl row and the same Alt 5-10; only Alt 1-4 change with the sub job. Set 1 ships as /WAR (a copy of Set 3). Sets 4 and 5 are spare library pages with Alt 1-4 empty, ready for your next sub job. Party management lives in the Chat book (Book 24 Set 2), reached from Common Alt 7 (`Party`).

Every set below is listed twice: a readable table, then the canonical JSON (the authoritative copy — import from the JSON, not the table). `null` = empty slot.

Sets defined in this book: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10. Any set number not listed is **not imported** and must be left as-is in the game.

> Set 10 (Common) is identical in every book. It is reproduced here for completeness; see `07-common-set.md`.

## Set 1 — Live combat

Home page for THF 40 / WAR 20. A copy of Set 3 (/WAR). Alt 1 and Alt 4 stay empty: WAR 20 has no heal, defensive tool or second tool yet.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Viper` | `/ws "Viper Bite" <t>` |
| Ctrl 2 | `Gust` | `/ws "Gust Slash" <t>` |
| Ctrl 3 | `SATA` | `/ja "Sneak Attack" <me> <wait 1>`<br>`/ja "Trick Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 4 | `SA` | `/ja "Sneak Attack" <me>` |
| Ctrl 5 | `TA` | `/ja "Trick Attack" <me>` |
| Ctrl 6 | `Steal` | `/ja "Steal" <t>` |
| Ctrl 7 | `Pull` | `/ra <t>`<br>`/p Pulling <t>` |
| Ctrl 8 | `Mug` | `/ja "Mug" <t>` |
| Ctrl 9 | `PDodge` | `/ja "Perfect Dodge" <me>`<br>`/p Perfect Dodge up` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | — | *(empty)* |
| Alt 2 | `Berserk` | `/ja "Berserk" <me>` |
| Alt 3 | `Provoke` | `/ja "Provoke" <t>` |
| Alt 4 | — | *(empty)* |
| Alt 5 | `TP` | `/equipset 31` |
| Alt 6 | `DT` | `/equipset 34` |
| Alt 7 | `Remedy` | `/item "Remedy" <me>` |
| Alt 8 | `TH` | `/equipset 33` |
| Alt 9 | `TP call` | `/p TP <tp>, Viper Bite ready on <t>` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 1,
  "name": "Live combat",
  "purpose": "Home page for THF 40 / WAR 20. A copy of Set 3 (/WAR). Alt 1 and Alt 4 stay empty: WAR 20 has no heal, defensive tool or second tool yet.",
  "ctrl": [
    {"title": "Viper", "lines": ["/ws \"Viper Bite\" <t>"]},
    {"title": "Gust", "lines": ["/ws \"Gust Slash\" <t>"]},
    {"title": "SATA", "lines": ["/ja \"Sneak Attack\" <me> <wait 1>", "/ja \"Trick Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "SA", "lines": ["/ja \"Sneak Attack\" <me>"]},
    {"title": "TA", "lines": ["/ja \"Trick Attack\" <me>"]},
    {"title": "Steal", "lines": ["/ja \"Steal\" <t>"]},
    {"title": "Pull", "lines": ["/ra <t>", "/p Pulling <t>"]},
    {"title": "Mug", "lines": ["/ja \"Mug\" <t>"]},
    {"title": "PDodge", "lines": ["/ja \"Perfect Dodge\" <me>", "/p Perfect Dodge up"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    null,
    {"title": "Berserk", "lines": ["/ja \"Berserk\" <me>"]},
    {"title": "Provoke", "lines": ["/ja \"Provoke\" <t>"]},
    null,
    {"title": "TP", "lines": ["/equipset 31"]},
    {"title": "DT", "lines": ["/equipset 34"]},
    {"title": "Remedy", "lines": ["/item \"Remedy\" <me>"]},
    {"title": "TH", "lines": ["/equipset 33"]},
    {"title": "TP call", "lines": ["/p TP <tp>, Viper Bite ready on <t>"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 2 — Thief extras

Alternate weapon skills and situational openers. Cyclone is AoE: it wakes slept or bound mobs nearby.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Cyclone` | `/ws "Cyclone" <t>` |
| Ctrl 2 | `Shadow` | `/ws "Shadowstitch" <t>` |
| Ctrl 3 | `Wasp` | `/ws "Wasp Sting" <t>` |
| Ctrl 4 | `SA+WS` | `/ja "Sneak Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 5 | `TA+WS` | `/ja "Trick Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 6 | `StealMug` | `/ja "Steal" <t> <wait 2>`<br>`/ja "Mug" <t>` |
| Ctrl 7 | `Ranged` | `/ra <t>` |
| Ctrl 8 | `Flee` | `/ja "Flee" <me>` |
| Ctrl 9 | — | *(empty)* |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Antidote` | `/item "Antidote" <me>` |
| Alt 2 | `EyeDrops` | `/item "Eye Drops" <me>` |
| Alt 3 | `Echo` | `/item "Echo Drops" <me>` |
| Alt 4 | `HolyH2O` | `/item "Holy Water" <me>` |
| Alt 5 | `WS set` | `/equipset 32` |
| Alt 6 | `DT` | `/equipset 34` |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | `TA call` | `/p Trick Attack: stay in front, <stpt>` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 2,
  "name": "Thief extras",
  "purpose": "Alternate weapon skills and situational openers. Cyclone is AoE: it wakes slept or bound mobs nearby.",
  "ctrl": [
    {"title": "Cyclone", "lines": ["/ws \"Cyclone\" <t>"]},
    {"title": "Shadow", "lines": ["/ws \"Shadowstitch\" <t>"]},
    {"title": "Wasp", "lines": ["/ws \"Wasp Sting\" <t>"]},
    {"title": "SA+WS", "lines": ["/ja \"Sneak Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "TA+WS", "lines": ["/ja \"Trick Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "StealMug", "lines": ["/ja \"Steal\" <t> <wait 2>", "/ja \"Mug\" <t>"]},
    {"title": "Ranged", "lines": ["/ra <t>"]},
    {"title": "Flee", "lines": ["/ja \"Flee\" <me>"]},
    null,
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Antidote", "lines": ["/item \"Antidote\" <me>"]},
    {"title": "EyeDrops", "lines": ["/item \"Eye Drops\" <me>"]},
    {"title": "Echo", "lines": ["/item \"Echo Drops\" <me>"]},
    {"title": "HolyH2O", "lines": ["/item \"Holy Water\" <me>"]},
    {"title": "WS set", "lines": ["/equipset 32"]},
    {"title": "DT", "lines": ["/equipset 34"]},
    null,
    null,
    {"title": "TA call", "lines": ["/p Trick Attack: stay in front, <stpt>"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 3 — Library /WAR

Full combat page for /WAR 20. Copy onto Set 1 when subbing Warrior.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Viper` | `/ws "Viper Bite" <t>` |
| Ctrl 2 | `Gust` | `/ws "Gust Slash" <t>` |
| Ctrl 3 | `SATA` | `/ja "Sneak Attack" <me> <wait 1>`<br>`/ja "Trick Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 4 | `SA` | `/ja "Sneak Attack" <me>` |
| Ctrl 5 | `TA` | `/ja "Trick Attack" <me>` |
| Ctrl 6 | `Steal` | `/ja "Steal" <t>` |
| Ctrl 7 | `Pull` | `/ra <t>`<br>`/p Pulling <t>` |
| Ctrl 8 | `Mug` | `/ja "Mug" <t>` |
| Ctrl 9 | `PDodge` | `/ja "Perfect Dodge" <me>`<br>`/p Perfect Dodge up` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | — | *(empty)* |
| Alt 2 | `Berserk` | `/ja "Berserk" <me>` |
| Alt 3 | `Provoke` | `/ja "Provoke" <t>` |
| Alt 4 | — | *(empty)* |
| Alt 5 | `TP` | `/equipset 31` |
| Alt 6 | `DT` | `/equipset 34` |
| Alt 7 | `Remedy` | `/item "Remedy" <me>` |
| Alt 8 | `TH` | `/equipset 33` |
| Alt 9 | `TP call` | `/p TP <tp>, Viper Bite ready on <t>` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 3,
  "name": "Library /WAR",
  "purpose": "Full combat page for /WAR 20. Copy onto Set 1 when subbing Warrior.",
  "ctrl": [
    {"title": "Viper", "lines": ["/ws \"Viper Bite\" <t>"]},
    {"title": "Gust", "lines": ["/ws \"Gust Slash\" <t>"]},
    {"title": "SATA", "lines": ["/ja \"Sneak Attack\" <me> <wait 1>", "/ja \"Trick Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "SA", "lines": ["/ja \"Sneak Attack\" <me>"]},
    {"title": "TA", "lines": ["/ja \"Trick Attack\" <me>"]},
    {"title": "Steal", "lines": ["/ja \"Steal\" <t>"]},
    {"title": "Pull", "lines": ["/ra <t>", "/p Pulling <t>"]},
    {"title": "Mug", "lines": ["/ja \"Mug\" <t>"]},
    {"title": "PDodge", "lines": ["/ja \"Perfect Dodge\" <me>", "/p Perfect Dodge up"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    null,
    {"title": "Berserk", "lines": ["/ja \"Berserk\" <me>"]},
    {"title": "Provoke", "lines": ["/ja \"Provoke\" <t>"]},
    null,
    {"title": "TP", "lines": ["/equipset 31"]},
    {"title": "DT", "lines": ["/equipset 34"]},
    {"title": "Remedy", "lines": ["/item \"Remedy\" <me>"]},
    {"title": "TH", "lines": ["/equipset 33"]},
    {"title": "TP call", "lines": ["/p TP <tp>, Viper Bite ready on <t>"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 4 — Library (spare)

Spare sub-job page. Alt 1-4 stay empty until you level another sub; fill them, then copy onto Set 1.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Viper` | `/ws "Viper Bite" <t>` |
| Ctrl 2 | `Gust` | `/ws "Gust Slash" <t>` |
| Ctrl 3 | `SATA` | `/ja "Sneak Attack" <me> <wait 1>`<br>`/ja "Trick Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 4 | `SA` | `/ja "Sneak Attack" <me>` |
| Ctrl 5 | `TA` | `/ja "Trick Attack" <me>` |
| Ctrl 6 | `Steal` | `/ja "Steal" <t>` |
| Ctrl 7 | `Pull` | `/ra <t>`<br>`/p Pulling <t>` |
| Ctrl 8 | `Mug` | `/ja "Mug" <t>` |
| Ctrl 9 | `PDodge` | `/ja "Perfect Dodge" <me>`<br>`/p Perfect Dodge up` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | — | *(empty)* |
| Alt 2 | — | *(empty)* |
| Alt 3 | — | *(empty)* |
| Alt 4 | — | *(empty)* |
| Alt 5 | `TP` | `/equipset 31` |
| Alt 6 | `DT` | `/equipset 34` |
| Alt 7 | `Remedy` | `/item "Remedy" <me>` |
| Alt 8 | `TH` | `/equipset 33` |
| Alt 9 | `TP call` | `/p TP <tp>, Viper Bite ready on <t>` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 4,
  "name": "Library (spare)",
  "purpose": "Spare sub-job page. Alt 1-4 stay empty until you level another sub; fill them, then copy onto Set 1.",
  "ctrl": [
    {"title": "Viper", "lines": ["/ws \"Viper Bite\" <t>"]},
    {"title": "Gust", "lines": ["/ws \"Gust Slash\" <t>"]},
    {"title": "SATA", "lines": ["/ja \"Sneak Attack\" <me> <wait 1>", "/ja \"Trick Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "SA", "lines": ["/ja \"Sneak Attack\" <me>"]},
    {"title": "TA", "lines": ["/ja \"Trick Attack\" <me>"]},
    {"title": "Steal", "lines": ["/ja \"Steal\" <t>"]},
    {"title": "Pull", "lines": ["/ra <t>", "/p Pulling <t>"]},
    {"title": "Mug", "lines": ["/ja \"Mug\" <t>"]},
    {"title": "PDodge", "lines": ["/ja \"Perfect Dodge\" <me>", "/p Perfect Dodge up"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    null,
    null,
    null,
    null,
    {"title": "TP", "lines": ["/equipset 31"]},
    {"title": "DT", "lines": ["/equipset 34"]},
    {"title": "Remedy", "lines": ["/item \"Remedy\" <me>"]},
    {"title": "TH", "lines": ["/equipset 33"]},
    {"title": "TP call", "lines": ["/p TP <tp>, Viper Bite ready on <t>"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 5 — Library (spare)

Spare sub-job page. Alt 1-4 stay empty until you level another sub; fill them, then copy onto Set 1.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Viper` | `/ws "Viper Bite" <t>` |
| Ctrl 2 | `Gust` | `/ws "Gust Slash" <t>` |
| Ctrl 3 | `SATA` | `/ja "Sneak Attack" <me> <wait 1>`<br>`/ja "Trick Attack" <me> <wait 1>`<br>`/ws "Viper Bite" <t>` |
| Ctrl 4 | `SA` | `/ja "Sneak Attack" <me>` |
| Ctrl 5 | `TA` | `/ja "Trick Attack" <me>` |
| Ctrl 6 | `Steal` | `/ja "Steal" <t>` |
| Ctrl 7 | `Pull` | `/ra <t>`<br>`/p Pulling <t>` |
| Ctrl 8 | `Mug` | `/ja "Mug" <t>` |
| Ctrl 9 | `PDodge` | `/ja "Perfect Dodge" <me>`<br>`/p Perfect Dodge up` |
| Ctrl 10 | `>Set 2` | `/macro set 2` |
| Alt 1 | — | *(empty)* |
| Alt 2 | — | *(empty)* |
| Alt 3 | — | *(empty)* |
| Alt 4 | — | *(empty)* |
| Alt 5 | `TP` | `/equipset 31` |
| Alt 6 | `DT` | `/equipset 34` |
| Alt 7 | `Remedy` | `/item "Remedy" <me>` |
| Alt 8 | `TH` | `/equipset 33` |
| Alt 9 | `TP call` | `/p TP <tp>, Viper Bite ready on <t>` |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 5,
  "name": "Library (spare)",
  "purpose": "Spare sub-job page. Alt 1-4 stay empty until you level another sub; fill them, then copy onto Set 1.",
  "ctrl": [
    {"title": "Viper", "lines": ["/ws \"Viper Bite\" <t>"]},
    {"title": "Gust", "lines": ["/ws \"Gust Slash\" <t>"]},
    {"title": "SATA", "lines": ["/ja \"Sneak Attack\" <me> <wait 1>", "/ja \"Trick Attack\" <me> <wait 1>", "/ws \"Viper Bite\" <t>"]},
    {"title": "SA", "lines": ["/ja \"Sneak Attack\" <me>"]},
    {"title": "TA", "lines": ["/ja \"Trick Attack\" <me>"]},
    {"title": "Steal", "lines": ["/ja \"Steal\" <t>"]},
    {"title": "Pull", "lines": ["/ra <t>", "/p Pulling <t>"]},
    {"title": "Mug", "lines": ["/ja \"Mug\" <t>"]},
    {"title": "PDodge", "lines": ["/ja \"Perfect Dodge\" <me>", "/p Perfect Dodge up"]},
    {"title": ">Set 2", "lines": ["/macro set 2"]}
  ],
  "alt": [
    null,
    null,
    null,
    null,
    {"title": "TP", "lines": ["/equipset 31"]},
    {"title": "DT", "lines": ["/equipset 34"]},
    {"title": "Remedy", "lines": ["/item \"Remedy\" <me>"]},
    {"title": "TH", "lines": ["/equipset 33"]},
    {"title": "TP call", "lines": ["/p TP <tp>, Viper Bite ready on <t>"]},
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 6 — Gear

Ctrl holds Thief's equipsets 31-34; Alt holds shared equipsets 1-5.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `TP` | `/equipset 31` |
| Ctrl 2 | `WS` | `/equipset 32` |
| Ctrl 3 | `TH` | `/equipset 33` |
| Ctrl 4 | `DT/Eva` | `/equipset 34` |
| Ctrl 5 | — | *(empty)* |
| Ctrl 6 | — | *(empty)* |
| Ctrl 7 | — | *(empty)* |
| Ctrl 8 | — | *(empty)* |
| Ctrl 9 | — | *(empty)* |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Idle` | `/equipset 1` |
| Alt 2 | `Move` | `/equipset 2` |
| Alt 3 | `Fish` | `/equipset 3` |
| Alt 4 | `Craft` | `/equipset 4` |
| Alt 5 | `Dig` | `/equipset 5` |
| Alt 6 | — | *(empty)* |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 6,
  "name": "Gear",
  "purpose": "Ctrl holds Thief's equipsets 31-34; Alt holds shared equipsets 1-5.",
  "ctrl": [
    {"title": "TP", "lines": ["/equipset 31"]},
    {"title": "WS", "lines": ["/equipset 32"]},
    {"title": "TH", "lines": ["/equipset 33"]},
    {"title": "DT/Eva", "lines": ["/equipset 34"]},
    null,
    null,
    null,
    null,
    null,
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Idle", "lines": ["/equipset 1"]},
    {"title": "Move", "lines": ["/equipset 2"]},
    {"title": "Fish", "lines": ["/equipset 3"]},
    {"title": "Craft", "lines": ["/equipset 4"]},
    {"title": "Dig", "lines": ["/equipset 5"]},
    null,
    null,
    null,
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 7 — Pull & camp

Leveling-party pulling: pull, target and party callouts. TH tag still works when you want drops.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Pull` | `/ra <t>`<br>`/p Pulling <t> <call14>` |
| Ctrl 2 | `ProvPull` | `/ja "Provoke" <t>`<br>`/p Pulling <t> <call14>` |
| Ctrl 3 | `Check` | `/check <t>` |
| Ctrl 4 | `Assist` | `/assist <stpt>` |
| Ctrl 5 | `Battle` | `/target <bt>` |
| Ctrl 6 | `Lock` | `/lockon` |
| Ctrl 7 | `TH tag` | `/equipset 33 <wait 1>`<br>`/ra <t> <wait 4>`<br>`/equipset 31` |
| Ctrl 8 | — | *(empty)* |
| Ctrl 9 | — | *(empty)* |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Inc` | `/p Incoming <t> <call14>` |
| Alt 2 | `Link!` | `/p Link! Two incoming <call14>` |
| Alt 3 | `Hold` | `/p Please sleep or hold <t>` |
| Alt 4 | `Runner` | `/p <t> is running, bind or sleep it` |
| Alt 5 | `MP?` | `/p MP check, ok to pull?` |
| Alt 6 | `Camp` | `/p Back at camp, ready for next` |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 7,
  "name": "Pull & camp",
  "purpose": "Leveling-party pulling: pull, target and party callouts. TH tag still works when you want drops.",
  "ctrl": [
    {"title": "Pull", "lines": ["/ra <t>", "/p Pulling <t> <call14>"]},
    {"title": "ProvPull", "lines": ["/ja \"Provoke\" <t>", "/p Pulling <t> <call14>"]},
    {"title": "Check", "lines": ["/check <t>"]},
    {"title": "Assist", "lines": ["/assist <stpt>"]},
    {"title": "Battle", "lines": ["/target <bt>"]},
    {"title": "Lock", "lines": ["/lockon"]},
    {"title": "TH tag", "lines": ["/equipset 33 <wait 1>", "/ra <t> <wait 4>", "/equipset 31"]},
    null,
    null,
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Inc", "lines": ["/p Incoming <t> <call14>"]},
    {"title": "Link!", "lines": ["/p Link! Two incoming <call14>"]},
    {"title": "Hold", "lines": ["/p Please sleep or hold <t>"]},
    {"title": "Runner", "lines": ["/p <t> is running, bind or sleep it"]},
    {"title": "MP?", "lines": ["/p MP check, ok to pull?"]},
    {"title": "Camp", "lines": ["/p Back at camp, ready for next"]},
    null,
    null,
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 8 — Travel & items

Teleport rings need ~10 s after equipping before use, hence <wait 11>. Sneak/Invisible come from oils and powders on THF/WAR.

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | `Warp` | `/equip ring1 "Warp Ring" <wait 11>`<br>`/item "Warp Ring" <me>` |
| Ctrl 2 | `Holla` | `/equip ring1 "Dim. Ring (Holla)" <wait 11>`<br>`/item "Dim. Ring (Holla)" <me>` |
| Ctrl 3 | `Oil` | `/item "Silent Oil" <me>` |
| Ctrl 4 | `Powder` | `/item "Prism Powder" <me>` |
| Ctrl 5 | `Oil+Pwdr` | `/item "Silent Oil" <me> <wait 2>`<br>`/item "Prism Powder" <me>` |
| Ctrl 6 | `Mount` | `/mount Chocobo` |
| Ctrl 7 | `Dismnt` | `/dismount` |
| Ctrl 8 | `InstWrp` | `/item "Instant Warp" <me>` |
| Ctrl 9 | `Flee` | `/ja "Flee" <me>` |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | `Remedy` | `/item "Remedy" <me>` |
| Alt 2 | `HolyH2O` | `/item "Holy Water" <me>` |
| Alt 3 | `Panacea` | `/item "Panacea" <me>` |
| Alt 4 | `Food` | `/item "Squid Sushi" <me>` |
| Alt 5 | `Move` | `/equipset 2` |
| Alt 6 | — | *(empty)* |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 8,
  "name": "Travel & items",
  "purpose": "Teleport rings need ~10 s after equipping before use, hence <wait 11>. Sneak/Invisible come from oils and powders on THF/WAR.",
  "ctrl": [
    {"title": "Warp", "lines": ["/equip ring1 \"Warp Ring\" <wait 11>", "/item \"Warp Ring\" <me>"]},
    {"title": "Holla", "lines": ["/equip ring1 \"Dim. Ring (Holla)\" <wait 11>", "/item \"Dim. Ring (Holla)\" <me>"]},
    {"title": "Oil", "lines": ["/item \"Silent Oil\" <me>"]},
    {"title": "Powder", "lines": ["/item \"Prism Powder\" <me>"]},
    {"title": "Oil+Pwdr", "lines": ["/item \"Silent Oil\" <me> <wait 2>", "/item \"Prism Powder\" <me>"]},
    {"title": "Mount", "lines": ["/mount Chocobo"]},
    {"title": "Dismnt", "lines": ["/dismount"]},
    {"title": "InstWrp", "lines": ["/item \"Instant Warp\" <me>"]},
    {"title": "Flee", "lines": ["/ja \"Flee\" <me>"]},
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    {"title": "Remedy", "lines": ["/item \"Remedy\" <me>"]},
    {"title": "HolyH2O", "lines": ["/item \"Holy Water\" <me>"]},
    {"title": "Panacea", "lines": ["/item \"Panacea\" <me>"]},
    {"title": "Food", "lines": ["/item \"Squid Sushi\" <me>"]},
    {"title": "Move", "lines": ["/equipset 2"]},
    null,
    null,
    null,
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 9 — Content

Intentionally empty except navigation. Filled per content (Odyssey, Dynamis, Ambuscade...).

| Slot | Title | Lines |
|---|---|---|
| Ctrl 1 | — | *(empty)* |
| Ctrl 2 | — | *(empty)* |
| Ctrl 3 | — | *(empty)* |
| Ctrl 4 | — | *(empty)* |
| Ctrl 5 | — | *(empty)* |
| Ctrl 6 | — | *(empty)* |
| Ctrl 7 | — | *(empty)* |
| Ctrl 8 | — | *(empty)* |
| Ctrl 9 | — | *(empty)* |
| Ctrl 10 | `>Set 1` | `/macro set 1` |
| Alt 1 | — | *(empty)* |
| Alt 2 | — | *(empty)* |
| Alt 3 | — | *(empty)* |
| Alt 4 | — | *(empty)* |
| Alt 5 | — | *(empty)* |
| Alt 6 | — | *(empty)* |
| Alt 7 | — | *(empty)* |
| Alt 8 | — | *(empty)* |
| Alt 9 | — | *(empty)* |
| Alt 10 | `Common` | `/macro set 10` |

```json
{
  "set": 9,
  "name": "Content",
  "purpose": "Intentionally empty except navigation. Filled per content (Odyssey, Dynamis, Ambuscade...).",
  "ctrl": [
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    {"title": ">Set 1", "lines": ["/macro set 1"]}
  ],
  "alt": [
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    {"title": "Common", "lines": ["/macro set 10"]}
  ]
}
```

## Set 10 — Common

Identical in every book. Quick chat and emotes on Ctrl, jumps to the shared books (Hub, Party, Emotes, Chat) on Alt.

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
