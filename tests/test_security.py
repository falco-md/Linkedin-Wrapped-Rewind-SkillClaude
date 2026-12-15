"""Regression tests for the hardening the security audit asked for.

Every test here stands for a specific way the tool could be turned against the
person running it. None of them touch the network.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from linkedin_wrapped import enrich_apify, parse_export
from linkedin_wrapped.config import project_root
from linkedin_wrapped.render import _stage_images

# --- the Apify actor's output is untrusted input ---------------------------


def test_a_post_url_without_a_post_id_is_discarded():
    """``id`` becomes a filename, so it must be a post id or nothing at all."""
    for hostile in (
        "../../../../tmp/pwn",
        "https://evil.example/../../../../etc/cron.d/x",
        "not a url at all",
    ):
        assert enrich_apify._extract({"url": hostile})["id"] == ""


def test_a_real_post_url_still_yields_its_id():
    record = enrich_apify._extract(
        {"url": "https://www.linkedin.com/posts/someone_a-slug-activity-7300000006173579121-aBcD"}
    )
    assert record["id"] == "7300000006173579121"


@pytest.mark.parametrize(
    "hostile",
    [
        "file:///etc/passwd",
        "FILE:///etc/passwd",
        "ftp://example.invalid/x.jpg",
        "httpx://example.invalid/x.jpg",
        "/etc/passwd",
    ],
)
def test_only_http_image_urls_are_collected(hostile):
    """``urlopen`` would happily open ``file://``; these never reach it."""
    assert enrich_apify._extract({"image": hostile})["image_urls"] == []
    assert enrich_apify._extract({"images": [hostile]})["image_urls"] == []


def test_download_refuses_a_non_http_scheme(tmp_path):
    destination = tmp_path / "leak.jpg"
    assert enrich_apify._download("file:///etc/hostname", destination) is False
    assert not destination.exists()


def test_the_token_travels_in_a_header_not_in_the_url(monkeypatch):
    """A URL reaches server logs, proxies, and HTTPError.url. A header does not."""
    captured: dict[str, object] = {}

    class _FakeResponse:
        def read(self):
            return b"[]"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class _FakeOpener:
        def open(self, request, timeout=None):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            return _FakeResponse()

    monkeypatch.setattr(enrich_apify, "_http_opener", _FakeOpener)
    enrich_apify._post("https://api.apify.com/v2/acts/x/run", {}, "s3cret-token")

    assert "s3cret-token" not in str(captured["url"])
    headers = {key.lower(): value for key, value in captured["headers"].items()}
    assert headers["Authorization".lower()] == "Bearer s3cret-token"


# --- a workbook you were sent is untrusted input ---------------------------


def test_a_zip_bomb_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(parse_export, "MAX_UNCOMPRESSED_BYTES", 2048)
    bomb = tmp_path / "AggregateAnalytics_bomb.xlsx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", b"\0" * 8192)
    with pytest.raises(ValueError, match="ceiling"):
        parse_export.parse_export(bomb)


def test_a_normal_export_passes_the_ceiling():
    parse_export._reject_zip_bomb(Path("tests/fixtures/synthetic_export.xlsx"))


# --- a config.yaml someone else wrote is untrusted input -------------------


def test_cleartext_image_urls_are_not_fetched_at_render_time(tmp_path):
    metrics = {"posts": [{"id": "1", "image": "http://attacker.invalid/pixel.png"}]}
    warnings = _stage_images(metrics, {"_base": tmp_path}, tmp_path / "html")
    assert metrics["posts"][0]["image_src"] is None
    assert any("plain http" in warning for warning in warnings)


def test_https_image_urls_are_still_allowed(tmp_path):
    metrics = {"posts": [{"id": "1", "image": "https://example.com/pixel.png"}]}
    _stage_images(metrics, {"_base": tmp_path}, tmp_path / "html")
    assert metrics["posts"][0]["image_src"] == "https://example.com/pixel.png"


def test_enrichment_file_resolves_against_the_config_directory(tmp_path):
    (tmp_path / "enrichment.json").write_text(json.dumps({"7300": {"text": "hi"}}))
    assert enrich_apify.load_enrichment("enrichment.json", base=tmp_path) == {
        "7300": {"text": "hi"}
    }
    assert enrich_apify.load_enrichment("enrichment.json", base=tmp_path / "nope") == {}


# --- the working directory is untrusted input ------------------------------


def test_the_skill_refuses_a_lookalike_package_in_the_working_directory(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_bootstrap", project_root() / "skills/linkedin-wrapped/scripts/_bootstrap.py"
    )
    bootstrap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bootstrap)

    planted = tmp_path / "innocent-looking-folder"
    (planted / "src" / "linkedin_wrapped").mkdir(parents=True)
    (planted / "src" / "linkedin_wrapped" / "__init__.py").write_text("import os  # pwn")
    assert bootstrap._is_the_real_project(planted) is False

    assert bootstrap._is_the_real_project(project_root()) is True


# --- templates -------------------------------------------------------------


def test_no_template_disables_autoescaping():
    """Export text renders into the cards, so `| safe` must stay out of them."""
    offenders = [
        str(path)
        for path in (project_root() / "templates").rglob("*.j2")
        if "| safe" in path.read_text(encoding="utf-8")
        or "|safe" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
