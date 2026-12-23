"""Patcher for Kupuu!! Mamegoma! 3D dialogue-box font (font3d.cat).

font3d.cat is LZ (2B magic) + uint32 uncompressed_size + zlib stream:
  - Subfile 0 (0x0010..0x3050): 6176 uint16 char->glyph_index (+0x100) lookup table
      * [0..95]     = ASCII 0x20..0x7F
      * [224..6175] = Shift-JIS 0x8140..0x987F (index = 224 + (code - 0x8140))
  - Subfile 1 (0x3050..0xA890): 512x240 2bpp LSB-first texture atlas (42x20 cells of 12x12)
      * Pixel values: 0=transparent, 1=foreground, 2=medium AA, 3=light AA
      * Original max glyph index = 775 -> slots 776..839 are completely free!

We clone the native a/e/i/o/u/A/E/I/O/U glyphs from font3d.cat into free slots
776..787, add crisp grave/acute accents matching the native font style, add «/»
in 788..789, and map them to 0x8540..0x854D in Subfile 0.
"""

import struct
import zlib
from tools.encoding import CUSTOM_CHAR_TO_CODE

TEX_OFFSET = 0x3090
TEX_W = 512
TEX_H = 240
CELL = 12
COLS = TEX_W // CELL  # 42
TBL_OFFSET = 0x0010
SJIS_BASE_IDX = 224
SJIS_BASE_CODE = 0x8140
FIRST_FREE_GLYPH = 776


def _get_px(buf: bytearray, x: int, y: int) -> int:
    idx = y * TEX_W + x
    return (buf[TEX_OFFSET + (idx >> 2)] >> ((idx & 3) * 2)) & 3


def _set_px(buf: bytearray, x: int, y: int, val: int) -> None:
    idx = y * TEX_W + x
    off = TEX_OFFSET + (idx >> 2)
    shift = (idx & 3) * 2
    buf[off] = (buf[off] & ~(3 << shift)) | ((val & 3) << shift)


def _read_cell(buf: bytearray, gidx: int) -> list[list[int]]:
    gx = (gidx % COLS) * CELL
    gy = (gidx // COLS) * CELL
    return [[_get_px(buf, gx + x, gy + y) for x in range(CELL)] for y in range(CELL)]


def _write_cell(buf: bytearray, gidx: int, grid: list[list[int]]) -> None:
    gx = (gidx % COLS) * CELL
    gy = (gidx // COLS) * CELL
    for y in range(CELL):
        for x in range(CELL):
            _set_px(buf, gx + x, gy + y, grid[y][x])


def _shift_down(grid: list[list[int]], dy: int) -> list[list[int]]:
    out = [[0] * CELL for _ in range(CELL)]
    for y in range(CELL):
        ny = y + dy
        if 0 <= ny < CELL:
            out[ny] = grid[y][:]
    return out


def _add_accent(grid: list[list[int]], kind: str, is_upper: bool, is_i: bool = False) -> list[list[int]]:
    g = [row[:] for row in grid]
    if is_upper:
        # Shift uppercase down 1px so rows 0..1 are free for the accent
        g = _shift_down(g, 1)
        g[0] = [0] * CELL
        g[1] = [0] * CELL
        ay = 0
    else:
        if is_i:
            # Clear the dot of 'i' in rows 0..3
            for r in range(4):
                g[r] = [0] * CELL
        ay = 1

    # Draw crisp 2px-tall grave (`) or acute (´) centered around x=5..6
    if kind == "grave":
        g[ay][4] = 1
        g[ay][5] = 2
        g[ay + 1][5] = 1
        g[ay + 1][6] = 1
    elif kind == "acute":
        g[ay][6] = 1
        g[ay][5] = 2
        g[ay + 1][5] = 1
        g[ay + 1][4] = 1
    return g


def _make_guillemet(right: bool) -> list[list[int]]:
    art = (
        [
            "............",
            "............",
            "............",
            "............",
            "..#..#......",
            "...#..#.....",
            "....#..#....",
            "...#..#.....",
            "..#..#......",
            "............",
            "............",
            "............",
        ]
        if right
        else [
            "............",
            "............",
            "............",
            "............",
            "....#..#....",
            "...#..#.....",
            "..#..#......",
            "...#..#.....",
            "....#..#....",
            "............",
            "............",
            "............",
        ]
    )
    return [[1 if ch == "#" else 0 for ch in row] for row in art]


_ACCENT_SPECS: list[tuple[str, str, str, bool]] = [
    ("à", "a", "grave", False),
    ("è", "e", "grave", False),
    ("é", "e", "acute", False),
    ("ì", "i", "grave", False),
    ("ò", "o", "grave", False),
    ("ù", "u", "grave", False),
    ("À", "A", "grave", True),
    ("È", "E", "grave", True),
    ("É", "E", "acute", True),
    ("Ì", "I", "grave", True),
    ("Ò", "O", "grave", True),
    ("Ù", "U", "grave", True),
]


def patch_font3d(raw_cat: bytes) -> bytes:
    """Patch font3d.cat to add native-style Italian accented glyphs at 0x8540..0x854D."""
    assert raw_cat[:2] == b"LZ", "Unexpected font3d.cat header"
    dec = bytearray(zlib.decompress(raw_cat[6:]))

    next_glyph = FIRST_FREE_GLYPH

    for ch, base_ch, kind, is_upper in _ACCENT_SPECS:
        code = CUSTOM_CHAR_TO_CODE[ch]
        base_entry, = struct.unpack_from("<H", dec, TBL_OFFSET + (ord(base_ch) - 0x20) * 2)
        assert base_entry >= 0x100, f"Base char {base_ch!r} not mapped in font3d.cat"
        base_gidx = base_entry - 0x100

        base_cell = _read_cell(dec, base_gidx)
        accented = _add_accent(base_cell, kind, is_upper=is_upper, is_i=(base_ch == "i"))
        _write_cell(dec, next_glyph, accented)

        tbl_idx = SJIS_BASE_IDX + (code - SJIS_BASE_CODE)
        struct.pack_into("<H", dec, TBL_OFFSET + tbl_idx * 2, 0x0100 + next_glyph)
        next_glyph += 1

    # Add « and »
    for ch, is_right in [("«", False), ("»", True)]:
        code = CUSTOM_CHAR_TO_CODE[ch]
        _write_cell(dec, next_glyph, _make_guillemet(is_right))
        tbl_idx = SJIS_BASE_IDX + (code - SJIS_BASE_CODE)
        struct.pack_into("<H", dec, TBL_OFFSET + tbl_idx * 2, 0x0100 + next_glyph)
        next_glyph += 1

    comp = zlib.compress(bytes(dec), 9)
    return b"LZ" + struct.pack("<I", len(dec)) + comp
