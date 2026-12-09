#!/usr/bin/env python3
"""Make library.pak again from library.lst, without the card: the rows and games come back,
the covers don't (the home screen shows each game's title in a tile instead).

For when the library is lost or empty and there's no computer to run make_covers.py on the
card: copy media/omega/library.lst off the card (a phone will do), run this anywhere, and put
the library.pak it makes back in media/omega/. Run make_covers.py on the card later to get the
covers back.

Usage: tools/library_from_list.py library.lst [library.pak]
"""
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_covers import MAX_GAMES, build_library, name_hash, title_of  # noqa: E402


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__.strip().splitlines()[-1])
    lst = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else lst.with_suffix(".pak")
    rows, index = [], {}
    for line in lst.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[1].startswith("/"):
            continue
        label, path = parts[0], parts[1]
        rom = PurePosixPath(path)
        if label not in index:
            index[label] = len(rows)
            rows.append((label, []))
        rows[index[label]][1].append((name_hash(rom.name), path, title_of(rom)))
    games = sum(len(g) for _, g in rows)
    if not games:
        sys.exit(f"{lst}: no games in it")
    if games > MAX_GAMES:
        sys.exit(f"{games} games: the kernel holds {MAX_GAMES}")
    out.write_bytes(build_library({}, rows))
    print(f"{out}: " + ", ".join(f"{label} {len(g)}" for label, g in rows) + " (no covers)")


if __name__ == "__main__":
    main()
