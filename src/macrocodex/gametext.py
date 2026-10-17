"""Game macro text <-> JSON text, losslessly.

The game stores macro text as raw bytes. Printable ASCII is shown as is,
including the game's own `<t>`, `<wait 1>` and `<call14>`. Everything else
becomes a token whose name contains a colon, so it can't collide with those:

    FD SS LL GG MM FD   <at:SSLLGGMM>   auto-translate phrase
    EF NN               <ico:NN>        element / arrow icon
    any other byte >=0x80  <b:HH>       (a double-byte character is two tokens)

Phrase names are not decoded (the dictionary lives in the game's DAT files).
decode() then encode() returns the original bytes up to the first NUL.
"""
import re

_AT = b"\xfd"
_TOKEN = re.compile(r"<(?:at:([0-9A-Fa-f]{8})|ico:([0-9A-Fa-f]{2})|b:([0-9A-Fa-f]{2}))>")
_PARTIAL = re.compile(r"<(?:at|ico|b):")


class TextError(ValueError):
    pass


def decode(raw):
    """Bytes -> JSON text. Stops at the first NUL (the game leaves stale bytes after it)."""
    raw = raw.split(b"\0", 1)[0]
    out, i = [], 0
    while i < len(raw):
        c = raw[i]
        if c == 0xFD and i + 5 < len(raw) and raw[i + 5] == 0xFD:
            out.append(f"<at:{raw[i + 1:i + 5].hex().upper()}>")
            i += 6
        elif c == 0xEF and i + 1 < len(raw):
            out.append(f"<ico:{raw[i + 1]:02X}>")
            i += 2
        elif 0x20 <= c <= 0x7E:
            out.append(chr(c))
            i += 1
        else:
            out.append(f"<b:{c:02X}>")
            i += 1
    return "".join(out)


def encode(text):
    """JSON text -> bytes. Raises TextError for a malformed token or a non-ASCII character."""
    out, pos = bytearray(), 0
    for m in _TOKEN.finditer(text):
        out += _plain(text[pos:m.start()])
        at, ico, b = m.groups()
        if at is not None:
            out += _AT + bytes.fromhex(at) + _AT
        elif ico is not None:
            out += b"\xef" + bytes.fromhex(ico)
        else:
            out += bytes.fromhex(b)
        pos = m.end()
    out += _plain(text[pos:])
    return bytes(out)


def _plain(s):
    if _PARTIAL.search(s):
        raise TextError(f"malformed token near {s[_PARTIAL.search(s).start():][:12]!r}")
    for ch in s:
        if not 0x20 <= ord(ch) <= 0x7E:
            raise TextError(f"character {ch!r} is not printable ASCII or a token")
    return s.encode("ascii")


def encoded_len(text):
    """Byte length in the game file; raises TextError like encode()."""
    return len(encode(text))


def is_valid(text):
    try:
        encode(text)
        return True
    except TextError:
        return False
