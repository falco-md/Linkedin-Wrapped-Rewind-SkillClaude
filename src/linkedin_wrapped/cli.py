"""Command line interface.

    linkedin-wrapped build   --input private/ --out out/ --lang en
    linkedin-wrapped metrics --input private/
    linkedin-wrapped enrich  --input private/      # optional, needs APIFY_TOKEN
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .config import load_config
from .metrics import compute_metrics, write_metrics
from .parse_export import ExportError, find_export, parse_export

GREEN, YELLOW, RED, DIM, BOLD, RESET = (
    "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[1m", "\033[0m",
)


def _supports_colour() -> bool:
    return sys.stdout.isatty()


def _paint(text: str, colour: str) -> str:
    return f"{colour}{text}{RESET}" if _supports_colour() else text


def _info(message: str) -> None:
    print(f"  {message}")


def _ok(message: str) -> None:
    print(f"{_paint('✓', GREEN)} {message}")


def _warn(message: str) -> None:
    print(f"{_paint('!', YELLOW)} {message}", file=sys.stderr)


def _summary_lines(metrics: dict[str, Any], config: dict[str, Any]) -> list[str]:
    """The five-line digest the skill shows before rendering anything."""
    from .i18n import I18n

    t = I18n(config.get("lang", "en"))
    totals, followers = metrics["totals"], metrics["followers"]
    best = metrics.get("best_month")
    viewed = (metrics.get("highlights") or {}).get("most_viewed")
    lines = [
        f"{t.num(totals['impressions'])} impressions · "
        f"{t.num(totals['members_reached'])} people reached · "
        f"{t.num(totals['engagements'])} engagements ({t.pct(totals['engagement_rate'])})",
        f"{t.signed(followers['gained'])} followers: "
        f"{t.num(followers['start'])} → {t.num(followers['end'])} "
        f"({t.pct_change(followers['growth_pct'])})",
        f"{totals['posts']} posts in the window "
        f"({t.decimal(totals.get('posts_per_month'))} a month)",
    ]
    if best:
        lines.append(
            f"Best month: {t.month_label(best['year'], best['month'])} — "
            f"{t.num(best['engagements'])} engagements "
            f"({t.pct(best['share_of_year_engagements'], 0)} of the year)"
        )
    if viewed:
        lines.append(
            f"Most-viewed: “{viewed['title']}” — {t.num(viewed['impressions'])} impressions "
            f"on {t.date(viewed['date'])}"
        )
    return lines


def _load(args: argparse.Namespace) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    config = load_config(args.config)
    if getattr(args, "lang", None):
        config["lang"] = args.lang
    if getattr(args, "author", None):
        config["author_name"] = args.author
        config["footer"] = config.get("footer") or args.author
    export = parse_export(args.input)
    metrics = compute_metrics(export, config)
    return export, metrics, config


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
def cmd_build(args: argparse.Namespace) -> int:
    from .render import render_cards

    started = time.perf_counter()
    export, metrics, config = _load(args)
    out = Path(args.out)
    _ok(f"Parsed {export.source_path.name} ({export.days} days, {len(export.posts)} posts seen)")
    for line in _summary_lines(metrics, config):
        _info(line)

    metrics_path = write_metrics(metrics, out / "metrics.json")
    _ok(f"Wrote {metrics_path}")

    only = args.only.split(",") if args.only else None
    caption_path = _write_caption(metrics, config, out, only=only)
    _ok(f"Wrote {caption_path} (the post text, with hashtags)")

    if args.metrics_only:
        return 0

    result = render_cards(
        metrics,
        out,
        config,
        only=only,
        make_pdf=not args.no_pdf,
        scale=args.scale,
    )
    _ok(f"Rendered {len(result.pngs)} cards → {out / 'cards'}")
    if result.pdf:
        _ok(f"Merged {result.pdf} ({len(result.pngs)} pages, ready to post as a document)")
    for warning in result.warnings:
        _warn(warning)
    print(_paint(f"  done in {time.perf_counter() - started:.1f}s", DIM))
    return 0


def _write_caption(
    metrics: dict[str, Any],
    config: dict[str, Any],
    out: Path,
    *,
    only: list[str] | None = None,
) -> Path:
    from .caption import build_caption

    out.mkdir(parents=True, exist_ok=True)
    destination = out / "linkedin-post.txt"
    destination.write_text(build_caption(metrics, config, only=only), encoding="utf-8")
    return destination


def cmd_caption(args: argparse.Namespace) -> int:
    """Print the LinkedIn post text that goes with the carousel."""
    from .caption import build_caption

    _export, metrics, config = _load(args)
    text = build_caption(metrics, config)
    if args.out:
        destination = Path(args.out)
        if destination.suffix != ".txt":
            destination = destination / "linkedin-post.txt"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        _ok(f"Wrote {destination}")
    print(text)
    return 0


def cmd_metrics(args: argparse.Namespace) -> int:
    _export, metrics, config = _load(args)
    destination = Path(args.out)
    if destination.suffix != ".json":
        destination = destination / "metrics.json"
    write_metrics(metrics, destination)
    _ok(f"Wrote {destination}")
    for line in _summary_lines(metrics, config):
        _info(line)
    for warning in metrics.get("warnings") or []:
        _warn(warning)
    return 0


def cmd_enrich(args: argparse.Namespace) -> int:
    from .enrich_apify import enrich

    _export, metrics, config = _load(args)
    result = enrich(
        metrics,
        out_dir=Path(args.out),
        cache_dir=Path(args.cache),
        max_posts=args.max_posts,
        dry_run=args.dry_run,
    )
    _ok(result.message)
    for warning in result.warnings:
        _warn(warning)
    return 0 if result.ok else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    """Check that the pieces a build needs are actually present."""
    from .config import project_root

    root = project_root()
    checks: list[tuple[bool, str]] = []
    checks.append(((root / "templates" / "base.css").is_file(), f"templates at {root / 'templates'}"))
    fonts = list((root / "assets" / "fonts").glob("*.woff2"))
    checks.append((bool(fonts), f"{len(fonts)} bundled font file(s)"))
    try:
        found = find_export(args.input)
        checks.append((True, f"export: {found}"))
    except FileNotFoundError as error:
        checks.append((False, str(error)))
    try:
        from playwright.sync_api import sync_playwright

        from .render import _launch

        with sync_playwright() as playwright:
            browser = _launch(playwright)
            checks.append((True, f"Chromium {browser.version}"))
            browser.close()
    except Exception as error:  # noqa: BLE001 - doctor reports, never raises
        checks.append((False, f"Chromium: {error}"))

    for ok, message in checks:
        print(f"{_paint('✓', GREEN) if ok else _paint('✗', RED)} {message}")
    return 0 if all(ok for ok, _ in checks) else 1


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="linkedin-wrapped",
        description="Turn a LinkedIn analytics export into a 10-card carousel.",
    )
    parser.add_argument("--version", action="version", version=f"linkedin-wrapped {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def _common(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "--input",
            default="private",
            help="Path, folder or glob for AggregateAnalytics_*.xlsx (default: private/).",
        )
        sub.add_argument("--config", default=None, help="Path to config.yaml.")
        sub.add_argument("--lang", choices=("en", "pt"), default=None, help="Card language.")
        sub.add_argument("--author", default=None, help="Name for the card footers.")

    build = subparsers.add_parser("build", help="Parse, compute metrics and render the carousel.")
    _common(build)
    build.add_argument("--out", default="out", help="Output folder (default: out/).")
    build.add_argument("--only", default=None, help="Comma-separated card ids or numbers.")
    build.add_argument("--no-pdf", action="store_true", help="Skip the merged PDF.")
    build.add_argument("--metrics-only", action="store_true", help="Stop after metrics.json.")
    build.add_argument("--scale", type=int, default=1, help="Device scale factor (default 1).")
    build.set_defaults(func=cmd_build)

    metrics = subparsers.add_parser("metrics", help="Write metrics.json and print a summary.")
    _common(metrics)
    metrics.add_argument("--out", default="out", help="Output folder or .json path.")
    metrics.set_defaults(func=cmd_metrics)

    enrich = subparsers.add_parser(
        "enrich", help="Optional: fetch post text and images via Apify (needs APIFY_TOKEN)."
    )
    _common(enrich)
    enrich.add_argument("--out", default="out", help="Where to write enrichment.json.")
    enrich.add_argument("--cache", default="private/cache", help="Where to cache downloaded media.")
    enrich.add_argument("--max-posts", type=int, default=50, help="Upper bound on posts fetched.")
    enrich.add_argument("--dry-run", action="store_true", help="Show what would be fetched.")
    enrich.set_defaults(func=cmd_enrich)

    caption = subparsers.add_parser(
        "caption", help="Print the LinkedIn post text (numbers + hashtags) for the carousel."
    )
    _common(caption)
    caption.add_argument("--out", default=None, help="Also write it to this folder or .txt path.")
    caption.set_defaults(func=cmd_caption)

    doctor = subparsers.add_parser("doctor", help="Check templates, fonts, export and Chromium.")
    doctor.add_argument("--input", default="private", help="Where to look for the export.")
    doctor.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except (ExportError, FileNotFoundError, ValueError) as error:
        print(f"{_paint('✗', RED)} {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
