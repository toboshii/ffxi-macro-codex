"""Command line: pull | push | restore | where | validate | migrate-waits | emulate."""
import argparse
import glob
import json
import os
import sys

from . import atnames, gamedata, gamesync
from .load import LoadError, load
from .transform import apply_plan, migrate_waits_in, resolved_shared
from .validate import validate

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_PLAN = os.path.join(ROOT, "data", "plan.json")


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


def _ranges(nums):
    nums, out = sorted(nums), []
    for n in nums:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def _book_label(ob):
    return "+".join(ob["names"])


def _parse_books(text):
    if not text:
        return None
    try:
        return {int(x) for x in text.split(",") if x.strip()}
    except ValueError:
        raise SystemExit(f"error   --books wants numbers like 6,23, got {text!r}")


def _user_dir(args, force=False):
    try:
        if args.user_dir:
            return gamesync.check_user_dir(args.user_dir, force=force)
        return gamesync.resolve_user_dir(None)
    except gamesync.SyncError as e:
        raise SystemExit(f"error   {e}")


def cmd_push(args):
    """data/ -> the game's mcr*.dat files."""
    try:
        codex, out_books, errors, warnings = check(args.plan)
    except LoadError as e:
        print(f"error   {e}")
        return 2
    plan = codex["plan"]
    _report(errors, warnings)
    if errors:
        print(f"push refused: {len(errors)} validation errors; nothing written.")
        return 1
    user_dir = _user_dir(args, args.force)
    try:
        result = gamesync.plan_push(out_books, plan, user_dir, _parse_books(args.books),
                                    args.set_book_names, args.force)
    except gamesync.SyncError as e:
        print(f"error   {e}")
        return 2
    for e in result["errors"]:
        print(f"error   {e}")
    if result["errors"]:
        print("push refused; nothing written.")
        return 2

    print(f"plan {_rel(plan['path'])}: {plan['bookCount']}-book layout, baseline={plan['baseline']}, "
          f"equipsets={'on' if plan['equipsetsSupported'] else 'off'}, skeletons={'on' if plan['emitSkeletons'] else 'off'}")
    print(f"game folder {user_dir}")
    by_book = {}
    for s in result["sets"]:
        by_book.setdefault(s["book"], []).append(s)
    for b in result["books"]:
        ob = out_books[b]
        rows = by_book.get(b, [])
        print(f"\nBook {b:>2}  {_book_label(ob)}" + ("" if rows else "  (already up to date)"))
        for s in rows:
            if s["kind"] == "blanked":
                print(f"  Set {s['set']:>2}  {'(not managed)':<24} emptied ({s['cleared']} macros removed)  {os.path.basename(s['path'])}")
            else:
                placed = ob["sets"][s["set"]]
                note = f"  (replaces {s['overwritten']} different macros)" if s["overwritten"] else ""
                print(f"  Set {s['set']:>2}  {placed.get('name', ''):<24} {placed['_origin']:<16} "
                      f"{s['filled']:>2}/20 slots  {os.path.basename(s['path'])}{note}")
    for t in result["titles"]:
        print(f"\nBook names in {os.path.basename(t['path'])}: books {_ranges(t['books'])}")
    total = len(result["sets"]) + len(result["titles"])
    _hint_names(line for ob in out_books.values() for s in ob["sets"].values()
                for mac in s["ctrl"] + s["alt"] if mac for line in mac["lines"])
    placeholders = sum(1 for w in warnings if w.startswith("V13:"))
    if placeholders:
        print(f"\n{placeholders} placeholder(s) to edit before use (listed above).")
    if not total:
        print("\nthe game folder already matches; nothing to write.")
        return 0
    if args.dry_run:
        print(f"\ndry run: {len(result['sets'])} set files"
              f"{f' and {len(result['titles'])} name files' if result['titles'] else ''} would be written "
              f"(after a backup); nothing written.")
        return 0
    try:
        dest = gamesync.apply_push(result, user_dir, args.force)
    except gamesync.SyncError as e:
        print(f"\nerror   {e}")
        return 2
    except OSError as e:
        print(f"\nerror   writing failed: {e}. Run `macros.py restore --user-dir {user_dir}` to put the backup back.")
        return 2
    print(f"\nwrote {len(result['sets'])} set files"
          f"{f' and {len(result['titles'])} name files' if result['titles'] else ''}. "
          f"Backup: {_rel(dest)}\nUndo with: macros.py restore --user-dir \"{user_dir}\"")
    return 0


def _confirm(prompt):
    """Ask yes/no on the terminal. Without a terminal there is nobody to ask: the answer is no."""
    if not sys.stdin.isatty():
        print(f"{prompt}(not an interactive terminal: use --yes to go ahead)")
        return False
    try:
        return input(prompt).strip().lower() in ("y", "yes")
    except EOFError:
        return False


def _confirm_layout(args, user_dir):
    """Pulling with a plan the game doesn't hold rewrites that plan's data with another layout's
    macros. When another plan clearly matches the game better, ask first."""
    try:
        verdict = gamesync.layout_check(args.plan, user_dir)
    except (LoadError, gamesync.SyncError):
        return True                      # can't tell; the pull itself will report real problems
    if not verdict:
        return True
    this = _rel(args.plan)
    better = _rel(verdict["best_path"])
    print(f"warning the game matches {better} ({verdict['best']:.0%}) much better than {this} "
          f"({verdict['current']:.0%}).\n"
          f"        Pulling into {this} would store macros from a different layout in it.\n"
          f"        Did you mean: pull --plan {better}")
    if args.dry_run or args.yes:
        return True                      # nothing is written, or the answer was given up front
    if _confirm(f"Pull into {this} anyway? [y/N] "):
        return True
    print("cancelled; nothing written.")
    return False


def cmd_pull(args):
    """The game's mcr*.dat files -> data/."""
    try:
        codex = load(args.plan)
    except LoadError as e:
        print(f"error   {e}")
        return 2
    plan = codex["plan"]
    out_books, common, place_errors = apply_plan(codex)
    user_dir = _user_dir(args)
    if not _confirm_layout(args, user_dir):
        return 2
    try:
        result = gamesync.plan_pull(codex, out_books, plan, user_dir, _parse_books(args.books),
                                    _parse_books(args.add_books), args.update_common)
    except gamesync.SyncError as e:
        print(f"error   {e}")
        return 2
    print(f"plan {_rel(plan['path'])}   game folder {user_dir}")
    for w in result["warnings"]:
        print(f"warning {w}")
    for c in result["changes"]:
        what = "new set" if c["new"] else "changed"
        print(f"  book {c['book']:>2} {c['name']:<8} game set {c['set']:>2} -> {what}, {c['slots']} slot(s)")
    for d in result["drift"]:
        if d["agree"] and args.update_common:
            print(f"  {d['label']} (Set {d['set']}): all {d['total']} books differ from data/ the same way; updating it")
        elif d["agree"]:
            print(f"  {d['label']} (Set {d['set']}): all {d['total']} books differ from data/ the same way; "
                  f"use --update-common to take it")
        else:
            print(f"warning {d['label']} (Set {d['set']}) differs from data/ in {len(d['books'])} of {d['total']} "
                  f"books ({_ranges(d['books'])}) and not identically; not changing {d['label']}")
    _hint_names(result["files"].values())
    if not result["files"]:
        print("data/ already matches the game; nothing to write.")
        return 0
    for path in sorted(result["files"]):
        print(f"  {'would write' if args.dry_run else 'writing'} {_rel(path)}")
    if args.dry_run:
        print("dry run; nothing written.")
        return 0
    for path, text in result["files"].items():
        os.makedirs(os.path.dirname(path), exist_ok=True)      # a new profile has no books/ yet
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    try:
        _, _, errors, warnings = check(args.plan)
    except LoadError as e:
        print(f"error   {e}")
        return 2
    print(f"wrote {len(result['files'])} file(s). validation: {len(errors)} errors, {len(warnings)} warnings"
          + ("  (run `macros.py validate` to see them)" if errors or warnings else ""))
    return 1 if errors else 0


def _hint_names(texts):
    """One line when AT codes were handled but there is no names file to show them by name."""
    if not atnames.available() and any("<at:" in t for t in texts):
        print("note    auto-translate codes are shown as hex; run `macros.py gamedata` to show them by name")


def cmd_gamedata(args):
    """Build (or check) the names file from the game install."""
    try:
        root = gamedata.find_install(args.user_dir, args.game_dir)
    except gamedata.GameDataError as e:
        print(f"error   {e}")
        return 2
    path = os.environ.get("MACROCODEX_NAMES", atnames.CACHE_PATH)
    if args.check:
        if not os.path.isfile(path):
            print(f"no names file at {_rel(path)}; run `macros.py gamedata`")
            return 1
        cache = atnames.read_cache(path)
        changed = gamedata.stale(cache, root)
        if changed:
            print(f"names file is out of date: {len(changed)} game file(s) changed ({', '.join(changed[:4])}...)")
            print("run `macros.py gamedata` to rebuild it")
            return 1
        print(f"names file is up to date ({_rel(path)})")
        return 0
    try:
        cache = gamedata.build(root, progress=lambda m: print(f"  {m}"))
    except gamedata.GameDataError as e:
        print(f"error   {e}")
        return 2
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(f"wrote {_rel(path)} from {root}\nnot committed (git-ignored): it holds game text")
    return 0


def cmd_restore(args):
    user_dir = _user_dir(args, force=True)
    if args.list or not args.name and not args.latest:
        found = gamesync.list_backups(user_dir)
        print("\n".join(found) if found else "no backups")
        if not args.list and found:
            print("\nrestore the newest with --latest, or name one: macros.py restore NAME")
        return 0
    if gamesync.running_game_processes() and not args.force:
        print("error   the game looks like it is running; close it first (or --force).")
        return 2
    try:
        name, safety = gamesync.restore(user_dir, args.name)
    except gamesync.SyncError as e:
        print(f"error   {e}")
        return 2
    print(f"restored {name}. The files before the restore are in {_rel(safety)}")
    return 0


def cmd_where(args):
    found = gamesync.find_user_dirs()
    if found:
        print("character folders found:")
        for d in found:
            print(f"  {d}")
    else:
        print("no FFXI USER folders found under ~/.var/app, Steam compatdata, ~/.wine or ~/Games.\n"
              "Pass --user-dir <USER/character id> or set FFXI_USER_DIR.")
    return 0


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
            json.dump(doc, f, indent=2, ensure_ascii=False)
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
    p.add_argument("--profile", "--layout", dest="profile",
                   help="shortcut for --plan data/<profile>/plan.json, e.g. center (default or classic = data/plan.json). "
                        "--layout is the old name of this option")


def profiles():
    """Profile names: "default" (data/plan.json) and every data/<name>/ with a plan.json."""
    found = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "data", "*", "plan.json")))
    return ["default"] + found


def _layout_plan(args):
    """--profile NAME overrides --plan with that profile's 40-book plan."""
    name = getattr(args, "profile", None)
    if not name:
        return
    args.plan = DEFAULT_PLAN if name in ("default", "classic") else os.path.join(ROOT, "data", name, "plan.json")
    if not os.path.isfile(args.plan):
        raise SystemExit(f"error   no profile {name!r}: {_rel(args.plan)} does not exist "
                         f"(profiles: {', '.join(profiles())})")


def main(argv=None):
    p = argparse.ArgumentParser(prog="macros", description="Vana'diel Macro Codex builder")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, text in (("push", "write data/ into the game's macro files (backs up first)"),
                       ("pull", "read the game's macro files into data/")):
        g = sub.add_parser(name, help=text)
        _plan_args(g)
        g.add_argument("--user-dir", help="the character folder, USER/<id> (default: $FFXI_USER_DIR, or the only one found)")
        g.add_argument("--books", help="comma-separated game book numbers to limit to, e.g. 6,23")
        g.add_argument("--dry-run", action="store_true", help="print what would change; touch nothing")
        if name == "push":
            g.add_argument("--force", action="store_true",
                           help="write even if the game seems to be running, a file's checksum is off, or the folder has no mcr.ttl")
            g.add_argument("--set-book-names", action="store_true", help="also write each pushed book's name to mcr.ttl")
        else:
            g.add_argument("--add-books", help="game book numbers that have no data file yet, to add as new job books")
            g.add_argument("-y", "--yes", action="store_true",
                           help="don't ask when the game looks like a different plan than the one being pulled into")
            g.add_argument("--update-common", action="store_true",
                           help="take Common/Social from the game when every book has the same edit")
    r = sub.add_parser("restore", help="put a backup made by push back (lists backups when no name is given)")
    r.add_argument("name", nargs="?", help="backup name, as listed")
    r.add_argument("--user-dir")
    r.add_argument("--list", action="store_true")
    r.add_argument("--latest", action="store_true", help="restore the newest backup")
    r.add_argument("--force", action="store_true")
    sub.add_parser("where", help="list FFXI character folders found on this machine")
    gd = sub.add_parser("gamedata", help="build the auto-translate / item names file from the game install")
    gd.add_argument("--game-dir", help="the FINAL FANTASY XI folder (default: $FFXI_GAME_DIR, or around --user-dir)")
    gd.add_argument("--user-dir", help="a character folder, USER/<id>, to find the install from")
    gd.add_argument("--check", action="store_true", help="only say whether the names file is up to date")
    v = sub.add_parser("validate", help="run V1-V13 on the data as it would be placed")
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
    return {"push": cmd_push, "pull": cmd_pull, "restore": cmd_restore, "where": cmd_where, "gamedata": cmd_gamedata,
            "validate": cmd_validate, "migrate-waits": cmd_migrate_waits,
            "emulate": cmd_emulate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
