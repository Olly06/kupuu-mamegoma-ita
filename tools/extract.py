"""Extract all translatable strings from Kupuu!! Mamegoma! (Japan).nds
into JSON files under translations/.
"""

import json
from pathlib import Path
import ndspy.rom

from tools.db_tool import parse_db
from tools.arm9_tool import extract_arm9_strings

ROM_PATH = Path("rom/Kupuu!! Mamegoma! (Japan).nds")
OUT_DIR = Path("translations")


def _write_or_merge(path: Path, entries: list[dict]) -> None:
    """Write extracted entries to JSON, preserving any existing 'it' translations."""
    existing: dict[str, str] = {}
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        for item in old:
            if item.get("it"):
                existing[str(item["id"])] = item["it"]

    for item in entries:
        k = str(item["id"])
        if k in existing:
            item["it"] = existing[k]

    path.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rom = ndspy.rom.NintendoDSRom.fromFile(str(ROM_PATH))

    # 1. sasaki.db & event.db
    for db_name, out_name in [("sasaki.db", "sasaki.json"), ("event.db", "event.json")]:
        data = rom.files[rom.filenames.idOf(db_name)]
        _, _, entries = parse_db(data, db_name)
        rows = [
            {
                "id": e.index,
                "jp": e.text,
                "it": "",
            }
            for e in entries
            if e.is_text and e.text is not None
        ]
        _write_or_merge(OUT_DIR / out_name, rows)
        print(f"{db_name:12s} -> translations/{out_name:12s} ({len(rows)} strings)")

    # 2. arm9.bin
    arm9_strs = extract_arm9_strings(rom.arm9, rom.arm9RamAddress)
    arm9_rows = [
        {
            "id": f"0x{s.offset:06X}",
            "ptrs": len(s.ptr_offsets),
            "jp": s.text,
            "it": "",
        }
        for s in arm9_strs
    ]
    _write_or_merge(OUT_DIR / "arm9.json", arm9_rows)
    print(f"{'arm9.bin':12s} -> translations/{'arm9.json':12s} ({len(arm9_rows)} strings)")
    print(f"Total translatable strings: {len(arm9_rows) + sum(len(json.loads((OUT_DIR/f).read_text())) for f in ('sasaki.json', 'event.json'))}")


if __name__ == "__main__":
    main()
