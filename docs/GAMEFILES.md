# Game files: how the codex reads and writes your macros

The codex talks to the game directly. There is no import tool in between.
This is what it relies on, pinned from the Macro Editor sources
(`MacroFileManager.cs`, `MacroEditorUtils.cs`, the original `Functions.vb`)
and checked against real game files (every MD5 verifies, and each file
re-serialises byte for byte). Code: `gamefile.py` (binary), `gametext.py`
(text), `gamesync.py` (workflow).

## Where the files are

`FINAL FANTASY XI/USER/<character id>/`. Under Wine, Proton or Windower that is
inside the prefix, under `drive_c/Program Files (x86)/PlayOnline/SquareEnix/`.
`macros.py where` looks in the usual places; otherwise pass `--user-dir` or set
`FFXI_USER_DIR`.

| File | Holds |
|---|---|
| `mcr.dat`, `mcr1.dat` ... `mcr399.dat` | One **set** each (20 macros). Created by the game only when needed; a missing file is an empty set. |
| `mcr.ttl`, `mcr_2.ttl` | Book **names** only (books 1-20, 21-40). No macros. |
| `mcr.sys` | Unknown 4 bytes. Never touched. |

File number `n = (book - 1) * 10 + (set - 1)`; the file is `mcr.dat` for 0, else `mcr{n}.dat`.
Book 6 set 1 is `mcr50.dat`, book 40 set 10 is `mcr399.dat`. A 20-book plan stays within `mcr0..199`.

## Binary layout

All files start with a 24-byte header: 8 bytes that are copied from the existing
file as they are (`.dat` files have `01 00 00 00 00 00 00 00`, `.ttl` and `.sys` have
`d0 6b 53 04` in bytes 4-7), then the 16-byte MD5 of everything after byte 24.

`mcr*.dat` is always 7624 bytes: the header, then 20 records of 380 bytes in the order
Ctrl 1-10, Alt 1-10.

| Record offset | Size | Field |
|---|---|---|
| 0 | 4 | Prefix. Zero in real macros; the game leaves junk in it on pages it created empty. |
| 4 + 61 x k | 61 | Line k+1 (k = 0..5): up to 60 bytes, then NUL |
| 370 | 9 | Title: up to 8 bytes, then NUL |
| 379 | 1 | Trailer. Zero in real macros, junk on empty pages. |

`mcr.ttl` / `mcr_2.ttl` are 344 bytes: the header, then 20 names of 16 bytes (15 + NUL).

## What the codex does with it

- **Fields are cut at the first NUL.** The game leaves stale bytes after it (`Mount\0nt`).
- **Unchanged slots keep their exact bytes**, including a junk prefix. Only slots whose
  content changed are rebuilt, with a zero prefix and trailer (as Macro Editor wrote them).
  A file whose slots all match is not written at all.
- **Bytes end to end.** No locale encoding is involved, so the corruption Macro Editor caused
  for bytes 0x80-0x9F cannot happen.
- **Limits** (V2, V4): a title is at most 8 bytes and a line at most 60 bytes *as stored*,
  so an auto-translate token costs 6.
- **Safety:** `push` validates first, backs up every `mcr*` file to
  `USER/<id>/macrocodex-backups/<time>/`, refuses while `pol.exe` and friends are running,
  refuses files whose size or MD5 is wrong, and writes each file through a temp file and a rename.
  `restore` puts a backup back (and keeps a copy of what it replaced).

## Text in JSON

Macro text is bytes in FFXI's Shift-JIS variant. In the JSON it is Unicode: printable ASCII (including
the game's own `<t>`, `<me>`, `<wait 1>`, `<call14>`), Japanese and accented letters as real characters
(the files are UTF-8, no `\uXXXX` escapes), and tokens for the rest. Token names contain a colon, so
they can't clash with the game's own `<name>` placeholders.

| In the game file | In JSON |
|---|---|
| `82 A0` (Japanese), `85 C8` (Latin row) | `あ`, `é` |
| `FD SS LL GG MM FD` (auto-translate code) | `<at:SSLLGGMM\|Name>` (name shown if known; the hex is what counts) |
| `EF 1F`-`EF 28` (element / arrow icons) | `<ico:fire>` `ice` `wind` `earth` `lightning` `water` `light` `dark` `atopen` `atclose`; other `EF NN`: `<ico:NN>` |
| any byte with no character | `<b:HH>` |

Written by hand or AI, these forms are also accepted:

- `<at:Nice to meet you.>`: a phrase by its exact text in English, Japanese, German or French (a text that
  occurs under several ids, such as month names, uses the lowest id).
- `<item:Potion>`, `<ki:Zeruhn report>`: an item or key item by name. Item and key item names must be unique
  (hundreds of item names repeat), otherwise the error lists the ids; use the hex form.
- `<at:SSLLGGMM>` or `<at:SSLLGGMM|anything>`: the hex wins, so a stale name can never corrupt a macro.
- Name-only phrases are written as `FD 02 02 gg ii FD`, items as `FD 07 02 hi lo FD`, key items as `FD 13 02 hi lo FD`
  (the client ignores the language byte when it looks a code up).

A pull then a push returns the same bytes, and a slot that is already equal (compared as stored bytes) is
never rewritten, however its text is spelled. The one exception is a character with two game codes, which is
written with the code Macro Editor used.

**Limits are in bytes as stored:** a title is at most 8 and a line at most 60, so a Japanese character costs
2 and an auto-translate code 6 (a title holds four kanji, a line thirty).

### The character set

- `00-7F` ASCII; `C0-DF` half-width katakana; double-byte leads `81-9F` and `E0-EA` (`ED`, `EE`), with
  Python's `cp932` giving the characters; `87` and the rare `FA-FC` codes only where the game has them;
  nothing in `F0-F9` (user defined).
- **Row `85` is FFXI's own Latin row**, not in cp932: trail `40-7F` is cp1252 `0x80-0xBF` (`85 40` = `€`,
  `85 52` = `’`), `80-9E` is half-width punctuation, `9F-DE` is `U+00C0-00FF` (`85 C8` = `é`).
  `85 4B` and `85 5B` are left unmapped: Macro Editor's table disagrees with cp1252 there.
- Macro Editor's decoding table has holes (a code or two in each kanji row, such as `9B E7` = `帷`) and about 46
  wrong characters (19 of them occur in the game's own text). The codex uses `cp932` for those rows; this agrees
  with Windower's published names for every Japanese item and key item. `tools/gen_charset.py` regenerates
  `_ffxichars_data.py` from the table.
- Bytes with no character stay `<b:HH>`: colour codes (`1E nn`, `1F nn`), `7F nn`, user-defined rows.

### Auto-translate names (`macros.py gamedata`)

An AT code is `FD <type> <lang> <hi> <lo> FD`. Phrases are type `02` with `id = group<<8 | message`; items `07`
and key items `13` with `id = hi<<8 | lo`. A zero byte would end the macro text, so an item or key item id that
contains one uses another type with `FF` where the zero byte was:

| Id | Type | Bytes | Status |
|---|---|---|---|
| item, zero low byte (Fire Crystal 0x1000) | `0A` | `FD 0A 02 10 FF FD` | seen in a real macro file |
| key item, zero high byte (stamp sheet 0x0066) | `15` | `FD 15 02 FF 66 FD` | seen in a real macro file |
| item below 0x100 (all Mog House furniture) | `09` | `FD 09 02 FF lo FD` | Windower's scheme, **not seen yet** |
| key item, zero low byte (e.g. 0x0200) | `16` | `FD 16 02 hi FF FD` | Windower's scheme, **not seen yet** |

The two unseen types are read and named, and a hex token for them is kept as is, but `<item:Name>` / `<ki:Name>`
refuses to *write* them until someone saves such a macro in game and pulls it. The names are in the game's own files, so
`./macros.py gamedata` reads your install (found from `--game-dir`, `FFXI_GAME_DIR` or `--user-dir`) and writes
`data/gamedata/names.json` (about 1.7 MB, git-ignored: it holds game text). Without it every code stays hex and
still round-trips. `gamedata --check` says whether a game update made it stale. Names are shown in the plan's
`atLanguage` (`en`, `ja`, `de`, `fr`; default `en`, falling back to English).

What it reads (read only): `VTABLE.DAT`/`FTABLE.DAT` (and the per-ROM tables) turn a file id into a `ROM*/dir/file.DAT`
path; the AT files (2,685 entries per language, 1,283 of them markers `@J` `@A` `@Y` `@C` that name a job, area,
ability or spell and are resolved from those files); item files (`0x1400`-byte records, every byte rotated right by 5);
key items (`d_msg`, keyed by the id in field 0, not the position). Verified against Windower's published tables:
no differences in 2,579 phrases (EN and JA), 23,537 items (EN and JA) and 3,231 key items (EN and JA).

Item and key item names exist in English and Japanese only; phrases in all four languages.

## Not known

- The meaning of the 4-byte prefix, the trailer byte, header bytes 4-7 and `mcr.sys`.
  They are preserved, never interpreted.
- What the game writes for an item below 0x100 (types `09`) and a key item with a zero low byte (type `16`); see the
  table above. To settle it, save an in-game macro with a piece of furniture (e.g. Oak Bed, Desk) and a key item such
  as "Moghancement: Fire" (0x200) or "treasure map" (0x100), then `pull`.
- Whether a Japanese client writes `FD 04 01 ...` for phrases. Such codes are kept as hex with no name.
- Whether the game accepts a macro with lines but no title. It is valid in the files, but the
  codex's rules (V2) require a title, so `pull` reports such slots instead of dropping them.
