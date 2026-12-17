"""Load and validate ``config.yaml``.

Everything is optional: with no config at all the pipeline still produces ten
cards. The config exists to put a real name in the footer, pick a language,
turn cards off, and correct what the export cannot tell us (post titles,
topics, images).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

__all__ = ["load_config", "DEFAULTS", "DEFAULT_REPO_URL", "project_root", "resolve_path", "https_url"]

DEFAULT_REPO_URL = "https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude"

DEFAULTS: dict[str, Any] = {
    "author_name": "",
    "footer": "",
    "lang": "en",
    "repo_url": DEFAULT_REPO_URL,
    "profile_photo": None,
    "cards": {},
    "post_titles": {},
    "post_topics": {},
    "post_images": {},
    "topics": {},
    "caption": {},
    "enrichment_file": "private/enrichment.json",
}

#: Card ids in carousel order. Any of them can be switched off in config.yaml.
CARD_IDS = (
    "cover",
    "reach",
    "followers",
    "most_viewed",
    "most_engaged",
    "different_topics",
    "topics",
    "readers",
    "summary",
    "make_your_own",
)


def https_url(url: str | None) -> str:
    """Return ``url`` with an ``https://`` scheme.

    ``git clone github.com/owner/repo`` is read by git as a local path and
    fails, so anything printed as a clone command needs the scheme.
    """
    value = (url or DEFAULT_REPO_URL).strip()
    if value.startswith("https://"):
        return value
    if value.startswith("http://"):
        return "https://" + value[len("http://") :]
    return "https://" + value.lstrip("/")


def project_root(start: Path | None = None) -> Path:
    """Find the repo root (the directory holding ``templates/base.css``)."""
    here = (start or Path(__file__)).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "templates" / "base.css").is_file():
            return candidate
    # Installed as a wheel without the templates alongside: fall back to cwd.
    return Path.cwd()


def resolve_path(value: str | Path | None, *, base: Path) -> Path | None:
    """Resolve a config path relative to the config file's own directory."""
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path)


def _normalize_keys(mapping: Any) -> dict[str, str]:
    """Accept either a full post URL or a bare post id as the key."""
    if not isinstance(mapping, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in mapping.items():
        text = str(key).strip()
        out[text] = str(value)
        match = re.search(r"(?:share|ugcPost|activity)-(\d+)", text, re.IGNORECASE)
        if match:
            out[match.group(1)] = str(value)
    return out


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Read ``config.yaml`` if present and merge it over :data:`DEFAULTS`.

    The returned dict always carries ``_base`` (the directory paths inside it
    are relative to) so callers can resolve images without guessing.
    """
    config: dict[str, Any] = {key: (value.copy() if isinstance(value, dict) else value)
                             for key, value in DEFAULTS.items()}
    base = Path.cwd()
    if path:
        candidate = Path(path)
        if not candidate.is_file():
            raise FileNotFoundError(f"Config file not found: {candidate}")
    else:
        candidate = next(
            (p for p in (Path("config.yaml"), Path("config.yml")) if p.is_file()), None
        )
    if candidate and candidate.is_file():
        loaded = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"{candidate} must contain a YAML mapping.")
        config.update(loaded)
        base = candidate.resolve().parent

    config["post_titles"] = _normalize_keys(config.get("post_titles"))
    config["post_topics"] = _normalize_keys(config.get("post_topics"))
    config["post_images"] = _normalize_keys(config.get("post_images"))
    if config.get("lang") not in ("en", "pt"):
        raise ValueError(f"lang must be 'en' or 'pt', got {config.get('lang')!r}")
    config["footer"] = config.get("footer") or config.get("author_name") or ""
    config["_base"] = base
    config["_config_file"] = str(candidate) if candidate else None
    return config


def enabled_cards(config: dict[str, Any], only: list[str] | None = None) -> list[str]:
    """Card ids to render, in carousel order.

    ``cards:`` in the config may be a mapping of id/number to bool, or a list of
    ids. ``only`` (from ``--only``) overrides it entirely.
    """
    if only:
        wanted: list[str] = []
        for token in only:
            token = str(token).strip()
            if token.isdigit():
                position = int(token)
                if 1 <= position <= len(CARD_IDS):
                    wanted.append(CARD_IDS[position - 1])
                continue
            if token in CARD_IDS:
                wanted.append(token)
            else:
                raise ValueError(f"Unknown card {token!r}; choose from {', '.join(CARD_IDS)}.")
        return [card for card in CARD_IDS if card in wanted]

    setting = config.get("cards") or {}
    if isinstance(setting, list):
        chosen = {str(item).strip() for item in setting}
        resolved = {
            CARD_IDS[int(item) - 1] if item.isdigit() and 1 <= int(item) <= len(CARD_IDS) else item
            for item in chosen
        }
        return [card for card in CARD_IDS if card in resolved]
    if isinstance(setting, dict) and setting:
        def _on(card: str, position: int) -> bool:
            for key in (card, str(position), f"{position:02d}", position):
                if key in setting:
                    return bool(setting[key])
            return True

        return [card for position, card in enumerate(CARD_IDS, start=1) if _on(card, position)]
    return list(CARD_IDS)
