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

from .config import enabled_cards, https_url
from .i18n import I18n
from .topics import top_topic

__all__ = ["build_caption", "build_hashtags", "DEFAULT_HASHTAGS", "TEMPLATE_HASHTAGS"]

#: Small counts read better as words: "in ten cards", "em oito cards".
_NUMBER_WORDS: dict[str, tuple[str, ...]] = {
    "en": ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"),
    "pt": ("zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez"),
}


def _count_words(count: int, language: str, t: I18n) -> str:
    words = _NUMBER_WORDS.get(language, _NUMBER_WORDS["en"])
    return words[count] if 0 <= count < len(words) else t.num(count)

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
    metrics: dict[str, Any],
    config: dict[str, Any] | None = None,
    lang: str | None = None,
    *,
    only: list[str] | None = None,
) -> str:
    """Return a ready-to-paste LinkedIn post for the carousel.

    ``only`` mirrors ``build --only`` so the card count in the text matches the
    carousel that was actually rendered.
    """
    config = config or {}
    language = lang or config.get("lang", "en")
    t = I18n(language)

    totals = metrics["totals"]
    followers = metrics["followers"]
    period = metrics["period"]
    best = metrics.get("best_month")
    viewed = (metrics.get("highlights") or {}).get("most_viewed")
    topics = metrics.get("topics") or []
    repo = https_url(config.get("repo_url"))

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
    # Same rule as card 09, so the post and the slides name the same topic.
    best_topic = top_topic(topics)
    if best_topic and best_topic.get("engagement_rate") is not None:
        stats.append(
            ("Tema que mais engajou" if language == "pt" else "Topic that landed best")
            + f": {t.topic(best_topic['label'])} ({t.pct(best_topic['engagement_rate'])})"
        )

    bullets = "\n".join(f"→ {line}" for line in stats)

    cards = enabled_cards(config, only)
    card_count = len(cards)
    has_cta_card = "make_your_own" in cards
    settings = config.get("caption") or {}
    # The template's author posts "a tool I built"; everyone else credits it.
    i_built_it = bool(settings.get("i_built_the_tool", False))

    if language == "pt":
        if card_count == 1:
            opening = f"Minha retrospectiva de {period['year']} no LinkedIn, em um card."
        else:
            opening = (
                f"Minha retrospectiva de {period['year']} no LinkedIn, "
                f"em {_count_words(card_count, language, t)} cards."
            )
        # The preposition contracts with the article ("por o" → "pelo"), so it
        # lives inside each variant.
        read_by = (
            "por uma ferramenta open source que montei para transformar o arquivo em "
            "um carrossel"
            if i_built_it
            else "pelo linkedin-wrapped, uma ferramenta open source criada por "
            "Wilson Falco, M.D., que transforma o arquivo em um carrossel"
        )
        make_your_own = (
            "Faça a sua: clone o repositório, ou tire um print do último card e peça ao "
            "seu Claude para baixar a skill linkedin-wrapped."
            if has_cta_card
            else "Faça a sua: clone o repositório e siga o README."
        )
        body = (
            f"{opening}\n\n"
            f"{bullets}\n\n"
            "Nenhum desses números foi digitado à mão: todos saem direto do meu export "
            f"de analytics do LinkedIn, lido {read_by}.\n\n"
            f"O código está aqui, é MIT e roda 100% na sua máquina — o seu export nunca "
            f"sai dela: {repo}\n\n"
            f"{make_your_own}\n\n"
            "Arrasta para o lado e me conta: qual número te surpreendeu mais?"
        )
    else:
        if card_count == 1:
            opening = f"My {period['year']} on LinkedIn, in one card."
        else:
            opening = (
                f"My {period['year']} on LinkedIn, "
                f"in {_count_words(card_count, language, t)} cards."
            )
        tool = (
            "a small open-source tool I built to turn that file into a carousel"
            if i_built_it
            else "linkedin-wrapped, a small open-source tool by Wilson Falco, M.D., "
            "that turns that file into a carousel"
        )
        make_your_own = (
            "Make your own: clone the repo, or screenshot the last card and ask your "
            "Claude to download the linkedin-wrapped skill."
            if has_cta_card
            else "Make your own: clone the repo and follow the README."
        )
        body = (
            f"{opening}\n\n"
            f"{bullets}\n\n"
            "Not one of these numbers was typed by hand. They all come straight out of "
            f"my LinkedIn analytics export, read by {tool}.\n\n"
            f"The code is MIT-licensed and runs entirely on your own machine — your "
            f"export never leaves it: {repo}\n\n"
            f"{make_your_own}\n\n"
            "Swipe through, and tell me which number surprised you most."
        )

    hashtags = " ".join(build_hashtags(metrics, config, language))
    return f"{body}\n\n{hashtags}\n"
