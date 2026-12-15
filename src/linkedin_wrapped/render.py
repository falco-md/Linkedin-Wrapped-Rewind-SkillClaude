"""Render the carousel: Jinja2 → HTML → Playwright PNG (1080×1350) → PDF.

The HTML stays on disk in ``out/html/`` so a card can be opened in a browser
and inspected, which is also how the Claude skill checks its own work.
"""

from __future__ import annotations

import json
import shutil
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, StrictUndefined

from .config import enabled_cards, project_root, resolve_path
from .i18n import I18n

__all__ = ["render_cards", "CARD_SPECS", "CardSpec", "RenderResult"]

CARD_WIDTH = 1080
CARD_HEIGHT = 1350

#: Cloud colours per background, in cycle order.
CLOUD_PALETTES = {
    "ink": ("#C6F432", "#FF8AD8", "#6FD3FF", "#F4F1EA", "#A48CFF"),
    "cream": ("#5B2BFF", "#FF5A36", "#0E0E12", "#FF8AD8"),
}


@dataclass(frozen=True)
class CardSpec:
    """One card: its template, background theme and context builder."""

    id: str
    template: str
    theme: str


CARD_SPECS: dict[str, CardSpec] = {
    "cover": CardSpec("cover", "cards/01_cover.html.j2", "ink"),
    "reach": CardSpec("reach", "cards/02_reach.html.j2", "violet"),
    "followers": CardSpec("followers", "cards/03_followers.html.j2", "lime"),
    "most_viewed": CardSpec("most_viewed", "cards/04_most_viewed.html.j2", "coral"),
    "most_engaged": CardSpec("most_engaged", "cards/05_most_engaged.html.j2", "pink"),
    "different_topics": CardSpec(
        "different_topics", "cards/06_different_topics.html.j2", "sky"
    ),
    "topics": CardSpec("topics", "cards/07_topics.html.j2", "ink"),
    "readers": CardSpec("readers", "cards/08_readers.html.j2", "cream"),
    "summary": CardSpec("summary", "cards/09_summary.html.j2", "violet"),
    "make_your_own": CardSpec("make_your_own", "cards/10_make_your_own.html.j2", "ink"),
}


@dataclass
class RenderResult:
    """What a build produced."""

    html: list[Path]
    pngs: list[Path]
    pdf: Path | None
    warnings: list[str]


# --------------------------------------------------------------------------- #
# Chromium discovery
# --------------------------------------------------------------------------- #
def _chromium_candidates() -> list[str]:
    import os

    explicit = [
        os.environ.get("LINKEDIN_WRAPPED_CHROMIUM"),
        os.environ.get("CHROME_PATH"),
    ]
    globbed = sorted(
        str(path)
        for pattern in ("/opt/pw-browsers/chromium-*/chrome-linux*/chrome",)
        for path in Path("/").glob(pattern.lstrip("/"))
    )
    fixed = [
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    return [path for path in [*explicit, *globbed, *fixed] if path]


def _launch(playwright: Any) -> Any:
    """Launch Chromium, falling back to any browser already on the machine.

    ``playwright install chromium`` is the happy path; the fallbacks keep the
    renderer working in containers that ship their own Chromium.
    """
    try:
        return playwright.chromium.launch()
    except Exception as first_error:  # noqa: BLE001 - we re-raise with context
        for candidate in _chromium_candidates():
            if not Path(candidate).exists():
                continue
            try:
                return playwright.chromium.launch(executable_path=candidate)
            except Exception:  # noqa: BLE001 - retry unsandboxed, e.g. running as root
                print(
                    "Note: starting Chromium without its sandbox "
                    f"({candidate}). Only local files are rendered.",
                    file=sys.stderr,
                )
                return playwright.chromium.launch(
                    executable_path=candidate, args=["--no-sandbox"]
                )
        raise RuntimeError(
            "Could not start Chromium. Run `playwright install chromium`, or point "
            "LINKEDIN_WRAPPED_CHROMIUM at a Chrome/Chromium binary.\n"
            f"Playwright said: {first_error}"
        ) from first_error


# --------------------------------------------------------------------------- #
# Context builders
# --------------------------------------------------------------------------- #
def _bar_heights(start: int, end: int, tallest: int = 280) -> tuple[int, int]:
    high = max(start, end, 1)
    return (
        max(40, round(tallest * start / high)),
        max(40, round(tallest * end / high)),
    )


def _cloud(metrics: dict[str, Any], theme: str) -> list[dict[str, Any]]:
    terms = metrics.get("topic_cloud") or []
    if not terms:
        return []
    palette = CLOUD_PALETTES.get(theme, CLOUD_PALETTES["ink"])
    largest = 110 if len(terms) <= 10 else (94 if len(terms) <= 16 else 80)
    smallest = 32
    return [
        {
            "term": term["term"],
            "size": round(smallest + (largest - smallest) * term["weight"]),
            "color": palette[index % len(palette)],
            "count": term["count"],
        }
        for index, term in enumerate(terms)
    ]


def _join(items: list[str], conjunction: str) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} {conjunction} {items[-1]}"


def _rest_sentence(locations: list[dict[str, Any]], t: I18n) -> str:
    """"Plus Rio de Janeiro (5%), and 2% each from Lisbon and Buenos Aires."

    Built from the data, never written by hand: entries that share a percentage
    are grouped so the sentence stays short however many places there are.
    """
    rest = locations[2:8]
    if not rest:
        return ""
    conjunction = "e" if t.lang == "pt" else "and"
    each = "de cada um entre" if t.lang == "pt" else "each from"
    groups: dict[str, list[str]] = {}
    for entry in rest:
        groups.setdefault(entry["percentage_text"], []).append(entry["value"])
    parts: list[str] = []
    for percentage, values in groups.items():
        if len(values) == 1:
            parts.append(f"{values[0]} ({percentage})")
        else:
            parts.append(f"{percentage} {each} {_join(values, conjunction)}")
    return t.s("readers_plus", items=_join(parts, conjunction))


def _top_topic(metrics: dict[str, Any]) -> str:
    topics = metrics.get("topics") or []
    if not topics:
        return "—"
    repeated = [topic for topic in topics if topic["posts"] >= 2]
    return (repeated or topics)[0]["label"]


def _context_for(
    card: str, metrics: dict[str, Any], shared: dict[str, Any], t: I18n
) -> dict[str, Any]:
    highlights = metrics.get("highlights") or {}
    builders: dict[str, Callable[[], dict[str, Any]]] = {
        "cover": lambda: {},
        "reach": lambda: {},
        "followers": lambda: dict(
            zip(
                ("bar_start_h", "bar_end_h"),
                _bar_heights(metrics["followers"]["start"], metrics["followers"]["end"]),
                strict=True,
            )
        ),
        "most_viewed": lambda: {"post": highlights.get("most_viewed")},
        "most_engaged": lambda: {
            "post": highlights.get("most_engaged"),
            "second_image": next(
                (
                    post
                    for post in (highlights.get("different_topics") or [])
                    if post.get("image_src")
                ),
                None,
            ),
        },
        "different_topics": lambda: {"posts": highlights.get("different_topics") or []},
        "topics": lambda: {"cloud": _cloud(metrics, CARD_SPECS["topics"].theme)},
        "readers": lambda: _readers_context(metrics, t),
        "summary": lambda: {
            "most_viewed": highlights.get("most_viewed"),
            "top_month_label": (
                t.month_label(
                    metrics["best_month"]["year"], metrics["best_month"]["month"], "short"
                )
                if metrics.get("best_month")
                else "—"
            ),
            "top_topic_label": _top_topic(metrics),
        },
        "make_your_own": lambda: {},
    }
    return {**shared, **builders[card]()}


def _readers_context(metrics: dict[str, Any], t: I18n) -> dict[str, Any]:
    audience = (metrics.get("demographics") or {}).get("audience") or {}
    locations = audience.get("location") or []
    top = locations[:2]
    widest = max((entry["pct"] or 0) for entry in top) if top else 0
    places = [
        {
            **entry,
            "width": round(100 * (entry["pct"] or 0) / widest) if widest else 0,
        }
        for entry in top
    ]
    return {
        "places": places,
        "rest_sentence": _rest_sentence(locations, t),
        "industries": (audience.get("industry") or [])[:2],
    }


# --------------------------------------------------------------------------- #
# Assets
# --------------------------------------------------------------------------- #
def _stage_assets(root: Path, html_dir: Path) -> None:
    html_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / "templates" / "base.css", html_dir / "cards.css")
    fonts_src = root / "assets" / "fonts"
    fonts_dst = html_dir / "fonts"
    fonts_dst.mkdir(exist_ok=True)
    for font in fonts_src.glob("*.woff2"):
        shutil.copyfile(font, fonts_dst / font.name)


def _stage_images(
    metrics: dict[str, Any], config: dict[str, Any], html_dir: Path
) -> list[str]:
    """Copy configured post images next to the HTML and rewrite the references."""
    warnings: list[str] = []
    base = config.get("_base", Path.cwd())
    images_dir = html_dir / "img"
    seen: dict[str, str] = {}

    def _stage(value: str | None) -> str | None:
        if not value:
            return None
        # A remote URL is fetched by Chromium at render time, so a config file
        # someone shared with you would phone home. https and data: only.
        if str(value).startswith(("https://", "data:")):
            return str(value)
        if str(value).startswith("http://"):
            warnings.append(f"Refusing to load an image over plain http: {value}")
            return None
        if value in seen:
            return seen[value]
        source = resolve_path(value, base=base)
        if source is None or not source.is_file():
            warnings.append(f"Image not found, using a placeholder: {value}")
            return None
        images_dir.mkdir(parents=True, exist_ok=True)
        destination = images_dir / f"{len(seen):02d}{source.suffix.lower()}"
        shutil.copyfile(source, destination)
        seen[value] = f"img/{destination.name}"
        return seen[value]

    for post in metrics.get("posts") or []:
        post["image_src"] = _stage(post.get("image"))
    highlights = metrics.get("highlights") or {}
    by_id = {post["id"]: post for post in metrics.get("posts") or []}
    for key in ("most_viewed", "second_most_viewed", "most_engaged"):
        post = highlights.get(key)
        if post:
            post["image_src"] = by_id.get(post["id"], {}).get("image_src")
    for post in highlights.get("different_topics") or []:
        post["image_src"] = by_id.get(post["id"], {}).get("image_src")
    return warnings


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def render_cards(
    metrics: dict[str, Any],
    out_dir: str | Path,
    config: dict[str, Any] | None = None,
    *,
    only: Iterable[str] | None = None,
    make_pdf: bool = True,
    scale: int = 1,
) -> RenderResult:
    """Render every enabled card to PNG and merge them into one PDF."""
    config = config or {}
    root = project_root()
    out = Path(out_dir)
    html_dir = out / "html"
    cards_dir = out / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    _stage_assets(root, html_dir)

    warnings = list(metrics.get("warnings") or [])
    warnings += _stage_images(metrics, config, html_dir)

    t = I18n(config.get("lang", "en"))
    chosen = enabled_cards(config, list(only) if only else None)
    if not chosen:
        raise ValueError("No cards selected: every card is switched off.")

    avatar = resolve_path(config.get("profile_photo"), base=config.get("_base", Path.cwd()))
    avatar_src = None
    if avatar and avatar.is_file():
        destination = html_dir / f"avatar{avatar.suffix.lower()}"
        shutil.copyfile(avatar, destination)
        avatar_src = destination.name
    elif config.get("profile_photo"):
        warnings.append(f"Profile photo not found: {config['profile_photo']}")

    environment = Environment(
        loader=ChoiceLoader([FileSystemLoader(str(root / "templates"))]),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=False,
        lstrip_blocks=False,
    )

    author = config.get("author_name") or ""
    shared = {
        "t": t,
        "lang": t.lang,
        "author": author,
        "footer": config.get("footer") or author,
        "repo_url": config.get("repo_url") or "github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude",
        "avatar_src": avatar_src,
        "metrics": metrics,
        "period": metrics["period"],
        "totals": metrics["totals"],
        "followers": metrics["followers"],
        "total": len(chosen),
    }

    html_paths: list[Path] = []
    for position, card in enumerate(chosen, start=1):
        spec = CARD_SPECS[card]
        context = _context_for(card, metrics, shared, t)
        context.update({"index": position, "theme": spec.theme})
        rendered = environment.get_template(spec.template).render(**context)
        path = html_dir / f"{position:02d}_{card}.html"
        path.write_text(rendered, encoding="utf-8")
        html_paths.append(path)

    png_paths, fit_warnings = _screenshot(html_paths, cards_dir, scale=scale)
    warnings += fit_warnings

    pdf_path = _merge_pdf(png_paths, out / "linkedin-wrapped.pdf") if make_pdf and png_paths else None
    return RenderResult(html=html_paths, pngs=png_paths, pdf=pdf_path, warnings=warnings)


def _screenshot(
    html_paths: list[Path], cards_dir: Path, *, scale: int = 1
) -> tuple[list[Path], list[str]]:
    from playwright.sync_api import sync_playwright

    outputs: list[Path] = []
    warnings: list[str] = []
    with sync_playwright() as playwright:
        browser = _launch(playwright)
        try:
            page = browser.new_page(
                viewport={"width": CARD_WIDTH, "height": CARD_HEIGHT},
                device_scale_factor=scale,
            )
            for path in html_paths:
                page.goto(path.resolve().as_uri(), wait_until="load")
                page.wait_for_function("document.fonts.status === 'loaded'", timeout=20_000)
                page.wait_for_function("window.__fitted === true", timeout=20_000)
                report = page.evaluate("window.__fitReport || []")
                for item in report:
                    warnings.append(
                        f"{path.name}: {item.get('reason')} on “{item.get('text', '')}”"
                    )
                destination = cards_dir / f"{path.stem.split('_')[0]}.png"
                page.locator("#card").screenshot(path=str(destination))
                outputs.append(destination)
        finally:
            browser.close()
    return outputs, warnings


def _merge_pdf(pngs: list[Path], destination: Path) -> Path:
    """One page per card, at the card's own pixel size (96 dpi → 11.25×14.06in)."""
    from PIL import Image

    images = [Image.open(path).convert("RGB") for path in pngs]
    destination.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        destination,
        format="PDF",
        save_all=True,
        append_images=images[1:],
        resolution=96.0,
    )
    for image in images:
        image.close()
    return destination


def write_debug_context(metrics: dict[str, Any], path: str | Path) -> Path:
    """Dump the card contexts, for template debugging."""
    out = Path(path)
    out.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    return out
