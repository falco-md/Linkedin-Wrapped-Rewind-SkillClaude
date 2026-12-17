"""Metrics tests: every number a card can show is checked here."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from linkedin_wrapped.i18n import I18n
from linkedin_wrapped.metrics import compute_metrics, write_metrics
from linkedin_wrapped.topics import build_topic_cloud, classify, summarize_topics


# --------------------------------------------------------------------------- #
# Totals
# --------------------------------------------------------------------------- #
def test_totals_come_from_the_right_sheets(export, metrics):
    totals = metrics["totals"]
    assert totals["impressions"] == export.total_impressions
    assert totals["members_reached"] == export.total_members_reached
    assert totals["engagements"] == sum(point.engagements for point in export.engagement)
    assert totals["new_followers"] == sum(day.new_followers for day in export.followers_daily)


def test_engagement_rate_is_engagements_over_impressions(metrics):
    totals = metrics["totals"]
    assert totals["engagement_rate"] == pytest.approx(
        totals["engagements"] / totals["impressions"]
    )


def test_posts_counted_only_inside_the_window(export, metrics):
    assert metrics["totals"]["posts"] == len(export.posts_in_period())
    assert metrics["totals"]["posts"] < len(export.posts)
    assert metrics["totals"]["posts_per_month"] == pytest.approx(
        metrics["totals"]["posts"] / (365 / 30.4375), rel=1e-6
    )


# --------------------------------------------------------------------------- #
# Followers
# --------------------------------------------------------------------------- #
def test_followers_start_is_end_minus_gained(metrics):
    followers = metrics["followers"]
    assert followers["start"] == followers["end"] - followers["gained"]
    assert followers["growth_pct"] == pytest.approx(followers["gained"] / followers["start"])


def test_cumulative_series_is_anchored_the_day_before_the_window(metrics):
    series = metrics["followers"]["series"]
    assert len(series) == 366  # 365 days plus the anchor
    assert series[0]["total"] == metrics["followers"]["start"]
    assert series[-1]["total"] == metrics["followers"]["end"]
    assert date.fromisoformat(series[0]["date"]) == date.fromisoformat(
        metrics["period"]["start"]
    ) - timedelta(days=1)
    assert all(
        later["total"] >= earlier["total"]
        for earlier, later in zip(series, series[1:], strict=False)
    )


# --------------------------------------------------------------------------- #
# Months
# --------------------------------------------------------------------------- #
def test_monthly_covers_every_month_and_flags_partial_ones(metrics):
    months = metrics["monthly"]
    assert len(months) == 13  # Dec 2025 .. Dec 2026, both partial
    partial = [month["key"] for month in months if month["partial"]]
    assert partial == ["2025-12", "2026-12"]
    assert sum(month["impressions"] for month in months) == metrics["totals"]["impressions"]
    assert sum(month["new_followers"] for month in months) == metrics["totals"]["new_followers"]


def test_best_month_is_the_peak_and_knows_its_share(metrics):
    best = metrics["best_month"]
    assert best["engagements"] == max(month["engagements"] for month in metrics["monthly"])
    assert best["share_of_year_engagements"] == pytest.approx(
        best["engagements"] / metrics["totals"]["engagements"]
    )


def test_quiet_months_are_complete_months_with_no_posts(metrics):
    quiet = metrics["quiet_months"]
    assert [month["key"] for month in quiet] == ["2026-09"]
    month = quiet[0]
    assert month["impressions"] > 0  # old posts keep working while you are away
    assert month["impressions_per_day"] == pytest.approx(month["impressions"] / month["days"])


# --------------------------------------------------------------------------- #
# Halves
# --------------------------------------------------------------------------- #
def test_halves_split_the_window_and_compare_follower_efficiency(metrics):
    halves = metrics["halves"]
    first, second = halves["first"], halves["second"]
    assert first["days"] + second["days"] == metrics["period"]["days"]
    assert abs(first["days"] - second["days"]) <= 1
    assert first["impressions"] + second["impressions"] == metrics["totals"]["impressions"]
    for half in (first, second):
        assert half["followers_per_thousand_impressions"] == pytest.approx(
            half["new_followers"] * 1000 / half["impressions"]
        )
    assert halves["followers_change_pct"] == pytest.approx(
        (second["new_followers"] - first["new_followers"]) / first["new_followers"]
    )


# --------------------------------------------------------------------------- #
# Posts and highlights
# --------------------------------------------------------------------------- #
def test_most_viewed_and_most_engaged_are_the_actual_maxima(metrics):
    in_window = [post for post in metrics["posts"] if post["in_period"]]
    highlights = metrics["highlights"]
    assert highlights["most_viewed"]["impressions"] == max(
        post["impressions"] for post in in_window if post["impressions"]
    )
    assert highlights["most_engaged"]["engagements"] == max(
        post["engagements"] for post in in_window if post["engagements"]
    )
    assert highlights["second_most_viewed"]["impressions"] <= (
        highlights["most_viewed"]["impressions"]
    )


def test_rate_vs_average_drives_the_comparison_sentence(metrics):
    post = metrics["highlights"]["most_engaged"]
    assert post["rate_vs_average"] == pytest.approx(
        post["engagement_rate"] / metrics["totals"]["engagement_rate"]
    )
    # The sentence is generated from that ratio, never hand-written.
    assert I18n("en").comparison(post["rate_vs_average"]) == "twice my yearly average"
    assert I18n("en").comparison(1.0) == "right on my yearly average"
    assert I18n("en").comparison(5.0) == "5.0× my yearly average"


def test_card_six_shows_two_posts_from_different_topics(metrics):
    chosen = metrics["highlights"]["different_topics"]
    assert len(chosen) == 2
    assert chosen[0]["topic"] != chosen[1]["topic"]
    spotlit = {
        metrics["highlights"]["most_viewed"]["id"],
        metrics["highlights"]["most_engaged"]["id"],
    }
    assert not spotlit & {post["id"] for post in chosen}
    assert all(post["impressions_rank"] >= 2 for post in chosen)


def test_engagement_rate_per_post(metrics):
    for post in metrics["posts"]:
        if post["impressions"] and post["engagements"] is not None:
            assert post["engagement_rate"] == pytest.approx(
                post["engagements"] / post["impressions"]
            )
        else:
            assert post["engagement_rate"] is None


# --------------------------------------------------------------------------- #
# Topics
# --------------------------------------------------------------------------- #
def test_topic_summary_uses_aggregate_rate_and_median_impressions(metrics):
    for topic in metrics["topics"]:
        assert topic["posts"] >= 1
        if topic["impressions"]:
            assert topic["engagement_rate"] == pytest.approx(
                topic["engagements"] / topic["impressions"]
            )
    assert sum(topic["posts"] for topic in metrics["topics"]) == metrics["totals"]["posts"]


def test_topic_overrides_win_over_keyword_rules():
    label, _colour = classify("anything at all", key="123", overrides={"123": "Milestones"})
    assert label == "Milestones"


def test_classification_falls_back_when_nothing_matches():
    assert classify("zzz qqq", fallback="Other")[0] == "Other"


def test_topic_cloud_is_weighted_and_free_of_slug_noise(metrics):
    cloud = metrics["topic_cloud"]
    assert cloud, "the cloud should not be empty"
    assert cloud[0]["weight"] == 1.0
    assert all(0 < term["weight"] <= 1 for term in cloud)
    terms = {term["term"] for term in cloud}
    assert "Acro" not in terms  # naive plural-stripping used to produce this
    assert not terms & {"The", "And", "Across", "Whole"}


def test_cloud_counts_each_term_once_per_post():
    posts = [
        {"title": "data data data about data", "hashtags": [], "impressions": 10},
        {"title": "more data", "hashtags": [], "impressions": 5},
    ]
    cloud = {term["term"]: term["count"] for term in build_topic_cloud(posts)}
    assert cloud["Data"] == 2


def test_summarize_topics_handles_posts_with_no_impressions():
    summary = summarize_topics([{"topic": "X", "impressions": 0, "engagements": 0}])
    assert summary[0]["median_impressions"] == 0
    assert summary[0]["engagement_rate"] is None


# --------------------------------------------------------------------------- #
# Demographics
# --------------------------------------------------------------------------- #
def test_demographics_are_grouped_and_sorted_with_unknowns_last(metrics):
    locations = metrics["demographics"]["audience"]["location"]
    known = [entry["pct"] for entry in locations if entry["pct"] is not None]
    assert known == sorted(known, reverse=True)
    assert locations[-1]["pct"] is None
    assert locations[-1]["percentage_text"] == "< 1%"


def test_out_of_network_terms_are_viewers_who_do_not_follow(metrics):
    terms = metrics["demographics"]["out_of_network_terms"]
    assert terms
    followers = {
        entry["value"]
        for rows in metrics["demographics"]["audience"].values()
        for entry in rows
    }
    assert all(term["value"] not in followers for term in terms)


# --------------------------------------------------------------------------- #
# Payload
# --------------------------------------------------------------------------- #
def test_metrics_json_round_trips(metrics, tmp_path):
    path = write_metrics(metrics, tmp_path / "metrics.json")
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1


def test_config_overrides_titles_images_and_topics(export):
    post_id = export.posts_in_period()[0].post_id
    payload = compute_metrics(
        export,
        {
            "post_titles": {post_id: "A title I chose"},
            "post_topics": {post_id: "Milestones"},
            "post_images": {post_id: "private/photo.png"},
        },
    )
    post = next(item for item in payload["posts"] if item["id"] == post_id)
    assert post["title"] == "A title I chose"
    assert post["topic"] == "Milestones"
    assert post["image"] == "private/photo.png"


def test_custom_topic_rules_replace_the_defaults(export):
    payload = compute_metrics(
        export,
        {"topics": {"rules": [{"label": "Everything", "keywords": ["a", "the", "my", "we"]}]}},
    )
    labels = {topic["label"] for topic in payload["topics"]}
    assert labels <= {"Everything", "Other"}


# --- Portuguese posts ---------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Mapeando internacoes por queimaduras em todo o estado", "Public health"),
        ("Nosso artigo foi publicado hoje", "Milestones"),
        ("Estamos contratando bolsista de pesquisa", "Jobs & mentorship"),
        ("Cinco gráficos que explicam nossos dados", "Data & visuals"),
        ("#ensaiosclinicos #randomizacao #protocolo", "Trials & protocols"),
    ],
)
def test_portuguese_slugs_are_classified(title, expected):
    from linkedin_wrapped.topics import classify

    hashtags = [word for word in title.split() if word.startswith("#")]
    assert classify(title, hashtags)[0] == expected


def test_portuguese_stopwords_stay_out_of_the_cloud():
    from linkedin_wrapped.topics import build_topic_cloud

    posts = [
        {"title": "O que aprendi com uma revisão para a revista", "hashtags": [], "impressions": 10},
        {"title": "Por que os dados de queimaduras são do SUS", "hashtags": [], "impressions": 10},
    ]
    terms = {entry["term"].lower() for entry in build_topic_cloud(posts)}
    assert not terms & {"que", "uma", "para", "por", "dos", "são", "sao"}


def test_built_in_topic_labels_are_translated_for_portuguese_cards():
    from linkedin_wrapped.i18n import I18n

    t = I18n("pt")
    assert t.topic("Milestones") == "Conquistas"
    assert t.topic("Other") == "Outros"
    assert t.topic("Ensaios clínicos") == "Ensaios clínicos"  # user labels untouched
    assert I18n("en").topic("Milestones") == "Milestones"
