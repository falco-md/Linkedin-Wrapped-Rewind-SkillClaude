#!/usr/bin/env python3
"""Generate a SYNTHETIC LinkedIn analytics export.

Nothing in here comes from a real account. The numbers are made up but
internally consistent (daily series are built from the fake posts, so the
totals add up), and the workbook deliberately reproduces every quirk the
parser has to survive:

* every value stored as text, dates as ``M/D/YYYY``
* ``TOP POSTS`` as two side-by-side tables of different lengths
* a post published *before* the window that still earned impressions
* a post that ranks on impressions but has no engagements
* a day with *negative* engagements (LinkedIn retractions)
* ``"< 1%"`` demographic rows
* empty cells in ``MOST RECENT POSTS``
* a complete month with no posts at all

Usage::

    python scripts/make_synthetic_export.py tests/fixtures/synthetic_export.xlsx
    python scripts/make_synthetic_export.py out/pt.xlsx --lang pt
"""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

SEED = 20261215
START = date(2025, 12, 16)
END = date(2026, 12, 15)

# (publish_date, slug, impressions, engagement_rate)
POSTS: list[tuple[date, str, int, float]] = [
    # Published before the window: still collects impressions inside it.
    (date(2025, 11, 20), "why-registry-data-beats-anecdote-in-trauma-care", 980, 0.019),
    (date(2025, 12, 18), "what-i-learned-building-a-burns-registry-from-scratch", 1_190, 0.021),
    (date(2026, 1, 9), "openscience-datasharing-reproducibility", 760, 0.014),
    (date(2026, 1, 23), "three-questions-to-ask-before-you-start-a-chart-review", 1_040, 0.024),
    (date(2026, 2, 6), "our-paper-on-prehospital-triage-is-out-today", 1_480, 0.031),
    (date(2026, 2, 19), "mapping-burn-admissions-across-a-whole-state", 2_050, 0.013),
    (date(2026, 3, 4), "a-short-guide-to-reading-a-forest-plot", 1_310, 0.028),
    (date(2026, 3, 17), "epidemiology-biostatistics-methods", 690, 0.012),
    (date(2026, 3, 30), "we-are-hiring-a-research-assistant-for-the-trauma-group", 820, 0.011),
    (date(2026, 4, 10), "what-nobody-tells-you-about-your-first-peer-review", 1_620, 0.034),
    (date(2026, 4, 28), "clinicaltrials-protocol-randomization", 540, 0.015),
    (date(2026, 5, 12), "small-hospitals-generate-most-of-the-missing-data", 2_310, 0.017),
    (date(2026, 5, 26), "how-we-cut-our-data-entry-time-in-half", 1_150, 0.026),
    (date(2026, 6, 8), "mentorship-is-infrastructure-not-a-favour", 1_380, 0.033),
    (date(2026, 6, 23), "a-national-plan-for-physician-scientists-is-overdue", 3_140, 0.012),
    (date(2026, 7, 7), "publichealth-burncare-globalhealth", 980, 0.016),
    (date(2026, 7, 21), "what-a-year-of-rejections-taught-me-about-writing", 1_260, 0.029),
    (date(2026, 8, 4), "five-plots-that-explain-our-cohort-better-than-any-table", 1_720, 0.022),
    (date(2026, 8, 18), "applications-are-open-for-the-summer-methods-course", 910, 0.013),
    # September 2026: deliberately empty — a complete month with no posts.
    (date(2026, 10, 6), "back-from-four-weeks-offline-here-is-what-changed", 1_090, 0.027),
    (date(2026, 10, 20), "we-finally-published-the-registry-protocol", 1_450, 0.024),
    (date(2026, 11, 3), "datavisualization-charts-communication", 870, 0.018),
    (date(2026, 11, 12), "the-clinical-trials-course-that-rewired-how-i-think", 1_590, 0.038),
    (date(2026, 11, 24), "thank-you-for-one-thousand-followers", 1_210, 0.035),
    (date(2026, 12, 2), "a-checklist-for-your-first-systematic-review", 1_330, 0.025),
    (date(2026, 12, 9), "what-i-am-reading-about-injury-prevention", 760, 0.020),
]

# A post that ranks on impressions but reports no engagements at all.
SILENT_POST = (date(2026, 10, 13), "a-quiet-repost-of-an-old-dataset", 430)

DECAY = [0.34, 0.20, 0.12, 0.08, 0.06, 0.05, 0.04, 0.03, 0.025, 0.02, 0.015, 0.01, 0.01, 0.005]

AUDIENCE = [
    ("Location", "Greater São Paulo Area", "21%"),
    ("Location", "Greater Boston", "8%"),
    ("Location", "Rio de Janeiro", "5%"),
    ("Location", "Lisbon", "3%"),
    ("Location", "Buenos Aires", "2%"),
    ("Location", "Nairobi", "< 1%"),
    ("Industry", "Hospitals and Health Care", "33%"),
    ("Industry", "Higher Education", "15%"),
    ("Industry", "Research Services", "9%"),
    ("Industry", "Pharmaceutical Manufacturing", "4%"),
    ("Industry", "Government Administration", "2%"),
    ("Seniority", "Entry", "38%"),
    ("Seniority", "Senior", "19%"),
    ("Seniority", "Director", "7%"),
    ("Seniority", "VP", "2%"),
    ("Seniority", "CXO", "< 1%"),
    ("Job title", "Physician", "17%"),
    ("Job title", "Research Assistant", "11%"),
    ("Job title", "Medical Student", "9%"),
    ("Job title", "Professor", "4%"),
    ("Company size", "11-50 employees", "24%"),
    ("Company size", "1001-5000 employees", "18%"),
    ("Company size", "10001+ employees", "16%"),
    ("Company", "Universidade de São Paulo", "6%"),
    ("Company", "Hospital das Clínicas", "4%"),
    ("Company", "Harvard T.H. Chan School of Public Health", "2%"),
]

CONTENT = [
    ("Location", "Greater São Paulo Area", "18%"),
    ("Location", "Greater Boston", "7%"),
    ("Location", "Belo Horizonte", "4%"),
    ("Location", "Mexico City", "3%"),
    ("Location", "Lagos", "2%"),
    ("Location", "Manila", "< 1%"),
    ("Industry", "Hospitals and Health Care", "29%"),
    ("Industry", "Higher Education", "17%"),
    ("Industry", "Research Services", "8%"),
    ("Industry", "Public Health", "5%"),
    ("Industry", "Non-profit Organizations", "3%"),
    ("Seniority", "Entry", "41%"),
    ("Seniority", "Senior", "17%"),
    ("Seniority", "Director", "6%"),
    ("Job title", "Medical Student", "14%"),
    ("Job title", "Physician", "13%"),
    ("Job title", "Data Analyst", "5%"),
    ("Company size", "11-50 employees", "22%"),
    ("Company size", "10001+ employees", "19%"),
    ("Company", "Universidade Federal de São Paulo", "3%"),
    ("Company", "Médecins Sans Frontières", "2%"),
]

SHEETS = {
    "en": {
        "discovery": "DISCOVERY",
        "engagement": "ENGAGEMENT",
        "recent": "MOST RECENT POSTS",
        "top": "TOP POSTS",
        "followers": "FOLLOWERS",
        "audience": "AUDIENCE DEMOGRAPHICS",
        "content": "CONTENT DEMOGRAPHICS",
    },
    "pt": {
        "discovery": "DESCOBERTA",
        "engagement": "ENGAJAMENTO",
        "recent": "PUBLICAÇÕES MAIS RECENTES",
        "top": "PRINCIPAIS PUBLICAÇÕES",
        "followers": "SEGUIDORES",
        "audience": "DADOS DEMOGRÁFICOS DO PÚBLICO",
        "content": "DADOS DEMOGRÁFICOS DO CONTEÚDO",
    },
}

HEADERS = {
    "en": {
        "overall": "Overall Performance",
        "impressions": "Impressions",
        "reached": "Members reached",
        "date": "Date",
        "engagements": "Engagements",
        "total_followers": "Total followers on",
        "new_followers": "New followers",
        "demographics": "Top Demographics",
        "value": "Value",
        "percentage": "Percentage",
        "url": "Post URL",
        "publish": "Post Publish Date",
        "post_type": "Post type",
    },
    "pt": {
        "overall": "Desempenho geral",
        "impressions": "Impressões",
        "reached": "Membros alcançados",
        "date": "Data",
        "engagements": "Engajamentos",
        "total_followers": "Total de seguidores em",
        "new_followers": "Novos seguidores",
        "demographics": "Principais dados demográficos",
        "value": "Valor",
        "percentage": "Porcentagem",
        "url": "URL da publicação",
        "publish": "Data de publicação",
        "post_type": "Tipo de publicação",
    },
}

CATEGORY_PT = {
    "Location": "Localização",
    "Industry": "Setor",
    "Seniority": "Senioridade",
    "Job title": "Cargo",
    "Company size": "Tamanho da empresa",
    "Company": "Empresa",
}


def post_url(publish: date, slug: str, index: int) -> str:
    kind = "share" if index % 3 else "ugcPost"
    activity = 7_300_000_000_000_000_000 + index * 1_234_567_891 + publish.toordinal()
    return f"https://www.linkedin.com/posts/sam-rivera-demo_{slug}-{kind}-{activity}-Ab{index:02d}"


def fmt_date(day: date) -> str:
    return f"{day.month}/{day.day}/{day.year}"


def build_series(rng: random.Random) -> tuple[dict[date, int], dict[date, int]]:
    """Spread every post's impressions/engagements over the days after it ran."""
    days = [START + timedelta(days=offset) for offset in range((END - START).days + 1)]
    impressions = {day: rng.randint(16, 38) for day in days}  # profile/search baseline
    engagements = {day: 0 for day in days}

    everything = [(d, s, i, r) for d, s, i, r in POSTS]
    everything.append((SILENT_POST[0], SILENT_POST[1], SILENT_POST[2], 0.0))

    for publish, _slug, post_impressions, rate in everything:
        total_engagements = round(post_impressions * rate)
        placed_impressions = 0
        placed_engagements = 0
        for offset, weight in enumerate(DECAY):
            day = publish + timedelta(days=offset)
            share = round(post_impressions * weight)
            engagement_share = round(total_engagements * weight)
            placed_impressions += share
            placed_engagements += engagement_share
            if day in impressions:
                impressions[day] += share
                engagements[day] += engagement_share
        # Dump any rounding remainder on the publish day (or the window start).
        remainder_day = publish if publish in impressions else START
        impressions[remainder_day] += post_impressions - placed_impressions
        engagements[remainder_day] += total_engagements - placed_engagements

    # One day where LinkedIn retracted more engagements than it counted.
    engagements[date(2026, 9, 17)] = -4
    return impressions, engagements


def build_followers(
    rng: random.Random, impressions: dict[date, int]
) -> tuple[list[tuple[date, int]], int]:
    daily: list[tuple[date, int]] = []
    for day, value in sorted(impressions.items()):
        base = value * 0.016
        gained = max(0, int(rng.gauss(base, 0.9)))
        daily.append((day, gained))
    start_followers = 742
    return daily, start_followers + sum(count for _day, count in daily)


def write_workbook(path: Path, lang: str) -> None:
    rng = random.Random(SEED)
    names, head = SHEETS[lang], HEADERS[lang]
    impressions, engagements = build_series(rng)
    followers_daily, followers_total = build_followers(rng, impressions)
    total_impressions = sum(impressions.values())
    members_reached = round(total_impressions * 0.248)

    workbook = Workbook()
    workbook.remove(workbook.active)

    discovery = workbook.create_sheet(names["discovery"])
    period = f"{START:%b} {START.day}, {START.year} - {END:%b} {END.day}, {END.year}"
    discovery.append([head["overall"], period])
    discovery.append([head["impressions"], str(total_impressions)])
    discovery.append([head["reached"], str(members_reached)])

    engagement = workbook.create_sheet(names["engagement"])
    engagement.append([head["date"], head["impressions"], head["engagements"]])
    for day in sorted(impressions):
        engagement.append([fmt_date(day), str(impressions[day]), str(engagements[day])])

    indexed = [(publish, slug, imp, rate, i) for i, (publish, slug, imp, rate) in enumerate(POSTS)]
    in_window = [row for row in indexed if row[0] >= START]

    recent = workbook.create_sheet(names["recent"])
    recent.append(
        [
            head["url"],
            head["publish"],
            head["post_type"],
            head["impressions"],
            "Impressions (in-network)",
            "Impressions (out-of-network)",
            head["reached"],
            "Followers gained",
            "Profile viewers",
            "Reactions",
            "Comments",
            "Reposts",
            "Saves",
            "Sends",
            "Custom button engagements",
            "Visits to links",
        ]
    )
    for publish, slug, post_impressions, rate, index in sorted(in_window, reverse=True)[:8]:
        total_engagements = round(post_impressions * rate)
        reactions = int(total_engagements * 0.68)
        comments = int(total_engagements * 0.16)
        reposts = int(total_engagements * 0.08)
        recent.append(
            [
                post_url(publish, slug, index),
                fmt_date(publish),
                "IMAGE" if index % 2 else "TEXT",
                str(post_impressions),
                str(int(post_impressions * 0.72)),
                str(int(post_impressions * 0.28)),
                str(int(post_impressions * 0.31)),
                str(max(0, int(total_engagements * 0.22))),
                str(int(post_impressions * 0.04)),
                str(reactions),
                str(comments),
                str(reposts),
                "",  # LinkedIn leaves these blank more often than not
                str(max(0, total_engagements - reactions - comments - reposts)),
                "",
                "",
            ]
        )

    top = workbook.create_sheet(names["top"])
    top.append(["Maximum of 50 posts. Data is updated daily."])
    top.append([])
    top.append(
        [
            head["url"],
            head["publish"],
            head["engagements"],
            None,
            head["url"],
            head["publish"],
            head["impressions"],
        ]
    )
    by_engagement = sorted(
        ((p, s, round(i * r), idx) for p, s, i, r, idx in indexed if round(i * r) > 0),
        key=lambda row: row[2],
        reverse=True,
    )
    by_impressions = sorted(
        [(p, s, i, idx) for p, s, i, _r, idx in indexed]
        + [(SILENT_POST[0], SILENT_POST[1], SILENT_POST[2], 99)],
        key=lambda row: row[2],
        reverse=True,
    )
    # The two rankings have different lengths on purpose.
    for position in range(max(len(by_engagement), len(by_impressions))):
        row: list[str | None] = []
        if position < len(by_engagement):
            publish, slug, value, index = by_engagement[position]
            row += [post_url(publish, slug, index), fmt_date(publish), str(value)]
        else:
            row += ["", "", ""]
        row.append(None)
        if position < len(by_impressions):
            publish, slug, value, index = by_impressions[position]
            row += [post_url(publish, slug, index), fmt_date(publish), str(value)]
        else:
            row += ["", "", ""]
        top.append(row)

    followers = workbook.create_sheet(names["followers"])
    export_day = END + timedelta(days=1)
    followers.append([f"{head['total_followers']} {fmt_date(export_day)}", str(followers_total)])
    followers.append([])
    followers.append([head["date"], head["new_followers"]])
    for day, gained in followers_daily:
        followers.append([fmt_date(day), str(gained)])

    for sheet_key, rows in ((names["audience"], AUDIENCE), (names["content"], CONTENT)):
        sheet = workbook.create_sheet(sheet_key)
        sheet.append([head["demographics"], head["value"], head["percentage"]])
        for category, value, percentage in rows:
            label = CATEGORY_PT.get(category, category) if lang == "pt" else category
            sheet.append([label, value, percentage])

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    print(f"wrote {path}")
    print(f"  impressions      {total_impressions:,}")
    print(f"  members reached  {members_reached:,}")
    print(f"  engagements      {sum(engagements.values()):,}")
    print(f"  new followers    {sum(c for _d, c in followers_daily):,}")
    print(f"  followers total  {followers_total:,}")
    print(f"  posts in window  {len(in_window)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=Path("tests/fixtures/synthetic_export.xlsx"))
    parser.add_argument("--lang", choices=("en", "pt"), default="en", help="Sheet-name language.")
    args = parser.parse_args()
    write_workbook(args.output, args.lang)


if __name__ == "__main__":
    main()
