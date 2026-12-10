"""Read names out of the game's own DAT files: auto-translate phrases, items, key items.

`macros.py gamedata` calls build() and writes the result where atnames.py reads it.
Formats (verified against a real install; see docs/GAMEFILES.md):

- file id -> path: VTABLE.DAT / FTABLE.DAT for ROM, ROM<n>/VTABLE<n>.DAT / FTABLE<n>.DAT for ROM<n>
- AT file: groups [4 id][32 header][32 completion][u32 count][u32 bytes], entries [4 id][len][text]
  (+ [len][completion] in Japanese and French). Many phrases are markers like @J6 or @C1B01 that name
  a job, area, ability or spell, which the client fills in from the d_msg files
- d_msg: 64-byte header, optionally every byte after it NOT'd; jobs and areas have a table of contents,
  abilities, spells and key items fixed-size records
- items: 0x1400-byte records, every byte rotated right by 5; the name is the first string of a table

Everything here is read only.
"""
import os
import re
import struct

from . import ffxichars

LANGS = {"ja": 1, "en": 2, "de": 3, "fr": 4}

# file ids, per language (jobs, areas, abilities, spells, key items, AT phrases)
DMSG = {
    "ja": {"jobs": 55536, "areas": 55535, "abilities": 55581, "spells": 55582, "keyitems": 55575},
    "en": {"jobs": 55467, "areas": 55465, "abilities": 55701, "spells": 55702, "keyitems": 55695},
    "de": {"jobs": 55776, "areas": 55775, "abilities": 55821, "spells": 55822},
    "fr": {"jobs": 56196, "areas": 56195, "abilities": 56241, "spells": 56242},
}
AT_FILES = {"ja": 55545, "en": 55665, "de": 55785, "fr": 56205}
ITEM_FILES = {"ja": (4, 5, 6, 7, 8, 9, 55547, 55548, 55551), "en": (73, 74, 75, 76, 77, 91, 55667, 55668, 55671)}
KEY_ITEM_NAME_FIELD = {"ja": 1, "en": 4}
ITEM_RECORD = 0x1400
JUNK_NAMES = {"", ".", "(NULL)", "dummy"}
MARKER = re.compile(rb"^@([JAYC])([0-9A-F]+)$")
_MARKER_KIND = {b"J": "jobs", b"A": "areas", b"Y": "abilities", b"C": "spells"}

_ROTATE = bytes(((b >> 5) | (b << 3)) & 0xFF for b in range(256))
_NOT = bytes(b ^ 0xFF for b in range(256))


class GameDataError(Exception):
    pass


# --- locating files -------------------------------------------------------------

def find_install(user_dir=None, explicit=None, env=None):
    """The FINAL FANTASY XI folder: --game-dir, $FFXI_GAME_DIR, or the parent of USER/<id>."""
    env = os.environ if env is None else env
    for cand in (explicit, env.get("FFXI_GAME_DIR")):
        if cand:
            return _check_install(cand)
    if user_dir:
        parent = os.path.dirname(os.path.dirname(os.path.abspath(user_dir)))
        if os.path.isfile(os.path.join(parent, "VTABLE.DAT")):
            return parent
    raise GameDataError("can't find the game install: pass --game-dir (the FINAL FANTASY XI folder), "
                        "set FFXI_GAME_DIR, or use --user-dir inside it")


def _check_install(path):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(os.path.join(path, "VTABLE.DAT")):
        raise GameDataError(f"{path} has no VTABLE.DAT, so it isn't the FINAL FANTASY XI folder")
    return path


class Install:
    def __init__(self, root):
        self.root = root
        self._tables = {}
        self.used = {}                       # relative path -> [size, mtime] of every file read

    def _table(self, n):
        if n not in self._tables:
            d = self.root if n == 1 else os.path.join(self.root, f"ROM{n}")
            v, f = (("VTABLE.DAT", "FTABLE.DAT") if n == 1 else (f"VTABLE{n}.DAT", f"FTABLE{n}.DAT"))
            try:
                with open(os.path.join(d, v), "rb") as fh:
                    vt = fh.read()
                with open(os.path.join(d, f), "rb") as fh:
                    ft = fh.read()
            except OSError:
                vt = ft = b""
            self._tables[n] = (vt, ft)
        return self._tables[n]

    def resolve(self, fid):
        """Path of the DAT for a file id, relative to the install, or None."""
        for n in range(1, 10):
            vt, ft = self._table(n)
            if fid < len(vt) and vt[fid] == n and 2 * fid + 2 <= len(ft):
                x = struct.unpack_from("<H", ft, 2 * fid)[0]
                return f"{'ROM' if n == 1 else f'ROM{n}'}/{x >> 7}/{x & 0x7F}.DAT"
        return None

    def read(self, fid):
        rel = self.resolve(fid)
        if rel is None:
            raise GameDataError(f"file id {fid} is not in the game's tables")
        path = os.path.join(self.root, *rel.split("/"))
        try:
            with open(path, "rb") as f:
                data = f.read()
            st = os.stat(path)
        except OSError as e:
            raise GameDataError(f"{path}: {e.strerror}")
        self.used[rel] = [st.st_size, int(st.st_mtime)]
        return data


# --- text ---------------------------------------------------------------------------

def dat_text(raw):
    """A name from a DAT: cut at the first NUL, decoded in the game's character set. Bytes with no
    character are dropped (names don't contain control codes)."""
    raw = bytes(raw).split(b"\0", 1)[0]
    out, i = [], 0
    while i < len(raw):
        ch = ffxichars.decode_at(raw, i)
        if ch:
            out.append(ch[0])
            i += ch[1]
        else:
            i += 1
    return "".join(out).strip()


# --- d_msg ---------------------------------------------------------------------------

def parse_dmsg(data):
    """-> ("toc", [bytes, ...]) for jobs/areas, or ("records", [[field, ...], ...]) for the rest."""
    if len(data) < 64 or data[:5] != b"d_msg":
        raise GameDataError("not a d_msg file")
    h = struct.unpack_from("<8sHHIIIIIIIII", data, 0)
    flip, size, head, tocsize, esize, count = h[2], h[5], h[6], h[7], h[8], h[10]
    if size != len(data):
        raise GameDataError(f"d_msg size field {size} does not match the file ({len(data)} bytes)")
    body = data[head:]
    if flip == 1:
        body = body.translate(_NOT)
    if tocsize:
        out = []
        for i in range(count):
            off, length = struct.unpack_from("<II", body, 8 * i)
            out.append(body[tocsize + off + 40:tocsize + off + length].split(b"\0", 1)[0])
        return "toc", out
    out = []
    for i in range(count):
        rec = body[i * esize:(i + 1) * esize]
        n = struct.unpack_from("<I", rec, 0)[0]
        fields = []
        for k in range(n):
            off, flag = struct.unpack_from("<II", rec, 4 + 8 * k)
            fields.append(struct.unpack_from("<I", rec, off)[0] if flag == 1 else rec[off + 28:].split(b"\0", 1)[0])
        out.append(fields)
    return "records", out


def names_list(data):
    """The name of every entry of a jobs/areas/abilities/spells file, by index ('' when blank)."""
    kind, rows = parse_dmsg(data)
    if kind == "toc":
        return [dat_text(r) for r in rows]
    return [dat_text(r[0]) if r and isinstance(r[0], bytes) else "" for r in rows]


def key_items(data, lang):
    """{id: name}, keyed on the id in field 0 (positions are not ids); later duplicates win."""
    kind, rows = parse_dmsg(data)
    out, field = {}, KEY_ITEM_NAME_FIELD[lang]
    for r in rows:
        if len(r) > field and isinstance(r[0], int) and isinstance(r[field], bytes):
            name = dat_text(r[field])
            if name not in JUNK_NAMES and name != "in-text name":
                out[r[0]] = name
    return out


# --- items ---------------------------------------------------------------------------

def parse_items(data):
    """{id: name} from one item DAT."""
    if len(data) % ITEM_RECORD:
        raise GameDataError(f"item file is {len(data)} bytes, not a multiple of {ITEM_RECORD}")
    out = {}
    for pos in range(0, len(data), ITEM_RECORD):
        rec = data[pos:pos + ITEM_RECORD].translate(_ROTATE)
        ident = struct.unpack_from("<I", rec, 0)[0]
        for p in range(0x0C, 0x200, 4):
            c, first = struct.unpack_from("<II", rec, p)
            if 1 <= c <= 12 and first == 4 + 8 * c:
                name = dat_text(rec[p + first + 28:])
                if name not in JUNK_NAMES:
                    out[ident] = name
                break
    return out


# --- auto-translate phrases -------------------------------------------------------------

def parse_at(data, lang):
    """-> [(id16, text_bytes, is_group_header)] in file order. For a group header the completion
    text is used when there is one (Windower's choice); an entry uses its own text."""
    out, i, n = [], 0, len(data)
    two_texts = LANGS[lang] in (1, 4)
    while i + 72 <= n:
        group, msg = data[i + 2], data[i + 3]
        header = data[i + 4:i + 36].split(b"\0", 1)[0]
        completion = data[i + 36:i + 68].split(b"\0", 1)[0]
        count = struct.unpack_from("<I", data, i + 68)[0]
        i += 76
        out.append((group << 8 | msg, completion or header, True))
        for _ in range(count):
            group, msg, ln = data[i + 2], data[i + 3], data[i + 4]
            text = data[i + 5:i + 5 + ln]
            i += 5 + ln
            if two_texts:
                i += 1 + data[i]
            out.append((group << 8 | msg, text, False))
    if i != n:
        raise GameDataError(f"auto-translate file has {n - i} bytes left over; format changed?")
    return out


def phrases(data, lang, lookup):
    """{id: text} for one language. `lookup(kind, index)` resolves @J/@A/@Y/@C markers."""
    out = {}
    for ident, raw, header in parse_at(data, lang):
        m = MARKER.match(raw.split(b"\0", 1)[0])
        if m:
            text = lookup(_MARKER_KIND[m.group(1)], int(m.group(2), 16))
        else:
            text = dat_text(raw)
            if header:
                text = text.strip("\u3010\u3011")       # 【Greetings】 -> Greetings, when there's no completion text
        if text and text.strip():
            out[ident] = text
    return out


# --- everything ------------------------------------------------------------------------

def build(root, progress=None):
    """Read the install and return the names cache (see atnames.py for its shape)."""
    say = progress or (lambda msg: None)
    inst = Install(_check_install(root))
    cache = {"version": 1, "phrases": {}, "items": {}, "keyitems": {}}
    for lang in LANGS:
        lists = {}
        for kind, fid in DMSG[lang].items():
            if kind != "keyitems":
                lists[kind] = names_list(inst.read(fid))

        def lookup(kind, index, lists=lists):
            names = lists.get(kind, [])
            name = names[index] if index < len(names) else ""
            return "" if name in JUNK_NAMES else name

        cache["phrases"][lang] = {str(k): v for k, v in phrases(inst.read(AT_FILES[lang]), lang, lookup).items()}
        say(f"{lang}: {len(cache['phrases'][lang])} phrases")
        if lang in ITEM_FILES:
            items = {}
            for fid in ITEM_FILES[lang]:
                items.update(parse_items(inst.read(fid)))
            cache["items"][lang] = {str(k): v for k, v in sorted(items.items())}
            cache["keyitems"][lang] = {str(k): v for k, v in sorted(key_items(inst.read(DMSG[lang]["keyitems"]), lang).items())}
            say(f"{lang}: {len(items)} items, {len(cache['keyitems'][lang])} key items")
    cache["source"] = {"install": inst.root, "files": dict(sorted(inst.used.items()))}
    return cache


def stale(cache, root):
    """Source files that changed (or vanished) since the cache was built."""
    changed = []
    for rel, (size, mtime) in cache.get("source", {}).get("files", {}).items():
        try:
            st = os.stat(os.path.join(root, *rel.split("/")))
        except OSError:
            changed.append(rel)
            continue
        if st.st_size != size or int(st.st_mtime) != mtime:
            changed.append(rel)
    return changed
