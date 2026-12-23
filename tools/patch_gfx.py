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


def _patch_songmenu_spr(ncer: bytes, ncgr: bytearray, nclr: bytes) -> None:
    """Shared glossy button & tab patcher for songmenu.cat (spr_9) and chorus_song.cat (spr_6)."""
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)
    green_txt = (40, 160, 60, 255)
    grey_txt = (175, 155, 135, 255)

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


def patch_songmenu_cat(raw: bytes) -> bytes:
    """Patch songmenu.cat (Canto): transparent titles + native glossy buttons & tabs."""
    subs = unpack_cat(raw)
    _patch_music_spr3(subs)
    _patch_songmenu_spr(subs[9], subs[10], subs[11])
    return pack_cat(subs)


def _patch_item_shop_spr(ncer: bytes, ncgr: bytearray, nclr: bytes, has_start_btns: bool = True) -> None:
    """Shared glossy button & sub-tab patcher for item.cat (spr_12) and shop.cat (spr_9)."""
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)
    green_txt = (40, 160, 60, 255)
    grey_txt = (135, 155, 175, 255)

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

    if has_start_btns:
        # Start buttons (#70..#73: 'はじめる' -> 'Inizia!')
        _replace_cell_label(ncer, ncgr, nclr, [70, 71], (28, 9, 76, 23), white, "Inizia!", white, pink_txt, gradient_x=27)
        _replace_cell_label(ncer, ncgr, nclr, [72, 73], (12, 9, 76, 23), white, "Inizia!", white, pink_txt, gradient_x=11)


def patch_item_cat(raw: bytes) -> bytes:
    """Patch item.cat (Borsa): seamless category headers, custom color screen, and all buttons/tabs."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)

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
    _patch_item_shop_spr(subs[12], subs[13], subs[14], has_start_btns=True)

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


def _commit_nscr_canvas(
    nscr: bytearray,
    ncgr: bytearray,
    nclr: bytes,
    im: Image.Image,
    dirty_boxes: list[tuple[int, int, int, int]],
    pal_override: dict[tuple[int, int], int] | None = None,
) -> None:
    """Commit custom pixel edits on an already-rendered NSCR image back into
    NSCR+NCGR with tile reclamation and deduplication (prevents 1024-tile overflow)."""
    pos = struct.unpack_from("<H", nscr, 12)[0]
    w_px, h_px = struct.unpack_from("<HH", nscr, pos + 8)
    map_start = pos + 20
    cols = w_px // 8
    rows = h_px // 8
    _, t_start, _, n_tiles = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)
    px = im.load()

    dirty_tiles: set[tuple[int, int]] = set()
    for (x1, y1, x2, y2) in dirty_boxes:
        for ty in range(y1 // 8, y2 // 8 + 1):
            for tx in range(x1 // 8, x2 // 8 + 1):
                if 0 <= tx < cols and 0 <= ty < rows:
                    dirty_tiles.add((tx, ty))

    # Count references outside dirty_tiles to reclaim freed tiles safely
    ref_counts = [0] * n_tiles
    for ty in range(rows):
        for tx in range(cols):
            if (tx, ty) not in dirty_tiles:
                entry, = struct.unpack_from("<H", nscr, map_start + (ty * cols + tx) * 2)
                tid = entry & 0x3FF
                if tid < n_tiles:
                    ref_counts[tid] += 1

    free_tids = [t for t in range(1, n_tiles) if ref_counts[t] == 0]
    tile_cache: dict[bytes, int] = {}
    for t in range(n_tiles):
        if ref_counts[t] > 0:
            tb = bytes(ncgr[t_start + t * 32 : t_start + (t + 1) * 32])
            tile_cache.setdefault(tb, t)

    extra_tiles = bytearray()
    next_tid = n_tiles

    for (tx, ty) in sorted(dirty_tiles):
        entry, = struct.unpack_from("<H", nscr, map_start + (ty * cols + tx) * 2)
        pal_idx = pal_override[(tx, ty)] if (pal_override and (tx, ty) in pal_override) else ((entry >> 12) & 0xF)
        pal = palettes[pal_idx] if pal_idx < len(palettes) else palettes[0]
        grid = [[_nearest_color(px[tx * 8 + x, ty * 8 + y], pal) for x in range(8)] for y in range(8)]
        tb = _encode_tile_4bpp(grid)
        if tb in tile_cache:
            tid = tile_cache[tb]
        elif free_tids:
            tid = free_tids.pop(0)
            ncgr[t_start + tid * 32 : t_start + (tid + 1) * 32] = tb
            tile_cache[tb] = tid
        else:
            assert next_tid < 1024, "NCGR tile overflow (>1024 tiles)"
            tid = next_tid
            next_tid += 1
            extra_tiles.extend(tb)
            tile_cache[tb] = tid
        struct.pack_into("<H", nscr, map_start + (ty * cols + tx) * 2, (pal_idx << 12) | tid)

    if extra_tiles:
        ncgr.extend(extra_tiles)
        # Update NCGR & RAHC sizes
        total_sz = len(ncgr)
        struct.pack_into("<I", ncgr, 8, total_sz)
        gpos = struct.unpack_from("<H", ncgr, 12)[0]
        rahc_sz, = struct.unpack_from("<I", ncgr, gpos + 4)
        t_len, = struct.unpack_from("<I", ncgr, gpos + 24)
        struct.pack_into("<I", ncgr, gpos + 4, rahc_sz + len(extra_tiles))
        struct.pack_into("<I", ncgr, gpos + 24, t_len + len(extra_tiles))


def patch_shop_cat(raw: bytes) -> bytes:
    """Patch shop.cat (Negozio Mamegoma): 'Ne hai: ... pz' + all shared glossy buttons/tabs."""
    subs = unpack_cat(raw)
    trans = (0, 0, 0, 0)
    white = (255, 255, 255, 255)
    pink_txt = (245, 70, 155, 255)

    # 1. spr_6 #1 (112x16): 'もっているかず   こ' -> 'Ne hai:        pz' (leave center gap for number!)
    ncer, ncgr, nclr = subs[6], subs[7], subs[8]
    _, cells = parse_ncer(ncer)
    _, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)
    res = render_ncer_cell(cells[1], tile_bytes, palettes)
    if res is not None:
        im, _, _ = res
        _clear_box(im, (0, 0, 111, 15), trans)
        _draw_pixel_text(im, 30, 8, "Ne hai:", fill=pink_txt, outline=white)
        _draw_pixel_text(im, 103, 8, "pz", fill=pink_txt, outline=white)
        patch_ncer_cell_into_ncgr(ncer, ncgr, nclr, 1, im)

    # 2. spr_9: identical layout to item.cat spr_12 (#0..#69)
    _patch_item_shop_spr(subs[9], subs[10], subs[11], has_start_btns=False)
    return pack_cat(subs)


def patch_sasaki_cat(raw: bytes) -> bytes:
    """Patch sasaki.cat (Casa di Sasaki): top banner + glossy buttons (Indietro, Incontro, Sì, No)."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    brown_txt = (115, 70, 55, 255)

    # 1. bg_6 (256x1024): top banner 'しりたい ことを タッチしてね' -> 'Tocca ciò che vuoi sapere!'
    # Sample clean green gingham from y=0..7 (x=64..127 is pure grass!) and cream below y=17
    bg6 = render_nscr(subs[6], subs[7], subs[8])
    px = bg6.load()
    cream = px[128, 40]
    for y in range(4, 31):
        for x in range(36, 218):
            if y < 16:
                px[x, y] = px[64 + (x % 8), y % 8]
            else:
                px[x, y] = cream
    _draw_pixel_text(bg6, 126, 12, "Tocca ciò che vuoi sapere!", fill=brown_txt, outline=white)
    # Use pal 3 (grass+brown+white) on ty=0..1 and pal 7 (pure cream) on ty=2..3 so zero pink/grey tint appears!
    pal_ov = {}
    for tx in range(36 // 8, 218 // 8 + 1):
        pal_ov[(tx, 0)] = 3
        pal_ov[(tx, 1)] = 3
        pal_ov[(tx, 2)] = 7
        pal_ov[(tx, 3)] = 7
    _commit_nscr_canvas(subs[6], subs[7], subs[8], bg6, [(36, 4, 218, 31)], pal_override=pal_ov)

    # 2. spr_9: glossy pill buttons (#4/#5 have Mamegoma on the RIGHT, text on the LEFT!)
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [0],    (7, 5, 48, 18),   white, "Indietro", white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [4, 5], (10, 12, 68, 28), white, "Incontro", white, pink_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [6],    (8, 6, 55, 22),   white, "Sì",       white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [7],    (8, 6, 55, 22),   white, "No",       white, blue_txt, gradient_x=7)
    return pack_cat(subs)


def _patch_watertank_spr(ncer: bytes, ncgr: bytearray, nclr: bytes) -> None:
    """Shared glossy button patcher for watertank.cat (spr_4), chorus.cat (spr_6), and take_picture.cat (spr_4)."""
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    orange_txt = (225, 115, 25, 255)
    green_txt = (40, 160, 60, 255)
    _replace_cell_label(ncer, ncgr, nclr, [6, 7],   (10, 12, 72, 28), white, "Canta",    white, pink_txt,   gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [8, 9],   (10, 12, 72, 28), white, "Nuota",    white, blue_txt,   gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [10, 11], (10, 12, 72, 28), white, "Foto",     white, orange_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [12],     (7, 5, 48, 18),   white, "Indietro", white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [13],     (7, 5, 48, 18),   white, "Esci",     white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [15],     (0, 19, 31, 31),  (0, 0, 0, 0), "Album", pink_txt, white)
    _replace_cell_label(ncer, ncgr, nclr, [27, 28, 29], (3, 18, 36, 29), (0, 0, 0, 0), "Cambia", green_txt, white)
    _replace_cell_label(ncer, ncgr, nclr, [31],     (7, 5, 48, 18),   white, "Sì",       white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [32],     (7, 5, 48, 18),   white, "No",       white, blue_txt,   gradient_x=6)


def patch_watertank_cat(raw: bytes) -> bytes:
    """Patch watertank.cat (Acquario): banners + all glossy action buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    brown_txt = (115, 65, 55, 255)

    # 1. bg_1 (256x384): 'だれと いっしょに およぐ？' -> 'Con chi vuoi nuotare?'
    bg1 = render_nscr(subs[1], subs[2], subs[3])
    px1 = bg1.load()
    for y in range(196, 227):
        row_col = px1[225, y]
        if row_col[2] < 200 or row_col[0] > 180:
            row_col = (82, 180, 255, 255)
        for x in range(44, 211):
            r, g, b, _ = px1[x, y]
            if (r > 210 and g > 165 and b < 130) or (g > 190 and b < 140):
                continue
            px1[x, y] = row_col
    _draw_pixel_text(bg1, 128, 212, "Con chi vuoi nuotare?", fill=brown_txt, outline=white)
    wt_pal_ov = {(tx, ty): 3 for ty in (25, 26, 27) for tx in range(48 // 8, 207 // 8 + 1)}
    _commit_nscr_canvas(subs[1], subs[2], subs[3], bg1, [(44, 196, 211, 227)], pal_override=wt_pal_ov)

    # 2. bg_7 (256x576): 'すいそう' -> 'Acquario' on green/sand hill (preserve silhouette & bubbles!)
    bg7 = render_nscr(subs[7], subs[8], subs[9])
    px7 = bg7.load()
    for y in range(402, 426):
        hill_col = (213, 246, 57, 255) if y < 414 else (230, 180, 115, 255)
        for x in range(82, 174):
            r, g, b, _ = px7[x, y]
            if (r > 230 and g < 30 and b > 230):
                continue
            if b > 170 or (r > 235 and g > 235 and b > 235):
                px7[x, y] = hill_col
    _draw_pixel_text(bg7, 128, 414, "Acquario", fill=blue_txt, outline=white, scale=2)
    _commit_nscr_canvas(subs[7], subs[8], subs[9], bg7, [(76, 400, 180, 428)])

    # 3. spr_4: glossy pill buttons
    _patch_watertank_spr(subs[4], subs[5], subs[6])
    return pack_cat(subs)


def patch_mgselect_cat(raw: bytes) -> bytes:
    """Patch mgselect.cat (Selezione Minigiochi): top screen, header, and 6 polka-dot cloud buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    brown_txt = (148, 65, 90, 255)

    # 1. bg_0 (256x192): white speech oval 'あそびたいミニゲームを\nタッチしてね！'
    bg0 = render_nscr(subs[0], subs[1], subs[2])
    ImageDraw.Draw(bg0).rectangle([44, 68, 212, 122], fill=white)
    _draw_pixel_text(bg0, 128, 86,  "Tocca il minigioco", fill=pink_txt)
    _draw_pixel_text(bg0, 128, 104, "che vuoi giocare!",  fill=pink_txt)
    _commit_nscr_canvas(subs[0], subs[1], subs[2], bg0, [(44, 68, 212, 122)])

    # 2. bg_6 (256x192): orange ribbon 'ミニゲーム' -> 'MINIGIOCHI'
    bg6 = render_nscr(subs[6], subs[7], subs[8])
    ImageDraw.Draw(bg6).rectangle([78, 20, 174, 46], fill=(255, 172, 115, 255))
    _draw_pixel_text(bg6, 126, 33, "MINIGIOCHI", fill=brown_txt, outline=white, scale=1)
    _commit_nscr_canvas(subs[6], subs[7], subs[8], bg6, [(78, 20, 174, 46)])

    # 3. spr_3: #0 'もどる' + 6 polka-dot cloud pairs (#1/#2..#11/#12 share tiles, only patch odd!)
    ncer, ncgr, nclr = subs[3], subs[4], subs[5]
    _replace_cell_label(ncer, ncgr, nclr, [0], (7, 5, 44, 20), white, "Indietro", white, blue_txt, gradient_x=6)

    _, cells = parse_ncer(ncer)
    _, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)

    # Reconstruct clean polka-dot cloud interior by sampling each cloud's own clean top band (y=6..11)!
    clouds = [
        (1,  ("Gara di",  "Nuoto"), (246, 32, 131, 255)),
        (3,  ("Fila",     "Goma"),  (30, 130, 230, 255)),
        (5,  ("Mini",     "Golf"),  (30, 130, 230, 255)),
        (7,  ("Pappa",    "Goma"),  (215, 120, 20, 255)),
        (9,  ("Trova il", "Goma"),  (246, 32, 131, 255)),
        (11, ("Rimbalzo", "Goma"),  (215, 120, 20, 255)),
    ]
    for cidx, (line1, line2), txt_col in clouds:
        res = render_ncer_cell(cells[cidx], tile_bytes, palettes)
        if res is None:
            continue
        im, _, _ = res
        px = im.load()
        # Sample clean polka-dot tile directly from clean upper strip (x=24..47, y=6..11)
        from collections import Counter
        top_band = [px[x, y] for y in range(6, 12) for x in range(22, 50) if px[x, y][3] > 0]
        top2 = [c for c, _ in Counter(top_band).most_common(2)]
        base_c = top2[0] if top2 else (255, 213, 230, 255)
        dot_c = top2[1] if len(top2) > 1 else base_c
        for y in range(11, 38):
            for x in range(11, 61):
                if px[x, y][3] == 0:
                    continue
                dx = (x + (4 if (y // 8) % 2 else 0)) % 8
                dy = y % 8
                is_dot = (2 <= dx <= 4) and (2 <= dy <= 4)
                px[x, y] = dot_c if is_dot else base_c
        _draw_pixel_text(im, 36, 18, line1, fill=txt_col, outline=white)
        _draw_pixel_text(im, 36, 30, line2, fill=txt_col, outline=white)
        patch_ncer_cell_into_ncgr(ncer, ncgr, nclr, cidx, im)

    # 4. Instruction cards for all 6 minigames (bg_9..bg_42: 2 pages per minigame!)
    orange_rib = (255, 172, 115, 255)
    orange_txt = (230, 115, 25, 255)
    # Page 1 cards (ribbon title + 2 instructions on pure white)
    page1_cards = [
        (9,  "GARA DI NUOTO", [
            ((12, 54, 148, 94),  ["Il Mamegoma va", "dove tocchi!"], orange_txt),
            ((124, 144, 240, 180), ["Evita gli", "ostacoli!"], blue_txt),
        ]),
        (12, "FILA GOMA", [
            ((12, 52, 194, 94),  ["Tocca i Mamegoma per", "scambiarli di posto!"], blue_txt),
            ((66, 144, 244, 182), ["Allinea 3 o più Mamegoma", "dello stesso colore!"], orange_txt),
        ]),
        (15, "MINI GOLF", [
            ((12, 54, 148, 92),  ["Trascina il fagiolo", "per lanciarlo!"], orange_txt),
            ((134, 144, 242, 182), ["Manda il fagiolo", "in buca!"], blue_txt),
        ]),
        (18, "PAPPA GOMA", [
            ((12, 54, 166, 92),  ["I Mamegoma spuntano", "dalle tane!"], blue_txt),
            ((78, 144, 244, 182), ["Trascina il fagiolo", "dello stesso colore!"], orange_txt),
        ]),
        (21, "TROVA IL GOMA", [
            ((12, 54, 158, 92),  ["Tocca i Mamegoma", "del colore chiesto!"], orange_txt),
        ]),
        (24, "RIMBALZO GOMA", [
            ((12, 54, 134, 92),  ["Muovi il baccello", "con lo stilo!"], blue_txt),
            ((54, 144, 244, 182), ["Fai rimbalzare i Mamegoma", "per non farli cadere!"], orange_txt),
        ]),
    ]
    for sub_i, title, blocks in page1_cards:
        bg = render_nscr(subs[sub_i], subs[sub_i + 1], subs[sub_i + 2])
        dr = ImageDraw.Draw(bg)
        dirty = [(70, 8, 186, 56)]
        # Ribbon title: clean orange inside y=10..46 and pure white below y=47..54 (removes protruding kana tails!)
        dr.rectangle([74, 10, 182, 46], fill=orange_rib)
        dr.rectangle([70, 47, 186, 54], fill=white)
        _draw_pixel_text(bg, 128, 28, title, fill=brown_txt, outline=white)
        for (x1, y1, x2, y2), lines, col in blocks:
            dr.rectangle([x1, y1, x2, y2], fill=white)
            dirty.append((x1, y1, x2, y2))
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            if len(lines) == 1:
                _draw_pixel_text(bg, cx, cy, lines[0], fill=col)
            else:
                _draw_pixel_text(bg, cx, cy - 7, lines[0], fill=col)
                _draw_pixel_text(bg, cx, cy + 7, lines[1], fill=col)
        _commit_nscr_canvas(subs[sub_i], subs[sub_i + 1], subs[sub_i + 2], bg, dirty)

    # Page 2 cards (bg_27..bg_42: white oval background, tips only)
    page2_cards = [
        (27, [
            ((18, 28, 124, 54),   ["Scatta veloce!"], blue_txt),
            ((120, 126, 240, 166), ["Gareggia con tutti", "fino al traguardo!"], blue_txt),
        ]),
        (30, [
            ((18, 26, 186, 62),   ["Continua ad allineare", "i Mamegoma!"], blue_txt),
            ((94, 126, 244, 166), ["Oggetto speciale:", "tocca 2 volte!"], orange_txt),
        ]),
        (33, [
            ((18, 28, 188, 52),   ["Hai un tiro per fagiolo!"], blue_txt),
            ((66, 138, 240, 170), ["Manda in buca più fagioli!"], blue_txt),
        ]),
        (36, [
            ((18, 26, 196, 60),   ["Se dai il colore sbagliato", "perdi punti!"], orange_txt),
        ]),
        (39, [
            ((18, 26, 206, 60),   ["Trascina lo stilo per", "esplorare lo schermo!"], orange_txt),
            ((68, 130, 242, 174), ["Trova tutti i Mamegoma", "prima che scada il tempo!"], blue_txt),
        ]),
        (42, [
            ((18, 26, 196, 60),   ["Colpisci i bersagli per", "fare più punti!"], orange_txt),
            ((94, 130, 242, 174), ["Se il Mamegoma", "cade hai perso!"], orange_txt),
        ]),
    ]
    for sub_i, blocks in page2_cards:
        bg = render_nscr(subs[sub_i], subs[sub_i + 1], subs[sub_i + 2])
        dr = ImageDraw.Draw(bg)
        dirty = []
        for (x1, y1, x2, y2), lines, col in blocks:
            dr.rectangle([x1, y1, x2, y2], fill=white)
            dirty.append((x1, y1, x2, y2))
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            if len(lines) == 1:
                _draw_pixel_text(bg, cx, cy, lines[0], fill=col)
            else:
                _draw_pixel_text(bg, cx, cy - 7, lines[0], fill=col)
                _draw_pixel_text(bg, cx, cy + 7, lines[1], fill=col)
        _commit_nscr_canvas(subs[sub_i], subs[sub_i + 1], subs[sub_i + 2], bg, dirty)

    return pack_cat(subs)


def patch_outing_cat(raw: bytes) -> bytes:
    """Patch outing.cat (A Spasso / Passeggiata): top notebook page + green location buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (225, 115, 25, 255)
    green_txt = (25, 155, 45, 255)
    brown_txt = (120, 70, 55, 255)

    # 1. bg_6 (256x192): 'おさんぽメニュー' circles -> 'A S P A S S O !' + 5 explanation lines
    bg6 = render_nscr(subs[6], subs[7], subs[8])
    px6 = bg6.load()
    draw6 = ImageDraw.Draw(bg6)
    cream = px6[240, 180]
    letters = list("ASPASSO!")
    centers = [53, 74, 95, 116, 137, 158, 179, 200]
    for cx, ch in zip(centers, letters):
        circ_col = px6[cx, 17]
        # Cleanly refill the interior of each pastel circle (radius 10 at cy=26) so zero kanji AA remains!
        draw6.ellipse([cx - 10, 26 - 10, cx + 10, 26 + 10], fill=circ_col)
        _draw_pixel_text(bg6, cx, 26, ch, fill=brown_txt, scale=2)

    lines = [
        (56, 70,  "Quando vai a spasso puoi"),
        (74, 88,  "giocare ai minigiochi."),
        (92, 106, "Alla fine potrebbe anche"),
        (110, 124, "iniziare una storia."),
        (128, 142, "Usa 1 quadrifoglio."),
    ]
    dirty = [(42, 14, 212, 42)]
    for y1, y2, text in lines:
        draw6.rectangle([18, y1, 238, y2], fill=cream)
        _draw_pixel_text(bg6, 128, (y1 + y2) // 2, text, fill=blue_txt)
        dirty.append((18, y1, 238, y2))
    _commit_nscr_canvas(subs[6], subs[7], subs[8], bg6, dirty)

    # 2. spr_3: #0 'もどる' + #3..#8 green destination buttons (sample from x=4, outside old text!)
    ncer, ncgr, nclr = subs[3], subs[4], subs[5]
    _replace_cell_label(ncer, ncgr, nclr, [0], (5, 5, 45, 22), white, "Indietro", white, orange_txt, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [3], (5, 5, 73, 23), white, "Acquario", green_txt, white, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [4], (5, 5, 73, 23), white, "Lunapark", green_txt, white, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [5], (5, 5, 73, 23), white, "Montagna", green_txt, white, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [6], (5, 5, 73, 23), white, "Città",    green_txt, white, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [7], (5, 5, 65, 23), white, "Negozi",   green_txt, white, gradient_x=4)
    _replace_cell_label(ncer, ncgr, nclr, [8], (5, 5, 73, 23), white, "Mare",     green_txt, white, gradient_x=4)
    return pack_cat(subs)


def _patch_chorus_bg(nscr: bytearray, ncgr: bytearray, nclr: bytes) -> None:
    """Shared chorus top-screen logos (chorus.cat bg_0, chorus_song.cat bg_3, chorus_sing.cat bg_0)."""
    white = (255, 255, 255, 255)
    blue_txt = (55, 130, 240, 255)
    bg = render_nscr(nscr, ncgr, nclr)
    px = bg.load()
    # Two pink musical staff banners: logo1 (y=590..618) 'うたのひろば', logo2 (y=790..818) 'うたをうたう'
    for y_top, text in ((590, "Piazza Canto"), (790, "Canta ora!")):
        # Restore horizontal pink staff lines from clean column x=182 (inside staff, right of text)
        for y in range(y_top, y_top + 26):
            row_col = px[182, y]
            if row_col[0] < 200 and row_col[2] > 180:
                row_col = white
            for x in range(74, 182):
                px[x, y] = row_col
        _draw_pixel_text(bg, 128, y_top + 13, text, fill=blue_txt, outline=white)
    _commit_nscr_canvas(nscr, ncgr, nclr, bg, [(74, 590, 182, 616), (74, 790, 182, 816)])


def patch_chorus_cat(raw: bytes) -> bytes:
    """Patch chorus.cat (Piazza del Canto): logos, piano banner, and shared action buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    brown_txt = (115, 65, 55, 255)

    # 1. bg_0: shared chorus logos
    _patch_chorus_bg(subs[0], subs[1], subs[2])

    # 2. bg_3: 'だれと いっしょに うたう？' on piano keys -> restore piano key lines from clean row y=227!
    bg3 = render_nscr(subs[3], subs[4], subs[5])
    px3 = bg3.load()
    for y in range(195, 226):
        for x in range(42, 214):
            r, g, b, _ = px3[x, y]
            # Preserve colored top black keys (y < 204) unless they are pink/brown text outline
            if y < 204 and not (r > 235 and g < 210 and b > 170) and not (r < 150 and g < 120):
                continue
            px3[x, y] = px3[x, 227]
    _draw_pixel_text(bg3, 128, 213, "Con chi vuoi cantare?", fill=brown_txt, outline=white)
    _commit_nscr_canvas(subs[3], subs[4], subs[5], bg3, [(42, 195, 214, 226)])

    # 3. spr_6: identical to watertank.cat spr_4!
    _patch_watertank_spr(subs[6], subs[7], subs[8])
    return pack_cat(subs)


def patch_chorus_song_cat(raw: bytes) -> bytes:
    """Patch chorus_song.cat (Scelta brano coro): 'Titolo' label, shared logos, and songmenu buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    sky_txt = (50, 165, 240, 255)

    # 1. bg_0: '曲名' -> 'Titolo' inside white dotted box (y=244..266, x=24..64)
    bg0 = render_nscr(subs[0], subs[1], subs[2])
    ImageDraw.Draw(bg0).rectangle([24, 244, 68, 266], fill=white)
    _draw_pixel_text(bg0, 46, 255, "Titolo", fill=sky_txt)
    _commit_nscr_canvas(subs[0], subs[1], subs[2], bg0, [(24, 244, 68, 266)])

    # 2. bg_3: shared chorus logos
    _patch_chorus_bg(subs[3], subs[4], subs[5])

    # 3. spr_6: identical to songmenu.cat spr_9!
    _patch_songmenu_spr(subs[6], subs[7], subs[8])
    return pack_cat(subs)


def patch_chorus_sing_cat(raw: bytes) -> bytes:
    """Patch chorus_sing.cat: shared chorus logos."""
    subs = unpack_cat(raw)
    _patch_chorus_bg(subs[0], subs[1], subs[2])
    return pack_cat(subs)


def patch_take_picture_cat(raw: bytes) -> bytes:
    """Patch take_picture.cat (Foto Ricordo): 3 banners, logo, and shared action buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    brown_txt = (115, 65, 55, 255)
    blue_txt = (45, 130, 225, 255)

    # 1. bg_1 (256x640): 3 instruction banners
    bg1 = render_nscr(subs[1], subs[2], subs[3])
    px1 = bg1.load()
    # Banner 1 (y=198..224, x=26..226): 'だれと いっしょに さつえいする？' on warm orange ribbon
    for y in range(198, 224):
        # Sample warm orange/peach ribbon color (avoid white/pink/brown text)
        row_col = (255, 189, 115, 255) if y < 214 else (246, 156, 82, 255)
        for x in range(28, 226):
            px1[x, y] = row_col
    _draw_pixel_text(bg1, 127, 211, "Con chi vuoi fare una foto?", fill=brown_txt, outline=white)

    # Banners 2 & 3 at bottom (y=576..639) on yellow polka-dot background -> restore yellow wave from y=544..575!
    for y in range(578, 638):
        for x in range(6, 250):
            px1[x, y] = px1[x, y - 32]
    _draw_pixel_text(bg1, 128, 594, "Scegli lo sfondo per la foto!", fill=brown_txt, outline=white)
    _draw_pixel_text(bg1, 128, 624, "Scegli un vestito!",            fill=brown_txt, outline=white)
    _commit_nscr_canvas(subs[1], subs[2], subs[3], bg1, [(28, 198, 226, 224), (6, 578, 250, 638)])

    # 2. bg_7 (256x576): logo 'きねんさつえい' -> 'Foto Ricordo' on mint-green banner
    bg7 = render_nscr(subs[7], subs[8], subs[9])
    px7 = bg7.load()
    for y in range(404, 428):
        mint = (123, 238, 197, 255)
        for x in range(62, 194):
            r, g, b, _ = px7[x, y]
            if r > 230 and g < 30 and b > 230:
                continue
            px7[x, y] = mint
    _draw_pixel_text(bg7, 128, 416, "Foto Ricordo", fill=blue_txt, outline=white)
    _commit_nscr_canvas(subs[7], subs[8], subs[9], bg7, [(62, 404, 194, 428)])

    # 3. spr_4: identical to watertank.cat spr_4!
    _patch_watertank_spr(subs[4], subs[5], subs[6])
    return pack_cat(subs)


def patch_photocon_cat(raw: bytes) -> bytes:
    """Patch photocon.cat (Concorso Fotografico): curtain banner, Avanti button, and award ribbons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    pink_txt = (230, 50, 140, 255)
    orange_txt = (235, 115, 20, 255)
    blue_txt = (45, 130, 225, 255)

    # 1. bg_0 (256x192): 'しゃしんコンテスト' + 'けっか はっぴょう！' on pink stage curtain (preserve curtain folds!)
    bg0 = render_nscr(subs[0], subs[1], subs[2])
    px0 = bg0.load()
    # Soft curtain-fold wave matching the stage drapes (preserving gold frame outline below y=36)
    curtain_shades = [
        (238, 65, 139, 255), (246, 82, 148, 255), (255, 106, 164, 255),
        (255, 123, 180, 255), (255, 106, 164, 255), (246, 82, 148, 255),
    ]
    for y in range(0, 46):
        for x in range(26, 230):
            r, g, b, _ = px0[x, y]
            # Preserve the gold scallop frame border below y=40
            if y >= 40 and (r > 235 and g > 165 and b < 130):
                continue
            fold_col = curtain_shades[(x // 4) % len(curtain_shades)]
            px0[x, y] = fold_col
    _draw_pixel_text(bg0, 128, 12, "CONCORSO FOTO", fill=white, outline=pink_txt)
    _draw_pixel_text(bg0, 128, 30, "RISULTATI!",    fill=(255, 246, 148, 255), outline=orange_txt, scale=2)
    _commit_nscr_canvas(subs[0], subs[1], subs[2], bg0, [(26, 0, 230, 46)])

    # 2. spr_6: #0 'つぎへ' -> 'Avanti' (pill ends at x=49, keep border intact!)
    _replace_cell_label(subs[6], subs[7], subs[8], [0], (7, 5, 44, 20), white, "Avanti", white, pink_txt, gradient_x=6)

    # 3. spr_9: Gold/Silver/Bronze award ribbons (#2/#10/#18 share base tiles with shiny frames!) + #26 'Ritenta!'
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [2],  (10, 20, 116, 36), white, "GOMA D'ORO",     white, (175, 115, 15, 255), gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [10], (10, 20, 116, 36), white, "GOMA D'ARGENTO", white, (70, 115, 165, 255), gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [18], (10, 20, 116, 36), white, "GOMA DI BRONZO", white, (145, 75, 35, 255),  gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [26], (14, 12, 96, 34),  white, "Ritenta!",       blue_txt, white, scale=1)
    return pack_cat(subs)


_MARRIAGE_SPECIES_40 = [
    "Shirogoma", "Hoshigoma", "Kurogoma", "Komagoma",
    "Sumigoma", "Pandagoma", "Mogoma", "Higegoma",
    "Soragoma", "Amagoma", "Mizugoma", "Utagoma",
    "Sakuragoma", "Benigoma", "Ichigoma", "Momopanda",
    "Marochagoma", "Shiogoma", "Purigoma", "Shimagoma",
    "Chapanda", "Hamugoma", "Mikegoma", "Sumiregoma",
    "Fujikoma", "Fujigoma", "Hanagoma", "Aopanda",
    "Kujiragoma", "Fujisangoma", "Maromomo", "Momohamu",
    "Heartgoma", "Lemongoma", "Chatoragoma", "Mikangoma",
    "Matchagoma", "Matchamilk", "Endogoma", "Clovergoma",
]


def _patch_marriage_spr(ncer: bytes, ncgr: bytearray, nclr: bytes) -> None:
    """Shared 40-species cards + navigation buttons for marriage.cat & goma_select.cat (spr_9)."""
    white = (255, 255, 255, 255)
    pink_txt = (230, 55, 140, 255)
    blue_txt = (45, 130, 225, 255)
    pastel_pink = (255, 205, 230, 255)
    for idx, sp_name in enumerate(_MARRIAGE_SPECIES_40):
        _replace_cell_label(ncer, ncgr, nclr, [4 + idx], (8, 44, 71, 57), pastel_pink, sp_name, pink_txt, white)

    _replace_cell_label(ncer, ncgr, nclr, [44], (7, 5, 48, 18),   white, "Indietro", white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [46], (8, 6, 55, 22),   white, "Sì",       white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [47], (8, 6, 55, 22),   white, "No",       white, blue_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [48], (10, 6, 69, 22),  white, "Avanti",   white, pink_txt, gradient_x=9)
    # #49 ('Avanti') & #50 ('Prima'): pink gingham shell arrows — restore gingham checks instead of flat fill!
    _, mcells = parse_ncer(ncer)
    _, _, mtiles, _ = parse_ncgr(ncgr)
    mpals = parse_nclr(nclr)
    for cidx, (x1, y1, x2, y2), lbl in ((49, (14, 14, 56, 34), "Avanti"), (50, (16, 14, 58, 34), "Prima")):
        res = render_ncer_cell(mcells[cidx], mtiles, mpals)
        if res is None:
            continue
        im, _, _ = res
        px = im.load()
        # Sample clean gingham pattern from upper shell (x=24..39, y=8..13)
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                if px[x, y][3] == 0:
                    continue
                gx = (x // 4) % 2
                gy = (y // 4) % 2
                if gx == 0 and gy == 0:
                    px[x, y] = (255, 164, 213, 255)
                elif gx == 1 and gy == 1:
                    px[x, y] = (255, 222, 238, 255)
                else:
                    px[x, y] = (255, 189, 222, 255)
        _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, lbl, fill=white, outline=pink_txt)
        patch_ncer_cell_into_ncgr(ncer, ncgr, nclr, cidx, im)


def patch_marriage_cat(raw: bytes) -> bytes:
    """Patch marriage.cat (Incontro/Matrimonio): shop sign, 40 species cards, and navigation buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    pink_txt = (230, 55, 140, 255)
    brown_txt = (120, 65, 55, 255)

    # 1. bg_0 (256x576): shop welcome sign 'まめゴマえんへ' -> 'PARCO MAMEGOMA' + 5 circles 'C I A O !'
    bg0 = render_nscr(subs[0], subs[1], subs[2])
    dr0 = ImageDraw.Draw(bg0)
    px0 = bg0.load()
    dr0.rectangle([12, 16, 156, 34], fill=white)
    _draw_pixel_text(bg0, 84, 25, "PARCO MAMEGOMA", fill=pink_txt)
    circ_centers = [(34, 48), (58, 56), (82, 48), (106, 56), (130, 48)]
    for (cx, cy), ch in zip(circ_centers, list("CIAO!")):
        cc = px0[cx, cy - 8]
        dr0.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=cc)
        _draw_pixel_text(bg0, cx, cy, ch, fill=white, outline=brown_txt)
    _commit_nscr_canvas(subs[0], subs[1], subs[2], bg0, [(12, 14, 156, 66)])

    # 2. spr_9: 40 species cards (#4..#43) + buttons (#44, #46..#50)
    _patch_marriage_spr(subs[9], subs[10], subs[11])
    return pack_cat(subs)


def _patch_mg_score_bg(nscr: bytearray, ncgr: bytearray, nclr: bytes) -> None:
    """Shared score table ('RECORD', 'PUNTI', 'pt') for mg_result.cat, mgresult.cat, and mg01..mg06."""
    white = (255, 255, 255, 255)
    orange_txt = (235, 130, 25, 255)
    pink_txt = (235, 70, 145, 255)
    green_txt = (75, 175, 55, 255)
    bg0 = render_nscr(nscr, ncgr, nclr)
    dr0 = ImageDraw.Draw(bg0)
    dr0.rectangle([86, 440, 170, 458], fill=white)
    _draw_pixel_text(bg0, 128, 449, "RECORD", fill=orange_txt)
    dr0.rectangle([156, 464, 188, 480], fill=white)
    _draw_pixel_text(bg0, 170, 472, "pt", fill=orange_txt)
    dr0.rectangle([90, 496, 166, 518], fill=white)
    _draw_pixel_text(bg0, 128, 507, "PUNTI", fill=green_txt, scale=2)
    dr0.rectangle([172, 542, 206, 560], fill=white)
    _draw_pixel_text(bg0, 186, 551, "pt", fill=pink_txt)
    _commit_nscr_canvas(
        nscr, ncgr, nclr, bg0,
        [(86, 440, 170, 458), (156, 464, 188, 480), (90, 496, 166, 518), (172, 542, 206, 560)],
    )


def _patch_mg_result_spr(ncer: bytes, ncgr: bytearray, nclr: bytes, has_end_btn: bool = False) -> None:
    """Shared animated result banners for mg_result.cat, mgresult.cat, and mg01..mg06."""
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    pink_txt = (235, 70, 145, 255)
    blue_txt = (45, 130, 225, 255)
    _replace_cell_label(ncer, ncgr, nclr, [21], (6, 8, 78, 22),  white, "NUOVO RECORD!", blue_txt, None, gradient_x=5)
    _replace_cell_label(ncer, ncgr, nclr, [35], (0, 0, 191, 31), trans, "RISULTATI!",    pink_txt, white, scale=2)
    _replace_cell_label(ncer, ncgr, nclr, [47], (0, 0, 191, 31), trans, "Scegli il tuo premio!", pink_txt, white)
    if has_end_btn:
        _replace_cell_label(ncer, ncgr, nclr, [95, 96], (14, 6, 82, 22), white, "Fine", white, pink_txt, gradient_x=13)


def patch_mg_result_cat(raw: bytes) -> bytes:
    """Patch mg_result.cat & mgresult.cat (Risultati Minigiochi): score labels & animated banners."""
    subs = unpack_cat(raw)
    _patch_mg_score_bg(subs[0], subs[1], subs[2])
    _patch_mg_result_spr(subs[3], subs[4], subs[5], has_end_btn=False)
    return pack_cat(subs)


def _patch_birth_kbd_spr(ncer: bytes, ncgr: bytearray, nclr: bytes, has_exit: bool = False) -> None:
    """Shared keyboard/confirmation button patcher for birth.cat (spr_8 & spr_11)."""
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    grey_txt = (130, 175, 215, 255)

    _replace_cell_label(ncer, ncgr, nclr, [0],    (7, 5, 48, 18),   white, "Indietro", white, blue_txt, gradient_x=6)
    # #1/#2 'けってい' (102x38, Mamegoma on the RIGHT!)
    _replace_cell_label(ncer, ncgr, nclr, [1, 2], (10, 12, 72, 28), white, "Conferma", white, pink_txt, gradient_x=9)
    # #3 active & #4 disabled backspace (keep blue left-arrow at x=4..22 intact!)
    _replace_cell_label(ncer, ncgr, nclr, [3],    (24, 5, 51, 24),  white, "Canc",     blue_txt, white, gradient_x=23)
    _replace_cell_label(ncer, ncgr, nclr, [4],    (24, 5, 49, 23),  white, "Canc",     grey_txt, white, gradient_x=23)
    _replace_cell_label(ncer, ncgr, nclr, [10],   (7, 5, 44, 20),   white, "Sì",       white, pink_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [11],   (7, 5, 44, 20),   white, "No",       white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [12],   (8, 5, 55, 18),   white, "Maschio",  white, blue_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [13],   (8, 5, 55, 18),   white, "Femmina",  white, pink_txt, gradient_x=7)
    if has_exit:
        _replace_cell_label(ncer, ncgr, nclr, [14], (7, 5, 44, 20), white, "Esci",     white, blue_txt, gradient_x=6)


def patch_birth_cat(raw: bytes) -> bytes:
    """Patch birth.cat (Nascita): keyboard & gender/confirmation buttons."""
    subs = unpack_cat(raw)
    _patch_birth_kbd_spr(subs[8],  subs[9],  subs[10], has_exit=False)
    _patch_birth_kbd_spr(subs[11], subs[12], subs[13], has_exit=True)
    return pack_cat(subs)


def patch_baby_cat(raw: bytes) -> bytes:
    """Patch baby.cat (Cucciolo): confirmation, cancel, keyboard, and gender buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    green_txt = (35, 165, 55, 255)
    grey_txt = (130, 175, 215, 255)

    # 1. spr_9: #0 'はい', #1 'いいえ', #3 'つぎへ', #6 'キャンセルする'
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [0], (7, 5, 44, 22),    white, "Sì",      white, green_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [1], (7, 5, 44, 22),    white, "No",      white, pink_txt,  gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [3], (6, 10, 50, 34),   white, "Avanti",  white, green_txt, gradient_x=5)
    _replace_cell_label(ncer, ncgr, nclr, [6], (24, 10, 190, 28), (255, 255, 238, 255), "Annulla", blue_txt)

    # 2. spr_15: #1/#9 '1文字けす', #2 'いいえ', #3 'はい'
    ncer2, ncgr2, nclr2 = subs[15], subs[16], subs[17]
    _replace_cell_label(ncer2, ncgr2, nclr2, [1], (24, 5, 51, 24), white, "Canc", blue_txt,  white, gradient_x=23)
    _replace_cell_label(ncer2, ncgr2, nclr2, [9], (24, 5, 49, 23), white, "Canc", grey_txt,  white, gradient_x=23)
    _replace_cell_label(ncer2, ncgr2, nclr2, [2], (7, 5, 46, 22),  white, "No",   pink_txt,  white, gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [3], (7, 5, 46, 22),  white, "Sì",   green_txt, white, gradient_x=6)

    # 3. spr_18: #0 'おとこのこ' -> 'Maschio', #1 'おんなのこ' -> 'Femmina'
    ncer3, ncgr3, nclr3 = subs[18], subs[19], subs[20]
    _replace_cell_label(ncer3, ncgr3, nclr3, [0], (14, 7, 98, 23), white, "Maschio", blue_txt)
    _replace_cell_label(ncer3, ncgr3, nclr3, [1], (14, 7, 98, 23), white, "Femmina", blue_txt)
    return pack_cat(subs)


def patch_growup_cat(raw: bytes) -> bytes:
    """Patch growup.cat (Crescita): 'È diventato grande!' and 'Migliori amici!' banners."""
    subs = unpack_cat(raw)
    trans = (0, 0, 0, 0)
    white = (255, 255, 255, 255)
    brown_txt = (120, 65, 55, 255)

    ncer, ncgr, nclr = subs[6], subs[7], subs[8]
    _replace_cell_label(ncer, ncgr, nclr, [0], (0, 0, 207, 39), trans, "È diventato grande!", brown_txt, white, scale=1)
    _replace_cell_label(ncer, ncgr, nclr, [1], (0, 0, 207, 39), trans, "Amici per sempre!",   brown_txt, white, scale=1)
    return pack_cat(subs)


def patch_dynamarriage_cat(raw: bytes) -> bytes:
    """Patch dynamarriage.cat (Cerimonia Incontro): grassy banners, Sì/No, and profile labels."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    trans = (0, 0, 0, 0)
    pink_txt = (230, 60, 145, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (235, 130, 25, 255)
    green_txt = (40, 175, 65, 255)
    rainbow = [blue_txt, pink_txt, orange_txt, green_txt]

    # 1. bg_0 (256x768): two leafy grass banners: 'ごたいめん' (y=384..443) & 'おめでとう' (y=576..635)
    bg0 = render_nscr(subs[0], subs[1], subs[2])
    px0 = bg0.load()
    grass = (24, 180, 16, 255)
    for y_top, text in ((404, "INCONTRO!"), (596, "AUGURI!")):
        for y in range(y_top, y_top + 28):
            for x in range(56, 200):
                r, g, b, _ = px0[x, y]
                # Preserve transparent white/magenta outside grass and red flowers/ladybug at top
                if (r > 230 and g < 30 and b > 230):
                    continue
                if r > 180 or b > 140:  # overwrite white outline & colorful kana inside the hedge
                    px0[x, y] = grass
        _draw_pixel_text(bg0, 128, y_top + 14, text, fill=pink_txt, outline=white, scale=2, rainbow=rainbow)
    _commit_nscr_canvas(subs[0], subs[1], subs[2], bg0, [(56, 404, 200, 432), (56, 596, 200, 624)])

    # 2. spr_9: #1 'はい', #2 'いいえ', #3 & #4 partner/owner label overlays
    ncer, ncgr, nclr = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer, ncgr, nclr, [1], (8, 6, 55, 22), white, "Sì", white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [2], (8, 6, 55, 22), white, "No", white, blue_txt, gradient_x=7)

    # #3 (176x96): top-left Partner/Propriet., bottom-right Nome/Tu
    _, cells = parse_ncer(ncer)
    _, _, tile_bytes, _ = parse_ncgr(ncgr)
    palettes = parse_nclr(nclr)
    for cidx, labels in (
        (3, [((0, 0, 71, 15), "Partner"), ((0, 32, 71, 47), "Propriet."), ((136, 48, 175, 63), "Nome"), ((136, 80, 175, 95), "Tu")]),
        (4, [((0, 0, 39, 15), "Nome"),    ((0, 32, 39, 47), "Tu"),        ((104, 48, 175, 63), "Partner"), ((104, 80, 175, 95), "Propriet.")]),
    ):
        res = render_ncer_cell(cells[cidx], tile_bytes, palettes)
        if res is None:
            continue
        im, _, _ = res
        _clear_box(im, (0, 0, im.width - 1, im.height - 1), trans)
        for (x1, y1, x2, y2), txt in labels:
            _draw_pixel_text(im, (x1 + x2 + 1) // 2, (y1 + y2 + 1) // 2, txt, fill=pink_txt, outline=white)
        patch_ncer_cell_into_ncgr(ncer, ncgr, nclr, cidx, im)

    return pack_cat(subs)


def patch_goma_select_cat(raw: bytes) -> bytes:
    """Patch goma_select.cat (Scelta Mamegoma iniziale): 40 species cards + navigation buttons."""
    subs = unpack_cat(raw)
    _patch_marriage_spr(subs[9], subs[10], subs[11])
    return pack_cat(subs)


def patch_nameinput_cat(raw: bytes) -> bytes:
    """Patch nameinput.cat (Nome Mamegoma): keyboard buttons + Maschio/Femmina."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    _patch_birth_kbd_spr(subs[3], subs[4], subs[5], has_exit=False)
    _replace_cell_label(subs[6], subs[7], subs[8], [0], (14, 7, 98, 23), white, "Maschio", blue_txt)
    _replace_cell_label(subs[6], subs[7], subs[8], [1], (14, 7, 98, 23), white, "Femmina", blue_txt)
    return pack_cat(subs)


def patch_profile_cat(raw: bytes) -> bytes:
    """Patch profile.cat (Profilo giocatore): prompts + keyboard buttons."""
    subs = unpack_cat(raw)
    trans = (0, 0, 0, 0)
    white = (255, 255, 255, 255)
    brown_txt = (120, 70, 55, 255)

    ncer, ncgr, nclr = subs[6], subs[7], subs[8]
    _replace_cell_label(ncer, ncgr, nclr, [0], (0, 0, 159, 15), trans, "Inserisci il tuo nome!",   brown_txt, white)
    _replace_cell_label(ncer, ncgr, nclr, [1], (0, 0, 159, 15), trans, "Scegli il tuo genere!",    brown_txt, white)
    _replace_cell_label(ncer, ncgr, nclr, [2], (0, 0, 159, 15), trans, "Quando è il compleanno?",  brown_txt, white)

    _patch_birth_kbd_spr(subs[9], subs[10], subs[11], has_exit=False)
    return pack_cat(subs)


def patch_turnend_sick_cat(raw: bytes) -> bytes:
    """Patch turnend.cat & sick.cat: 'Avanti' glossy button."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    pink_txt = (230, 60, 145, 255)
    _replace_cell_label(subs[3], subs[4], subs[5], [0], (7, 5, 44, 20), white, "Avanti", white, pink_txt, gradient_x=6)
    return pack_cat(subs)


def patch_food_cat(raw: bytes) -> bytes:
    """Patch food.cat (Pappa): 'Tocca lo schermo!' prompt."""
    subs = unpack_cat(raw)
    trans = (0, 0, 0, 0)
    white = (255, 255, 255, 255)
    pink_txt = (230, 55, 140, 255)
    _replace_cell_label(subs[3], subs[4], subs[5], [0], (0, 0, 159, 23), trans, "Tocca lo schermo!", pink_txt, white)
    return pack_cat(subs)


def patch_tutorial_cat(raw: bytes) -> bytes:
    """Patch tutorial.cat: room icon labels and confirmation/navigation buttons."""
    subs = unpack_cat(raw)
    trans = (0, 0, 0, 0)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)

    ncer, ncgr, nclr = subs[4], subs[5], subs[6]
    icons = [
        (8,  "Album"), (9,  "Diario"), (10, "Dormi"), (11, "Salva"),
        (12, "Borsa"), (13, "Canto"),  (14, "Esci"),
    ]
    for ci, lbl in icons:
        _replace_cell_label(ncer, ncgr, nclr, [ci], (0, 20, 31, 31), trans, lbl, white, blue_txt)

    _replace_cell_label(ncer, ncgr, nclr, [20], (7, 5, 44, 20),  white, "Sì",       white, pink_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [21], (7, 5, 44, 20),  white, "No",       white, blue_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [26], (4, 3, 35, 13),  white, "Indietro", white, blue_txt, gradient_x=3)
    _replace_cell_label(ncer, ncgr, nclr, [27], (3, 20, 36, 31), trans, "Riponi",   white, blue_txt)
    _replace_cell_label(ncer, ncgr, nclr, [28], (3, 28, 36, 39), trans, "Riponi",   white, blue_txt)
    _replace_cell_label(ncer, ncgr, nclr, [29], (7, 5, 44, 20),  white, "Avanti",   white, pink_txt, gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [30], (7, 5, 48, 18),  white, "Ciao!",    white, pink_txt, gradient_x=6)
    return pack_cat(subs)


def _patch_mg_common(subs: list[bytearray]) -> None:
    """Shared minigame UI: exit dialog (bg_1), score screen (bg_9), ranking (bg_12), and result banners (spr_15)."""
    white = (255, 255, 255, 255)
    orange_txt = (235, 130, 25, 255)
    blue_txt = (45, 130, 225, 255)

    # 0. bg_1 (256x192): pause/exit confirmation dialog on pure white
    bg1 = render_nscr(subs[1], subs[2], subs[3])
    ImageDraw.Draw(bg1).rectangle([24, 52, 232, 128], fill=white)
    _draw_pixel_text(bg1, 128, 72,  "Vuoi uscire dal minigioco", fill=blue_txt)
    _draw_pixel_text(bg1, 128, 90,  "e tornare all'Isola Mamegoma?", fill=blue_txt)
    _draw_pixel_text(bg1, 128, 108, "Sei sicuro?", fill=blue_txt)
    _commit_nscr_canvas(subs[1], subs[2], subs[3], bg1, [(24, 52, 232, 128)])

    # 1. bg_9: shared score table ('RECORD', 'PUNTI', 'pt')
    _patch_mg_score_bg(subs[9], subs[10], subs[11])

    # 2. bg_12: ranking screen '1位'..'4位' -> '1.'..'4.'
    bg12 = render_nscr(subs[12], subs[13], subs[14])
    dr12 = ImageDraw.Draw(bg12)
    ranks = [
        ((68, 438, 108, 462), "1.", orange_txt, 2),
        ((72, 466, 106, 480), "2.", blue_txt,   1),
        ((72, 482, 106, 496), "3.", blue_txt,   1),
        ((72, 498, 106, 512), "4.", blue_txt,   1),
    ]
    dirty12 = []
    for (x1, y1, x2, y2), txt, col, sc in ranks:
        dr12.rectangle([x1, y1, x2, y2], fill=white)
        _draw_pixel_text(bg12, (x1 + x2) // 2, (y1 + y2) // 2, txt, fill=col, scale=sc)
        dirty12.append((x1, y1, x2, y2))
    _commit_nscr_canvas(subs[12], subs[13], subs[14], bg12, dirty12)

    # 3. spr_15: shared animated banners + '#95/#96 Fine'
    _patch_mg_result_spr(subs[15], subs[16], subs[17], has_end_btn=True)


def _patch_mg_top_hud(nscr: bytearray, ncgr: bytearray, nclr: bytes, title: str, has_pt: bool = True, is_find: bool = False) -> None:
    """Patch top-screen minigame title & score unit ('pt') on mg02/mg03/mg04/mg05."""
    white = (255, 255, 255, 255)
    pink_txt = (230, 60, 145, 255)
    orange_txt = (230, 115, 25, 255)
    green_txt = (45, 165, 55, 255)

    bg = render_nscr(nscr, ncgr, nclr)
    dr = ImageDraw.Draw(bg)
    dr.rectangle([62, 206, 194, 230], fill=white)
    _draw_pixel_text(bg, 128, 218, title, fill=pink_txt)
    dirty = [(62, 206, 194, 230)]

    if has_pt and not is_find:
        dr.rectangle([156, 334, 184, 348], fill=white)
        _draw_pixel_text(bg, 170, 341, "pt", fill=pink_txt)
        dirty.append((156, 334, 184, 348))
    elif is_find:
        dr.rectangle([86, 326, 112, 340], fill=white)
        _draw_pixel_text(bg, 99, 333, "pt", fill=pink_txt)
        dr.rectangle([162, 326, 192, 340], fill=white)
        _draw_pixel_text(bg, 177, 333, "Rest.", fill=green_txt)
        dr.rectangle([212, 326, 238, 340], fill=white)
        _draw_pixel_text(bg, 225, 333, "pz", fill=orange_txt)
        dirty.extend([(86, 326, 112, 340), (162, 326, 192, 340), (212, 326, 238, 340)])

    _commit_nscr_canvas(nscr, ncgr, nclr, bg, dirty)


def patch_mg01_cat(raw: bytes) -> bytes:
    """Patch mg01.cat (Gara di Nuoto): common UI + top race progress bar (VIA, TEMPO, FINE)."""
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    orange_txt = (230, 115, 25, 255)
    pink_txt = (230, 60, 145, 255)

    bg30 = render_nscr(subs[30], subs[31], subs[32])
    dr = ImageDraw.Draw(bg30)
    dr.rectangle([0, 16, 36, 34], fill=white)
    _draw_pixel_text(bg30, 18, 25, "VIA", fill=blue_txt)
    dr.rectangle([74, 0, 112, 16], fill=white)
    _draw_pixel_text(bg30, 93, 8, "TEMPO", fill=orange_txt)
    dr.rectangle([218, 16, 255, 34], fill=white)
    _draw_pixel_text(bg30, 236, 25, "FINE", fill=pink_txt)
    _commit_nscr_canvas(subs[30], subs[31], subs[32], bg30, [(0, 16, 36, 34), (74, 0, 112, 16), (218, 16, 255, 34)])
    return pack_cat(subs)


def patch_mg02_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    _patch_mg_top_hud(subs[22], subs[23], subs[24], "FILA GOMA", has_pt=True)
    return pack_cat(subs)


def patch_mg03_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    _patch_mg_top_hud(subs[21], subs[22], subs[23], "MINI GOLF", has_pt=False)
    return pack_cat(subs)


def patch_mg04_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    _patch_mg_top_hud(subs[25], subs[26], subs[27], "PAPPA GOMA", has_pt=True)
    return pack_cat(subs)


def patch_mg05_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    _patch_mg_top_hud(subs[21], subs[22], subs[23], "TROVA IL GOMA", has_pt=True, is_find=True)
    return pack_cat(subs)


def patch_mg06_cat(raw: bytes) -> bytes:
    subs = unpack_cat(raw)
    _patch_mg_common(subs)
    return pack_cat(subs)


def patch_logo_cat(raw: bytes) -> bytes:
    """Patch logo.cat: Sì / No confirmation buttons in spr_6."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    pink_txt = (230, 60, 145, 255)
    blue_txt = (45, 130, 225, 255)
    _replace_cell_label(subs[6], subs[7], subs[8], [1], (8, 6, 55, 22), white, "Sì", white, pink_txt, gradient_x=7)
    _replace_cell_label(subs[6], subs[7], subs[8], [2], (8, 6, 55, 22), white, "No", white, blue_txt, gradient_x=7)
    return pack_cat(subs)


def patch_network_cat(raw: bytes) -> bytes:
    """Patch network.cat (Comunicazione Locale DS): top headers (bg_3) + all lobby, mode, and action buttons."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    blue_txt = (45, 130, 225, 255)
    pink_txt = (230, 60, 145, 255)
    orange_txt = (225, 115, 25, 255)
    green_txt = (40, 160, 60, 255)
    grey_txt = (135, 155, 175, 255)
    brown_txt = (120, 70, 55, 255)

    # 0. bg_3 (256x448): 9 top-screen headers on blue gingham pattern!
    blue_gingham = (56, 16, 71, 31)
    _patch_nscr_pattern(
        subs[3], subs[4], subs[5],
        [
            ((56, 22, 200, 46),   blue_gingham, "LOCALE DS",     brown_txt, white, 1),
            ((56, 198, 200, 222), blue_gingham, "FOTO RICORDO",  brown_txt, white, 1),
            ((56, 230, 200, 254), blue_gingham, "CORO",          brown_txt, white, 1),
            ((56, 262, 200, 286), blue_gingham, "ACQUARIO",      brown_txt, white, 1),
            ((56, 294, 200, 318), blue_gingham, "GARA DI NUOTO", brown_txt, white, 1),
            ((56, 326, 200, 350), blue_gingham, "INCONTRO",      brown_txt, white, 1),
            ((56, 358, 200, 382), blue_gingham, "INVITA AMICI",  brown_txt, white, 1),
            ((56, 390, 200, 414), blue_gingham, "PARTECIPA",     brown_txt, white, 1),
            ((56, 422, 200, 446), blue_gingham, "CANTO",         brown_txt, white, 1),
        ],
    )

    # 1. spr_6: main multiplayer menu & start buttons
    ncer, ncgr, nclr = subs[6], subs[7], subs[8]
    _replace_cell_label(ncer, ncgr, nclr, [0],      (7, 5, 48, 18),   white, "Indietro",          white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [2],      (7, 5, 48, 18),   white, "Sì",                white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [3],      (7, 5, 48, 18),   white, "No",                white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer, ncgr, nclr, [4],      (7, 5, 48, 18),   white, "Esci",              white, blue_txt,   gradient_x=6)
    # Wide mode pills with DS icon on left (x=0..25 intact!)
    _replace_cell_label(ncer, ncgr, nclr, [5],      (28, 7, 152, 22), white, "Foto Ricordo (2P)", white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [6],      (28, 7, 152, 22), white, "Coro (2-8P)",       white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [7],      (28, 7, 152, 22), white, "Acquario (2P)",     white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [8],      (28, 7, 152, 22), white, "Acquario (2P)",     white, grey_txt,   gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [9],      (28, 7, 152, 22), white, "Gara Nuoto (2-4P)", white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [10],     (28, 7, 152, 22), white, "Gara Nuoto (2-4P)", white, grey_txt,   gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [11],     (28, 7, 152, 22), white, "Incontro (2P)",     white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [12],     (28, 7, 152, 22), white, "Incontro (2P)",     white, grey_txt,   gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [13],     (28, 7, 120, 22), white, "Invita amici",      white, orange_txt, gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [14],     (28, 7, 120, 22), white, "Invita amici",      white, grey_txt,   gradient_x=27)
    _replace_cell_label(ncer, ncgr, nclr, [15],     (28, 7, 120, 22), white, "Partecipa",         white, orange_txt, gradient_x=27)
    # Pink Mamegoma-right start buttons (168x38, Mamegoma at right x=136..167!)
    _replace_cell_label(ncer, ncgr, nclr, [16, 17], (10, 12, 134, 28), white, "Vai a Foto Ricordo", white, pink_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [18, 19], (10, 12, 134, 28), white, "Inizia Coro",        white, pink_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [20, 21], (10, 12, 134, 28), white, "Vai in Acquario",    white, pink_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [22, 23], (10, 12, 134, 28), white, "Inizia Minigioco",   white, pink_txt, gradient_x=9)
    _replace_cell_label(ncer, ncgr, nclr, [24, 25], (10, 12, 134, 28), white, "Inizia Incontro",    white, pink_txt, gradient_x=9)

    # 2. spr_9: secondary multiplayer buttons & tabs
    ncer2, ncgr2, nclr2 = subs[9], subs[10], subs[11]
    _replace_cell_label(ncer2, ncgr2, nclr2, [0],      (7, 5, 48, 18),  white, "Indietro",     white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [3, 4],   (4, 2, 48, 13),  white, "Colore",       white, blue_txt,   gradient_x=3)
    _replace_cell_label(ncer2, ncgr2, nclr2, [9],      (7, 5, 44, 20),  white, "Compra",       white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [10],     (7, 5, 40, 18),  white, "Compra",       white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [62],     (7, 5, 44, 20),  white, "Indossa",      white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [63],     (7, 5, 44, 20),  white, "Indossa",      white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [64],     (7, 5, 44, 20),  white, "Togli",        white, blue_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [65],     (7, 5, 44, 20),  white, "Togli",        white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [71],     (7, 5, 44, 20),  white, "Cambia",       white, pink_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [72],     (7, 5, 44, 20),  white, "Cambia",       white, grey_txt,   gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [73, 74], (28, 12, 96, 28), white, "Avvia Locale", white, pink_txt,  gradient_x=27)
    _replace_cell_label(ncer2, ncgr2, nclr2, [75],     (7, 5, 62, 18),  white, "Ricevuti",     pink_txt,  white,  gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [76],     (7, 8, 62, 22),  white, "Ricevuti",     pink_txt,  white,  gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [77],     (7, 5, 62, 18),  white, "Creati",       green_txt, white,  gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [78],     (7, 8, 62, 22),  white, "Creati",       green_txt, white,  gradient_x=6)
    _replace_cell_label(ncer2, ncgr2, nclr2, [79],     (26, 7, 72, 22), white, "Canta",        white, orange_txt, gradient_x=25)
    _replace_cell_label(ncer2, ncgr2, nclr2, [80],     (7, 5, 48, 18),  white, "Esci",         white, blue_txt,   gradient_x=6)
    return pack_cat(subs)


def patch_net_chorus_cat(raw: bytes) -> bytes:
    """Patch net_chorus.cat (Coro Locale DS): Sì, No, Esci."""
    subs = unpack_cat(raw)
    white = (255, 255, 255, 255)
    pink_txt = (230, 60, 145, 255)
    blue_txt = (45, 130, 225, 255)
    ncer, ncgr, nclr = subs[3], subs[4], subs[5]
    _replace_cell_label(ncer, ncgr, nclr, [1], (8, 6, 55, 22), white, "Sì",   white, pink_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [2], (8, 6, 55, 22), white, "No",   white, blue_txt, gradient_x=7)
    _replace_cell_label(ncer, ncgr, nclr, [7], (7, 5, 48, 18), white, "Esci", white, blue_txt, gradient_x=6)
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
    "shop.cat": patch_shop_cat,
    "sasaki.cat": patch_sasaki_cat,
    "watertank.cat": patch_watertank_cat,
    "mgselect.cat": patch_mgselect_cat,
    "outing.cat": patch_outing_cat,
    "chorus.cat": patch_chorus_cat,
    "chorus_song.cat": patch_chorus_song_cat,
    "chorus_sing.cat": patch_chorus_sing_cat,
    "take_picture.cat": patch_take_picture_cat,
    "photocon.cat": patch_photocon_cat,
    "marriage.cat": patch_marriage_cat,
    "mg_result.cat": patch_mg_result_cat,
    "mgresult.cat": patch_mg_result_cat,
    "birth.cat": patch_birth_cat,
    "baby.cat": patch_baby_cat,
    "growup.cat": patch_growup_cat,
    "dynamarriage.cat": patch_dynamarriage_cat,
    "goma_select.cat": patch_goma_select_cat,
    "nameinput.cat": patch_nameinput_cat,
    "profile.cat": patch_profile_cat,
    "turnend.cat": patch_turnend_sick_cat,
    "sick.cat": patch_turnend_sick_cat,
    "food.cat": patch_food_cat,
    "tutorial.cat": patch_tutorial_cat,
    "mg01.cat": patch_mg01_cat,
    "mg02.cat": patch_mg02_cat,
    "mg03.cat": patch_mg03_cat,
    "mg04.cat": patch_mg04_cat,
    "mg05.cat": patch_mg05_cat,
    "mg06.cat": patch_mg06_cat,
    "logo.cat": patch_logo_cat,
    "network.cat": patch_network_cat,
    "net_chorus.cat": patch_net_chorus_cat,
}
