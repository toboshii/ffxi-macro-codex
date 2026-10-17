"""Canonical sets -> Macro Editor "macro-editor-ai-v1" files.

This is the only importer-specific code. See ADAPTER_NOTES.md for how the
format was pinned from the player's own exports.

A file is an instruction header, then JSON between <<<MACRO_JSON_BEGIN>>>
and <<<MACRO_JSON_END>>>. The JSON is re-emitted in the exporter's exact
layout (CRLF, one macro per line, .NET-style \\u003c escapes), so a file we
don't change round-trips byte for byte.
"""
import copy
import glob
import json
import os

FORMAT = "macro-editor-ai-v1"
BEGIN = "<<<MACRO_JSON_BEGIN>>>"
END = "<<<MACRO_JSON_END>>>"
SLOTS = [f"Ctrl{i}" for i in range(1, 11)] + [f"Alt{i}" for i in range(1, 11)]
LINES_PER_MACRO = 6
# Characters the exporter writes as \uXXXX (seen: < > '; & + ` follow the same encoder).
_ESCAPE = {c: f"\\u{ord(c):04x}" for c in "<>&'+`"}


class AdapterError(Exception):
    pass


# --- parse / serialise ------------------------------------------------------

def parse(text, source="<text>"):
    try:
        b = text.index(BEGIN) + len(BEGIN)
        e = text.index(END)
    except ValueError:
        raise AdapterError(f"{source}: missing {BEGIN} / {END} markers")
    mid = text[b:e]
    body = mid.strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError as err:
        raise AdapterError(f"{source}: JSON between the markers is invalid: {err}")
    if data.get("format") != FORMAT:
        raise AdapterError(f"{source}: format is {data.get('format')!r}, expected {FORMAT!r}")
    newline = "\r\n" if "\r\n" in text else "\n"
    return {
        "source": source,
        "head": text[:b] + mid[: len(mid) - len(mid.lstrip())],
        "tail": mid[len(mid.rstrip()):] + text[e:],
        "newline": newline,
        "data": data,
    }


def _str(s):
    out = json.dumps(s, ensure_ascii=True)
    for c, esc in _ESCAPE.items():
        out = out.replace(c, esc)
    return out


def _inline(v):
    if isinstance(v, str):
        return _str(v)
    if isinstance(v, bool) or v is None:
        return json.dumps(v)
    if isinstance(v, (int, float)):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_inline(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_str(k)}: {_inline(x)}" for k, x in v.items()) + " }"
    raise AdapterError(f"cannot serialise {v!r}")


def _obj(d, indent, nested):
    """Pretty-print dict d; keys in `nested` are lists of objects handled by callbacks."""
    pad = " " * indent
    rows = []
    for k, v in d.items():
        if k in nested:
            items = [nested[k](x, indent + 4) for x in v]
            inner = ("," + "\n").join(items)
            rows.append(f'{pad}  {_str(k)}: [\n{inner}\n{pad}  ]')
        else:
            rows.append(f"{pad}  {_str(k)}: {_inline(v)}")
    return f"{pad}{{\n" + ",\n".join(rows) + f"\n{pad}}}"


def serialise(doc):
    data = doc["data"]
    macro = lambda m, ind: " " * ind + _inline(m)  # noqa: E731
    page = lambda p, ind: _obj(p, ind, {"macros": macro})  # noqa: E731
    book = lambda b, ind: _obj(b, ind, {"pages": page})  # noqa: E731
    body = _obj(data, 0, {"books": book})
    return doc["head"] + body.replace("\n", doc["newline"]) + doc["tail"]


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return parse(f.read(), path)


def write(doc, path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(serialise(doc))


# --- exports index ----------------------------------------------------------

def index_exports(exports_dir):
    """{book_number: path} for every *.ai.txt in exports_dir (one book per file)."""
    found = {}
    for path in sorted(glob.glob(os.path.join(exports_dir, "*.ai.txt"))):
        doc = read(path)
        books = doc["data"].get("books") or []
        if doc["data"].get("scope") != "book" or len(books) != 1:
            raise AdapterError(f"{path}: expected scope 'book' with exactly one book")
        n = books[0].get("book")
        if n in found:
            raise AdapterError(f"{path}: book {n} is also exported in {found[n]}")
        _check_shape(books[0], path)
        found[n] = path
    return found


def _check_shape(book, source):
    pages = book.get("pages") or []
    if [p.get("page") for p in pages] != list(range(1, 11)):
        raise AdapterError(f"{source}: expected pages 1-10 in order")
    for p in pages:
        if [m.get("slot") for m in p.get("macros", [])] != SLOTS:
            raise AdapterError(f"{source}: page {p['page']}: unexpected slot list")
        for m in p["macros"]:
            if list(m.keys()) != ["slot", "title", "lines"] or len(m["lines"]) != LINES_PER_MACRO:
                raise AdapterError(f"{source}: page {p['page']} {m.get('slot')}: unexpected macro shape")


# --- canonical -> importer --------------------------------------------------

def to_slot(macro):
    """Canonical macro (or None) -> (title, six lines)."""
    if macro is None:
        return "", [""] * LINES_PER_MACRO
    lines = list(macro["lines"])
    if len(lines) > LINES_PER_MACRO:
        raise AdapterError(f"macro {macro['title']!r} has more than {LINES_PER_MACRO} lines")
    return macro["title"], lines + [""] * (LINES_PER_MACRO - len(lines))


def blank_page(page):
    return {"page": page, "macros": [{"slot": s, "title": "", "lines": [""] * LINES_PER_MACRO} for s in SLOTS]}


def is_blank(page):
    return all(m["title"] == "" and all(l == "" for l in m["lines"]) for m in page["macros"])


def render_book(export_doc, sets, baseline):
    """Return (new_doc, report). sets: {set_no: canonical set}.

    baseline "blank": every page not in `sets` is emptied.
    baseline "export": pages not in `sets` are kept exactly as exported.
    report: {set_no: {"filled", "overwritten"}} plus "cleared": [pages emptied].
    """
    doc = copy.deepcopy(export_doc)
    book = doc["data"]["books"][0]
    report = {"sets": {}, "cleared": []}
    for i, page in enumerate(book["pages"]):
        n = page["page"]
        if n in sets:
            filled = overwritten = 0
            canonical = [*sets[n]["ctrl"], *sets[n]["alt"]]
            for m, c in zip(page["macros"], canonical):
                title, lines = to_slot(c)
                had = m["title"] != "" or any(m["lines"])
                if had and (m["title"], m["lines"]) != (title, lines):
                    overwritten += 1
                m["title"], m["lines"] = title, lines
                filled += c is not None
            report["sets"][n] = {"filled": filled, "overwritten": overwritten}
        elif baseline == "blank":
            if not is_blank(page):
                report["cleared"].append(n)
            book["pages"][i] = blank_page(n)
    _check_shape(book, "generated book")
    return doc, report
