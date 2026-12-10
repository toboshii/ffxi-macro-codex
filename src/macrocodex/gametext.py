"""Game macro text <-> JSON text, losslessly.

Macro text is bytes in FFXI's Shift-JIS variant (ffxichars). In JSON it is Unicode:
printable ASCII (including the game's own `<t>`, `<wait 1>`, `<call14>`), Japanese
and accented letters as real characters, and tokens for everything else. Token names
contain a colon, so they can't collide with the game's own `<name>` placeholders:

    FD SS LL GG MM FD   <at:SSLLGGMM|Name>   auto-translate code; the hex is what counts,
                                              the name is shown when the names file knows it
    EF NN               <ico:fire> ...        element / arrow icons (EF 1F-28), else <ico:NN>
    any other byte      <b:HH>                no character in the game's set

Written by hand or AI, these are also accepted: `<at:Phrase text>` (exact phrase in any
language), `<item:Name>` and `<ki:Name>` (names must be unique), `<ico:1F>`.

decode() then encode() gives the same bytes up to the first NUL, except that a character
with two game codes comes back as its preferred code. normalize() shows that form.
"""
import re

from . import atnames, ffxichars

ICONS = ("fire", "ice", "wind", "earth", "lightning", "water", "light", "dark", "atopen", "atclose")
_ICON_BY_NAME = {n: 0x1F + i for i, n in enumerate(ICONS)}

_AT_HEX = re.compile(r"([0-9A-Fa-f]{8})(?:\|[^<>]*)?")
_TOKEN = re.compile(r"<(at|item|ki|ico|b):([^<>]*)>")
_PARTIAL = re.compile(r"<(?:at|item|ki|ico|b):")


class TextError(ValueError):
    pass


def decode(raw):
    """Bytes -> JSON text. Stops at the first NUL (the game leaves stale bytes after it)."""
    raw = bytes(raw).split(b"\0", 1)[0]
    out, i = [], 0
    while i < len(raw):
        c = raw[i]
        if c == 0xFD and i + 5 < len(raw) and raw[i + 5] == 0xFD:
            target = atnames.resolve(raw[i + 1], raw[i + 3], raw[i + 4])
            label = atnames.name(*target) if target else None
            out.append(f"<at:{raw[i + 1:i + 5].hex().upper()}{'|' + label if label else ''}>")
            i += 6
        elif c == 0xEF and i + 1 < len(raw):
            n = raw[i + 1]
            out.append(f"<ico:{ICONS[n - 0x1F] if 0x1F <= n < 0x1F + len(ICONS) else format(n, '02X')}>")
            i += 2
        else:
            ch = ffxichars.decode_at(raw, i)
            if ch:
                out.append(ch[0])
                i += ch[1]
            else:
                out.append(f"<b:{c:02X}>")
                i += 1
    return "".join(out)


def encode(text):
    """JSON text -> bytes. Raises TextError for a malformed token, an unknown name, or a character
    the game has no code for."""
    out, pos = bytearray(), 0
    for m in _TOKEN.finditer(text):
        out += _plain(text[pos:m.start()])
        out += _token(m.group(1), m.group(2))
        pos = m.end()
    out += _plain(text[pos:])
    return bytes(out)


def _plain(s):
    if _PARTIAL.search(s):
        raise TextError(f"malformed token near {s[_PARTIAL.search(s).start():][:14]!r}")
    out = bytearray()
    for ch in s:
        code = ffxichars.encode_char(ch)
        if code is None:
            raise TextError(f"{ch!r} has no code in the game's character set")
        out += code
    return bytes(out)


def _token(kind, body):
    if kind == "b":
        if not re.fullmatch(r"[0-9A-Fa-f]{2}", body):
            raise TextError(f"<b:{body}> needs two hex digits")
        if int(body, 16) == 0:
            raise TextError("<b:00> would end the macro text")
        return bytes.fromhex(body)
    if kind == "ico":
        if re.fullmatch(r"[0-9A-Fa-f]{2}", body):
            return b"\xef" + bytes.fromhex(body)
        if body.lower() in _ICON_BY_NAME:
            return bytes([0xEF, _ICON_BY_NAME[body.lower()]])
        raise TextError(f"unknown icon <ico:{body}> (names: {', '.join(ICONS)}; or two hex digits)")
    if kind == "at":
        m = _AT_HEX.fullmatch(body)
        if m:
            raw = bytes.fromhex(m.group(1))
            if 0 in raw:
                raise TextError(f"<at:{m.group(1)}> contains a 00 byte, which would end the macro text")
            return b"\xfd" + raw + b"\xfd"
        ids = atnames.find("phrases", body)
        if not ids:
            raise TextError(_unknown("auto-translate phrase", body))
        return _code("phrases", ids[0])
    kinds = {"item": ("items", "item"), "ki": ("keyitems", "key item")}
    plural, label = kinds[kind]
    ids = atnames.find(plural, body)
    if not ids:
        raise TextError(_unknown(label, body))
    if len(ids) > 1:
        raise TextError(f"{label} name {body!r} is ambiguous (ids {', '.join(f'{i:#06x}' for i in ids[:6])}); "
                        f"write the hex token for the id you mean")
    return _code(plural, ids[0])


def _code(kind, ident):
    code = atnames.code_for(kind, ident)
    if code is None:
        raise TextError(f"id {ident:#06x} can't be written as an auto-translate code")
    code_type, b3, b4 = code
    if code_type in atnames.UNVERIFIED_TYPES:
        raise TextError(f"id {ident:#06x} needs type {code_type:02X}, which hasn't been seen in a game file yet "
                        f"(see docs/GAMEFILES.md); write the hex token <at:{code_type:02X}02{b3:02X}{b4:02X}> yourself")
    return bytes([0xFD, code_type, 0x02, b3, b4, 0xFD])


def _unknown(label, body):
    if not atnames.available():
        return (f"unknown {label} {body!r}: no names file, run `macros.py gamedata` to build one "
                f"(or write the hex token)")
    return f"unknown {label} {body!r}"


def encoded_len(text):
    """Byte length in the game file; raises TextError like encode()."""
    return len(encode(text))


def is_valid(text):
    try:
        encode(text)
        return True
    except TextError:
        return False


def normalize(text):
    """The text as it comes back after one trip through the game bytes."""
    return decode(encode(text))
