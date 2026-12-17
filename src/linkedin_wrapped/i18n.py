"""Formatting and wording for the cards, in English and Portuguese.

Templates never hold a literal number or a hand-written comparison. They ask
this module to format a value or to turn a ratio into a sentence, so EN and PT
stay in step and no card can drift from ``metrics.json``.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

__all__ = ["I18n", "LANGUAGES"]

LANGUAGES = ("en", "pt")

_MONTHS = {
    "en": {
        "short": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "long": [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ],
    },
    "pt": {
        "short": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
        "long": [
            "janeiro", "fevereiro", "março", "abril", "maio", "junho",
            "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
        ],
    },
}

_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "brand": "LinkedIn Rewind",
        "counter": "{index:02d} / {total:02d}",
        # 01
        "cover_kicker": "MY YEAR ON LINKEDIN",
        "cover_word": "REWIND",
        "cover_swipe": "Swipe →",
        # 02
        "reach_headline": "My posts showed up on someone’s screen",
        "reach_times": "times.",
        "reach_and": "and reached",
        "reach_people": "different people.",
        # 03
        "followers_headline": "New people chose to follow along",
        "followers_unit": "new followers",
        "followers_growth": "+{pct} in twelve months.",
        "followers_before": "Where I started",
        "followers_after": "Where I am now",
        # 04
        "most_viewed_label": "My most-viewed post",
        "impressions_unit": "impressions",
        "engagements_unit": "engagements",
        "reactions_unit": "reactions",
        # 05
        "most_engaged_label": "My most-engaged post",
        "most_engaged_line": "on {impressions} impressions: a {rate} engagement rate, {comparison}",
        # 06
        "different_headline": "Two more that travelled",
        "nth_most_viewed": "my {ordinal} most-viewed post",
        # 07
        "topics_headline": "My topics:",
        "topics_note": "Sized by how often each topic showed up in the titles and hashtags of my {posts} posts.",
        # 08
        "readers_headline": "Where my readers are",
        "readers_plus": "Plus {items}.",
        "readers_and_each": "and {pct} each from {items}",
        "readers_industry_lead": "of the people who follow me work in",
        # 09
        "summary_headline": "The year in six numbers",
        "summary_impressions": "Impressions",
        "summary_reached": "People reached",
        "summary_followers": "New followers",
        "summary_posts": "Posts",
        "summary_top_month": "Top month",
        "summary_top_topic": "Top topic",
        "summary_most_viewed": "Most-viewed post",
        "summary_closing": "Thanks for reading, sharing and debating. On to {year}.",
        # 10
        "cta_kicker": "Want one of these?",
        "cta_word": "MAKE YOUR OWN",
        "cta_lead": "Two ways to build your own:",
        "cta_one": "1 · Access it on GitHub and clone",
        "cta_two": "2 · Or screenshot this slide",
        "cta_skill_before": "Show the screenshot to Claude, ask it to download the",
        "cta_skill_after": "skill from that repo, then say: “Make my LinkedIn Wrapped.”",
        "cta_credit": "Template created by Wilson Falco, M.D.",
        # comparisons
        "cmp_below": "below my yearly average",
        "cmp_on_par": "right on my yearly average",
        "cmp_above": "well above my yearly average",
        "cmp_one_half": "one and a half times my yearly average",
        "cmp_twice": "twice my yearly average",
        "cmp_two_half": "two and a half times my yearly average",
        "cmp_three": "three times my yearly average",
        "cmp_times": "{factor}× my yearly average",
        "quiet_month_note": "{month}: no posts, {impressions} impressions, about {per_day} a day.",
    },
    "pt": {
        "brand": "LinkedIn Rewind",
        "counter": "{index:02d} / {total:02d}",
        "cover_kicker": "MEU ANO NO LINKEDIN",
        "cover_word": "REWIND",
        "cover_swipe": "Arraste →",
        "reach_headline": "Meus posts apareceram na tela de alguém",
        "reach_times": "vezes.",
        "reach_and": "e alcançaram",
        "reach_people": "pessoas diferentes.",
        "followers_headline": "Novas pessoas decidiram acompanhar",
        "followers_unit": "novos seguidores",
        "followers_growth": "+{pct} em doze meses.",
        "followers_before": "Onde comecei",
        "followers_after": "Onde estou agora",
        "most_viewed_label": "Meu post mais visto",
        "impressions_unit": "impressões",
        "engagements_unit": "engajamentos",
        "reactions_unit": "reações",
        "most_engaged_label": "Meu post com mais engajamento",
        "most_engaged_line": "em {impressions} impressões: uma taxa de {rate}, {comparison}",
        "different_headline": "Mais dois que viajaram longe",
        "nth_most_viewed": "meu {ordinal} post mais visto",
        "topics_headline": "Meus temas:",
        "topics_note": "O tamanho reflete quantas vezes cada tema apareceu nos títulos e hashtags dos meus {posts} posts.",
        "readers_headline": "Onde estão meus leitores",
        "readers_plus": "Mais {items}.",
        "readers_and_each": "e {pct} de cada um entre {items}",
        "readers_industry_lead": "de quem me segue trabalha em",
        "summary_headline": "O ano em seis números",
        "summary_impressions": "Impressões",
        "summary_reached": "Pessoas alcançadas",
        "summary_followers": "Novos seguidores",
        "summary_posts": "Posts",
        "summary_top_month": "Melhor mês",
        "summary_top_topic": "Tema principal",
        "summary_most_viewed": "Post mais visto",
        "summary_closing": "Obrigado por ler, compartilhar e debater. Rumo a {year}.",
        "cta_kicker": "Quer um desses?",
        "cta_word": "FAÇA O SEU",
        "cta_lead": "Dois jeitos de montar o seu:",
        "cta_one": "1 · Acesse no GitHub e clone",
        "cta_two": "2 · Ou tire um print deste slide",
        "cta_skill_before": "Mostre o print ao Claude, peça para baixar a skill",
        "cta_skill_after": "desse repositório e diga: “Make my LinkedIn Wrapped.”",
        "cta_credit": "Template created by Wilson Falco, M.D.",
        "cmp_below": "abaixo da minha média do ano",
        "cmp_on_par": "em linha com a minha média do ano",
        "cmp_above": "bem acima da minha média do ano",
        "cmp_one_half": "uma vez e meia a minha média do ano",
        "cmp_twice": "o dobro da minha média do ano",
        "cmp_two_half": "duas vezes e meia a minha média do ano",
        "cmp_three": "o triplo da minha média do ano",
        "cmp_times": "{factor}× a minha média do ano",
        "quiet_month_note": "{month}: nenhum post, {impressions} impressões, cerca de {per_day} por dia.",
    },
}

_ORDINALS_PT = {1: "1º", 2: "2º", 3: "3º", 4: "4º", 5: "5º"}

#: Portuguese names for the built-in topic labels. Labels a user writes in
#: config.yaml (post_topics, topics.rules) are shown exactly as written.
_TOPIC_LABELS_PT = {
    "Jobs & mentorship": "Vagas & mentoria",
    "Milestones": "Conquistas",
    "Trials & protocols": "Ensaios & protocolos",
    "Research & methods": "Pesquisa & métodos",
    "Data & visuals": "Dados & visualização",
    "Public health": "Saúde pública",
    "Teaching & guides": "Ensino & guias",
    "Personal & reflection": "Pessoal & reflexões",
    "Other": "Outros",
}


class I18n:
    """Formatter + string table for one language."""

    def __init__(self, lang: str = "en") -> None:
        if lang not in LANGUAGES:
            raise ValueError(f"Unsupported language {lang!r}; choose one of {LANGUAGES}.")
        self.lang = lang
        self._strings = _STRINGS[lang]

    # -- strings ---------------------------------------------------------- #
    def s(self, key: str, **kwargs: Any) -> str:
        """Look up a string, formatting any placeholders."""
        template = self._strings.get(key)
        if template is None:
            raise KeyError(f"Unknown string {key!r} for language {self.lang!r}.")
        return template.format(**kwargs) if kwargs else template

    def topic(self, label: Any) -> str:
        """Display name of a topic label in this language."""
        text = str(label or "")
        if self.lang == "pt":
            return _TOPIC_LABELS_PT.get(text, text)
        return text

    # -- numbers ---------------------------------------------------------- #
    def num(self, value: Any, decimals: int = 0) -> str:
        """``31572`` → ``31,572`` (en) / ``31.572`` (pt)."""
        if value is None:
            return "—"
        text = f"{float(value):,.{decimals}f}"
        if self.lang == "pt":
            text = text.translate(str.maketrans({",": ".", ".": ","}))
        return text

    def signed(self, value: Any, decimals: int = 0) -> str:
        if value is None:
            return "—"
        prefix = "+" if value > 0 else ""
        return prefix + self.num(value, decimals)

    def pct(self, fraction: Any, decimals: int = 1) -> str:
        """``0.019`` → ``1.9%`` (en) / ``1,9%`` (pt)."""
        if fraction is None:
            return "—"
        return self.num(fraction * 100, decimals) + "%"

    def pct_change(self, fraction: Any, decimals: int = 0) -> str:
        if fraction is None:
            return "—"
        return ("+" if fraction > 0 else "") + self.pct(fraction, decimals)

    def decimal(self, value: Any, decimals: int = 1) -> str:
        return self.num(value, decimals) if value is not None else "—"

    def ordinal(self, number: int) -> str:
        if self.lang == "pt":
            return _ORDINALS_PT.get(number, f"{number}º")
        if 10 <= number % 100 <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
        return f"{number}{suffix}"

    # -- dates ------------------------------------------------------------ #
    @staticmethod
    def _as_date(value: Any) -> date | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        try:
            return datetime.fromisoformat(str(value)[:10]).date()
        except ValueError:
            return None

    def date(self, value: Any, style: str = "short") -> str:
        """``2026-07-15`` → ``Jul 15, 2026`` (en) / ``15 de jul de 2026`` (pt)."""
        day = self._as_date(value)
        if day is None:
            return "—"
        name = _MONTHS[self.lang][style][day.month - 1]
        if self.lang == "pt":
            return f"{day.day} de {name} de {day.year}"
        return f"{name} {day.day}, {day.year}"

    def month_label(self, year: int, month: int, style: str = "long") -> str:
        name = _MONTHS[self.lang][style][month - 1]
        if self.lang == "pt":
            return f"{name} de {year}" if style == "long" else f"{name}/{str(year)[-2:]}"
        return f"{name} {year}" if style == "long" else f"{name} ’{str(year)[-2:]}"

    def month_short(self, year: int, month: int) -> str:
        return self.month_label(year, month, style="short")

    def period(self, start: Any, end: Any) -> str:
        return f"{self.date(start)} – {self.date(end)}"

    # -- generated comparisons --------------------------------------------- #
    def comparison(self, factor: Any) -> str:
        """Turn "this post's rate ÷ my average rate" into words.

        Nothing here is hand-written per account: the band is picked from the
        ratio in ``metrics.json``.
        """
        if factor is None:
            return self.s("cmp_on_par")
        bands = (
            (0.90, "cmp_below"),
            (1.10, "cmp_on_par"),
            (1.40, "cmp_above"),
            (1.75, "cmp_one_half"),
            (2.25, "cmp_twice"),
            (2.75, "cmp_two_half"),
            (3.25, "cmp_three"),
        )
        for limit, key in bands:
            if factor < limit:
                return self.s(key)
        return self.s("cmp_times", factor=self.decimal(factor, 1))
