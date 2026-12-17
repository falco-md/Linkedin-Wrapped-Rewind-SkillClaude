"""End-to-end render test. Skipped automatically when Chromium is unavailable."""

from __future__ import annotations

import pytest

from linkedin_wrapped.config import load_config
from linkedin_wrapped.render import CARD_HEIGHT, CARD_WIDTH, render_cards


def _chromium_available() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        from linkedin_wrapped.render import _launch

        with sync_playwright() as playwright:
            _launch(playwright).close()
        return True
    except Exception:  # noqa: BLE001 - this is exactly the "cannot render" case
        return False


pytestmark = pytest.mark.skipif(
    not _chromium_available(),
    reason="Chromium not installed; run `playwright install chromium`.",
)


LAYOUT_FLAGS = ("width", "lines", "outside-frame", "cloud-overflow", "behind-image")


@pytest.fixture(scope="module")
def built(metrics, tmp_path_factory):
    out = tmp_path_factory.mktemp("build")
    config = {**load_config(None), "author_name": "Sam Rivera, MD", "lang": "en"}
    return render_cards(metrics, out, config), out


def test_ten_cards_at_the_right_size(built):
    from PIL import Image

    result, _out = built
    assert len(result.pngs) == 10
    for path in result.pngs:
        with Image.open(path) as image:
            assert image.size == (CARD_WIDTH, CARD_HEIGHT)


def test_pdf_has_one_page_per_card(built):
    result, _out = built
    assert result.pdf and result.pdf.is_file()
    header = result.pdf.read_bytes()
    assert header.startswith(b"%PDF")
    assert header.count(b"/Type /Page\n") >= 10 or header.count(b"/Type /Page") >= 10


def test_nothing_is_clipped_or_overflowing(built):
    """The in-page fitter reports any text it could not fit; there should be none."""
    result, _out = built
    layout_problems = [
        warning
        for warning in result.warnings
        if any(flag in warning for flag in LAYOUT_FLAGS)
    ]
    assert layout_problems == [], layout_problems


def test_disabled_cards_renumber_the_counter(metrics, tmp_path):
    config = {**load_config(None), "author_name": "Sam Rivera, MD"}
    result = render_cards(metrics, tmp_path, config, only=["cover", "summary"], make_pdf=False)
    assert len(result.pngs) == 2
    assert "02 / 02" in result.html[1].read_text(encoding="utf-8")


def test_portuguese_cards_use_portuguese_numbers(metrics, tmp_path):
    config = {**load_config(None), "author_name": "Sam Rivera, MD", "lang": "pt"}
    result = render_cards(metrics, tmp_path, config, only=["reach"], make_pdf=False)
    html = result.html[0].read_text(encoding="utf-8")
    assert "42.813" in html  # pt-BR thousands separator
    assert "Meus posts apareceram" in html


def test_portuguese_cards_fit_too(metrics, tmp_path):
    """Portuguese runs longer than English; card 05 used to hide its rate."""
    config = {**load_config(None), "author_name": "Sam Rivera, MD", "lang": "pt"}
    result = render_cards(metrics, tmp_path, config, make_pdf=False)
    layout_problems = [w for w in result.warnings if any(f in w for f in LAYOUT_FLAGS)]
    assert layout_problems == [], layout_problems


def test_text_behind_an_image_frame_is_reported(metrics, tmp_path):
    """Widen card 05's sentence back over the image stack: the fitter must say so."""
    from playwright.sync_api import sync_playwright

    from linkedin_wrapped.render import _launch

    config = {**load_config(None), "lang": "pt"}
    result = render_cards(metrics, tmp_path, config, only=["most_engaged"], make_pdf=False)
    original = result.html[0]
    html = original.read_text(encoding="utf-8")
    assert "max-width:540px" in html
    widened = original.with_name("widened.html")
    widened.write_text(html.replace("max-width:540px", "max-width:900px"), encoding="utf-8")

    with sync_playwright() as playwright:
        browser = _launch(playwright)
        page = browser.new_page(viewport={"width": CARD_WIDTH, "height": CARD_HEIGHT})
        page.goto(widened.resolve().as_uri(), wait_until="load")
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.wait_for_function("window.__fitted === true")
        report = page.evaluate("window.__fitReport")
        browser.close()
    assert any(item["reason"] == "behind-image" for item in report), report


def test_make_your_own_card_prints_a_cloneable_url(metrics, tmp_path):
    config = {**load_config(None), "repo_url": "github.com/someone/else"}
    result = render_cards(metrics, tmp_path, config, only=["make_your_own"], make_pdf=False)
    assert "git clone https://github.com/someone/else" in result.html[0].read_text(encoding="utf-8")


def test_portuguese_cards_translate_built_in_topics(metrics, tmp_path):
    from linkedin_wrapped.i18n import I18n
    from linkedin_wrapped.topics import top_topic

    config = {**load_config(None), "lang": "pt"}
    result = render_cards(metrics, tmp_path, config, only=["summary"], make_pdf=False)
    from markupsafe import escape

    best = top_topic(metrics["topics"])
    label = str(escape(I18n("pt").topic(best["label"])))
    assert label in result.html[0].read_text(encoding="utf-8")
