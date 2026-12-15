"""Parser tests, all against the synthetic fixture."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from linkedin_wrapped.parse_export import (
    MissingSheetError,
    hashtags_from_url,
    parse_export,
    title_from_url,
    to_date,
    to_int,
    to_percentage,
)

SENTENCE_URL = (
    "https://www.linkedin.com/posts/sam-rivera-demo_"
    "a-national-plan-for-physician-scientists-is-overdue-share-7300000000000000001-Ab01"
)
HASHTAG_URL = (
    "https://www.linkedin.com/posts/sam-rivera-demo_"
    "publichealth-burncare-globalhealth-ugcPost-7300000000000000002-Ab02"
)


# --------------------------------------------------------------------------- #
# Scalar coercion
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("31572", 31572),
        ("31,572", 31572),
        (" 1 234 ", 1234),
        ("-4", -4),  # LinkedIn retractions arrive as negative engagements
        ("(7)", -7),
        ("", None),
        (None, None),
        ("n/a", None),
        (42, 42),
        ("1.234", 1234),  # localized thousands separator
    ],
)
def test_to_int(raw, expected):
    assert to_int(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12/16/2025", date(2025, 12, 16)),
        ("7/4/2026", date(2026, 7, 4)),
        ("25/12/2026", date(2026, 12, 25)),  # day-first fallback
        ("2026-07-15", date(2026, 7, 15)),
        ("", None),
        ("not a date", None),
    ],
)
def test_to_date(raw, expected):
    assert to_date(raw) == expected


def test_to_percentage_keeps_less_than_one_as_text():
    """"< 1%" must never become 0.5% or 1%: LinkedIn did not say which."""
    text, number = to_percentage("< 1%")
    assert text == "< 1%"
    assert number is None


@pytest.mark.parametrize(
    ("raw", "expected"), [("2%", 0.02), ("20%", 0.20), ("2.5%", 0.025), ("", None)]
)
def test_to_percentage_numbers(raw, expected):
    assert to_percentage(raw)[1] == expected


# --------------------------------------------------------------------------- #
# Titles from slugs
# --------------------------------------------------------------------------- #
def test_title_from_sentence_slug():
    assert title_from_url(SENTENCE_URL) == "A national plan for physician scientists is overdue"


def test_title_from_hashtag_slug():
    assert title_from_url(HASHTAG_URL) == "#publichealth #burncare #globalhealth"
    assert hashtags_from_url(HASHTAG_URL) == ["#publichealth", "#burncare", "#globalhealth"]
    assert hashtags_from_url(SENTENCE_URL) == []


def test_title_override_by_url_and_by_id():
    assert title_from_url(SENTENCE_URL, {SENTENCE_URL: "Custom"}) == "Custom"
    assert title_from_url(SENTENCE_URL, {"7300000000000000001": "By id"}) == "By id"


def test_title_of_unparseable_url():
    assert title_from_url("https://example.com/nothing") == "Untitled post"


# --------------------------------------------------------------------------- #
# Workbook structure
# --------------------------------------------------------------------------- #
def test_period_and_totals(export):
    assert export.period_start == date(2025, 12, 16)
    assert export.period_end == date(2026, 12, 15)
    assert export.days == 365
    assert export.total_impressions == sum(point.impressions for point in export.engagement)
    assert export.total_members_reached > 0


def test_engagement_series_can_go_negative(export):
    """A day of retractions must survive as a negative, not be clamped to 0."""
    negatives = [point for point in export.engagement if point.engagements < 0]
    assert negatives, "fixture should contain a negative engagement day"
    total = sum(point.engagements for point in export.engagement)
    assert total == sum(p.engagements for p in export.engagement)
    assert total > 0  # one bad day does not flip the year


def test_followers_sheet(export):
    assert export.followers_total > 0
    assert len(export.followers_daily) == 365
    assert export.followers_total_date == date(2026, 12, 16)


def test_top_posts_lists_have_different_lengths_and_merge_by_url(export):
    """The engagements ranking and the impressions ranking are not the same set."""
    only_impressions = [
        post for post in export.posts if post.impressions and post.engagements is None
    ]
    assert only_impressions, "a post ranked on impressions but with no engagements"
    assert all(post.url for post in export.posts)
    assert len({post.post_id for post in export.posts}) == len(export.posts)


def test_posts_published_before_the_window_are_excluded_from_period(export):
    older = [
        post
        for post in export.posts
        if post.publish_date and post.publish_date < export.period_start
    ]
    assert older, "fixture should contain a post published before the window"
    assert all(post not in export.posts_in_period() for post in older)
    # ...but the year totals still come from ENGAGEMENT/DISCOVERY, untouched.
    assert export.total_impressions == sum(p.impressions for p in export.engagement)


def test_demographics_parsed_with_categories(export):
    categories = {entry.category for entry in export.audience}
    assert {"location", "industry", "seniority"} <= categories
    assert any(entry.pct_num is None for entry in export.audience)
    assert any(entry.pct_num == 0.21 for entry in export.audience)


def test_content_demographics_reach_beyond_the_follower_base(export):
    audience_places = {entry.value for entry in export.audience if entry.category == "location"}
    content_places = {entry.value for entry in export.content if entry.category == "location"}
    assert content_places - audience_places


def test_portuguese_sheet_names_parse_identically(export, export_path_pt):
    other = parse_export(export_path_pt)
    assert other.total_impressions == export.total_impressions
    assert other.days == export.days
    assert len(other.posts) == len(export.posts)
    assert {entry.category for entry in other.audience} == {
        entry.category for entry in export.audience
    }


def test_missing_required_sheet_raises_a_useful_error(tmp_path: Path):
    workbook = Workbook()
    workbook.active.title = "SOMETHING ELSE"
    broken = tmp_path / "AggregateAnalytics_broken.xlsx"
    workbook.save(broken)
    with pytest.raises(MissingSheetError) as error:
        parse_export(broken)
    assert "DISCOVERY" in str(error.value)


def test_find_export_accepts_a_directory(export_path: Path):
    assert parse_export(export_path.parent).source_path == export_path


def test_missing_export_raises_file_not_found(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        parse_export(tmp_path)
