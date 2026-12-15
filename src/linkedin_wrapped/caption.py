"""Write the LinkedIn post text that goes with the carousel.

A document carousel still needs a caption, and the caption should carry the
same numbers as the cards. Everything here is built from ``metrics.json``, so
the post and the slides can never disagree.

Two hashtags identify the template itself and make every carousel built with it
findable from any other one:

* ``#LinkedinRewind<year>Y``   - this year's edition
* ``#LinkedinRewindTemplateU`` - the template, across all years

Both can be switched off with ``caption.include_template_hashtags: false``.
"""

from __future__ import annotations

from typing import Any

from .i18n import I18n

__all__ = ["build_caption", "build_hashtags", "DEFAULT_HASHTAGS", "TEMPLATE_HASHTAGS"]

#: Searchable, topical tags. Replace wholesale with `caption.hashtags` in config.
DEFAULT_HASHTAGS: dict[str, tuple[str, ...]] = {
    "en": (
        "LinkedInWrapped",
        "LinkedInRewind",
        "YearInReview",
        "LinkedInAnalytics",
        "ContentStrategy",
        "PersonalBranding",
        "DataStorytelling",
        "DataVisualization",
        "CreatorEconomy",
        "OpenSource",
        "LinkedInTips",
        "BuildInPublic",
    ),
    "pt": (
        "RetrospectivaLinkedIn",
        "LinkedInWrapped",
        "LinkedInRewind",
        "AnaliseDeDados",
        "MarcaPessoal",
        "EstrategiaDeConteudo",
        "VisualizacaoDeDados",
        "ConteudoDigital",
        "CodigoAberto",
        "DicasDeLinkedIn",
    ),
}

#: The two tags unique to this template.
TEMPLATE_HASHTAGS = ("LinkedinRewind{year}Y", "LinkedinRewindTemplateU")


def build_hashtags(
    metrics: dict[str, Any], config: dict[str, Any] | None = None, lang: str = "en"
) -> list[str]:
    """Topical hashtags plus the two that identify this template."""
    config = config or {}
    settings = config.get("caption") or {}
    custom = settings.get("hashtags")
    tags = [
        str(tag).lstrip("#")
        for tag in (custom if custom else DEFAULT_HASHTAGS.get(lang, DEFAULT_HASHTAGS["en"]))
    ]
    if settings.get("include_template_hashtags", True):
        year = metrics["period"]["year"]
        tags += [template.format(year=year) for template in TEMPLATE_HASHTAGS]
    seen: dict[str, None] = {}
    for tag in tags:
        seen.setdefault(tag, None)
    return [f"#{tag}" for tag in seen]


def build_caption(
    metrics: dict[str, Any], config: dict[str, Any] | None = None, lang: str | None = None
) -> str:
    """Return a ready-to-paste LinkedIn post for the carousel."""
    config = config or {}
    language = lang or config.get("lang", "en")
    t = I18n(language)

    totals = metrics["totals"]
    followers = metrics["followers"]
    period = metrics["period"]
    best = metrics.get("best_month")
    viewed = (metrics.get("highlights") or {}).get("most_viewed")
    topics = metrics.get("topics") or []
    repo = config.get("repo_url") or "github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude"

    stats = [
        f"{t.num(totals['impressions'])} "
        + ("impressões" if language == "pt" else "impressions")
        + " · "
        + f"{t.num(totals['members_reached'])} "
        + ("pessoas alcançadas" if language == "pt" else "people reached"),
        f"{t.num(totals['engagements'])} "
        + ("engajamentos" if language == "pt" else "engagements")
        + f" ({t.pct(totals['engagement_rate'])})",
        f"{t.signed(followers['gained'])} "
        + ("novos seguidores" if language == "pt" else "new followers")
        + f" — {t.num(followers['start'])} → {t.num(followers['end'])} "
        + f"({t.pct_change(followers['growth_pct'])})",
        f"{t.num(totals['posts'])} "
        + ("posts" if language == "pt" else "posts")
        + f" ({t.decimal(totals.get('posts_per_month'))} "
        + ("por mês" if language == "pt" else "a month")
        + ")",
    ]
    if best:
        stats.append(
            ("Melhor mês" if language == "pt" else "Best month")
            + f": {t.month_label(best['year'], best['month'])} — "
            + f"{t.num(best['engagements'])} "
            + ("engajamentos" if language == "pt" else "engagements")
            + f" ({t.pct(best['share_of_year_engagements'], 0)} "
            + ("do ano" if language == "pt" else "of the year")
            + ")"
        )
    if viewed:
        stats.append(
            ("Post mais visto" if language == "pt" else "Most-viewed post")
            + f": “{viewed['title']}” — {t.num(viewed['impressions'])} "
            + ("impressões" if language == "pt" else "impressions")
        )
    if topics:
        stats.append(
            ("Tema que mais engajou" if language == "pt" else "Topic that landed best")
            + f": {topics[0]['label']} ({t.pct(topics[0]['engagement_rate'])})"
        )

    bullets = "\n".join(f"→ {line}" for line in stats)

    if language == "pt":
        body = (
            f"Minha retrospectiva de {period['year']} no LinkedIn, em dez cards.\n\n"
            f"{bullets}\n\n"
            "Nenhum desses números foi digitado à mão: todos saem direto do meu export "
            "de analytics do LinkedIn, lido por uma ferramenta open source que montei "
            "para transformar o arquivo em um carrossel.\n\n"
            f"O código está aqui, é MIT e roda 100% na sua máquina — o seu export nunca "
            f"sai dela: {repo}\n\n"
            "Faça a sua: clone o repositório, ou tire um print do último card e peça ao "
            "seu Claude para baixar a skill linkedin-wrapped.\n\n"
            "Arrasta para o lado e me conta: qual número te surpreendeu mais?"
        )
    else:
        body = (
            f"My {period['year']} on LinkedIn, in ten cards.\n\n"
            f"{bullets}\n\n"
            "Not one of these numbers was typed by hand. They all come straight out of "
            "my LinkedIn analytics export, read by a small open-source tool I built to "
            "turn that file into a carousel.\n\n"
            f"The code is MIT-licensed and runs entirely on your own machine — your "
            f"export never leaves it: {repo}\n\n"
            "Make your own: clone the repo, or screenshot the last card and ask your "
            "Claude to download the linkedin-wrapped skill.\n\n"
            "Swipe through, and tell me which number surprised you most."
        )

    hashtags = " ".join(build_hashtags(metrics, config, language))
    return f"{body}\n\n{hashtags}\n"
