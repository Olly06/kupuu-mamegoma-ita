"""Build a translated Nintendo DS ROM for Kupuu!! Mamegoma! (ITA).

Applies:
  1. Proportional Italian NFTR font patch (sjis12.NFTR and sjis10.NFTR)
  2. Translated strings from translations/sasaki.json -> sasaki.db
  3. Translated strings from translations/event.json  -> event.db
  4. Translated strings from translations/arm9.json   -> arm9.bin
"""

import argparse
import json
import re
from pathlib import Path
import ndspy.rom

from tools.patch_font import patch_nftr
from tools.patch_font3d import patch_font3d
from tools.patch_gfx import GFX_PATCHERS
from tools.db_tool import rebuild_db
from tools.arm9_tool import patch_arm9_strings, patch_dialogue_spacing

ROM_PATH = Path("rom/Kupuu!! Mamegoma! (Japan).nds")
TRANS_DIR = Path("translations")
DEFAULT_OUT = Path("out/Kupuu_Mamegoma_ITA.nds")

_PLACEHOLDER_RE = re.compile(r"\{[A-Z0-9_]+\}|<[0-9A-Fa-f]{2}>|\$e\d{2}|\$\d|%[-+0-9.]*[sdxX]")


def _validate_placeholders(items: list[dict], source_name: str) -> None:
    errors: list[str] = []
    for item in items:
        it = item.get("it")
        if not it:
            continue
        jp_tags = sorted(_PLACEHOLDER_RE.findall(item["jp"]))
        it_tags = sorted(_PLACEHOLDER_RE.findall(it))
        if jp_tags != it_tags:
            errors.append(f"{source_name} id={item['id']}: jp={jp_tags} != it={it_tags}")
    if errors:
        raise ValueError("Placeholder mismatch:\n  " + "\n  ".join(errors[:20]))


def _load_db_translations(path: Path) -> dict[int, str]:
    if not path.exists():
        return {}
    items = json.loads(path.read_text(encoding="utf-8"))
    _validate_placeholders(items, path.name)
    return {int(x["id"]): x["it"] for x in items if x.get("it")}


def _load_arm9_translations(path: Path) -> dict[int, str]:
    if not path.exists():
        return {}
    items = json.loads(path.read_text(encoding="utf-8"))
    _validate_placeholders(items, path.name)
    return {int(x["id"], 16): x["it"] for x in items if x.get("it")}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build translated Kupuu!! Mamegoma! ROM")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUT, help="Output .nds path")
    parser.add_argument("--no-font", action="store_true", help="Skip NFTR font patching")
    args = parser.parse_args()

    rom = ndspy.rom.NintendoDSRom.fromFile(str(ROM_PATH))

    # 1. Patch NFTR fonts & 3D dialogue font (font3d.cat)
    if not args.no_font:
        for font_name in ("sjis12.NFTR", "sjis10.NFTR"):
            fid = rom.filenames.idOf(font_name)
            orig = rom.files[fid]
            patched = patch_nftr(orig)
            rom.files[fid] = patched
            print(f"[font] {font_name}: {len(orig)} -> {len(patched)} bytes")
        f3d_id = rom.filenames.idOf("font3d.cat")
        f3d_orig = rom.files[f3d_id]
        f3d_patched = patch_font3d(f3d_orig)
        rom.files[f3d_id] = f3d_patched
        print(f"[font] font3d.cat: {len(f3d_orig)} -> {len(f3d_patched)} bytes")

        for cat_name, fn in GFX_PATCHERS.items():
            cid = rom.filenames.idOf(cat_name)
            orig_cat = rom.files[cid]
            patched_cat = fn(orig_cat)
            rom.files[cid] = patched_cat
            print(f"[gfx]  {cat_name}: {len(orig_cat)} -> {len(patched_cat)} bytes")

    # 2. Patch sasaki.db & event.db
    for db_name, json_name in [("sasaki.db", "sasaki.json"), ("event.db", "event.json")]:
        tr = _load_db_translations(TRANS_DIR / json_name)
        if tr:
            fid = rom.filenames.idOf(db_name)
            orig = rom.files[fid]
            rebuilt = rebuild_db(orig, db_name, tr)
            rom.files[fid] = rebuilt
            print(f"[db]   {db_name}: {len(tr)} strings translated ({len(orig)} -> {len(rebuilt)} bytes)")
        else:
            print(f"[db]   {db_name}: 0 translations (skipped)")

    # 3. Patch arm9.bin (dialogue spacing + strings)
    if not args.no_font:
        rom.arm9 = patch_dialogue_spacing(rom.arm9)
        print("[arm9] dialogue-box spacing (8px, cols x1.5), nameplate, and ABC default keyboard patched")
    arm9_tr = _load_arm9_translations(TRANS_DIR / "arm9.json")
    if arm9_tr:
        rom.arm9 = patch_arm9_strings(rom.arm9, arm9_tr, rom.arm9RamAddress)
        print(f"[arm9] arm9.bin: {len(arm9_tr)} strings translated (size unchanged: {len(rom.arm9)} bytes)")
    else:
        print("[arm9] arm9.bin: 0 translations (skipped)")

    # 4. Update ROM banner title so TWiLight Menu++ distinguishes ITA from JP
    if rom.iconBanner:
        banner = bytearray(rom.iconBanner)
        title_utf16 = "Kupuu!! Mamegoma! [ITA]\nCreative Plus".encode("utf-16-le")
        title_padded = title_utf16[:256].ljust(256, b"\x00")
        for lang_idx in range(6):
            off = 0x240 + lang_idx * 0x100
            if off + 0x100 <= len(banner):
                banner[off : off + 0x100] = title_padded
        # Recompute CRC16 of banner (0x020..0x840) -> stored at 0x002
        crc = 0xFFFF
        for b in banner[0x020:0x840]:
            crc ^= b
            for _ in range(8):
                crc = (crc >> 1) ^ 0xA001 if (crc & 1) else (crc >> 1)
        banner[0x002] = crc & 0xFF
        banner[0x003] = (crc >> 8) & 0xFF
        rom.iconBanner = bytes(banner)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rom.saveToFile(str(args.output))
    print(f"\nSaved ROM -> {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
