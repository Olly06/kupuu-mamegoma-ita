"""Programmatic Italian UI graphics patcher for Kupuu!! Mamegoma! .cat files:
  - title.cat   (Title screen 'TOCCA QUI!')
  - load.cat    (Main menu / save select: Sì, No, Gioca, Elim., Nuova Partita)
  - misland.cat (Mamegoma Island map: Torna, Acquario, Canto, Foto, Negozio, Minigiochi, Locale, Sasaki)
  - room.cat    (Home screen HUD & buttons: Femmina, Maschio, Indietro, Riponi, Mese, Sett, Amicizia, Umore, Fame)
"""

import struct
from PIL import Image, ImageDraw
from tools.cat_gfx import (
    unpack_cat,
    pack_cat,
    parse_ncer,
    parse_ncgr,
    parse_nclr,
    render_ncer_cell,
    patch_ncer_cell_into_ncgr,
    render_nscr,
    _nearest_color,
    _encode_tile_4bpp,
)
from tools.patch_font import GLYPHS_12


def _measure_pixel_text(text: str, scale: int = 1, spacing: int = 1) -> tuple[int, int]:
    w = 0
    for i, ch in enumerate(text):
        g = GLYPHS_12.get(ch, GLYPHS_12[" "])
        gw = len(g[0]) * scale
        w += gw + (spacing if i + 1 < len(text) else 0)
    return w, 9 * scale


def _draw_pixel_text(
    img: Image.Image,
    cx: int,
    cy: int,
    text: str,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    scale: int = 1,
    spacing: int = 1,
    rainbow: list[tuple[int, int, int, int]] | None = None,
) -> None:
    """Draw crisp pixel-art text centered at (cx, cy) using our GLYPHS_12 bitmaps."""
    tw, th = _measure_pixel_text(text, scale=scale, spacing=spacing)
    x0 = cx - tw // 2
    y0 = cy - th // 2 - 2 * scale  # GLYPHS_12 has 2 top padding rows

    px = img.load()
    W, H = img.size

    def plot_glyph(gx: int, gy: int, rows: list[str], color: tuple[int, int, int, int], dx: int = 0, dy: int = 0):
        for ry, row in enumerate(rows):
            for rx, c in enumerate(row):
                if c == "#":
                    for sy in range(scale):
                        for sx in range(scale):
                            xx = gx + rx * scale + sx + dx
                            yy = gy + ry * scale + sy + dy
                            if 0 <= xx < W and 0 <= yy < H:
                                px[xx, yy] = color

    # Pass 1: outline
    if outline is not None:
        cur_x = x0
        for ch in text:
            rows = GLYPHS_12.get(ch, GLYPHS_12[" "])
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx != 0 or dy != 0:
                        plot_glyph(cur_x, y0, rows, outline, dx, dy)
            cur_x += len(rows[0]) * scale + spacing

    # Pass 2: fill
    cur_x = x0
    color_idx = 0
    for ch in text:
        rows = GLYPHS_12.get(ch, GLYPHS_12[" "])
        c = rainbow[color_idx % len(rainbow)] if (rainbow and ch != " ") else fill
        if ch != " ":
            color_idx += 1
        plot_glyph(cur_x, y0, rows, c)
        cur_x += len(rows[0]) * scale + spacing


def _clear_box(
    im: Image.Image,
    box: tuple[int, int, int, int],
    bg_color: tuple[int, int, int, int] | None,
    sample_x: int | None = None,
) -> None:
    """Clear `box` either with a solid color or by copying each row's native
    vertical gradient from column `sample_x` (so glossy buttons keep their exact shading!)."""
    x1, y1, x2, y2 = box
    if sample_x is not None:
        px = im.load()
        for y in range(y1, y2 + 1):
            col = px[sample_x, y]
            for x in range(x1, x2 + 1):
                px[x, y] = col
    elif bg_color is not None:
        ImageDraw.Draw(im).rectangle([x1, y1, x2, y2], fill=bg_color)


def _replace_cell_label(
    ncer: bytes,
    ncgr: bytearray,
    nclr: bytes,
    cell_indices: list[int],
    clear_box: tuple[int, int, int, int],
    bg_color: tuple[int, int, int, int],
    text: str,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    scale: int = 1,
    text_offset_y: int = 0,
    rainbow: list[tuple[int, int, int, int]] | None = None,
    gradient_x: int | None = None,
) -> None:
    _, cells = parse_ncer(ncer)
    _, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)

    for cidx in cell_indices:
        res = render_ncer_cell(cells[cidx], tile_bytes, palettes)
        if res is None:
            continue
        im, _, _ = res
        x1, y1, x2, y2 = clear_box
        _clear_box(im, clear_box, bg_color, sample_x=gradient_x)
        cx = (x1 + x2 + 1) // 2
        cy = (y1 + y2 + 1) // 2 + text_offset_y
        _draw_pixel_text(im, cx, cy, text, fill=fill, outline=outline, scale=scale, rainbow=rainbow)
        patch_ncer_cell_into_ncgr(ncer, ncgr, nclr, cidx, im)


def _patch_nscr_region(
    nscr: bytes,
    ncgr: bytearray,
    nclr: bytes,
    region: tuple[int, int, int, int],
    bg_color: tuple[int, int, int, int],
    text: str,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
) -> None:
    """Replace a label inside an NSCR+NCGR+NCLR background by editing the
    underlying NCGR tiles covered by `region` (x1, y1, x2, y2)."""
    im = render_nscr(nscr, ncgr, nclr)
    draw = ImageDraw.Draw(im)
    x1, y1, x2, y2 = region
    draw.rectangle([x1, y1, x2, y2], fill=bg_color)
    _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, text, fill=fill, outline=outline)

    pos = struct.unpack_from("<H", nscr, 12)[0]
    w_px, h_px = struct.unpack_from("<HH", nscr, pos + 8)
    map_start = pos + 20
    cols = w_px // 8
    _, t_start, _, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)
    px = im.load()

    tx0, tx1 = x1 // 8, x2 // 8
    ty0, ty1 = y1 // 8, y2 // 8
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            entry, = struct.unpack_from("<H", nscr, map_start + (ty * cols + tx) * 2)
            tid = entry & 0x3FF
            hflip = (entry >> 10) & 1
            vflip = (entry >> 11) & 1
            pal_idx = (entry >> 12) & 0xF
            pal = palettes[pal_idx] if pal_idx < len(palettes) else palettes[0]
            grid = [[0] * 8 for _ in range(8)]
            for y in range(8):
                sy = 7 - y if vflip else y
                for x in range(8):
                    sx = 7 - x if hflip else x
                    grid[sy][sx] = _nearest_color(px[tx * 8 + x, ty * 8 + y], pal)
            ncgr[t_start + tid * 32 : t_start + (tid + 1) * 32] = _encode_tile_4bpp(grid)


def patch_title_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    # spr_14 (#0, 136x32): 'タッチしてね！' -> 'TOCCA QUI!'
    rainbow = [
        (80, 180, 255, 255),
        (255, 110, 180, 255),
        (255, 165, 50, 255),
        (110, 220, 70, 255),
        (190, 130, 255, 255),
    ]
    _replace_cell_label(
        subs[14], subs[15], subs[16],
        [0], (0, 0, 135, 31), (0, 0, 0, 0),
        "TOCCA QUI!", fill=(255, 120, 180, 255),
        outline=(255, 255, 255, 255), scale=2, rainbow=rainbow,
    )
    return pack_cat(subs)


def patch_load_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    white = (255, 255, 255, 255)
    pink_bg = (255, 130, 185, 255)
    blue_bg = (100, 180, 255, 255)
    red_bg = (255, 110, 110, 255)
    pink_txt = (230, 70, 140, 255)
    blue_txt = (60, 140, 220, 255)

    # #1 'はい' -> 'Sì'
    _replace_cell_label(ncer, ncgr, nclr, [1], (10, 5, 45, 18), pink_bg, "Sì", fill=white, outline=pink_txt, gradient_x=9)
    # #2 'いいえ' -> 'No'
    _replace_cell_label(ncer, ncgr, nclr, [2], (10, 5, 45, 18), blue_bg, "No", fill=white, outline=blue_txt, gradient_x=9)
    # #3, #4 'あそぶ' -> 'Gioca'
    _replace_cell_label(ncer, ncgr, nclr, [3, 4], (14, 11, 70, 29), pink_bg, "Gioca", fill=white, outline=pink_txt, gradient_x=13)
    # #5 'けす' -> 'Elim.'
    _replace_cell_label(ncer, ncgr, nclr, [5], (10, 5, 45, 18), red_bg, "Elim.", fill=white, outline=(190, 50, 50, 255), gradient_x=9)

    # 'はじめから' text lives in dedicated transparent 64x16 OAMs (tid=200 & tid=208, pal=11)
    # shared by #6, #8, #10, #16, #18, #20 — patching ONLY these 16 tiles leaves #7/#9/#11 untouched!
    _, t_start, _, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)
    pal11 = palettes[11]
    # Pick the main dark/accent color from pal11 (index 1..15, darkest non-white)
    im64 = Image.new("RGBA", (64, 16), (0, 0, 0, 0))
    _draw_pixel_text(im64, 32, 8, "Inizia!", fill=blue_txt)
    px = im64.load()
    for half, base_tid in ((0, 200), (32, 208)):
        for ty in range(2):
            for tx in range(4):
                grid = [[_nearest_color(px[half + tx * 8 + x, ty * 8 + y], pal11) for x in range(8)] for y in range(8)]
                tid = base_tid + ty * 4 + tx
                ncgr[t_start + tid * 32 : t_start + (tid + 1) * 32] = _encode_tile_4bpp(grid)

    return pack_cat(subs)


def patch_misland_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    ncer, ncgr, nclr = subs[3], subs[4], subs[5]
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_bg = (95, 175, 255, 255)
    blue_txt = (50, 120, 210, 255)
    pink_txt = (230, 55, 130, 255)

    # #0 'かえる' -> 'Torna'
    _replace_cell_label(ncer, ncgr, nclr, [0], (9, 5, 46, 18), blue_bg, "Torna", fill=white, outline=blue_txt, gradient_x=8)
    # #5..#8 'すいそう' -> 'Acquario'
    _replace_cell_label(ncer, ncgr, nclr, [5], (21, 14, 72, 26), white, "Acquario", fill=pink_txt)
    _replace_cell_label(ncer, ncgr, nclr, [6], (33, 10, 86, 22), white, "Acquario", fill=pink_txt)
    _replace_cell_label(ncer, ncgr, nclr, [7], (28, 6, 80, 18), white, "Acquario", fill=pink_txt)
    _replace_cell_label(ncer, ncgr, nclr, [8], (18, 6, 70, 18), white, "Acquario", fill=pink_txt)
    # #9..#11 'うたのひろば' -> 'Canto'
    _replace_cell_label(ncer, ncgr, nclr, [9, 10, 11], (0, 0, 55, 15), trans, "Canto", fill=pink_txt, outline=white)
    # #12..#16 'きねんさつえい' -> 'Foto'
    _replace_cell_label(ncer, ncgr, nclr, [12, 13, 14, 15, 16], (0, 0, 71, 15), trans, "Foto", fill=pink_txt, outline=white)
    # #17..#19 'ショップ' -> 'Negozio'
    _replace_cell_label(ncer, ncgr, nclr, [17, 18, 19], (10, 0, 58, 13), trans, "Negozio", fill=pink_txt, outline=white)
    # #20..#22 'ミニゲーム' -> 'Minigiochi'
    _replace_cell_label(ncer, ncgr, nclr, [20, 21, 22], (0, 0, 58, 13), trans, "Minigiochi", fill=pink_txt, outline=white)
    # #23..#25 'つうしん' -> 'Locale' (leave wireless icon on left x=0..15 intact!)
    _replace_cell_label(ncer, ncgr, nclr, [23, 24, 25], (16, 0, 67, 15), trans, "Locale", fill=pink_txt, outline=white)
    # #26..#28 '佐々木さん' -> 'Sasaki'
    _replace_cell_label(ncer, ncgr, nclr, [26, 27, 28], (0, 0, 55, 15), trans, "Sasaki", fill=pink_txt, outline=white)
    return pack_cat(subs)


def _patch_3d_sprite_atlas(
    sub: bytearray,
    edits: list[tuple],
) -> None:
    """Patch labeled regions inside a 3D 4bpp linear sprite atlas (like room.cat sub[0]).
    Each edit: (sprite_idx, (x1,y1,x2,y2), bg_rgba, text, fill_rgba, outline_rgba[, gradient_x])."""
    cnt, = struct.unpack_from("<I", sub, 0)
    hdr_off = 4 + cnt * 12
    fmt = sub[hdr_off]
    assert fmt == 3, f"Expected 4bpp linear atlas, got fmt={fmt}"
    tex_w, tex_h, psz, tsz = struct.unpack_from("<HHII", sub, hdr_off + 4)
    pal_off = hdr_off + 32
    tex_off = pal_off + psz

    # Parse 16-color palettes
    palettes: list[list[tuple[int, int, int, int]]] = []
    n_colors = psz // 2
    for p in range(0, n_colors, 16):
        pal = []
        for c in range(16):
            v, = struct.unpack_from("<H", sub, pal_off + (p + c) * 2)
            r = (v & 0x1F) * 255 // 31
            g = ((v >> 5) & 0x1F) * 255 // 31
            b = ((v >> 10) & 0x1F) * 255 // 31
            pal.append((r, g, b, 0 if c == 0 else 255))
        palettes.append(pal)

    for item in edits:
        sidx, box, bg_col, text, fill_col, out_col = item[:6]
        grad_x = item[6] if len(item) > 6 else None
        sw, sh, u, v, _, pidx, _ = struct.unpack_from("<BBHHHHH", sub, 4 + sidx * 12)
        pal = palettes[pidx & 0xF]
        # Extract current sprite RGBA
        im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        px = im.load()
        for y in range(sh):
            for x in range(sw):
                idx = (v + y) * tex_w + (u + x)
                b = sub[tex_off + (idx >> 1)]
                c = (b & 0xF) if (idx & 1) == 0 else ((b >> 4) & 0xF)
                if c != 0:
                    px[x, y] = pal[c]
        # Clear box (preserving native vertical gradient if grad_x is given) & draw crisp Italian text
        x1, y1, x2, y2 = box
        _clear_box(im, box, bg_col, sample_x=grad_x)
        _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, text, fill=fill_col, outline=out_col)
        # Write back quantized 4bpp pixels
        for y in range(sh):
            for x in range(sw):
                c = _nearest_color(px[x, y], pal)
                idx = (v + y) * tex_w + (u + x)
                off = tex_off + (idx >> 1)
                if (idx & 1) == 0:
                    sub[off] = (sub[off] & 0xF0) | (c & 0xF)
                else:
                    sub[off] = (sub[off] & 0x0F) | ((c & 0xF) << 4)


def patch_room_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_out = (50, 120, 215, 255)
    blue_bg = (95, 175, 255, 255)
    pink_bg = (255, 150, 200, 255)
    pink_txt = (230, 60, 135, 255)

    # 0. sub[0]: Bottom-screen 3D room buttons & Sì/No save dialog buttons!
    _patch_3d_sprite_atlas(
        subs[0],
        [
            # Bottom-bar 32x32 icon buttons (label at bottom y=19..31)
            (8,  (0, 19, 31, 31), trans, "Album",  white, blue_out),
            (9,  (0, 19, 31, 31), trans, "Diario", white, blue_out),
            (10, (0, 19, 31, 31), trans, "Dormi",  white, blue_out),
            (11, (0, 19, 31, 31), trans, "Salva",  white, blue_out),
            (12, (0, 19, 31, 31), trans, "Borsa",  white, blue_out),
            (13, (0, 19, 31, 31), trans, "Canto",  white, blue_out),
            (14, (0, 19, 31, 31), trans, "Esci",   white, blue_out),
            # Dialog pill buttons (56x24): preserve native glossy button gradient from x=9!
            (20, (10, 5, 45, 18), pink_bg, "Sì",     white, pink_txt, 9),
            (21, (10, 5, 45, 18), blue_bg, "No",     white, blue_out, 9),
            (29, (10, 5, 45, 18), pink_bg, "Avanti", white, pink_txt, 9),
            (30, (10, 5, 45, 18), pink_bg, "Addio",  white, pink_txt, 9),
            # Back button (40x16, native gradient from x=2) & Put-away box (40x32, 40x40)
            (26, (3, 2, 36, 13), blue_bg, "Torna",  white, blue_out, 2),
            (27, (4, 19, 35, 30), trans,  "Riponi", pink_txt, white),
            (28, (4, 27, 35, 38), trans,  "Riponi", pink_txt, white),
        ],
    )

    # 1. spr_4: #23 'おんなのこ' -> 'Femmina', #24 'おとこのこ' -> 'Maschio'
    _replace_cell_label(
        subs[4], subs[5], subs[6], [23], (0, 0, 55, 15), trans,
        "Femmina", fill=(235, 80, 145, 255), outline=white,
    )
    _replace_cell_label(
        subs[4], subs[5], subs[6], [24], (0, 0, 55, 15), trans,
        "Maschio", fill=(55, 155, 95, 255), outline=white,
    )

    # 2. spr_12: #35 'もどる' -> 'Indietro', #36/#37 'しまう' -> 'Riponi'
    _replace_cell_label(
        subs[12], subs[13], subs[14], [35], (8, 5, 47, 18), (95, 175, 255, 255),
        "Indietro", fill=white, outline=(50, 120, 210, 255), gradient_x=7,
    )
    _replace_cell_label(
        subs[12], subs[13], subs[14], [36], (4, 19, 35, 30), (95, 175, 255, 255),
        "Riponi", fill=white, outline=(50, 120, 210, 255),
    )
    _replace_cell_label(
        subs[12], subs[13], subs[14], [37], (4, 27, 35, 38), (95, 175, 255, 255),
        "Riponi", fill=white, outline=(50, 120, 210, 255),
    )

    # 3. bg_1 (Top screen Home HUD labels: がつ, しゅう, なかよし, ごきげん, おなか on BOTH cards!)
    # Use _patch_nscr_pattern so pink gingham bar and yellow polka-dot cards stay 100% seamless!
    nscr, ncgr, nclr = subs[1], subs[2], subs[3]
    brown_txt = (195, 85, 55, 255)
    pink_gingham = (200, 192, 215, 207)   # clean 16x16 pink gingham on top bar
    yellow_polka = (16, 296, 31, 311)     # clean 16x16 yellow polka dots inside card
    bg1_edits = [
        ((44, 192, 75, 209), pink_gingham, "Mese",  white, brown_txt, 1),
        ((92, 192, 123, 209), pink_gingham, "Sett.", white, brown_txt, 1),
    ]
    for dx in (0, 120):
        bg1_edits.extend([
            ((16 + dx, 280, 63 + dx, 294), yellow_polka, "Amicizia", brown_txt, white, 1),
            ((16 + dx, 312, 63 + dx, 326), yellow_polka, "Umore",    brown_txt, white, 1),
            ((16 + dx, 344, 63 + dx, 358), yellow_polka, "Fame",     brown_txt, white, 1),
        ])
    _patch_nscr_pattern(nscr, ncgr, nclr, bg1_edits)

    return pack_cat(subs)


def _patch_nscr_dedup(
    nscr: bytearray,
    ncgr: bytearray,
    nclr: bytes,
    edits: list[tuple[tuple[int, int, int, int], tuple[int, int, int, int], str, tuple[int, int, int, int], tuple[int, int, int, int] | None, int]],
) -> None:
    """Safely patch multiple regions of an NSCR+NCGR+NCLR background even when
    regions share tile IDs, by appending deduplicated new 4bpp tiles to NCGR
    and updating the NSCR map entries."""
    im = render_nscr(nscr, ncgr, nclr)
    touched_tiles: set[tuple[int, int]] = set()

    for box, bg_col, text, fill_col, out_col, scale in edits:
        x1, y1, x2, y2 = box
        ImageDraw.Draw(im).rectangle([x1, y1, x2, y2], fill=bg_col)
        _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, text, fill=fill_col, outline=out_col, scale=scale)
        for ty in range(y1 // 8, y2 // 8 + 1):
            for tx in range(x1 // 8, x2 // 8 + 1):
                touched_tiles.add((tx, ty))

    nscr_pos = struct.unpack_from("<H", nscr, 12)[0]
    w_px, h_px = struct.unpack_from("<HH", nscr, nscr_pos + 8)
    map_start = nscr_pos + 20
    cols = w_px // 8

    bpp, t_start, orig_tbytes, orig_ntiles = parse_ncgr(ncgr)
    assert bpp == 4
    palettes = parse_nclr(nclr)
    px = im.load()

    # Find which original tile IDs are still referenced by UNTOUCHED NSCR cells
    rows_total = h_px // 8
    used_by_untouched: set[int] = set()
    for ty in range(rows_total):
        for tx in range(cols):
            if (tx, ty) not in touched_tiles:
                e, = struct.unpack_from("<H", nscr, map_start + (ty * cols + tx) * 2)
                used_by_untouched.add(e & 0x3FF)

    # Keep untouched tiles in-place; reclaim all freed Japanese-text tile IDs!
    tile_list: list[bytes] = [orig_tbytes[i * 32 : (i + 1) * 32] for i in range(orig_ntiles)]
    free_ids: list[int] = [i for i in range(1, orig_ntiles) if i not in used_by_untouched]
    tile_to_id: dict[bytes, int] = {}
    for i in used_by_untouched:
        if i < len(tile_list):
            tile_to_id.setdefault(tile_list[i], i)

    for tx, ty in sorted(touched_tiles):
        entry_off = map_start + (ty * cols + tx) * 2
        entry, = struct.unpack_from("<H", nscr, entry_off)
        pal_idx = (entry >> 12) & 0xF
        pal = palettes[pal_idx] if pal_idx < len(palettes) else palettes[0]
        grid = [[_nearest_color(px[tx * 8 + x, ty * 8 + y], pal) for x in range(8)] for y in range(8)]
        tb = _encode_tile_4bpp(grid)
        if tb in tile_to_id:
            new_tid = tile_to_id[tb]
        elif free_ids:
            new_tid = free_ids.pop(0)
            tile_list[new_tid] = tb
            tile_to_id[tb] = new_tid
        else:
            new_tid = len(tile_list)
            assert new_tid < 1024, f"NCGR tile overflow ({new_tid} >= 1024)"
            tile_list.append(tb)
            tile_to_id[tb] = new_tid
        # Write new NSCR entry (no flip, same palette)
        struct.pack_into("<H", nscr, entry_off, (pal_idx << 12) | new_tid)

    # Write updated tiles back into NCGR (grow only if needed)
    new_tbytes = b"".join(tile_list)
    if len(tile_list) <= orig_ntiles:
        ncgr[t_start : t_start + len(new_tbytes)] = new_tbytes
    else:
        ncgr_pos = struct.unpack_from("<H", ncgr, 12)[0]
        h_tiles, w_tiles = struct.unpack_from("<HH", ncgr, ncgr_pos + 8)
        if w_tiles != 0xFFFF and w_tiles > 0:
            new_h = (len(tile_list) + w_tiles - 1) // w_tiles
            pad_tiles = new_h * w_tiles - len(tile_list)
            if pad_tiles > 0:
                new_tbytes += b"\x00" * (pad_tiles * 32)
            struct.pack_into("<H", ncgr, ncgr_pos + 8, new_h)
        char_size = struct.unpack_from("<I", ncgr, ncgr_pos + 4)[0]
        tail = bytes(ncgr[ncgr_pos + char_size :])
        new_char_size = (t_start - ncgr_pos) + len(new_tbytes)
        new_ncgr = bytearray(ncgr[:t_start]) + new_tbytes + tail
        struct.pack_into("<I", new_ncgr, ncgr_pos + 4, new_char_size)
        struct.pack_into("<I", new_ncgr, ncgr_pos + 24, len(new_tbytes))
        struct.pack_into("<I", new_ncgr, 8, len(new_ncgr))
        ncgr[:] = new_ncgr


def patch_note_cat(raw: bytes) -> bytes:
    """Patch note.cat (Diario): Indietro/Opzioni buttons + all 8 pages of text labels."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_txt = (50, 120, 210, 255)
    orange_bg = (255, 155, 35, 255)
    orange_txt = (210, 95, 20, 255)
    yellow_bg = (255, 195, 40, 255)
    green_txt = (45, 155, 30, 255)
    cream_bg = (255, 250, 232, 255)
    sky_txt = (45, 155, 245, 255)

    # 1. spr_3: #0 'もどる' -> 'Indietro', #37 'せってい' -> 'Opzioni' (pill bbox is 56x24 inside 64x32 OAM)
    _replace_cell_label(
        subs[3], subs[4], subs[5], [0], (8, 5, 47, 18), (95, 175, 255, 255),
        "Indietro", fill=white, outline=blue_txt, gradient_x=7,
    )
    _replace_cell_label(
        subs[3], subs[4], subs[5], [37], (8, 5, 47, 18), orange_bg,
        "Opzioni", fill=white, outline=orange_txt, gradient_x=7,
    )

    # 2. bg_0 (8 stacked 256x192 pages)
    edits = [
        # Page 0 & 1 header: 'まめゴマノート' -> 'DIARIO MAMEGOMA'
        ((56, 4, 204, 30), cream_bg, "DIARIO MAMEGOMA", sky_txt, white, 1),
        ((56, 192 + 4, 204, 192 + 30), cream_bg, "DIARIO MAMEGOMA", sky_txt, white, 1),
        # Page 2 (y=384): Profilo
        ((20, 384 + 34, 123, 384 + 47), orange_bg, "PROFILO", white, None, 1),
        ((12, 384 + 54, 66, 384 + 67), trans, "Nome:", green_txt, white, 1),
        ((12, 384 + 72, 66, 384 + 85), trans, "Tipo:", green_txt, white, 1),
        ((12, 384 + 90, 66, 384 + 103), trans, "Sesso:", green_txt, white, 1),
        ((12, 384 + 108, 68, 384 + 121), trans, "Carattere:", green_txt, white, 1),
        ((12, 384 + 144, 66, 384 + 157), trans, "Padrone:", green_txt, white, 1),
        ((84, 384 + 166, 171, 384 + 181), yellow_bg, "Pag. 1 / 6", white, orange_txt, 1),
        # Page 3 (y=576): Livello Goma
        ((20, 576 + 34, 123, 576 + 47), orange_bg, "LIVELLO GOMA", white, None, 1),
        ((12, 576 + 54, 84, 576 + 67), trans, "Intelligenza", green_txt, white, 1),
        ((12, 576 + 90, 84, 576 + 103), trans, "Forza", green_txt, white, 1),
        ((12, 576 + 126, 84, 576 + 139), trans, "Dolcezza", green_txt, white, 1),
        ((84, 576 + 166, 171, 576 + 181), yellow_bg, "Pag. 2 / 6", white, orange_txt, 1),
        # Page 4 (y=768): Cibi preferiti / sgraditi
        ((20, 768 + 34, 123, 768 + 47), orange_bg, "CIBI PREFERITI", white, None, 1),
        ((20, 768 + 98, 123, 768 + 111), orange_bg, "CIBI SGRADITI", white, None, 1),
        ((84, 768 + 166, 171, 768 + 181), yellow_bg, "Pag. 3 / 6", white, orange_txt, 1),
        # Page 5 (y=960): Canzoni imparate 1
        ((20, 960 + 34, 147, 960 + 47), orange_bg, "CANZONI IMPARATE 1", white, None, 1),
        ((84, 960 + 166, 171, 960 + 181), yellow_bg, "Pag. 4 / 6", white, orange_txt, 1),
        # Page 6 (y=1152): Canzoni imparate 2
        ((20, 1152 + 34, 147, 1152 + 47), orange_bg, "CANZONI IMPARATE 2", white, None, 1),
        ((84, 1152 + 166, 171, 1152 + 181), yellow_bg, "Pag. 5 / 6", white, orange_txt, 1),
        # Page 7 (y=1344): Canzoni imparate 3
        ((20, 1344 + 34, 147, 1344 + 47), orange_bg, "CANZONI IMPARATE 3", white, None, 1),
        ((84, 1344 + 166, 171, 1344 + 181), yellow_bg, "Pag. 6 / 6", white, orange_txt, 1),
    ]
    _patch_nscr_dedup(subs[0], subs[1], subs[2], edits)
    return pack_cat(subs)


def _patch_nscr_pattern(
    nscr: bytearray,
    ncgr: bytearray,
    nclr: bytes,
    edits: list[tuple[tuple[int, int, int, int], tuple[int, int, int, int], str, tuple[int, int, int, int], tuple[int, int, int, int] | None, int]],
) -> None:
    """Like _patch_nscr_dedup, but instead of a solid bg_color, fills each box by
    tiling pixels from a clean source patch `src_box = (sx1, sy1, sx2, sy2)` in the
    original image so patterned backgrounds (gingham, polka dots) stay 100% seamless!"""
    im = render_nscr(nscr, ncgr, nclr)
    orig_im = im.copy()
    opx = orig_im.load()
    px = im.load()
    touched_tiles: set[tuple[int, int]] = set()

    for box, src_box, text, fill_col, out_col, scale in edits:
        x1, y1, x2, y2 = box
        sx1, sy1, sx2, sy2 = src_box
        sw = sx2 - sx1 + 1
        sh = sy2 - sy1 + 1
        for y in range(y1, y2 + 1):
            sy = sy1 + ((y - sy1) % sh)
            for x in range(x1, x2 + 1):
                sx = sx1 + ((x - sx1) % sw)
                px[x, y] = opx[sx, sy]
        _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, text, fill=fill_col, outline=out_col, scale=scale)
        for ty in range(y1 // 8, y2 // 8 + 1):
            for tx in range(x1 // 8, x2 // 8 + 1):
                touched_tiles.add((tx, ty))

    nscr_pos = struct.unpack_from("<H", nscr, 12)[0]
    w_px, h_px = struct.unpack_from("<HH", nscr, nscr_pos + 8)
    map_start = nscr_pos + 20
    cols = w_px // 8
    rows_total = h_px // 8

    bpp, t_start, orig_tbytes, orig_ntiles = parse_ncgr(ncgr)
    assert bpp == 4
    palettes = parse_nclr(nclr)

    used_by_untouched: set[int] = set()
    for ty in range(rows_total):
        for tx in range(cols):
            if (tx, ty) not in touched_tiles:
                e, = struct.unpack_from("<H", nscr, map_start + (ty * cols + tx) * 2)
                used_by_untouched.add(e & 0x3FF)

    tile_list: list[bytes] = [orig_tbytes[i * 32 : (i + 1) * 32] for i in range(orig_ntiles)]
    free_ids: list[int] = [i for i in range(1, orig_ntiles) if i not in used_by_untouched]
    tile_to_id: dict[bytes, int] = {}
    for i in used_by_untouched:
        if i < len(tile_list):
            tile_to_id.setdefault(tile_list[i], i)

    for tx, ty in sorted(touched_tiles):
        entry_off = map_start + (ty * cols + tx) * 2
        entry, = struct.unpack_from("<H", nscr, entry_off)
        pal_idx = (entry >> 12) & 0xF
        pal = palettes[pal_idx] if pal_idx < len(palettes) else palettes[0]
        grid = [[_nearest_color(px[tx * 8 + x, ty * 8 + y], pal) for x in range(8)] for y in range(8)]
        tb = _encode_tile_4bpp(grid)
        if tb in tile_to_id:
            new_tid = tile_to_id[tb]
        elif free_ids:
            new_tid = free_ids.pop(0)
            tile_list[new_tid] = tb
            tile_to_id[tb] = new_tid
        else:
            new_tid = len(tile_list)
            assert new_tid < 1024, f"NCGR tile overflow ({new_tid} >= 1024)"
            tile_list.append(tb)
            tile_to_id[tb] = new_tid
        struct.pack_into("<H", nscr, entry_off, (pal_idx << 12) | new_tid)

    new_tbytes = b"".join(tile_list)
    if len(tile_list) <= orig_ntiles:
        ncgr[t_start : t_start + len(new_tbytes)] = new_tbytes
    else:
        ncgr_pos = struct.unpack_from("<H", ncgr, 12)[0]
        h_tiles, w_tiles = struct.unpack_from("<HH", ncgr, ncgr_pos + 8)
        if w_tiles != 0xFFFF and w_tiles > 0:
            new_h = (len(tile_list) + w_tiles - 1) // w_tiles
            pad_tiles = new_h * w_tiles - len(tile_list)
            if pad_tiles > 0:
                new_tbytes += b"\x00" * (pad_tiles * 32)
            struct.pack_into("<H", ncgr, ncgr_pos + 8, new_h)
        char_size = struct.unpack_from("<I", ncgr, ncgr_pos + 4)[0]
        tail = bytes(ncgr[ncgr_pos + char_size :])
        new_char_size = (t_start - ncgr_pos) + len(new_tbytes)
        new_ncgr = bytearray(ncgr[:t_start]) + new_tbytes + tail
        struct.pack_into("<I", new_ncgr, ncgr_pos + 4, new_char_size)
        struct.pack_into("<I", new_ncgr, ncgr_pos + 24, len(new_tbytes))
        struct.pack_into("<I", new_ncgr, 8, len(new_ncgr))
        ncgr[:] = new_ncgr


def patch_option_cat(raw: bytes) -> bytes:
    """Patch option.cat (Opzioni): seamless gingham/polka-dot headers & native glossy buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 65, 145, 255)
    brown_txt = (180, 95, 45, 255)
    sky_out = (50, 165, 240, 255)

    # 1. bg_0 (256x768): gingham-patterned panels ('まわりのおと', 'おんがく', 'こうか音', 'オートセーブ')
    # Clean 16x16 gingham sample from (160, 280, 175, 295)
    gingham = (160, 280, 175, 295)
    _patch_nscr_pattern(
        subs[0], subs[1], subs[2],
        [
            ((72, 238, 184, 274), gingham, "Rumore esterno", white, sky_out, 1),
            ((16, 404, 116, 434), gingham, "Musica",         white, sky_out, 1),
            ((16, 452, 116, 482), gingham, "Effetti",        white, sky_out, 1),
            ((16, 500, 116, 530), gingham, "Salvat. auto",   white, sky_out, 1),
        ],
    )

    # 2. bg_3 (256x384): polka-dot headers ('せってい', 'マイクのせってい' at y=16..47)
    polka = (80, 0, 111, 15)
    _patch_nscr_pattern(
        subs[3], subs[4], subs[5],
        [
            ((76, 16, 180, 47),             polka, "OPZIONI",   white, sky_out, 2),
            ((54, 192 + 16, 202, 192 + 47), polka, "MICROFONO", white, sky_out, 2),
        ],
    )

    # 3. spr_6: ALL glossy pill buttons using native row gradient (zero flat overlay!)
    ncer, ncgr, nclr = subs[6], subs[7], subs[8]
    _replace_cell_label(ncer, ncgr, nclr, [0],  (7, 5, 56, 18),  white, "Annulla",       white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1],  (7, 5, 48, 18),  white, "Indietro",      white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [2],  (7, 6, 40, 19),  white, "Sì",            white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [3],  (7, 6, 40, 20),  white, "Sì",            white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [4],  (7, 6, 40, 19),  white, "No",            white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [5],  (7, 6, 40, 20),  white, "No",            white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [6],  (8, 5, 103, 18), white, "Mic: Silenzio", white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [7],  (8, 5, 103, 18), white, "Mic: Normale",  white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [8],  (8, 5, 103, 18), white, "Mic: Vivace",   white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [9],  (8, 5, 103, 18), white, "Mic: Rumore",   white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [12], (8, 9, 71, 22),  white, "Silenzio",      white, blue_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [13], (8, 9, 71, 22),  white, "Silenzio",      white, orange_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [14], (8, 9, 71, 22),  white, "Normale",       white, blue_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [15], (8, 9, 71, 22),  white, "Normale",       white, orange_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [16], (8, 9, 71, 22),  white, "Vivace",        white, blue_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [17], (8, 9, 71, 22),  white, "Vivace",        white, orange_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [18], (8, 9, 71, 22),  white, "Rumore",        white, blue_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [19], (8, 9, 71, 22),  white, "Rumore",        white, orange_txt, gradient_x=7)

    return pack_cat(subs)


def patch_album_cat(raw: bytes) -> bytes:
    """Patch album.cat (Album): seamless backgrounds + native glossy buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    red_txt = (210, 55, 55, 255)
    pink_txt = (230, 60, 145, 255)
    grey_txt = (120, 150, 170, 255)
    orange_txt = (230, 115, 20, 255)
    sky_txt = (50, 155, 240, 255)
    yellow_txt = (255, 235, 40, 255)

    # 1. spr_9: ALL glossy pill buttons with native row gradient
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [0],      (7, 5, 48, 18), white, "Indietro",   white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1],      (7, 5, 48, 18), white, "Elimina",    white, red_txt,  gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [2, 3],   (8, 6, 89, 19), white, "Invia foto", white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [4],      (8, 6, 89, 19), white, "Invia foto", white, grey_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [21],     (8, 6, 50, 19), white, "Sì",         white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [22],     (8, 6, 50, 19), white, "No",         white, blue_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [23],     (7, 5, 48, 18), white, "Elimina",    white, grey_txt, gradient_x=6)

    # 2. bg_0 (256x768): clouds + photo contest banner
    white_cloud = (20, 286, 35, 297)  # clean pure white inside cloud
    pink_banner = (242, 578, 249, 585)  # clean pure light-pink on contest banner
    blue_frame  = (66, 652, 71, 657)  # clean pure sky-blue inside theme frame
    _patch_nscr_pattern(
        subs[0], subs[1], subs[2],
        [
            ((54, 276, 202, 304), white_cloud, "Attendi un attimo!",   sky_txt,    orange_txt, 1),
            ((54, 468, 212, 496), white_cloud, "Nessuna foto!",        sky_txt,    orange_txt, 1),
            ((16, 578, 240, 595), pink_banner, "AVVISO ISOLA MAMEGOMA", pink_txt,  white,      1),
            ((34, 596, 222, 622), pink_banner, "CONCORSO FOTO",        yellow_txt, pink_txt,   2),
            ((68, 636, 188, 654), blue_frame,  "TEMA DEL MESE",        pink_txt,   white,      1),
        ],
    )

    # 3. bg_3 (256x896): 'アルバム' header, '/ 7ページ' bar, '写真をとりました！' sunburst
    orange_polka = (8, 0, 23, 15)     # clean orange polka dots at top-left
    orange_bar   = (70, 31, 85, 42)   # clean solid orange inside page bar
    yellow_sun   = (124, 330, 131, 337) # clean bright yellow inside sunburst center
    _patch_nscr_pattern(
        subs[3], subs[4], subs[5],
        [
            ((76, 2, 180, 25),    orange_polka, "ALBUM",          white,   sky_txt,    2),
            ((114, 33, 174, 45),  orange_bar,   "/ 7 Pag.",       white,   orange_txt, 1),
            ((48, 342, 208, 368), yellow_sun,   "Foto scattata!", sky_txt, orange_txt, 1),
        ],
    )

    return pack_cat(subs)


def _patch_music_spr3(subs: list[bytearray]) -> None:
    """Patch the shared music section titles sprite sheet (spr_3 in songmenu/compose/songname/singing)."""
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_txt = (45, 130, 225, 255)
    n3, g3, p3 = subs[3], subs[4], subs[5]
    _replace_cell_label(n3, g3, p3, [0], (0, 0, 87, 23),  trans, "SUONA",      blue_txt, white, scale=2)
    _replace_cell_label(n3, g3, p3, [1], (0, 0, 87, 23),  trans, "REGISTRA",   blue_txt, white, scale=1)
    _replace_cell_label(n3, g3, p3, [2], (0, 0, 87, 23),  trans, "VERIFICA",   blue_txt, white, scale=1)
    _replace_cell_label(n3, g3, p3, [3], (0, 0, 87, 23),  trans, "ASCOLTA",    blue_txt, white, scale=1)
    _replace_cell_label(n3, g3, p3, [4], (0, 0, 119, 23), trans, "NOME BRANO", blue_txt, white, scale=1)
    _replace_cell_label(n3, g3, p3, [5], (0, 0, 63, 23),  trans, "CANTO",      blue_txt, white, scale=2)
    _replace_cell_label(n3, g3, p3, [6], (0, 0, 87, 23),  trans, "INSEGNA",    blue_txt, white, scale=1)
    _replace_cell_label(n3, g3, p3, [7], (0, 0, 111, 23), trans, "CANTA",      blue_txt, white, scale=2)


def patch_songmenu_cat(raw: bytes) -> bytes:
    """Patch songmenu.cat (Canto): transparent titles + native glossy buttons & tabs."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)
    green_txt = (40, 160, 60, 255)
    grey_txt = (175, 155, 135, 255)

    _patch_music_spr3(subs)

    # 2. spr_9: ALL glossy pill buttons & tabs with native row gradient
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [0],    (7, 5, 48, 18),  white, "Indietro",   white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1, 2], (38, 10, 95, 24), white, "Crea brano", white, pink_txt,   gradient_x=37)
    _replace_cell_label(ncer, ncgr, nclr, [3],    (8, 16, 63, 29), white, "Ricevuti",   pink_txt,  white,  gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [4],    (8, 8, 63, 22),  white, "Ricevuti",   pink_txt,  white,  gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [5],    (8, 16, 63, 29), white, "Creati",     green_txt, white,  gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [6],    (8, 8, 63, 22),  white, "Creati",     green_txt, white,  gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [10],   (7, 5, 48, 18),  white, "Canta",      white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [11],   (7, 5, 48, 18),  white, "Ascolta",    white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [12],   (7, 5, 48, 18),  white, "Esci",       white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [13],   (7, 5, 48, 18),  white, "Elimina",    white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [15],   (7, 5, 48, 18),  white, "Sì",         white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [16],   (7, 5, 48, 18),  white, "No",         white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [17],   (7, 4, 48, 17),  white, "Canta",      white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [18],   (7, 4, 48, 17),  white, "Ascolta",    white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [19],   (7, 5, 48, 18),  white, "Duetto",     white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [20],   (7, 4, 48, 17),  white, "Duetto",     white, grey_txt,   gradient_x=6)

    return pack_cat(subs)


def patch_item_cat(raw: bytes) -> bytes:
    """Patch item.cat (Borsa): seamless category headers, custom color screen, and all buttons/tabs."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)
    green_txt = (40, 160, 60, 255)
    grey_txt = (135, 155, 175, 255)
    sky_txt = (50, 155, 240, 255)

    # 1. bg_3 (256x768): 4 category headers on periwinkle polka dots (keep flowers untouched!)
    peri_polka = (8, 0, 23, 15)
    _patch_nscr_pattern(
        subs[3], subs[4], subs[5],
        [
            ((74, 4, 182, 32),             peri_polka, "CIBO",      orange_txt, white, 2),
            ((86, 192 + 4, 170, 192 + 32), peri_polka, "OGGETTI",   pink_txt,   white, 2),
            ((58, 384 + 4, 198, 384 + 32), peri_polka, "ACCESSORI", orange_txt, white, 2),
            ((86, 576 + 4, 170, 576 + 32), peri_polka, "STANZA",    orange_txt, white, 2),
        ],
    )

    # 2. bg_6 (256x192): Custom Color header & bottom ribbon
    yel_gingham = (0, 0, 15, 15)
    blue_ribbon = (200, 168, 215, 183)  # clean periwinkle polka dots on right side of bottom bar
    _patch_nscr_pattern(
        subs[6], subs[7], subs[8],
        [
            ((64, 4, 192, 30),   yel_gingham, "COLORE CUSTOM",         pink_txt, white, 1),
            ((8, 168, 184, 190), blue_ribbon, "Scegli il tuo colore!", pink_txt, white, 1),
        ],
    )

    # 3. spr_15: #0 'もどる' -> 'Indietro'
    _replace_cell_label(subs[15], subs[16], subs[17], [0], (7, 5, 48, 18), white, "Indietro", white, blue_txt, gradient_x=6)

    # 4. spr_12: ALL buttons & sub-tabs with native gradients!
    ncer, ncgr, nclr = subs[12], subs[13], subs[14]
    # Main action pills (56x24 / 56x22)
    _replace_cell_label(ncer, ncgr, nclr, [0], (7, 5, 48, 18), white, "Indietro", white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1], (7, 5, 48, 18), white, "Compra",   white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [2], (7, 4, 48, 17), white, "Compra",   white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [3], (7, 5, 48, 18), white, "Metti",    white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [4], (7, 4, 48, 17), white, "Metti",    white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [5], (7, 5, 48, 18), white, "Indossa",  white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [6], (7, 4, 48, 17), white, "Indossa",  white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [7], (7, 5, 48, 18), white, "Togli",    white, orange_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [8], (7, 4, 48, 17), white, "Togli",    white, grey_txt,   gradient_x=6)
    # Custom color mini buttons (#9 active, #10 disabled: 48x13)
    _replace_cell_label(ncer, ncgr, nclr, [9],  (4, 2, 43, 11), white, "Colore", white, orange_txt, gradient_x=3)
    _replace_cell_label(ncer, ncgr, nclr, [10], (4, 2, 43, 11), white, "Colore", white, grey_txt,   gradient_x=3)
    # Main category tab text overlays (transparent! shared with #11/#14/#17/#20!)
    _replace_cell_label(ncer, ncgr, nclr, [13], (0, 1, 46, 15), trans, "Cibo",    white, blue_txt)
    _replace_cell_label(ncer, ncgr, nclr, [16], (0, 1, 39, 15), trans, "Oggetti", white, pink_txt)
    _replace_cell_label(ncer, ncgr, nclr, [19], (5, 1, 51, 15), trans, "Access.", white, orange_txt)
    _replace_cell_label(ncer, ncgr, nclr, [22], (3, 1, 43, 15), trans, "Stanza",  white, green_txt)
    # Small 42x20 sub-tab pills (#26..#57) with native row gradient (gradient_x=4)
    sub_tabs = [
        ([26, 27], "Cibo",   blue_txt),   ([28], "Cibo",   grey_txt),
        ([29, 30], "Cucc.",  blue_txt),   ([31], "Cucc.",  grey_txt),
        ([32, 33], "1 pz",   blue_txt),   ([34], "1 pz",   grey_txt),
        ([35, 36], "5 pz",   blue_txt),   ([37], "5 pz",   grey_txt),
        ([38, 39], "10 pz",  blue_txt),   ([40], "10 pz",  grey_txt),
        ([41],     "Ogg.",   pink_txt),
        ([42, 43], "Corpo",  orange_txt), ([44], "Corpo",  grey_txt),
        ([45, 46], "Testa",  orange_txt), ([47], "Testa",  grey_txt),
        ([48, 49], "Viso",   orange_txt), ([50], "Viso",   grey_txt),
        ([51, 52], "Cucc.",  orange_txt), ([53], "Cucc.",  grey_txt),
        ([54, 55], "Tavolo", green_txt),
        ([56, 57], "Parete", green_txt),
    ]
    for idxs, label, col in sub_tabs:
        _replace_cell_label(ncer, ncgr, nclr, idxs, (5, 4, 36, 15), white, label, white, col, gradient_x=4)

    # Start buttons (#70..#73: 'はじめる' -> 'Inizia!')
    _replace_cell_label(ncer, ncgr, nclr, [70, 71], (28, 9, 76, 23), white, "Inizia!", white, pink_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [72, 73], (12, 9, 76, 23), white, "Inizia!", white, pink_txt, gradient_x=11)

    return pack_cat(subs)


def patch_compose_cat(raw: bytes) -> bytes:
    """Patch compose.cat (Crea brano): titles, piano panel, piano keys (Do..Si), and all glossy buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_txt = (45, 130, 225, 255)
    sky_txt = (50, 165, 240, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)

    # 1. Shared music titles (spr_3)
    _patch_music_spr3(subs)

    # 2. bg_6 (256x576): recording/playback timer labels & speed bar
    blue_bar = (0, 192 + 24, 3, 192 + 27)       # clean solid medium sky-blue
    white_box = (14, 192 + 34, 19, 192 + 39)    # clean solid pure white inside speed box
    _patch_nscr_pattern(
        subs[6], subs[7], subs[8],
        [
            ((6, 192 + 2, 84, 192 + 14),    blue_bar,  "Tempo reg.", white,   None, 1),
            ((6, 192 + 16, 38, 192 + 28),   blue_bar,  "Rest.",      white,   None, 1),
            ((54, 192 + 16, 84, 192 + 28),  blue_bar,  "sec",        white,   None, 1),
            ((36, 192 + 31, 118, 192 + 43), white_box, "Velocità",   sky_txt, None, 1),
            ((8, 192 + 48, 35, 192 + 60),   white_box, "Lento",      sky_txt, None, 1),
            ((122, 192 + 48, 148, 192 + 60), white_box, "Vel.",      sky_txt, None, 1),
            ((6, 384 + 2, 84, 384 + 14),    blue_bar,  "Durata",     white,   None, 1),
            ((54, 384 + 16, 84, 384 + 28),  blue_bar,  "sec",        white,   None, 1),
        ],
    )

    # 3. spr_9: glossy pill buttons, piano keys (Do..Si + sharps), and recording/playback banners
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [1],      (8, 6, 50, 19),   white, "Sì",          white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [2],      (8, 6, 50, 19),   white, "No",          white, blue_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [3],      (4, 2, 35, 13),   white, "Torna",       white, blue_txt,   gradient_x=3)
    _replace_cell_label(ncer, ncgr, nclr, [4],      (8, 6, 79, 19),   white, "Salva brano", white, orange_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [5],      (8, 6, 79, 19),   white, "Ascolta",     white, orange_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [6],      (8, 6, 79, 19),   white, "Cancella",    white, pink_txt,   gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [57, 58], (10, 10, 68, 25), white, "Registra",    white, pink_txt,   gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [59],     (10, 10, 68, 25), white, "Stop",        white, pink_txt,   gradient_x=9)

    # Sharp piano keys (#7..#16, 24x26/28)
    sharps = [
        ([7, 8],   "Do#"), ([9, 10],  "Re#"), ([11, 12], "Fa#"),
        ([13, 14], "Sol#"), ([15, 16], "La#"),
    ]
    for idxs, lbl in sharps:
        _replace_cell_label(ncer, ncgr, nclr, [idxs[0]], (3, 7, 20, 20), white, lbl, white, None, gradient_x=2)
        _replace_cell_label(ncer, ncgr, nclr, [idxs[1]], (3, 9, 20, 22), white, lbl, white, None, gradient_x=2)

    # White piano keys (#17..#32): unpressed has sky-blue text on white; pressed has white text on sky-blue!
    notes = [
        ([17, 18], "Do"), ([19, 20], "Re"), ([21, 22], "Mi"), ([23, 24], "Fa"),
        ([25, 26], "Sol"), ([27, 28], "La"), ([29, 30], "Si"), ([31, 32], "Do"),
    ]
    for idxs, lbl in notes:
        _replace_cell_label(ncer, ncgr, nclr, [idxs[0]], (5, 34, 22, 46), white, lbl, sky_txt, None, gradient_x=4)
        _replace_cell_label(ncer, ncgr, nclr, [idxs[1]], (5, 36, 22, 48), white, lbl, white,   None, gradient_x=4)

    # Animated banners (#60..#67 Recording & #68..#75 Playing share right-half 'ちゅう' tiles -> use same suffix 'in corso')
    rainbow = [blue_txt, pink_txt, orange_txt, (40, 175, 65, 255)]
    _replace_cell_label(ncer, ncgr, nclr, [60], (6, 7, 87, 24), trans, "Reg.  corso!", blue_txt, white, rainbow=rainbow)
    _replace_cell_label(ncer, ncgr, nclr, [68], (6, 7, 87, 24), trans, "Play  corso!", blue_txt, white, rainbow=rainbow)

    return pack_cat(subs)


def patch_songname_cat(raw: bytes) -> bytes:
    """Patch songname.cat (Nome brano): titles + native glossy buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    grey_txt = (130, 175, 215, 255)

    _patch_music_spr3(subs)

    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [0],    (7, 5, 48, 18),  white, "Indietro", white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1, 2], (12, 10, 72, 26), white, "Conferma", white, pink_txt, gradient_x=11)
    # #3 active & #4 disabled backspace (keep blue left-arrow at x=4..22 intact; sample clean interior from x=23!)
    _replace_cell_label(ncer, ncgr, nclr, [3],    (24, 5, 51, 24), white, "Canc",     blue_txt, white, gradient_x=23)
    _replace_cell_label(ncer, ncgr, nclr, [4],    (24, 5, 49, 23), white, "Canc",     grey_txt, white, gradient_x=23)
    _replace_cell_label(ncer, ncgr, nclr, [10],   (7, 5, 48, 18),  white, "Sì",       white, pink_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [11],   (7, 5, 48, 18),  white, "No",       white, blue_txt, gradient_x=6)

    return pack_cat(subs)


def patch_singing_cat(raw: bytes) -> bytes:
    """Patch singing.cat: shared music section titles."""
    subs = unpack_cat(raw)
    _patch_music_spr3(subs)
    return pack_cat(subs)


GFX_PATCHERS = {
    "title.cat": patch_title_cat,
    "load.cat": patch_load_cat,
    "misland.cat": patch_misland_cat,
    "room.cat": patch_room_cat,
    "note.cat": patch_note_cat,
    "option.cat": patch_option_cat,
    "album.cat": patch_album_cat,
    "songmenu.cat": patch_songmenu_cat,
    "item.cat": patch_item_cat,
    "compose.cat": patch_compose_cat,
    "songname.cat": patch_songname_cat,
    "singing.cat": patch_singing_cat,
}
