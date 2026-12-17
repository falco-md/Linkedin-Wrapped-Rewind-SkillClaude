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


# --- regressions from the end-to-end test of the skill --------------------


def test_caption_credits_the_tool_instead_of_claiming_it(metrics):
    for lang in ("en", "pt"):
        text = build_caption(metrics, {}, lang)
        assert "I built" not in text and "que montei" not in text
        assert "Wilson Falco" in text


def test_the_author_can_still_say_he_built_it(metrics):
    config = {"caption": {"i_built_the_tool": True}}
    assert "I built" in build_caption(metrics, config, "en")
    assert "lido por uma ferramenta open source que montei" in build_caption(metrics, config, "pt")


def test_portuguese_credit_contracts_the_preposition(metrics):
    text = build_caption(metrics, {}, "pt")
    assert "lido pelo linkedin-wrapped" in text
    assert "por o " not in text


def test_caption_names_the_same_top_topic_as_card_nine(metrics):
    from linkedin_wrapped.topics import top_topic

    best = top_topic(metrics["topics"])
    assert best["posts"] >= 2  # the fixture has repeated topics
    text = build_caption(metrics, {}, "en")
    assert f"Topic that landed best: {best['label']} (" in text


def test_a_single_lucky_post_does_not_make_the_best_topic():
    from linkedin_wrapped.topics import top_topic

    topics = [
        {"label": "One-off", "posts": 1, "engagement_rate": 0.09},
        {"label": "Steady", "posts": 4, "engagement_rate": 0.03},
    ]
    assert top_topic(topics)["label"] == "Steady"
    assert top_topic(topics[:1])["label"] == "One-off"  # nothing repeats: fall back
    assert top_topic([]) is None


def test_caption_counts_the_cards_that_are_switched_on(metrics):
    off = {"cards": {"readers": False, "make_your_own": False}}
    en = build_caption(metrics, off, "en")
    pt = build_caption(metrics, off, "pt")
    assert "in eight cards" in en and "ten cards" not in en
    assert "em oito cards" in pt and "dez cards" not in pt
    # With the last card gone there is nothing to screenshot.
    assert "screenshot" not in en
    assert "print do último card" not in pt


def test_caption_follows_build_only(metrics):
    text = build_caption(metrics, {}, "en", only=["cover", "summary"])
    assert "in two cards" in text


def test_caption_with_every_card_still_says_ten(metrics):
    assert "in ten cards" in build_caption(metrics, {}, "en")
    assert "em dez cards" in build_caption(metrics, {}, "pt")


def test_caption_topic_label_is_translated_in_portuguese(metrics):
    from linkedin_wrapped.i18n import I18n
    from linkedin_wrapped.topics import top_topic

    best = top_topic(metrics["topics"])
    text = build_caption(metrics, {}, "pt")
    assert f"Tema que mais engajou: {I18n('pt').topic(best['label'])} (" in text


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        (None, "https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude"),
        ("github.com/someone/else", "https://github.com/someone/else"),
        ("http://github.com/someone/else", "https://github.com/someone/else"),
        ("https://github.com/someone/else", "https://github.com/someone/else"),
    ],
)
def test_clone_urls_always_carry_a_scheme(configured, expected):
    from linkedin_wrapped.config import https_url

    assert https_url(configured) == expected
