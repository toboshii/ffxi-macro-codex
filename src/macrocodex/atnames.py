"""Names for auto-translate codes, from a local cache built from the game's own files.

The cache (data/gamedata/names.json, written by `macros.py gamedata`, not committed) holds,
per language, phrase texts, item names and key item names:

    {"version": 1, "source": {...},
     "phrases":  {"en": {"257": "Nice to meet you.", ...}, "ja": {...}, "de": {...}, "fr": {...}},
     "items":    {"en": {"4096": "Fire Crystal", ...}, "ja": {...}},
     "keyitems": {"en": {...}, "ja": {...}}}

Without the cache every function returns "no name": AT codes then stay hex tokens, which
still round-trip. An AT code is FD <type> <lang> <hi> <lo> FD; the name is looked up by
(type, id) and ignores the language byte, as the client does.
"""
import json
import os

PHRASE, ITEM, KEY_ITEM = 0x02, 0x07, 0x13
# A zero byte would end the macro text, so the game writes an id that has one with a different type
# and 0xFF where the zero byte was: item 0x1000 is FD 0A 02 10 FF FD, key item 0x0066 is
# FD 15 02 FF 66 FD (both seen in a real macro file). Types 09 (item below 0x100) and 16 (key item
# with a zero low byte) follow Windower's scheme but have not been seen in a file yet.
ITEM_LO_ZERO, ITEM_HI_ZERO = 0x0A, 0x09
KEY_ITEM_HI_ZERO, KEY_ITEM_LO_ZERO = 0x15, 0x16
UNVERIFIED_TYPES = (ITEM_HI_ZERO, KEY_ITEM_LO_ZERO)
LANGUAGES = ("en", "ja", "de", "fr")

CACHE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                          "data", "gamedata", "names.json")

language = "en"           # which language names are shown in (set from the plan's atLanguage)
_data = None
_loaded_from = None
_index = {}


class NamesError(Exception):
    pass


def use(data):
    """Use `data` (the cache structure) instead of the file. For tests and tools."""
    global _data, _loaded_from, _index
    _data, _loaded_from, _index = data, "<memory>", {}


def reset():
    global _data, _loaded_from, _index
    _data, _loaded_from, _index = None, None, {}


def _load():
    global _data, _loaded_from
    path = os.environ.get("MACROCODEX_NAMES", CACHE_PATH)
    if _loaded_from == path or _loaded_from == "<memory>":
        return _data
    _loaded_from = path
    try:
        with open(path, encoding="utf-8") as f:
            _data = json.load(f)
    except (OSError, ValueError):
        _data = None
    return _data


def available():
    return bool(_load())


def read_cache(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _table(kind, lang):
    data = _load()
    return (data or {}).get(kind, {}).get(lang, {})


def clean(name):
    """A name as shown inside a token: no characters the token syntax uses."""
    return "".join(c for c in name if c not in "<>|\r\n").strip()


def resolve(code_type, b3, b4):
    """(kind, id) for the two id bytes of an AT code, or None when the type isn't one we know."""
    if code_type == PHRASE:
        return "phrases", b3 << 8 | b4
    if code_type == ITEM:
        return "items", b3 << 8 | b4
    if code_type == KEY_ITEM:
        return "keyitems", b3 << 8 | b4
    if code_type == ITEM_LO_ZERO and b4 == 0xFF:
        return "items", b3 << 8
    if code_type == ITEM_HI_ZERO and b3 == 0xFF:
        return "items", b4
    if code_type == KEY_ITEM_HI_ZERO and b3 == 0xFF:
        return "keyitems", b4
    if code_type == KEY_ITEM_LO_ZERO and b4 == 0xFF:
        return "keyitems", b3 << 8
    return None


def code_for(kind, ident):
    """(type, b3, b4) that the game writes for an id of this kind (phrases, items, keyitems)."""
    hi, lo = ident >> 8, ident & 0xFF
    if kind == "phrases":
        return PHRASE, hi, lo
    both = (ITEM, ITEM_LO_ZERO, ITEM_HI_ZERO) if kind == "items" else (KEY_ITEM, KEY_ITEM_LO_ZERO, KEY_ITEM_HI_ZERO)
    if hi and lo:
        return both[0], hi, lo
    if lo == 0 and hi:
        return both[1], hi, 0xFF
    if hi == 0 and lo:
        return both[2], 0xFF, lo
    return None


def name(kind, ident):
    """The display name for an entry of this kind (phrases, items, keyitems) and id, or None."""
    for lang in (language, "en"):
        text = _table(kind, lang).get(str(ident))
        if text and text.strip():
            return clean(text)
    return None


def _reverse(kind):
    key = (kind, _loaded_from)
    if key not in _index:
        rev = {}
        for lang in LANGUAGES:
            for ident, text in _table(kind, lang).items():
                text = clean(text)
                if text:
                    rev.setdefault(text, set()).add(int(ident))
        _index[key] = {t: sorted(ids) for t, ids in rev.items()}
    return _index[key]


def find(kind, text):
    """Ids of every entry called `text` (in any language), lowest first. kind: phrases|items|keyitems."""
    _load()
    return _reverse(kind).get(text.strip(), [])
