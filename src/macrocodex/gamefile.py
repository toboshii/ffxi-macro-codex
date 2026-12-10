"""The game's macro files: mcr*.dat (one set each) and mcr.ttl / mcr_2.ttl (book names).

Layout (see docs/GAMEFILES.md):
- every file: 8-byte header, MD5 of the body (16 bytes), body from byte 24
- mcr*.dat: 20 records of 380 bytes, Ctrl 1-10 then Alt 1-10. A record is
  4 bytes prefix, 6 lines of 61 bytes, a 9-byte title, 1 trailing byte
- mcr.ttl: 20 book names of 16 bytes (books 1-20); mcr_2.ttl books 21-40

All work is on bytes; text goes through gametext.
"""
import hashlib
import os

from . import gametext

HEADER = 24
RECORD = 380
SLOTS = 20
SET_SIZE = HEADER + SLOTS * RECORD       # 7624
LINES = 6
LINE_FIELD = 61                           # 60 bytes + NUL
LINE_MAX = 60
TITLE_OFFSET = 370
TITLE_FIELD = 9                           # 8 bytes + NUL
TITLE_MAX = 8
NAME_FIELD = 16
NAME_MAX = 15
NAMES_PER_FILE = 20
TTL_SIZE = HEADER + NAMES_PER_FILE * NAME_FIELD   # 344
NEW_DAT_HEADER = b"\x01\0\0\0\0\0\0\0"
BLANK_RECORD = bytes(RECORD)


class GameFileError(Exception):
    """A game file isn't what we expect; nothing was written."""


def set_number(book, set_no):
    """Zero-based file number of a set: book 1 set 1 is 0."""
    return (book - 1) * 10 + (set_no - 1)


def set_filename(book, set_no):
    n = set_number(book, set_no)
    return "mcr.dat" if n == 0 else f"mcr{n}.dat"


def set_path(user_dir, book, set_no):
    return os.path.join(user_dir, set_filename(book, set_no))


def ttl_path(user_dir, book):
    return os.path.join(user_dir, "mcr.ttl" if book <= NAMES_PER_FILE else "mcr_2.ttl")


def md5_ok(data):
    return len(data) >= HEADER and hashlib.md5(data[HEADER:]).digest() == data[8:HEADER]


def _seal(header8, body):
    return header8 + hashlib.md5(body).digest() + body


def macro_from_record(rec):
    """380 raw bytes -> {"title", "lines"}, or None for an empty slot.

    Each field is cut at its first NUL. Trailing empty lines are dropped; empty
    lines in the middle are kept ("" so line numbers stay put).
    """
    title = gametext.decode(rec[TITLE_OFFSET:TITLE_OFFSET + TITLE_FIELD])
    lines = [gametext.decode(rec[4 + LINE_FIELD * i:4 + LINE_FIELD * (i + 1)]) for i in range(LINES)]
    while lines and lines[-1] == "":
        lines.pop()
    if not title and not lines:
        return None
    return {"title": title, "lines": lines}


def macro_bytes(macro):
    """A macro as the bytes it would be stored as, or None for an empty slot.

    Two macros are the same macro when these match, however their text is spelled
    (`<at:02020101>` and `<at:Nice to meet you.>` are the same bytes). Raises
    GameFileError when the text can't be stored.
    """
    if macro is None:
        return None
    try:
        return (gametext.encode(macro["title"]), tuple(gametext.encode(l) for l in macro["lines"]))
    except gametext.TextError as e:
        raise GameFileError(f"{macro['title']!r}: {e}")


def same_macro(a, b):
    try:
        return macro_bytes(a) == macro_bytes(b)
    except GameFileError:
        return a == b


def record_from_macro(macro):
    """{"title", "lines"} or None -> 380 bytes with a zero prefix and trailer."""
    if macro is None:
        return BLANK_RECORD
    rec = bytearray(RECORD)
    lines = macro["lines"]
    if len(lines) > LINES:
        raise GameFileError(f"{macro['title']!r}: {len(lines)} lines (max {LINES})")
    try:
        encoded = [gametext.encode(l) for l in lines]
        title = gametext.encode(macro["title"])
    except gametext.TextError as e:
        raise GameFileError(f"{macro['title']!r}: {e}")
    for i, raw in enumerate(encoded):
        if len(raw) > LINE_MAX:
            raise GameFileError(f"{macro['title']!r} line {i + 1}: {len(raw)} bytes (max {LINE_MAX})")
        rec[4 + LINE_FIELD * i:4 + LINE_FIELD * i + len(raw)] = raw
    if len(title) > TITLE_MAX:
        raise GameFileError(f"title {macro['title']!r}: {len(title)} bytes (max {TITLE_MAX})")
    rec[TITLE_OFFSET:TITLE_OFFSET + len(title)] = title
    return bytes(rec)


class GameSet:
    """One mcr*.dat: raw header and records, plus the decoded slots."""

    def __init__(self, header, records, exists=True, md5_valid=True):
        self.header = header
        self.records = records            # 20 x 380 bytes, exactly as in the file
        self.exists = exists
        self.md5_valid = md5_valid

    @property
    def slots(self):
        """20 macros (Ctrl 1-10, Alt 1-10): {"title", "lines"} or None."""
        return [macro_from_record(r) for r in self.records]

    def rows(self):
        s = self.slots
        return s[:10], s[10:]

    def to_bytes(self):
        return _seal(self.header, b"".join(self.records))

    def with_slots(self, slots):
        """A copy holding `slots`. A slot whose decoded content is unchanged keeps
        its original bytes; a changed slot is rebuilt with a zero prefix and trailer.
        """
        if len(slots) != SLOTS:
            raise GameFileError(f"need {SLOTS} slots, got {len(slots)}")
        records = [old if same_macro(macro_from_record(old), new) else record_from_macro(new)
                   for old, new in zip(self.records, slots)]
        return GameSet(self.header, records, self.exists, True)


def blank_set():
    return GameSet(NEW_DAT_HEADER, [BLANK_RECORD] * SLOTS, exists=False)


def parse_set(data):
    if len(data) != SET_SIZE:
        raise GameFileError(f"is {len(data)} bytes, a macro set file is {SET_SIZE}")
    records = [data[HEADER + RECORD * i:HEADER + RECORD * (i + 1)] for i in range(SLOTS)]
    return GameSet(data[:8], records, True, md5_ok(data))


def read_set(user_dir, book, set_no):
    """A set, or an empty one when its file doesn't exist (the game creates files on demand)."""
    path = set_path(user_dir, book, set_no)
    try:
        with open(path, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return blank_set()
    except OSError as e:
        raise GameFileError(f"{path}: {e.strerror}")
    try:
        return parse_set(data)
    except GameFileError as e:
        raise GameFileError(f"{path}: {e}")


def sets_equal(a, b):
    return a.records == b.records


# --- book names ---------------------------------------------------------------

def read_titles(user_dir, book_count=40):
    """{book: name} from mcr.ttl (and mcr_2.ttl for 40 books). Missing file: no names."""
    names = {}
    for first, fname in ((1, "mcr.ttl"), (21, "mcr_2.ttl")):
        if first > book_count:
            break
        data = _read_ttl(os.path.join(user_dir, fname))
        if data is None:
            continue
        for i in range(NAMES_PER_FILE):
            raw = data[HEADER + NAME_FIELD * i:HEADER + NAME_FIELD * (i + 1)]
            names[first + i] = gametext.decode(raw)
    return names


def _read_ttl(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return None
    if len(data) != TTL_SIZE:
        raise GameFileError(f"{path}: is {len(data)} bytes, a book names file is {TTL_SIZE}")
    return data


def build_titles(user_dir, book, name_by_book):
    """New bytes for the .ttl holding `book`, with only names in `name_by_book` changed.

    Returns (path, bytes), or None when there is no .ttl to extend (we never
    invent one: its header comes from the game).
    """
    path = ttl_path(user_dir, book)
    data = _read_ttl(path)
    if data is None:
        return None
    body = bytearray(data[HEADER:])
    first = 1 if book <= NAMES_PER_FILE else 21
    for b, name in name_by_book.items():
        if not first <= b < first + NAMES_PER_FILE:
            continue
        try:
            raw = gametext.encode(name)
        except gametext.TextError as e:
            raise GameFileError(f"book name {name!r}: {e}")
        if len(raw) > NAME_MAX:
            raise GameFileError(f"book name {name!r}: {len(raw)} bytes (max {NAME_MAX})")
        i = (b - first) * NAME_FIELD
        body[i:i + NAME_FIELD] = raw.ljust(NAME_FIELD, b"\0")
    return path, _seal(data[:8], bytes(body))
