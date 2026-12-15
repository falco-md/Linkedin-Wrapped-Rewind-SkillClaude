"""Turn a parsed :class:`~linkedin_wrapped.parse_export.Export` into ``metrics.json``.

Every number a card shows is computed here. Templates format, they never
calculate, and no comparative sentence ("twice my yearly average") is written by
hand -- the ratios behind those sentences are fields in this payload.

The payload is language-neutral: raw numbers and ratios only. Formatting and
wording live in :mod:`linkedin_wrapped.i18n` and the templates.
"""

from __future__ import annotations

import calendar
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .enrich_apify import load_enrichment
from .parse_export import Export, PostRow
from .topics import (
    DEFAULT_TOPIC_RULES,
    TopicRule,
    build_topic_cloud,
    classify,
    summarize_topics,
)

__all__ = ["compute_metrics", "write_metrics"]

SCHEMA_VERSION = 1


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _ratio(numerator: float | int | None, denominator: float | int | None) -> float | None:
    if not denominator or numerator is None:
        return None
    return numerator / denominator


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


@dataclass
class _MonthBucket:
    year: int
    month: int
    impressions: int = 0
    engagements: int = 0
    new_followers: int = 0
    days: int = 0
    posts: int = 0


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def _monthly(export: Export) -> list[dict[str, Any]]:
    buckets: dict[str, _MonthBucket] = {}
    for point in export.engagement:
        bucket = buckets.setdefault(
            _month_key(point.date), _MonthBucket(point.date.year, point.date.month)
        )
        bucket.impressions += point.impressions
        bucket.engagements += point.engagements
        bucket.days += 1
    for entry in export.followers_daily:
        key = _month_key(entry.date)
        if key in buckets:
            buckets[key].new_followers += entry.new_followers
    for post in export.posts_in_period():
        if post.publish_date:
            key = _month_key(post.publish_date)
            if key in buckets:
                buckets[key].posts += 1

    months: list[dict[str, Any]] = []
    for key in sorted(buckets):
        bucket = buckets[key]
        days_in_month = calendar.monthrange(bucket.year, bucket.month)[1]
        months.append(
            {
                "key": key,
                "year": bucket.year,
                "month": bucket.month,
                "impressions": bucket.impressions,
                "engagements": bucket.engagements,
                "new_followers": bucket.new_followers,
                "posts": bucket.posts,
                "days_in_period": bucket.days,
                "days_in_month": days_in_month,
                # A month the export only partly covers cannot be compared like for like.
                "partial": bucket.days < days_in_month,
                "engagement_rate": _ratio(bucket.engagements, bucket.impressions),
                "impressions_per_day": _ratio(bucket.impressions, bucket.days),
            }
        )
    return months


def _halves(export: Export) -> dict[str, Any]:
    points = export.engagement
    split = len(points) // 2
    followers_by_day = {entry.date: entry.new_followers for entry in export.followers_daily}

    def _half(chunk: list[Any], name: str) -> dict[str, Any]:
        impressions = sum(point.impressions for point in chunk)
        engagements = sum(point.engagements for point in chunk)
        followers = sum(followers_by_day.get(point.date, 0) for point in chunk)
        return {
            "name": name,
            "start": _iso(chunk[0].date),
            "end": _iso(chunk[-1].date),
            "days": len(chunk),
            "impressions": impressions,
            "engagements": engagements,
            "new_followers": followers,
            "engagement_rate": _ratio(engagements, impressions),
            # The headline comparison: how efficiently reach turned into followers.
            "followers_per_thousand_impressions": _ratio(followers * 1000, impressions),
        }

    first = _half(points[:split], "first")
    second = _half(points[split:], "second")
    return {
        "first": first,
        "second": second,
        "followers_change_pct": _ratio(
            second["new_followers"] - first["new_followers"], first["new_followers"]
        ),
        "impressions_change_pct": _ratio(
            second["impressions"] - first["impressions"], first["impressions"]
        ),
        "efficiency_change_pct": _ratio(
            (second["followers_per_thousand_impressions"] or 0)
            - (first["followers_per_thousand_impressions"] or 0),
            first["followers_per_thousand_impressions"],
        ),
    }


def _quiet_months(export: Export, months: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Complete months inside the window in which nothing was published."""
    return [
        {
            "key": month["key"],
            "year": month["year"],
            "month": month["month"],
            "impressions": month["impressions"],
            "engagements": month["engagements"],
            "new_followers": month["new_followers"],
            "impressions_per_day": month["impressions_per_day"],
            "days": month["days_in_period"],
        }
        for month in months
        if month["posts"] == 0 and not month["partial"]
    ]


def _follower_series(export: Export, start_total: int) -> list[dict[str, Any]]:
    """Cumulative follower count, anchored the day before the window opens."""
    series = [
        {"date": _iso(export.period_start - timedelta(days=1)), "total": start_total}
    ]
    running = start_total
    by_day = {entry.date: entry.new_followers for entry in export.followers_daily}
    for point in export.engagement:
        running += by_day.get(point.date, 0)
        series.append({"date": _iso(point.date), "total": running})
    return series


def _post_payload(
    post: PostRow,
    *,
    rules: tuple[TopicRule, ...],
    title_overrides: dict[str, str],
    topic_overrides: dict[str, str],
    images: dict[str, str],
    enrichment: dict[str, Any],
    in_period: bool,
) -> dict[str, Any]:
    title = post.title(title_overrides)
    hashtags = post.hashtags
    key = post.post_id
    topic, color = classify(
        title, hashtags, rules=rules, overrides=topic_overrides, key=key
    )
    if key not in topic_overrides and post.url in topic_overrides:
        topic, color = classify(
            title, hashtags, rules=rules, overrides=topic_overrides, key=post.url
        )
    extra = enrichment.get(key) or enrichment.get(post.url) or {}
    return {
        "id": key,
        "url": post.url,
        "title": title,
        "excerpt": extra.get("excerpt"),
        "hashtags": hashtags,
        "date": _iso(post.publish_date),
        "post_type": post.post_type,
        "impressions": post.impressions,
        "engagements": post.engagements,
        "engagements_estimated": post.engagements_estimated,
        "engagement_rate": post.engagement_rate,
        "reactions": post.reactions,
        "comments": post.comments,
        "reposts": post.reposts,
        "members_reached": post.members_reached,
        "followers_gained": post.followers_gained,
        "topic": topic,
        "topic_color": color,
        "image": images.get(key) or images.get(post.url) or extra.get("image"),
        "in_period": in_period,
        "sources": sorted(post.sources),
    }


def _demographics(entries: list[Any]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        grouped[entry.category].append(
            {
                "value": entry.value,
                "percentage_text": entry.percentage_text,
                "pct": entry.pct_num,
            }
        )
    for rows in grouped.values():
        rows.sort(key=lambda row: (row["pct"] is None, -(row["pct"] or 0)))
    return dict(grouped)


def _out_of_network_terms(
    audience: dict[str, list[dict[str, Any]]], content: dict[str, list[dict[str, Any]]]
) -> list[dict[str, str]]:
    """Values that show up among post viewers but not among followers."""
    terms: list[dict[str, str]] = []
    for category, rows in content.items():
        known = {row["value"].casefold() for row in audience.get(category, [])}
        for row in rows:
            if row["value"].casefold() not in known:
                terms.append(
                    {
                        "category": category,
                        "value": row["value"],
                        "percentage_text": row["percentage_text"],
                    }
                )
    return terms


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def compute_metrics(export: Export, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute the full metrics payload for one export."""
    config = config or {}
    topics_config = config.get("topics") or {}
    rules = (
        tuple(
            TopicRule(
                str(entry["label"]),
                tuple(str(k).lower() for k in entry.get("keywords", [])),
                str(entry.get("color", "violet")),
            )
            for entry in topics_config.get("rules", [])
            if entry.get("label") and entry.get("keywords")
        )
        or DEFAULT_TOPIC_RULES
    )
    title_overrides = {str(k): str(v) for k, v in (config.get("post_titles") or {}).items()}
    topic_overrides = {str(k): str(v) for k, v in (config.get("post_topics") or {}).items()}
    images = {str(k): str(v) for k, v in (config.get("post_images") or {}).items()}
    enrichment = load_enrichment(config.get("enrichment_file"), base=config.get("_base"))

    engagements_total = sum(point.engagements for point in export.engagement)
    new_followers = sum(entry.new_followers for entry in export.followers_daily)
    followers_end = export.followers_total or new_followers
    followers_start = followers_end - new_followers

    period_posts = export.posts_in_period()
    posts_payload = [
        _post_payload(
            post,
            rules=rules,
            title_overrides=title_overrides,
            topic_overrides=topic_overrides,
            images=images,
            enrichment=enrichment,
            in_period=post in period_posts,
        )
        for post in export.posts
    ]
    in_period_payload = [post for post in posts_payload if post["in_period"]]

    months = _monthly(export)
    complete_months = [month for month in months if not month["partial"]]
    best_month = max(months, key=lambda month: month["engagements"]) if months else None

    ranked_by_impressions = sorted(
        (post for post in in_period_payload if post["impressions"]),
        key=lambda post: post["impressions"],
        reverse=True,
    )
    ranked_by_engagements = sorted(
        (post for post in in_period_payload if post["engagements"]),
        key=lambda post: post["engagements"],
        reverse=True,
    )
    most_viewed = ranked_by_impressions[0] if ranked_by_impressions else None
    second_most_viewed = ranked_by_impressions[1] if len(ranked_by_impressions) > 1 else None
    most_engaged = ranked_by_engagements[0] if ranked_by_engagements else None

    # Card 06: two strong posts from *different* topics, excluding cards 04 and 05.
    spotlight_ids = {post["id"] for post in (most_viewed, most_engaged) if post}
    shown_topics = {post["topic"] for post in (most_viewed, most_engaged) if post}
    candidates = [post for post in ranked_by_impressions if post["id"] not in spotlight_ids]
    different_topics: list[dict[str, Any]] = []
    for allow_repeat_topic in (False, True):
        for post in candidates:
            if len(different_topics) == 2:
                break
            if any(post["id"] == chosen["id"] for chosen in different_topics):
                continue
            topic = post["topic"]
            if topic in {chosen["topic"] for chosen in different_topics}:
                continue
            if not allow_repeat_topic and topic in shown_topics:
                continue  # prefer a topic the carousel has not shown yet
            different_topics.append(post)
        if len(different_topics) == 2:
            break

    for post in different_topics:
        post["impressions_rank"] = ranked_by_impressions.index(post) + 1

    engagement_rate = _ratio(engagements_total, export.total_impressions)
    audience = _demographics(export.audience)
    content = _demographics(export.content)

    topic_summary = summarize_topics(in_period_payload)
    cloud = build_topic_cloud(in_period_payload, aliases=topics_config.get("aliases") or {})

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "source_file": export.source_path.name,
        "period": {
            "start": _iso(export.period_start),
            "end": _iso(export.period_end),
            "days": export.days,
            "label": export.period_label,
            "year": export.period_end.year,
            "next_year": export.period_end.year + 1,
        },
        "totals": {
            "impressions": export.total_impressions,
            "members_reached": export.total_members_reached,
            "engagements": engagements_total,
            "engagement_rate": engagement_rate,
            "new_followers": new_followers,
            "posts": len(in_period_payload),
            "posts_per_month": _ratio(len(in_period_payload), export.days / 30.4375),
            "posts_truncated": export.posts_truncated,
        },
        "followers": {
            "start": followers_start,
            "end": followers_end,
            "gained": new_followers,
            "growth_pct": _ratio(new_followers, followers_start),
            "series": _follower_series(export, followers_start),
        },
        "monthly": months,
        "halves": _halves(export),
        "best_month": (
            {
                **best_month,
                "share_of_year_engagements": _ratio(
                    best_month["engagements"], engagements_total
                ),
                "share_of_year_impressions": _ratio(
                    best_month["impressions"], export.total_impressions
                ),
            }
            if best_month
            else None
        ),
        "quiet_months": _quiet_months(export, months),
        "posts": posts_payload,
        "highlights": {
            "most_viewed": most_viewed,
            "second_most_viewed": second_most_viewed,
            "most_engaged": most_engaged,
            "different_topics": different_topics,
        },
        "topics": topic_summary,
        "topic_cloud": cloud,
        "demographics": {
            "audience": audience,
            "content": content,
            "out_of_network_terms": _out_of_network_terms(audience, content),
        },
        "warnings": list(export.warnings),
    }

    # Comparative ratios the cards turn into sentences (never hand-written text).
    if most_engaged and engagement_rate:
        payload["highlights"]["most_engaged"]["rate_vs_average"] = _ratio(
            most_engaged["engagement_rate"], engagement_rate
        )
    if most_viewed and export.total_impressions:
        payload["highlights"]["most_viewed"]["share_of_year_impressions"] = _ratio(
            most_viewed["impressions"], export.total_impressions
        )
    if complete_months:
        payload["totals"]["median_month_impressions"] = sorted(
            month["impressions"] for month in complete_months
        )[len(complete_months) // 2]

    if export.total_members_reached and export.total_impressions:
        payload["totals"]["impressions_per_member"] = _ratio(
            export.total_impressions, export.total_members_reached
        )
    return payload


def write_metrics(payload: dict[str, Any], path: str | Path) -> Path:
    """Write ``metrics.json`` (UTF-8, stable key order, human-readable)."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return destination
