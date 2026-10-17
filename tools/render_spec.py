#!/usr/bin/env python3
"""Render canonical sets as spec markdown sections (readable table + JSON block).

Usage: render_spec.py <book-or-set.json> [--sets 1,2]
Prints one "## Set N — Name" section per set, in the format files 03-07 use.
"""
import argparse
import json


def _cell_lines(macro):
    return "<br>".join(f"`{line}`" for line in macro["lines"])


def _json_block(s):
    def macro(m):
        return "null" if m is None else json.dumps(m, ensure_ascii=False)
    rows = []
    for key in ("ctrl", "alt"):
        inner = ",\n".join(f"    {macro(m)}" for m in s[key])
        rows.append(f'  "{key}": [\n{inner}\n  ]')
    head = (f'  "set": {s["set"]},\n  "name": {json.dumps(s["name"])},\n'
            f'  "purpose": {json.dumps(s["purpose"])},\n')
    return "```json\n{\n" + head + ",\n".join(rows) + "\n}\n```"


def render_set(s):
    out = [f"## Set {s['set']} — {s['name']}", "", s["purpose"], "",
           "| Slot | Title | Lines |", "|---|---|---|"]
    for key, label in (("ctrl", "Ctrl"), ("alt", "Alt")):
        for i, m in enumerate(s[key], 1):
            if m is None:
                out.append(f"| {label} {i} | — | *(empty)* |")
            else:
                note = f" ⚠ {m['placeholder']}" if m.get("placeholder") else ""
                out.append(f"| {label} {i} | `{m['title']}` | {_cell_lines(m)}{note} |")
    out += ["", _json_block(s), ""]
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--sets")
    a = p.parse_args()
    with open(a.file) as f:
        doc = json.load(f)
    sets = doc["sets"] if "sets" in doc else [doc]
    if a.sets:
        wanted = {int(x) for x in a.sets.split(",")}
        sets = [s for s in sets if s["set"] in wanted]
    print("\n".join(render_set(s) for s in sets), end="")


if __name__ == "__main__":
    main()
