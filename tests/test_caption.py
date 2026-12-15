"""The generated LinkedIn post must carry the same numbers as the cards."""

from __future__ import annotations

import pytest

from linkedin_wrapped.caption import TEMPLATE_HASHTAGS, build_caption, build_hashtags
from linkedin_wrapped.i18n import I18n


def test_caption_repeats_the_numbers_from_metrics(metrics):
    text = build_caption(metrics, {}, "en")
    t = I18n("en")
    assert t.num(metrics["totals"]["impressions"]) in text
    assert t.num(metrics["totals"]["members_reached"]) in text
    assert t.signed(metrics["followers"]["gained"]) in text
    assert metrics["highlights"]["most_viewed"]["title"] in text


def test_template_hashtags_are_present_and_year_stamped(metrics):
    tags = build_hashtags(metrics, {}, "en")
    year = metrics["period"]["year"]
    assert f"#LinkedinRewind{year}Y" in tags
    assert "#LinkedinRewindTemplateU" in tags


def test_template_hashtags_can_be_switched_off(metrics):
    tags = build_hashtags(metrics, {"caption": {"include_template_hashtags": False}}, "en")
    assert not any(template.split("{")[0] in tag for tag in tags for template in TEMPLATE_HASHTAGS)


def test_custom_hashtags_replace_the_defaults_but_keep_the_template_tags(metrics):
    tags = build_hashtags(metrics, {"caption": {"hashtags": ["Mine", "#AlsoMine"]}}, "en")
    assert tags[:2] == ["#Mine", "#AlsoMine"]
    assert "#LinkedinRewindTemplateU" in tags


def test_hashtags_are_deduplicated(metrics):
    tags = build_hashtags(metrics, {"caption": {"hashtags": ["Same", "Same"]}}, "en")
    assert tags.count("#Same") == 1


def test_portuguese_caption_uses_portuguese_numbers_and_tags(metrics):
    text = build_caption(metrics, {}, "pt")
    assert "42.813" in text  # pt-BR thousands separator
    assert "#RetrospectivaLinkedIn" in text
    assert "retrospectiva" in text.lower()


def test_caption_links_the_repo_from_config(metrics):
    text = build_caption(metrics, {"repo_url": "github.com/someone/else"}, "en")
    assert "github.com/someone/else" in text


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_caption_ends_with_hashtags(metrics, lang):
    text = build_caption(metrics, {}, lang).strip()
    assert text.splitlines()[-1].startswith("#")
