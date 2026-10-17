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

Printable ASCII is stored as is, including the game's own `<t>`, `<me>`, `<wait 1>`, `<call14>`.
Everything else is an exact, lossless token (the name has a colon, so it can't clash with those):

| In the game file | In JSON |
|---|---|
| `FD SS LL GG MM FD` (auto-translate phrase) | `<at:SSLLGGMM>` |
| `EF NN` (element and arrow icons, NN = 1F-28) | `<ico:NN>` |
| any other byte >= 0x80 (Japanese and accented text) | `<b:HH>`, one per byte |

Phrase names are not decoded: the dictionary is in the game's DAT files, not in the macro files.
A pull then a push returns the same bytes. You can copy a token between macros, but keep each
line within 60 bytes.

## Not known

- The meaning of the 4-byte prefix, the trailer byte, header bytes 4-7 and `mcr.sys`.
  They are preserved, never interpreted.
- Whether the game accepts a macro with lines but no title. It is valid in the files, but the
  codex's rules (V2) require a title, so `pull` reports such slots instead of dropping them.
