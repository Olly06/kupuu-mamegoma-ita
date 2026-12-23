"""Extractor and safe in-place/repacked rebuilder for pointer-referenced
Japanese strings in Kupuu!! Mamegoma! ARM9 binary.
"""

import struct
from dataclasses import dataclass
from tools.encoding import decode_game_bytes, encode_game_text, is_sjis_lead, is_sjis_trail


@dataclass
class Arm9String:
    offset: int          # file offset in arm9.bin
    ptr_offsets: list[int]  # all 32-bit pointer locations in arm9.bin referencing this string
    raw: bytes
    text: str


def extract_arm9_strings(arm9: bytes, ram_base: int = 0x02000000) -> list[Arm9String]:
    """Find all aligned 32-bit pointers in ARM9 pointing to valid null-terminated
    Japanese Shift-JIS strings."""
    refs: dict[int, list[int]] = {}
    lo = ram_base + 0x0C0000
    hi = ram_base + 0x0F0000
    for off in range(0, len(arm9) - 4, 4):
        val, = struct.unpack_from("<I", arm9, off)
        if lo <= val < hi:
            refs.setdefault(val - ram_base, []).append(off)

    results: list[Arm9String] = []
    for target in sorted(refs):
        end = arm9.find(b"\x00", target, min(len(arm9), target + 512))
        if end == -1 or end == target:
            continue
        raw = arm9[target:end]
        if _is_valid_jp_string(raw):
            results.append(
                Arm9String(
                    offset=target,
                    ptr_offsets=refs[target],
                    raw=raw,
                    text=decode_game_bytes(raw),
                )
            )
    return results


def _is_valid_jp_string(raw: bytes) -> bool:
    i = 0
    n = len(raw)
    has_jp = False
    while i < n:
        b = raw[i]
        if b in (0x0A, 0x0D) or 0x20 <= b <= 0x7E:
            i += 1
        elif raw.startswith(b"\x0b\x0f\x02", i):
            i += 3
        elif i + 1 < n and is_sjis_lead(b) and is_sjis_trail(raw[i + 1]):
            has_jp = True
            i += 2
        else:
            return False
    return has_jp


def patch_dialogue_spacing(arm9: bytes) -> bytes:
    """Patch the 3D dialogue-box constructor at 0x0764CC..0x0764FB so that:
      - horizontal character pitch ([r5, #56]) is 8px instead of 12px
      - columns per line ([r5, #48]) is 1.5x (cols + cols//2)
    This keeps the dialogue box pixel width identical ((cols*1.5)*8 == cols*12),
    increases auto-wrap capacity by 50%, and gives clean, airy spacing for font3d.cat.
    """
    orig_words = (
        0xE3A0000C,  # mov   r0, #12
        0xE1C503B8,  # strh  r0, [r5, #56]
        0xE3A0000D,  # mov   r0, #13
        0xE1C503BA,  # strh  r0, [r5, #58]
        0xE1C520B8,  # strh  r2, [r5, #8]
        0xE59D4010,  # ldr   r4, [sp, #16]
        0xE1C530BA,  # strh  r3, [r5, #10]
        0xE59D2014,  # ldr   r2, [sp, #20]
        0xE1C543B0,  # strh  r4, [r5, #48]
        0xE1C523B2,  # strh  r2, [r5, #50]
        0xE58510A4,  # str   r1, [r5, #164]
        0xE1D513F8,  # ldrsh r1, [r5, #56]
    )
    off = 0x0764CC
    actual = struct.unpack_from("<12I", arm9, off)
    if actual != orig_words:
        raise ValueError(f"Unexpected ARM9 code at 0x{off:06X}; refusing to patch spacing")

    patched_words = (
        0xE58510A4,  # str   r1, [r5, #164]  ; save font first
        0xE3A01008,  # mov   r1, #8          ; char_pitch_x = 8px (kept in r1!)
        0xE1C513B8,  # strh  r1, [r5, #56]   ; this->char_pitch_x = 8
        0xE3A0000D,  # mov   r0, #13         ; line_pitch_y = 13
        0xE1C503BA,  # strh  r0, [r5, #58]
        0xE1C520B8,  # strh  r2, [r5, #8]    ; x
        0xE59D4010,  # ldr   r4, [sp, #16]   ; cols
        0xE08440A4,  # add   r4, r4, r4, lsr #1 ; cols = cols * 1.5 (cols*1.5*8 == cols*12!)
        0xE1C530BA,  # strh  r3, [r5, #10]   ; y
        0xE59D2014,  # ldr   r2, [sp, #20]   ; rows
        0xE1C543B0,  # strh  r4, [r5, #48]   ; this->cols = cols * 1.5
        0xE1C523B2,  # strh  r2, [r5, #50]   ; this->rows = rows
    )
    out = bytearray(arm9)
    struct.pack_into("<12I", out, off, *patched_words)

    # Also patch the 3D speaker nameplate renderer (0x010B5C & 0x0785B8 & width table 0x0DF998):
    # - 0x010B5C: char advance 12px (lsl r3, r3, #12) -> 8px (mov r3, #32768 = 8 << 12)
    # - 0x0785B8: centering pitch 12 -> 16 (since [r0, #216] = strlen // 2, (strlen//2)*16 == strlen*8)
    # - 0x0DF998: widen nameplate tile counts for 6-7 char (3->4 tiles = 64px) and 10 char (4->5 tiles = 80px)
    assert struct.unpack_from("<I", out, 0x010B5C)[0] == 0xE1A03603
    struct.pack_into("<I", out, 0x010B5C, 0xE3A03902)  # mov r3, #32768 (8 << 12)

    assert struct.unpack_from("<I", out, 0x0785B8)[0] == 0xE3A0100C
    struct.pack_into("<I", out, 0x0785B8, 0xE3A01010)  # mov r1, #16

    assert out[0x0DF998 + 3] == 3 and out[0x0DF998 + 5] == 4
    out[0x0DF998 + 3] = 4
    out[0x0DF998 + 5] = 5

    # Default keyboard tab to ABC (tab 2) in Keyboard::Init (0x086A50: mov r4, r2 -> mov r4, #2)
    assert struct.unpack_from("<I", out, 0x086A50)[0] == 0xE1A04002
    struct.pack_into("<I", out, 0x086A50, 0xE3A04002)  # mov r4, #2

    # Patch the 26 unreferenced/indirectly-referenced JP strings in ARM9 string pool in-place
    # (every Italian string fits strictly inside its original Shift-JIS slot)
    inplace_extras: dict[int, tuple[int, str]] = {
        0x0CA607: (5, "Yui"),
        0x0CA6AD: (7, "Marie"),
        0x0CA755: (7, "Akane"),
        0x0CA7F6: (7, "Kota"),
        0x0CA82E: (7, "Hikaru"),
        0x0CA87B: (7, "Sasaki"),
        0x0CCC3B: (52, "Una casetta dove il Mamegoma\npuò entrare!"),
        0x0CCF3C: (59, "Un bel libro illustrato.\nIl Mamegoma ci gioca sopra."),
        0x0CD0DB: (61, "Un comodo divanetto.\nIl Mamegoma ci si rilassa."),
        0x0CD20F: (63, "Una paperella decorativa.\nIl Mamegoma ci sale sopra!"),
        0x0CD24E: (63, "Una simpatica altalena.\nIl Mamegoma ci gioca sopra!"),
        0x0CD30B: (65, "Un bel diario.\nIl Mamegoma ci gioca sopra!"),
        0x0CD34C: (65, "Un grosso dizionario.\nIl Mamegoma ci gioca sopra!"),
        0x0CD559: (67, "Un vaso di quadrifogli.\nIl Mamegoma ci si appoggia."),
        0x0CD59C: (67, "Una tazza carina.\nIl Mamegoma ci entra dentro!"),
        0x0CD5DF: (67, "Un libro di ricette.\nIl Mamegoma ci gioca sopra!"),
        0x0CD72E: (69, "Un vaso di fiori rosa.\nIl Mamegoma ci si appoggia."),
        0x0CD773: (69, "Un vaso di fiori gialli.\nIl Mamegoma ci si appoggia."),
        0x0CD7B8: (69, "Una tazzina elegante.\nIl Mamegoma ci entra dentro!"),
        0x0CD917: (71, "Un vaso di fiori arancio.\nIl Mamegoma ci si appoggia."),
        0x0CDA39: (73, "Una macchinina giocattolo.\nIl Mamegoma ci sale sopra!"),
        0x0CDBF9: (77, "Un bel lettino bianco.\nIl Mamegoma ci dorme beato."),
        0x0CDD33: (79, "Un bel lettino rosa.\nIl Mamegoma ci dorme beato."),
        0x0CDD82: (79, "Un bel lettino blu.\nIl Mamegoma ci dorme beato."),
        0x0CDDD1: (79, "Un bel lettino giallo.\nIl Mamegoma ci dorme beato."),
        0x0CDE20: (79, "Uno scivolo a elefantino.\nIl Mamegoma ci scivola giù!"),
    }
    for foff, (slot_len, text) in inplace_extras.items():
        enc = encode_game_text(text) + b"\x00"
        assert len(enc) <= slot_len, f"Extra ARM9 0x{foff:06X}: {len(enc)} > {slot_len}"
        out[foff : foff + len(enc)] = enc
        if len(enc) < slot_len:
            out[foff + len(enc) : foff + slot_len] = b"\x00" * (slot_len - len(enc))

    return bytes(out)


def patch_arm9_strings(
    arm9: bytes,
    translations: dict[int, str],
    ram_base: int = 0x02000000,
) -> bytes:
    """Patch translated strings into ARM9 without changing ARM9 binary size.

    Strategy (100% BSS-safe):
    1. Every translated string that fits in its original slot (<= len(orig)+1)
       is written in-place (zero pointer changes needed, leftover bytes zeroed
       and added to the free-block pool).
    2. Any translated string longer than its original slot is placed into the
       freed space reclaimed from shorter translated strings (since 1-byte
       Italian ASCII is ~40% smaller than 2-byte Shift-JIS), and all 32-bit
       pointers referencing it are updated!
    """
    all_strs = {s.offset: s for s in extract_arm9_strings(arm9, ram_base)}
    out = bytearray(arm9)

    # Encode requested translations
    encoded_map: dict[int, bytes] = {}
    for off, new_text in translations.items():
        if off not in all_strs:
            raise KeyError(f"ARM9 string offset 0x{off:06X} not found")
        encoded_map[off] = encode_game_text(new_text) + b"\x00"

    # First pass: place strings that fit in-place; collect overflow & freed gaps
    free_blocks: list[list[int]] = []  # [start, length]
    overflow: list[tuple[int, bytes]] = []

    for off, new_bytes in encoded_map.items():
        s = all_strs[off]
        orig_slot = len(s.raw) + 1
        if len(new_bytes) <= orig_slot:
            out[off : off + len(new_bytes)] = new_bytes
            rem = orig_slot - len(new_bytes)
            if rem > 0:
                out[off + len(new_bytes) : off + orig_slot] = b"\x00" * rem
                free_blocks.append([off + len(new_bytes), rem])
        else:
            # Free the entire original slot (we will relocate this string)
            out[off : off + orig_slot] = b"\x00" * orig_slot
            free_blocks.append([off, orig_slot])
            overflow.append((off, new_bytes))

    # Coalesce adjacent free blocks
    free_blocks.sort()
    merged: list[list[int]] = []
    for start, length in free_blocks:
        if merged and merged[-1][0] + merged[-1][1] == start:
            merged[-1][1] += length
        else:
            merged.append([start, length])

    # Second pass: allocate overflow strings (largest first, best-fit)
    overflow.sort(key=lambda x: -len(x[1]))
    for orig_off, new_bytes in overflow:
        need = len(new_bytes)
        best_idx = -1
        best_len = 10**9
        for i, (fstart, flen) in enumerate(merged):
            if flen >= need and flen < best_len:
                best_idx = i
                best_len = flen
        if best_idx == -1:
            raise MemoryError(
                f"Not enough reclaimed ARM9 space for string at 0x{orig_off:06X} "
                f"(needs {need} bytes; max free block is "
                f"{max((b[1] for b in merged), default=0)} bytes). "
                "Shorten the translation slightly or translate more strings to free space."
            )
        dest = merged[best_idx][0]
        out[dest : dest + need] = new_bytes
        merged[best_idx][0] += need
        merged[best_idx][1] -= need

        # Update all 32-bit ARM9 pointers referencing orig_off
        new_ram = ram_base + dest
        for p_off in all_strs[orig_off].ptr_offsets:
            struct.pack_into("<I", out, p_off, new_ram)

    return bytes(out)
