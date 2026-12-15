#!/usr/bin/env python3
"""Build examples/sample_output/preview.png: a 5x2 contact sheet of the cards.

    python scripts/make_preview.py examples/sample_output

Cream background, 12 px padding and gutters, each card scaled to a third of
its size. Run it after regenerating the example cards so the README image and
the cards never drift apart.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

CREAM = (244, 241, 234)
PAD = GUTTER = 12
COLUMNS = 5
THUMB = (352, 440)  # 1080x1350 scaled by 0.3259


def main(folder: Path) -> int:
    cards = sorted(folder.glob("[0-9][0-9].png"))
    if not cards:
        print(f"No NN.png cards in {folder}", file=sys.stderr)
        return 1
    rows = -(-len(cards) // COLUMNS)
    width = PAD * 2 + COLUMNS * THUMB[0] + (COLUMNS - 1) * GUTTER
    height = PAD * 2 + rows * THUMB[1] + (rows - 1) * GUTTER
    sheet = Image.new("RGB", (width, height), CREAM)
    for index, card in enumerate(cards):
        thumb = Image.open(card).convert("RGB").resize(THUMB, Image.LANCZOS)
        x = PAD + (index % COLUMNS) * (THUMB[0] + GUTTER)
        y = PAD + (index // COLUMNS) * (THUMB[1] + GUTTER)
        sheet.paste(thumb, (x, y))
    destination = folder / "preview.png"
    sheet.save(destination, optimize=True)
    print(f"{destination} -> {sheet.size[0]}x{sheet.size[1]} from {len(cards)} cards")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "examples/sample_output")))
