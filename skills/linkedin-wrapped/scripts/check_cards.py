#!/usr/bin/env python3
"""Confirm the rendered cards are the right size and nothing overflowed.

    python scripts/check_cards.py --out out/

This is a sanity check, not a substitute for looking at the PNGs.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import ensure_importable  # noqa: E402

ensure_importable()

EXPECTED = (1080, 1350)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="out")
    args = parser.parse_args()

    from PIL import Image

    out = Path(args.out)
    cards = sorted((out / "cards").glob("*.png"))
    if not cards:
        print(f"No PNGs in {out / 'cards'} — run the build first.", file=sys.stderr)
        return 1

    problems = 0
    for path in cards:
        with Image.open(path) as image:
            ok = image.size == EXPECTED
        print(f"{'ok ' if ok else 'BAD'} {path.name}  {image.size[0]}x{image.size[1]}")
        problems += 0 if ok else 1

    pdf = out / "linkedin-wrapped.pdf"
    if pdf.is_file():
        # "/Type /Pages" is the page tree, not a page: count only "/Type /Page".
        pages = len(re.findall(rb"/Type\s*/Page(?![A-Za-z])", pdf.read_bytes()))
        ok = pages == len(cards)
        print(f"{'ok ' if ok else 'BAD'} {pdf.name}  {pages} pages for {len(cards)} cards")
        problems += 0 if ok else 1
    else:
        print(f"BAD {pdf.name} missing")
        problems += 1

    print(f"\n{len(cards)} cards checked, {problems} problem(s).")
    print("Now open the PNGs and look at them: clipped commas, unreadable text")
    print("over a decoration disc, and placeholder image frames do not show up here.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
