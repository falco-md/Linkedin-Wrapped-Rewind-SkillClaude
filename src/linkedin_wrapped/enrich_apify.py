"""Optional enrichment: post text and images via Apify. Off by default.

The core pipeline never needs this. The LinkedIn export carries no post text
and no images, so titles come from URL slugs and the picture frames are
placeholders. If you want the real thing, this module asks the Apify actor
``harvestapi/linkedin-profile-posts`` (no LinkedIn cookies, no login) for your
*own* posts and caches the images locally.

Rules this module keeps, by design and not by configuration:

* only your own posts are fetched - the URLs come from your own export;
* comments and reactions are never scraped, so no one else's name is collected;
* images are downloaded immediately, because ``media.licdn.com`` URLs expire;
* nothing leaves the machine unless you run this command yourself, with your
  own ``APIFY_TOKEN``.

Apify bills per post returned, so ``--dry-run`` tells you the cost first.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

__all__ = ["enrich", "EnrichResult", "load_enrichment"]

ACTOR = "harvestapi~linkedin-profile-posts"
API_ROOT = "https://api.apify.com/v2"
#: Published pay-per-event price for one post result, for the dry-run estimate.
USD_PER_POST = 0.002
TIMEOUT = 300
#: Hard ceiling for one downloaded image. The URLs come from a third party, so
#: a hostile host must not be able to fill the disk.
MAX_IMAGE_BYTES = 20 * 1024 * 1024
#: Suffixes we are willing to write. Anything else becomes ``.jpg``.
ALLOWED_IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})


@dataclass
class EnrichResult:
    ok: bool
    message: str
    path: Path | None = None
    posts: int = 0
    images: int = 0
    warnings: list[str] = field(default_factory=list)


def _read_dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("'\"")
    return values


def _token() -> str | None:
    token = os.environ.get("APIFY_TOKEN")
    if token:
        return token
    for candidate in (Path(".env"), Path.cwd() / ".env"):
        token = _read_dotenv(candidate).get("APIFY_TOKEN")
        if token:
            return token
    return None


def _http_opener() -> urllib.request.OpenerDirector:
    """An opener that speaks HTTP(S) only.

    ``urllib.request.urlopen`` installs ``FileHandler`` and ``FTPHandler``, so a
    bare ``urlopen`` on a string from someone else's API will happily open
    ``file:///home/you/.ssh/id_rsa``. This opener simply has no such handler.
    """
    opener = urllib.request.OpenerDirector()
    for handler in (
        urllib.request.ProxyHandler(),
        urllib.request.HTTPHandler(),
        urllib.request.HTTPSHandler(),
        urllib.request.HTTPRedirectHandler(),
        urllib.request.HTTPErrorProcessor(),
    ):
        opener.add_handler(handler)
    return opener


def _post(url: str, payload: dict[str, Any], token: str) -> Any:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            # The token goes in a header, never in the query string: a URL is
            # written to server logs, to any intercepting proxy, and onto
            # urllib's HTTPError.url, where a printed traceback would leak it.
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with _http_opener().open(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _download(url: str, destination: Path) -> bool:
    """Fetch one image over HTTP(S), with a size ceiling.

    Treated as untrusted input throughout: the actor chooses these URLs, not us.
    """
    if not url.lower().startswith(("http://", "https://")):
        return False
    try:
        with _http_opener().open(url, timeout=60) as response:
            payload = response.read(MAX_IMAGE_BYTES + 1)
    except (urllib.error.URLError, OSError, ValueError):
        return False
    if len(payload) > MAX_IMAGE_BYTES:
        return False
    try:
        destination.write_bytes(payload)
    except OSError:
        return False
    return True


def _first_sentence(text: str, limit: int = 160) -> str:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return ""
    match = re.search(r"(?<=[.!?])\s", cleaned)
    sentence = cleaned[: match.start() + 1] if match else cleaned
    return sentence if len(sentence) <= limit else cleaned[: limit - 1].rstrip() + "…"


def _extract(item: dict[str, Any]) -> dict[str, Any]:
    """Pull the few fields the cards use out of one actor result."""
    text = item.get("content") or item.get("text") or item.get("postText") or ""
    images: list[str] = []
    for key in ("images", "media", "postImages", "attachments"):
        value = item.get(key)
        if isinstance(value, list):
            for entry in value:
                candidate = (
                    entry.get("url") or entry.get("image") or entry.get("src")
                    if isinstance(entry, dict)
                    else entry
                )
                if isinstance(candidate, str) and candidate.lower().startswith(
                    ("http://", "https://")
                ):
                    images.append(candidate)
    single = item.get("image")
    if isinstance(single, str) and single.lower().startswith(("http://", "https://")):
        images.append(single)
    url = item.get("linkedinUrl") or item.get("url") or item.get("postUrl") or ""
    match = re.search(r"(?:share|ugcPost|activity)[-:](\d+)", str(url), re.IGNORECASE)
    return {
        # A real post id or nothing. This value becomes a filename and a key in
        # enrichment.json, so the raw URL must never stand in for it.
        "id": match.group(1) if match else "",
        "url": url,
        "text": text,
        "excerpt": _first_sentence(text),
        "image_urls": list(dict.fromkeys(images)),
        "reactions_by_type": item.get("reactionsByType") or item.get("reactionTypeCounts") or {},
    }


def enrich(
    metrics: dict[str, Any],
    *,
    out_dir: Path,
    cache_dir: Path,
    max_posts: int = 50,
    dry_run: bool = False,
) -> EnrichResult:
    """Fetch text and images for the posts in ``metrics`` and cache them."""
    urls = [post["url"] for post in (metrics.get("posts") or []) if post.get("url")][:max_posts]
    if not urls:
        return EnrichResult(False, "No post URLs in this export - nothing to enrich.")

    if dry_run:
        cost = len(urls) * USD_PER_POST
        return EnrichResult(
            True,
            f"Would ask Apify for {len(urls)} posts (~${cost:.2f} at "
            f"${USD_PER_POST}/post, plus a few cents to start the actor). "
            "Re-run without --dry-run to do it.",
            posts=len(urls),
        )

    token = _token()
    if not token:
        return EnrichResult(
            False,
            "APIFY_TOKEN is not set. Put it in .env (see .env.example) or export it. "
            "Enrichment is optional - the carousel builds fine without it.",
        )

    payload = {
        "targetUrls": urls,
        "maxPosts": max_posts,
        # Never collect other people's comments or reactions.
        "scrapeComments": False,
        "scrapeReactions": False,
        "includeReposts": True,
        "includeQuotePosts": True,
    }
    endpoint = f"{API_ROOT}/acts/{ACTOR}/run-sync-get-dataset-items"
    try:
        items = _post(endpoint, payload, token)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        return EnrichResult(False, f"Apify returned HTTP {error.code}: {detail}")
    except urllib.error.URLError as error:
        return EnrichResult(False, f"Could not reach Apify: {error.reason}")

    if not isinstance(items, list):
        return EnrichResult(False, f"Unexpected response from Apify: {str(items)[:200]}")

    cache_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    enrichment: dict[str, Any] = {}
    images_saved = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        record = _extract(item)
        if not record["id"]:
            continue
        # licdn URLs carry an expiry (?e=...), so persist the bytes right away.
        local: list[str] = []
        for position, image_url in enumerate(record.pop("image_urls")[:3]):
            suffix = Path(urllib.parse.urlparse(image_url).path).suffix.lower()
            if suffix not in ALLOWED_IMAGE_SUFFIXES:
                suffix = ".jpg"
            destination = cache_dir / f"{record['id']}_{position}{suffix}"
            if destination.resolve().parent != cache_dir.resolve():
                warnings.append(f"Refused an image path outside the cache for {record['id']}.")
                continue
            if destination.exists() or _download(image_url, destination):
                local.append(str(destination))
                images_saved += 1
            else:
                warnings.append(f"Could not download an image for post {record['id']}.")
        record["images"] = local
        record["image"] = local[0] if local else None
        enrichment[record["id"]] = record

    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "enrichment.json"
    destination.write_text(
        json.dumps(enrichment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return EnrichResult(
        True,
        f"Enriched {len(enrichment)} posts and cached {images_saved} images → {destination}",
        path=destination,
        posts=len(enrichment),
        images=images_saved,
        warnings=warnings,
    )


def load_enrichment(path: str | Path | None, *, base: Path | None = None) -> dict[str, Any]:
    """Read an ``enrichment.json`` if it exists; otherwise return ``{}``.

    ``base`` is the config file's own directory, so a relative path here means
    the same thing it means for ``post_images`` and ``profile_photo``.
    """
    if not path:
        return {}
    candidate = Path(path).expanduser()
    if not candidate.is_absolute() and base is not None:
        candidate = base / candidate
    if not candidate.is_file():
        return {}
    try:
        loaded = json.loads(candidate.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return loaded if isinstance(loaded, dict) else {}
