"""Extractor and rebuilder for Kupuu!! Mamegoma! .db text/script files
(event.db and sasaki.db).
"""

import struct
from dataclasses import dataclass
from tools.encoding import decode_game_bytes, encode_game_text


@dataclass
class DbEntry:
    index: int          # unique entry index (0..M-1)
    ptr_indices: list[int]  # which pointer-table slots reference this entry
    orig_offset: int    # relative to ptr_table_base
    is_text: bool
    raw: bytes          # raw bytes (without trailing NUL/pad if is_text)
    text: str | None    # decoded editable string if is_text


def _find_ptr_table_base(data: bytes) -> int:
    """Locate the 32-bit relative pointer table inside a text .db file."""
    # Header at 0x30 has (sec_off=0x290, sec_size=len(data)-0x290).
    # Right before the pointer table is uint32(len(data) - base).
    for off in range(0x290, min(len(data) - 8, 0x4000), 4):
        val, = struct.unpack_from("<I", data, off)
        if val == len(data) - (off + 4):
            return off + 4
    raise ValueError("Could not locate pointer table in .db file")


def parse_db(data: bytes, filename: str) -> tuple[int, list[int], list[DbEntry]]:
    """Parse a text .db file into (ptr_table_base, ptrs, unique_entries)."""
    base = _find_ptr_table_base(data)
    first_off, = struct.unpack_from("<I", data, base)
    n_ptrs = first_off // 4
    ptrs = [struct.unpack_from("<I", data, base + i * 4)[0] for i in range(n_ptrs)]

    # Group pointer indices by target offset
    off_to_slots: dict[int, list[int]] = {}
    for slot, p in enumerate(ptrs):
        off_to_slots.setdefault(p, []).append(slot)

    unique_offs = sorted(off_to_slots)
    entries: list[DbEntry] = []

    for idx, off in enumerate(unique_offs):
        start = base + off
        end = base + unique_offs[idx + 1] if idx + 1 < len(unique_offs) else len(data)
        chunk = data[start:end]

        is_last = idx == len(unique_offs) - 1
        nul = _find_string_end(chunk)
        is_text = _is_text_chunk(chunk, nul, filename, off == first_off, is_last)
        if is_text:
            raw = chunk[:nul]
            text = decode_game_bytes(raw)
        else:
            raw = chunk
            text = None

        entries.append(
            DbEntry(
                index=idx,
                ptr_indices=off_to_slots[off],
                orig_offset=off,
                is_text=is_text,
                raw=raw,
                text=text,
            )
        )

    return base, ptrs, entries


def _find_string_end(chunk: bytes) -> int:
    """Find the terminating NUL byte of a game string, skipping embedded
    3-byte wait control codes (0x0F 0x00 <frames>)."""
    i = 0
    n = len(chunk)
    while i < n:
        b = chunk[i]
        if b == 0:
            return i
        if b == 0x0F and i + 2 < n and chunk[i + 1] == 0x00:
            i += 3
        elif b == 0x0C and i + 1 < n:
            i += 2
        else:
            i += 1
    return -1


def _is_text_chunk(chunk: bytes, nul: int, filename: str, is_first: bool, is_last: bool = False) -> bool:
    if filename == "sasaki.db" and is_first:
        return False
    if len(chunk) >= 4 and chunk[:4] == b"\x04\x00\x00\x00":
        return False
    max_pad = 16 if is_last else 4
    # Text chunks are null-terminated strings padded to 4-byte boundary (up to 16 at EOF)
    if nul <= 0 or (len(chunk) - nul) > max_pad:
        return False
    return True


def rebuild_db(
    orig_data: bytes,
    filename: str,
    translations: dict[int, str],
) -> bytes:
    """Rebuild a .db file replacing text entries present in `translations`
    (keyed by DbEntry.index). All pointer offsets and header sizes are updated."""
    base, ptrs, entries = parse_db(orig_data, filename)
    n_ptrs = len(ptrs)

    new_ptrs = [0] * n_ptrs
    body = bytearray()
    cur_off = n_ptrs * 4  # relative to base

    for e in entries:
        for slot in e.ptr_indices:
            new_ptrs[slot] = cur_off

        if e.is_text:
            if e.index in translations:
                encoded = encode_game_text(translations[e.index])
            else:
                encoded = e.raw
            # Null-terminate and pad to 4-byte boundary
            chunk = bytearray(encoded)
            chunk.append(0)
            while len(chunk) % 4 != 0:
                chunk.append(0)
        else:
            chunk = bytearray(e.raw)
            while len(chunk) % 4 != 0:
                chunk.append(0)

        body.extend(chunk)
        cur_off += len(chunk)

    # Assemble full file
    prefix = bytearray(orig_data[:base])
    ptr_bytes = struct.pack(f"<{n_ptrs}I", *new_ptrs)
    data_block_size = len(ptr_bytes) + len(body)

    # Update size field right before pointer table (at base - 4)
    struct.pack_into("<I", prefix, base - 4, data_block_size)

    out = bytes(prefix) + ptr_bytes + bytes(body)

    # Update .db file header at 0x34: section size = len(out) - 0x290
    out_ba = bytearray(out)
    sec_off, = struct.unpack_from("<I", out_ba, 0x30)
    struct.pack_into("<I", out_ba, 0x34, len(out_ba) - sec_off)
    return bytes(out_ba)
