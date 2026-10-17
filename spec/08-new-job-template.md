# 08 — Adding a New Job

Each new job book follows the same template. Thief (`03-book-06-thief.md`) is the worked example to copy from.

## Procedure

1. Look up the job's book number *N* in `01-system-spec.md` §4. Its equipsets are TP = `10+(N−1)×4+1`, WS = TP+1, Special = TP+2, DT = TP+3 (§7).
2. Create `data/books/<NN>-<job>.json` in the canonical format with Sets 1–10.
3. Fill **Set 1** from the slot table below, using that job's weapon skills, abilities and best sub job.
4. Make **Sets 3–5** one per sub job the player uses. They share Ctrl 1–10 and Alt 5–10 with Set 1; only Alt 1–4 change. Set 1 = Set 3.
5. Fill **Set 2** (extras), **6** (gear), **7** (role tactics) and **8** (travel & items). Set 9 holds navigation only.
6. **Set 10** = the Common set, generated rather than written out.
7. Add the job to the plan's `jobBooks`, add its jump to the Hub if missing, and run validation.
8. Use `<wait n>` inline wherever a sequence needs a pause.

## Blank combat page (Sets 1, 3, 4, 5)

| Slot | Ctrl (main job) | Alt (support) |
|---|---|---|
| 1 | Main weapon skill | Sub job: heal or defensive tool |
| 2 | Second weapon skill | Sub job: buff |
| 3 | Opener / combo macro | Sub job: tool |
| 4 | Core job ability (most used) | Sub job: tool |
| 5 | Core job ability | `/equipset <TP>` |
| 6 | Core job ability | `/equipset <DT>` |
| 7 | Pull / ranged attack | Status remedy item |
| 8 | Utility job ability | `/equipset <Special>` |
| 9 | SP ability / emergency | Party callout |
| 10 | `>Set 2` → `/macro set 2` | `Common` → `/macro set 10` |

## Navigation slots on the other sets

| Set | Ctrl 10 | Alt 10 |
|---|---|---|
| 2, 6, 7, 8, 9 | `>Set 1` → `/macro set 1` | `Common` → `/macro set 10` |
| 10 (Common) | `Hub` → `/macro book <hub>` + `/macro set 1` | `>Set 1` → `/macro set 1` |

## Skeleton (canonical JSON, nothing filled in)

Use this as the starting file for a new job. Replace `NN` and the set names.

```json
{
  "book": NN,
  "name": "JOB",
  "sets": [
    {"set": 1, "name": "Live combat", "purpose": "Copy of Set 3.",
     "ctrl": [null,null,null,null,null,null,null,null,null,{"title": ">Set 2", "lines": ["/macro set 2"]}],
     "alt":  [null,null,null,null,null,null,null,null,null,{"title": "Common", "lines": ["/macro set 10"]}]},
    {"set": 9, "name": "Content", "purpose": "Navigation only.",
     "ctrl": [null,null,null,null,null,null,null,null,null,{"title": ">Set 1", "lines": ["/macro set 1"]}],
     "alt":  [null,null,null,null,null,null,null,null,null,{"title": "Common", "lines": ["/macro set 10"]}]}
  ]
}
```

Sets 2–8 follow the same pattern as Set 9 until filled. Set 10 is injected by the generator.

## Job specifics worth planning for

- **Pet jobs (BST, SMN, PUP, DRG):** Set 7 becomes the pet page (summon / call, pet commands). For SMN, put one avatar per set across 3–8 and use the sub-job library on fewer sets.
- **Mages (WHM, BLM, RDM, SCH, GEO):** "weapon skill" slots become the main spells. Party heals target `<stpt>`. Weapon skills move to Set 2.
- **Spell sequences** that need a gear swap before the cast finishes still follow the inline-wait rule, e.g. `/ma "Cure IV" <stpt> <wait 2>` then `/equipset 11`.
