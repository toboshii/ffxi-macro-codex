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


def name(code_type, ident):
    """The display name for an AT code of this type and 16-bit id, or None."""
    kind = {PHRASE: "phrases", ITEM: "items", KEY_ITEM: "keyitems"}.get(code_type)
    if kind is None:
        return None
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
