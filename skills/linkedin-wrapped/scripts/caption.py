#!/usr/bin/env python3
"""Print the LinkedIn post text for the carousel, with hashtags.

    python scripts/caption.py --input private/ --lang en
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import ensure_importable  # noqa: E402

ensure_importable()

from linkedin_wrapped.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["caption", *sys.argv[1:]]))
