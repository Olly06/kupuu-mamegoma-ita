"""Extractor and re-importer for Nintendo DS Nitro 2D graphics (NCGR/NCLR/NSCR/NCER)
inside Kupuu!! Mamegoma! LZ+zlib .cat archives.
"""

import struct
import zlib
from pathlib import Path
from PIL import Image, ImageDraw

# NDS OAM shape/size lookup -> (width, height) in pixels
_OAM_SIZES: dict[tuple[int, int], tuple[int, int]] = {
    (0, 0): (8, 8),   (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8),  (1, 1): (32, 8),  (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16),  (2, 1): (8, 32),  (2, 2): (16, 32), (2, 3): (32, 64),
}


def unpack_cat(raw: bytes) -> list[bytearray]:
    assert raw[:2] == b"LZ"
    dec = zlib.decompress(raw[6:])
    n_sub, = struct.unpack_from("<I", dec, 0)
    offs = struct.unpack_from(f"<{n_sub + 1}I", dec, 4)
    return [bytearray(dec[offs[i] : offs[i + 1]]) for i in range(n_sub)]


def pack_cat(subfiles: list[bytes | bytearray]) -> bytes:
    n_sub = len(subfiles)
    hdr_size = 4 + (n_sub + 1) * 4
    # Align header to 16 bytes? Original title.cat has 18 subfiles: 4 + 19*4 = 80 = 0x50 (already 4-byte aligned, exact!)
    offs = []
    cur = hdr_size
    for s in subfiles:
        offs.append(cur)
        cur += len(s)
    offs.append(cur)
    dec = bytearray(struct.pack(f"<I{n_sub + 1}I", n_sub, *offs))
    for s in subfiles:
        dec.extend(s)
    comp = zlib.compress(bytes(dec), 9)
    return b"LZ" + struct.pack("<I", len(dec)) + comp


def parse_nclr(data: bytes) -> list[list[tuple[int, int, int, int]]]:
    """Parse NCLR (RLCN) into list of 16-color RGBA palettes (color 0 = transparent)."""
    assert data[:4] == b"RLCN"
    # Find TTPL block
    pos = struct.unpack_from("<H", data, 12)[0]
    m, sz = struct.unpack_from("<4sI", data, pos)
    assert m == b"TTLP"
    data_size, p_off = struct.unpack_from("<II", data, pos + 16)
    p_start = pos + 8 + p_off
    n_colors = data_size // 2
    palettes: list[list[tuple[int, int, int, int]]] = []
    for p in range(0, n_colors, 16):
        pal = []
        for c in range(16):
            if p + c < n_colors:
                v, = struct.unpack_from("<H", data, p_start + (p + c) * 2)
                r = (v & 0x1F) * 255 // 31
                g = ((v >> 5) & 0x1F) * 255 // 31
                b = ((v >> 10) & 0x1F) * 255 // 31
                a = 0 if c == 0 else 255
                pal.append((r, g, b, a))
            else:
                pal.append((0, 0, 0, 0))
        palettes.append(pal)
    return palettes


def parse_ncgr(data: bytes) -> tuple[int, int, bytes, int]:
    """Parse NCGR (RGCN) -> (bpp, tile_data_offset, tile_bytes, num_tiles)."""
    assert data[:4] == b"RGCN"
    pos = struct.unpack_from("<H", data, 12)[0]
    m, sz = struct.unpack_from("<4sI", data, pos)
    assert m == b"RAHC"
    fmt, = struct.unpack_from("<I", data, pos + 12)
    bpp = 4 if fmt == 3 else 8
    tile_bytes_len, t_off = struct.unpack_from("<II", data, pos + 24)
    t_start = pos + 8 + t_off
    tile_size = 32 if bpp == 4 else 64
    return bpp, t_start, bytes(data[t_start : t_start + tile_bytes_len]), tile_bytes_len // tile_size


def _decode_tile_4bpp(tile_bytes: bytes, tid: int) -> list[list[int]]:
    off = tid * 32
    if off + 32 > len(tile_bytes):
        return [[0] * 8 for _ in range(8)]
    grid = []
    for y in range(8):
        row = []
        for x in range(0, 8, 2):
            b = tile_bytes[off + y * 4 + (x >> 1)]
            row.append(b & 0xF)
            row.append((b >> 4) & 0xF)
        grid.append(row)
    return grid


def _encode_tile_4bpp(grid: list[list[int]]) -> bytes:
    out = bytearray(32)
    for y in range(8):
        for x in range(0, 8, 2):
            out[y * 4 + (x >> 1)] = (grid[y][x] & 0xF) | ((grid[y][x + 1] & 0xF) << 4)
    return bytes(out)


def render_nscr(nscr: bytes, ncgr: bytes, nclr: bytes) -> Image.Image:
    """Render NSCR + NCGR + NCLR into an RGBA PIL Image."""
    assert nscr[:4] == b"RCSN"
    pos = struct.unpack_from("<H", nscr, 12)[0]
    m, sz = struct.unpack_from("<4sI", nscr, pos)
    assert m == b"NRCS"
    w_px, h_px = struct.unpack_from("<HH", nscr, pos + 8)
    map_size, = struct.unpack_from("<I", nscr, pos + 16)
    map_start = pos + 20

    bpp, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)

    img = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    px = img.load()
    cols = w_px // 8
    rows = h_px // 8
    for ty in range(rows):
        for tx in range(cols):
            idx = ty * cols + tx
            if idx * 2 + 2 > map_size:
                continue
            entry, = struct.unpack_from("<H", nscr, map_start + idx * 2)
            tid = entry & 0x3FF
            hflip = (entry >> 10) & 1
            vflip = (entry >> 11) & 1
            pal_idx = (entry >> 12) & 0xF
            pal = palettes[pal_idx] if pal_idx < len(palettes) else palettes[0]
            tile = _decode_tile_4bpp(tile_bytes, tid)
            for y in range(8):
                sy = 7 - y if vflip else y
                for x in range(8):
                    sx = 7 - x if hflip else x
                    px[tx * 8 + x, ty * 8 + y] = pal[tile[sy][sx]]
    return img


def parse_ncer(ncer: bytes) -> tuple[int, list[list[dict]]]:
    """Parse NCER (RECN) -> (tile_shift, cells) where each cell is a list of OAM dicts."""
    assert ncer[:4] == b"RECN"
    pos = struct.unpack_from("<H", ncer, 12)[0]
    m, sz = struct.unpack_from("<4sI", ncer, pos)
    assert m == b"KBEC"
    n_banks, bank_type, cell_off, mapping_mode = struct.unpack_from("<HHII", ncer, pos + 8)
    # mapping_mode: 0=1D_32K (shift 0), 1=1D_64K (shift 1), 2=1D_128K (shift 2), 3=1D_256K (shift 3)
    tile_shift = mapping_mode & 3
    bank_size = 16 if bank_type == 1 else 8
    banks_start = pos + 8 + cell_off
    oam_base = banks_start + n_banks * bank_size

    cells: list[list[dict]] = []
    for i in range(n_banks):
        n_oam, attr, oam_rel = struct.unpack_from("<HHI", ncer, banks_start + i * bank_size)
        oams = []
        for j in range(n_oam):
            a0, a1, a2 = struct.unpack_from("<HHH", ncer, oam_base + oam_rel + j * 6)
            y = a0 & 0xFF
            if y >= 128:
                y -= 256
            shape = (a0 >> 14) & 3
            x = a1 & 0x1FF
            if x >= 256:
                x -= 512
            hflip = (a1 >> 12) & 1
            vflip = (a1 >> 13) & 1
            size_bits = (a1 >> 14) & 3
            w, h = _OAM_SIZES[(shape, size_bits)]
            tid = (a2 & 0x3FF) << tile_shift
            pal_idx = (a2 >> 12) & 0xF
            oams.append(
                {
                    "x": x, "y": y, "w": w, "h": h,
                    "hflip": hflip, "vflip": vflip,
                    "tid": tid, "pal": pal_idx,
                }
            )
        cells.append(oams)
    return tile_shift, cells


def render_ncer_cell(oams: list[dict], tile_bytes: bytes, palettes: list) -> tuple[Image.Image, int, int] | None:
    if not oams:
        return None
    min_x = min(o["x"] for o in oams)
    min_y = min(o["y"] for o in oams)
    max_x = max(o["x"] + o["w"] for o in oams)
    max_y = max(o["y"] + o["h"] for o in oams)
    img = Image.new("RGBA", (max_x - min_x, max_y - min_y), (0, 0, 0, 0))
    px = img.load()
    # Draw in reverse OAM order so OAM 0 is on top
    for o in reversed(oams):
        pal = palettes[o["pal"]] if o["pal"] < len(palettes) else palettes[0]
        tw = o["w"] // 8
        th = o["h"] // 8
        base_tid = o["tid"]
        for ty in range(th):
            for tx in range(tw):
                tile = _decode_tile_4bpp(tile_bytes, base_tid + ty * tw + tx)
                for y in range(8):
                    for x in range(8):
                        c = tile[y][x]
                        if c == 0:
                            continue
                        dx = (o["w"] - 1 - (tx * 8 + x)) if o["hflip"] else (tx * 8 + x)
                        dy = (o["h"] - 1 - (ty * 8 + y)) if o["vflip"] else (ty * 8 + y)
                        px[o["x"] - min_x + dx, o["y"] - min_y + dy] = pal[c]
    return img, min_x, min_y


def render_ncer_sheet(ncer: bytes, ncgr: bytes, nclr: bytes) -> Image.Image:
    """Render all cells of an NCER into a labeled contact sheet for easy visual inspection."""
    _, cells = parse_ncer(ncer)
    _, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)

    rendered = []
    for idx, oams in enumerate(cells):
        res = render_ncer_cell(oams, tile_bytes, palettes)
        if res is not None:
            rendered.append((idx, res[0]))

    if not rendered:
        return Image.new("RGBA", (64, 64), (40, 40, 40, 255))

    pad = 8
    cols = 4
    cell_w = max(im.width for _, im in rendered) + pad * 2
    cell_h = max(im.height for _, im in rendered) + 18 + pad
    rows = (len(rendered) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (48, 48, 64, 255))
    draw = ImageDraw.Draw(sheet)

    for k, (idx, im) in enumerate(rendered):
        r, c = divmod(k, cols)
        ox = c * cell_w + pad
        oy = r * cell_h + 14
        draw.rectangle([c * cell_w + 1, r * cell_h + 1, (c + 1) * cell_w - 2, (r + 1) * cell_h - 2], outline=(90, 90, 120, 255))
        draw.text((c * cell_w + 4, r * cell_h + 2), f"#{idx} ({im.width}x{im.height})", fill=(255, 255, 160, 255))
        sheet.alpha_composite(im, (ox, oy))
    return sheet


def _nearest_color(rgba: tuple[int, int, int, int], pal: list[tuple[int, int, int, int]]) -> int:
    if rgba[3] < 128:
        return 0
    r, g, b = rgba[:3]
    best_i = 1
    best_d = 10**9
    for i in range(1, len(pal)):
        pr, pg, pb, _ = pal[i]
        d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if d < best_d:
            best_d = d
            best_i = i
    return best_i


def patch_ncer_cell_into_ncgr(
    ncer: bytes,
    ncgr: bytearray,
    nclr: bytes,
    cell_idx: int,
    new_img: Image.Image,
) -> None:
    """Write an edited cell PNG back into the NCGR 4bpp tiles in-place."""
    _, cells = parse_ncer(ncer)
    oams = cells[cell_idx]
    _, t_start, _, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)

    min_x = min(o["x"] for o in oams)
    min_y = min(o["y"] for o in oams)
    img = new_img.convert("RGBA")
    px = img.load()

    for o in oams:
        pal = palettes[o["pal"]] if o["pal"] < len(palettes) else palettes[0]
        tw = o["w"] // 8
        th = o["h"] // 8
        base_tid = o["tid"]
        for ty in range(th):
            for tx in range(tw):
                grid = [[0] * 8 for _ in range(8)]
                for y in range(8):
                    for x in range(8):
                        dx = (o["w"] - 1 - (tx * 8 + x)) if o["hflip"] else (tx * 8 + x)
                        dy = (o["h"] - 1 - (ty * 8 + y)) if o["vflip"] else (ty * 8 + y)
                        sx = o["x"] - min_x + dx
                        sy = o["y"] - min_y + dy
                        if 0 <= sx < img.width and 0 <= sy < img.height:
                            grid[y][x] = _nearest_color(px[sx, sy], pal)
                tid = base_tid + ty * tw + tx
                ncgr[t_start + tid * 32 : t_start + (tid + 1) * 32] = _encode_tile_4bpp(grid)
