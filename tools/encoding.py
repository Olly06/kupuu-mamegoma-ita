"""Custom Italian-over-Shift-JIS text encoding and control-code serializer
for Kupuu!! Mamegoma! (NDS, B53J).
"""

import re

# Accented Italian & special characters mapped to unused 2-byte Shift-JIS codes
# (0x8540..0x854F). Using 2-byte codes ensures compatibility with both standard
# Shift-JIS parsers and naive (b >= 0x80) 2-byte parsers.
CUSTOM_CHAR_TO_CODE: dict[str, int] = {
    "à": 0x8540,
    "è": 0x8541,
    "é": 0x8542,
    "ì": 0x8543,
    "ò": 0x8544,
    "ù": 0x8545,
    "À": 0x8546,
    "È": 0x8547,
    "É": 0x8548,
    "Ì": 0x8549,
    "Ò": 0x854A,
    "Ù": 0x854B,
    "«": 0x854C,
    "»": 0x854D,
}

CODE_TO_CUSTOM_CHAR: dict[int, str] = {v: k for k, v in CUSTOM_CHAR_TO_CODE.items()}

# Named control tags for human-friendly translation editing
TAG_TO_BYTES: dict[str, bytes] = {
    "{PAGE}": b"\x0b\x0f\x02",
    "{WAIT30}": b"\x0f\x00\x1e",
    "{CHOICE}": b"\x08",
    "{MAMEGOMA}": b"\x0c\x16",
    "{PLAYER}": b"\x0c\x19",
    "{PARTNER}": b"\x0c\x18",
    "{FRIEND}": b"\x0c\x1a",
    "{ITEM}": b"\x0c\x12",
}

# Ordered longest-first for decoding
_DECODE_SEQ: list[tuple[bytes, str]] = sorted(
    [(b, tag) for tag, b in TAG_TO_BYTES.items()],
    key=lambda x: -len(x[0]),
)

_TAG_RE = re.compile(r"(\{[A-Z0-9_]+\}|<[0-9A-Fa-f]{2}>)")


def is_sjis_lead(b: int) -> bool:
    return (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEF)


def is_sjis_trail(b: int) -> bool:
    return (0x40 <= b <= 0x7E) or (0x80 <= b <= 0xFC)


def decode_game_bytes(raw: bytes) -> str:
    """Decode raw null-stripped game string bytes into an editable UTF-8 string
    preserving all control codes as readable tags."""
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        # Check named control sequences first
        matched = False
        for seq, tag in _DECODE_SEQ:
            if raw.startswith(seq, i):
                out.append(tag)
                i += len(seq)
                matched = True
                break
        if matched:
            continue

        b = raw[i]
        if b == 0x0A:
            out.append("\n")
            i += 1
        elif 0x20 <= b <= 0x7E:
            out.append(chr(b))
            i += 1
        elif i + 1 < n and is_sjis_lead(b) and is_sjis_trail(raw[i + 1]):
            code = (b << 8) | raw[i + 1]
            if code in CODE_TO_CUSTOM_CHAR:
                out.append(CODE_TO_CUSTOM_CHAR[code])
            else:
                try:
                    out.append(raw[i : i + 2].decode("cp932"))
                except UnicodeDecodeError:
                    out.append(f"<{b:02X}><{raw[i+1]:02X}>")
            i += 2
        else:
            out.append(f"<{b:02X}>")
            i += 1
    return "".join(out)


def encode_game_text(text: str) -> bytes:
    """Encode an editable UTF-8 string (with {TAG} / <XX> control codes) into
    game Shift-JIS + custom Italian bytes."""
    out = bytearray()
    pos = 0
    for m in _TAG_RE.finditer(text):
        if m.start() > pos:
            _encode_plain(text[pos : m.start()], out)
        token = m.group(0)
        if token in TAG_TO_BYTES:
            out.extend(TAG_TO_BYTES[token])
        elif token.startswith("<") and token.endswith(">") and len(token) == 4:
            out.append(int(token[1:3], 16))
        else:
            # Unknown {something}: encode literally
            _encode_plain(token, out)
        pos = m.end()
    if pos < len(text):
        _encode_plain(text[pos:], out)
    return bytes(out)


def _encode_plain(s: str, out: bytearray) -> None:
    for ch in s:
        if ch == "\n":
            out.append(0x0A)
        elif ch == "\r":
            continue
        elif ch in CUSTOM_CHAR_TO_CODE:
            code = CUSTOM_CHAR_TO_CODE[ch]
            out.append((code >> 8) & 0xFF)
            out.append(code & 0xFF)
        elif 0x20 <= ord(ch) <= 0x7E:
            out.append(ord(ch))
        elif ch in ("’", "‘"):
            out.append(ord("'"))
        elif ch in ("“", "”"):
            out.append(ord('"'))
        elif ch == "–" or ch == "—":
            out.append(ord("-"))
        else:
            try:
                out.extend(ch.encode("cp932"))
            except UnicodeEncodeError as exc:
                raise ValueError(
                    f"Unsupported character {ch!r} (U+{ord(ch):04X}) in string {s!r}"
                ) from exc
