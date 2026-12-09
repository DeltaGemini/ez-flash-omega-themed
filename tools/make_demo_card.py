#!/usr/bin/env python3
"""Make a demo SD card for screenshots: made-up games (empty files) with covers drawn here,
so the README's pictures show no real game's box art.

Usage: tools/make_demo_card.py FOLDER
  then tools/make_covers.py FOLDER and tools/preview.py --home FOLDER (see README, Artwork)
"""
import random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
root = Path(sys.argv[1])
font_path = Path(__file__).resolve().parent.parent / "art" / "fonts" / "Antonio.ttf"
games = {
 "gba": ["Starfall Tactics", "Crystal Caverns", "Neon Racer Advance", "Moonlit Kingdom",
         "Robo Rally X", "Ocean Quest", "Sky Pirates", "Dungeon Delve", "Comet Kart",
         "Tiny Knights", "Lantern Woods", "Mecha Arena"],
 "gbc": ["Pixel Ranch", "Ghost Train", "Cave Story Lite", "Puzzle Pop DX", "Rocket Pup"],
 "gb":  ["Brick Breaker", "Frog Hop", "Maze Monk"],
}
random.seed(7)
def cover(title, path):
    w, h = 300, 300
    a = [random.randint(30, 200) for _ in range(3)]; b = [random.randint(30, 230) for _ in range(3)]
    im = Image.new("RGB", (w, h)); d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h; d.line([(0, y), (w, y)], fill=tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3)))
    for _ in range(6):
        x, y, r = random.randint(0, w), random.randint(60, h), random.randint(20, 90)
        c = tuple(min(255, v + 60) for v in random.choice([a, b]))
        random.choice([d.ellipse, d.rectangle])([x - r, y - r, x + r, y + r], fill=c)
    d.rectangle([0, 0, w, 78], fill=(20, 20, 30))
    f = ImageFont.truetype(str(font_path), 34)
    words, lines, cur = title.split(), [], ""
    for wd in words:
        if d.textlength((cur + " " + wd).strip(), font=f) > w - 20: lines.append(cur); cur = wd
        else: cur = (cur + " " + wd).strip()
    lines.append(cur)
    for i, ln in enumerate(lines[:2]):
        d.text((w // 2, 22 + i * 34), ln, font=f, fill=(250, 240, 210), anchor="mm")
    im.save(path)
for folder, names in games.items():
    (root / folder / "media" / "box2d").mkdir(parents=True, exist_ok=True)
    ext = "." + folder
    for n in names:
        (root / folder / (n + ext)).write_bytes(b"")
        cover(n, root / folder / "media" / "box2d" / (n + ".png"))
print("demo card at", root)
