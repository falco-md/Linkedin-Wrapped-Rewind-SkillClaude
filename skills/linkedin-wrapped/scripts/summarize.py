#!/usr/bin/env python3
"""Parse + compute metrics and print a summary. Renders nothing.

    python scripts/summarize.py --input private/
    python scripts/summarize.py --input private/ --topics
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import ensure_importable  # noqa: E402

ensure_importable()

from linkedin_wrapped.cli import _summary_lines  # noqa: E402
from linkedin_wrapped.config import load_config  # noqa: E402
from linkedin_wrapped.metrics import compute_metrics  # noqa: E402
from linkedin_wrapped.parse_export import parse_export  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="private")
    parser.add_argument("--config", default=None)
    parser.add_argument("--topics", action="store_true", help="Print the proposed topic per post.")
    args = parser.parse_args()

    config = load_config(args.config)
    export = parse_export(args.input)
    metrics = compute_metrics(export, config)

    print(f"Export: {export.source_path.name}  ({metrics['period']['label']})")
    for line in _summary_lines(metrics, config):
        print(f"  {line}")

    for warning in metrics.get("warnings") or []:
        print(f"  ! {warning}", file=sys.stderr)

    if args.topics:
        print("\nProposed topics — confirm or correct these before rendering:")
        print(f"  {'post id':<20} {'date':<12} {'topic':<22} {'impr':>7} {'eng':>5}  title")
        for post in metrics["posts"]:
            if not post["in_period"]:
                continue
            print(
                f"  {post['id'] or '—':<20} {post['date'] or '—':<12} {post['topic']:<22} "
                f"{post['impressions'] or 0:>7} {post['engagements'] or 0:>5}  "
                f"{post['title'][:52]}"
            )
        print("\n  Corrections go in config.yaml under post_topics / post_titles,")
        print("  keyed by the post id in the first column (or the full URL).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
