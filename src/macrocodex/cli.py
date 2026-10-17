"""Command line: build | validate | migrate-waits | emulate."""
import argparse
import glob
import json
import os
import sys

from . import adapter
from .load import LoadError, load
from .transform import apply_plan, migrate_waits_in, resolved_shared
from .validate import validate

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_PLAN = os.path.join(ROOT, "data", "plan.json")
DEFAULT_OUT = os.path.join(ROOT, "out")
DEFAULT_EXPORTS = os.path.dirname(ROOT)


def _rel(path):
    return os.path.relpath(path)


def check(plan_path):
    """Load, place and validate. Returns (codex, out_books, errors, warnings)."""
    codex = load(plan_path)
    out_books, common, place_errors = apply_plan(codex)
    errors, warnings = validate(out_books, common, codex["plan"], place_errors, shared=resolved_shared(codex))
    return codex, out_books, errors, warnings


def _report(errors, warnings):
    for w in warnings:
        print(f"warning {w}")
    for e in errors:
        print(f"error   {e}")


def cmd_validate(args):
    try:
        _, out_books, errors, warnings = check(args.plan)
    except LoadError as e:
        print(f"error   {e}")
        return 2
    _report(errors, warnings)
    sets = sum(len(b["sets"]) for b in out_books.values())
    status = "FAILED" if errors else "passed"
    print(f"validation {status}: {len(out_books)} books, {sets} sets, "
          f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


def _book_label(ob):
    return "+".join(ob["names"])


def _ranges(nums):
    nums, out = sorted(nums), []
    for n in nums:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def cmd_build(args):
    try:
        codex, out_books, errors, warnings = check(args.plan)
    except LoadError as e:
        print(f"error   {e}")
        return 2
    plan = codex["plan"]
    _report(errors, warnings)
    if errors:
        print(f"build refused: {len(errors)} validation errors; nothing written.")
        return 1

    selected = sorted(out_books)
    if args.books:
        wanted = {int(x) for x in args.books.split(",") if x.strip()}
        unknown = wanted - set(out_books)
        if unknown:
            print(f"error   --books {_ranges(unknown)}: not managed by this plan (managed: {_ranges(out_books)})")
            return 2
        selected = sorted(wanted)

    try:
        exports = adapter.index_exports(args.exports)
    except adapter.AdapterError as e:
        print(f"error   {e}")
        return 2
    missing = [b for b in selected if b not in exports]
    if missing:
        print(f"error   no Macro Editor export found in {_rel(args.exports)} for book(s) {_ranges(missing)}.\n"
              f"        Export those books from Macro Editor first; the export supplies the file header "
              f"and character id. Nothing written.")
        return 2

    rendered = []
    for b in selected:
        ob = out_books[b]
        sets = {n: s for n, s in ob["sets"].items()}
        doc, rep = adapter.render_book(adapter.read(exports[b]), sets, plan["baseline"])
        rendered.append((b, ob, os.path.basename(exports[b]), doc, rep))

    print(f"plan {_rel(plan['path'])}: {plan['bookCount']}-book layout, baseline={plan['baseline']}, "
          f"equipsets={'on' if plan['equipsetsSupported'] else 'off'}, skeletons={'on' if plan['emitSkeletons'] else 'off'}")
    for b, ob, fname, doc, rep in rendered:
        print(f"\nBook {b:>2}  {_book_label(ob)}  -> {_rel(os.path.join(args.out, fname))}")
        if ob["kinds"] == {"skeleton"}:
            had = f"; replaces existing content on sets {_ranges(rep['cleared'] + [n for n, r in rep['sets'].items() if r['overwritten']])}" \
                if rep["cleared"] or any(r["overwritten"] for r in rep["sets"].values()) else ""
            shared = plan["sharedSets"]
            own = f"Sets 1-{min(shared) - 1}"
            kind = "navigation only" if plan["layout"] == "classic" else "targeting and travel only"
            tail = ", ".join(f"Set {n} {label}" for n, label in sorted(shared.items()))
            print(f"  skeleton: {own} {kind}, {tail}{had}")
            continue
        for n in sorted(ob["sets"]):
            s = ob["sets"][n]
            r = rep["sets"][n]
            note = f"  (overwrites {r['overwritten']} existing slots)" if r["overwritten"] else ""
            print(f"  Set {n:>2}  {s.get('name', ''):<24} {s['_origin']:<16} {r['filled']:>2}/20 slots{note}")
        others = [n for n in range(1, 11) if n not in ob["sets"]]
        if others:
            action = "emptied" if plan["baseline"] == "blank" else "kept as exported"
            had = f"; had content: {_ranges(rep['cleared'])}" if rep["cleared"] else ""
            print(f"  Sets {_ranges(others)}: not managed, {action}{had}")
    if warnings:
        print(f"\n{len(warnings)} placeholder(s) to edit before use (listed above and in out/README.md).")

    if args.dry_run:
        print(f"\ndry run: {len(rendered)} files would be written to {_rel(args.out)}; nothing written.")
        return 0

    os.makedirs(args.out, exist_ok=True)
    for old in glob.glob(os.path.join(args.out, "*.ai.txt")):
        os.remove(old)  # out/ is generated; stale books (e.g. after a layout change) must not linger
    for b, ob, fname, doc, rep in rendered:
        adapter.write(doc, os.path.join(args.out, fname))
    with open(os.path.join(args.out, "README.md"), "w", encoding="utf-8") as f:
        f.write(out_readme(plan, rendered, warnings))
    print(f"\nwrote {len(rendered)} files + README.md to {_rel(args.out)}")
    return 0


def out_readme(plan, rendered, warnings):
    character = rendered[0][3]["data"].get("character", "<character id>") if rendered else "<character id>"
    rows = "\n".join(
        f"| {b} | {_book_label(ob)} | `{fname}` | {_ranges(ob['sets'])} |" for b, ob, fname, _, _ in rendered)
    if warnings:
        ph = "\n".join(f"- {w.split(': ', 1)[1]}" for w in warnings)
    else:
        ph = "None."
    others = ("emptied (this build starts from blank macros)" if plan["baseline"] == "blank"
              else "left exactly as they were in your export")
    return f"""# Macro import files

Generated by `ffxi-macros build`. Do not edit these files by hand; change
`data/` and rebuild.

## 1. Back up first

Your macros live in the game's `USER` folder, one sub-folder per character
(this build was made from exports of character `{character}`). Copy the whole
`USER` folder somewhere safe before importing:

- Windows: `C:\\Program Files (x86)\\PlayOnline\\SquareEnix\\FINAL FANTASY XI\\USER`
- Steam Deck / Linux (Proton or Wine): the same path inside the game's prefix,
  under `drive_c/`.

To undo an import, close the game and copy the backup back over `USER`.

## 2. Import

1. Log the character out (close the game). The client saves macros on logout
   and would overwrite an import made while logged in.
2. In Macro Editor, import each file below with its AI-file import, the
   counterpart of the export that produced the `*.ai.txt` files.
3. Log in and check Book 6 Set 1 (Ctrl row) and Set 10 (Common) look right.

## 3. Files

| Book | Contents | File | Sets written |
|---|---|---|---|
{rows}

Each file replaces the whole book. Sets not listed under "Sets written" are
{others}. No other books are included; books not listed here are not changed.

Layout: {plan['bookCount']} books; equipsets {'on' if plan['equipsetsSupported'] else 'off'}.

## 4. Placeholders to edit

{ph}
"""


def cmd_migrate_waits(args):
    try:
        with open(args.file, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error   {args.file}: {e}")
        return 2
    changed, stuck = migrate_waits_in(doc)
    if changed:
        with open(args.file, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, indent=2, ensure_ascii=True)
            f.write("\n")
    print(f"{args.file}: {changed} macros rewritten")
    if stuck:
        print(f"warning {stuck} /wait line(s) open a macro and have no previous line to join; fix by hand")
    return 0


def cmd_emulate(args):
    from . import emulator  # only this command needs the web server
    try:
        return emulator.run(args.plan, args.host, args.port, browser=not args.no_browser,
                            fullscreen=not args.windowed, command=args.browser,
                            data_dir=os.path.join(ROOT, "data"))
    except OSError as e:
        print(f"error   cannot serve on {args.host}:{args.port}: {e.strerror}")
        return 2


def _plan_args(p):
    p.add_argument("--plan", default=DEFAULT_PLAN)
    p.add_argument("--layout", help="shortcut for --plan data/<layout>/plan.json, e.g. center "
                                    "(classic = data/plan.json)")


def _layout_plan(args):
    """--layout NAME overrides --plan with that layout's 40-book plan."""
    if not getattr(args, "layout", None):
        return
    args.plan = DEFAULT_PLAN if args.layout == "classic" else os.path.join(ROOT, "data", args.layout, "plan.json")
    if not os.path.isfile(args.plan):
        found = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "data", "*", "plan.json")))
        raise SystemExit(f"error   no layout {args.layout!r}: {_rel(args.plan)} does not exist "
                         f"(layouts: classic, {', '.join(found)})")


def main(argv=None):
    p = argparse.ArgumentParser(prog="macros", description="Vana'diel Macro Codex builder")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="validate, then write importer files to out/")
    _plan_args(b)
    b.add_argument("--out", default=DEFAULT_OUT)
    b.add_argument("--exports", default=DEFAULT_EXPORTS, help="folder of Macro Editor *.ai.txt exports")
    b.add_argument("--books", help="comma-separated output book numbers to emit, e.g. 6,23")
    b.add_argument("--dry-run", action="store_true", help="print what would be written; touch nothing")
    v = sub.add_parser("validate", help="run V1-V13 on the data as it would be built")
    _plan_args(v)
    m = sub.add_parser("migrate-waits", help="fold legacy /wait lines into inline <wait n>")
    m.add_argument("file")
    e = sub.add_parser("emulate", help="try the layout with a controller, in a browser window")
    _plan_args(e)
    e.add_argument("--host", default="127.0.0.1")
    e.add_argument("--port", type=int, default=8765, help="0 picks a free port")
    e.add_argument("--no-browser", action="store_true", help="only serve; open the printed URL yourself")
    e.add_argument("--windowed", action="store_true", help="don't start full screen")
    e.add_argument("--browser", help="browser command to run with the URL, e.g. 'firefox --kiosk'")
    args = p.parse_args(argv)
    _layout_plan(args)
    return {"build": cmd_build, "validate": cmd_validate, "migrate-waits": cmd_migrate_waits,
            "emulate": cmd_emulate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
