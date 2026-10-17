"""Read the authoritative fenced ```json blocks out of the spec markdown files."""
import json
import re

_FENCE = re.compile(r"^```json\s*\n(.*?)^```", re.S | re.M)


def json_blocks(markdown_text):
    """Return every fenced json block in the text, parsed, in document order."""
    return [json.loads(m.group(1)) for m in _FENCE.finditer(markdown_text)]


def json_blocks_from(path):
    with open(path, encoding="utf-8") as f:
        return json_blocks(f.read())
