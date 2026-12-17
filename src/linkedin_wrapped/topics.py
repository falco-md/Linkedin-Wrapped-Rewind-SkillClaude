"""Topic classification and the word cloud behind card 07.

The export carries no post text, so topics are inferred from the URL slug and
its hashtags. Defaults are deliberately broad; real accuracy comes from the
``topics:`` block in ``config.yaml`` (or, when running as a Claude skill, from
Claude proposing a classification and the user confirming it).
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "TopicRule",
    "DEFAULT_TOPIC_RULES",
    "DEFAULT_TERM_ALIASES",
    "classify",
    "build_topic_cloud",
    "summarize_topics",
    "top_topic",
    "rules_from_config",
]


@dataclass(frozen=True)
class TopicRule:
    """One keyword bucket. First rule with the highest score wins."""

    label: str
    keywords: tuple[str, ...]
    color: str = "violet"


#: Broad starting point. Override per account in ``config.yaml``.
DEFAULT_TOPIC_RULES: tuple[TopicRule, ...] = (
    TopicRule(
        "Jobs & mentorship",
        (
            "hiring", "hire", "job", "jobs", "role", "vacancy", "vacancies", "career",
            "recruit", "recruiting", "intern", "internship", "apply", "applications",
            "open", "position", "mentorship", "mentor", "mentoring", "fellowship",
            "scholarship", "opportunity",
        ),
        "coral",
    ),
    TopicRule(
        "Milestones",
        (
            "published", "accepted", "awarded", "award", "thank", "thanks", "thankyou",
            "anniversary", "milestone", "launch", "launched", "finally", "proud",
            "announcement", "announcing", "out", "today", "followers", "celebrating",
        ),
        "lime",
    ),
    TopicRule(
        "Trials & protocols",
        (
            "trial", "trials", "clinicaltrials", "randomization", "randomised",
            "randomized", "protocol", "protocols", "ppcr", "blinding", "endpoint",
            "placebo", "recruitment",
        ),
        "sky",
    ),
    TopicRule(
        "Research & methods",
        (
            "research", "paper", "papers", "study", "studies", "publication",
            "preprint", "journal", "peer", "review", "reviewer", "registry",
            "cohort", "methods", "methodology", "epidemiology", "biostatistics",
            "statistics", "systematic", "metaanalysis", "chart", "evidence",
            "reproducibility", "openscience", "datasharing", "science",
        ),
        "pink",
    ),
    TopicRule(
        "Data & visuals",
        (
            "data", "dataset", "datasets", "analysis", "visualization", "visualisation",
            "datavisualization", "charts", "plot", "plots", "forest", "dashboard",
            "code", "python", "sql", "mapping", "map", "maps", "entry", "tables",
            "table", "figures",
        ),
        "violet",
    ),
    TopicRule(
        "Public health",
        (
            "publichealth", "globalhealth", "prevention", "policy", "health",
            "burns", "burncare", "trauma", "injury", "triage", "prehospital",
            "admissions", "hospital", "hospitals", "national", "state", "access",
        ),
        "sky",
    ),
    TopicRule(
        "Teaching & guides",
        (
            "guide", "guides", "checklist", "how", "learn", "learning", "teaching",
            "lesson", "lessons", "tutorial", "explain", "course", "courses",
            "reading", "questions", "tips", "beginners", "first",
        ),
        "lime",
    ),
    TopicRule(
        "Personal & reflection",
        (
            "my", "me", "myself", "year", "offline", "learned", "taught", "reflection",
            "reflections", "honest", "rejections", "nobody", "tells", "back",
            "changed", "rewired", "thinking",
        ),
        "coral",
    ),
)

#: Portuguese keywords for the same rules. LinkedIn slugs drop accents
#: ("saude-publica"), while titles typed in config.yaml keep them, so both
#: spellings are listed where they differ.
_PT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Jobs & mentorship": (
        "vaga", "vagas", "emprego", "oportunidade", "oportunidades", "contratando",
        "contratacao", "contratação", "estagio", "estágio", "bolsa", "bolsas", "bolsista",
        "mentoria", "mentora", "carreira", "inscricoes", "inscrições", "selecao",
        "seleção", "residencia", "residência",
    ),
    "Milestones": (
        "publicado", "publicada", "publicamos", "aceito", "aceita", "aprovado",
        "aprovada", "premio", "prêmio", "premiado", "premiada", "premiacao",
        "premiação", "conquista", "conquistas", "obrigado", "obrigada", "gratidao",
        "gratidão", "seguidores", "lancamento", "lançamento", "lancamos", "lançamos",
        "finalmente", "orgulho", "formatura",
    ),
    "Trials & protocols": (
        "ensaio", "ensaios", "ensaioclinico", "ensaiosclinicos", "randomizado",
        "randomizacao", "randomização", "protocolo", "protocolos", "desfecho",
        "desfechos", "cegamento", "recrutamento",
    ),
    "Research & methods": (
        "pesquisa", "pesquisas", "artigo", "artigos", "estudo", "estudos",
        "publicacao", "publicação", "revista", "revisao", "revisão",
        "revisaosistematica", "metanalise", "metanálise", "epidemiologia",
        "bioestatistica", "bioestatística", "estatistica", "estatística",
        "metodologia", "metodos", "métodos", "ciencia", "ciência", "coorte",
        "registro", "evidencia", "evidência", "cientifica", "científica",
    ),
    "Data & visuals": (
        "dados", "analise", "análise", "visualizacao", "visualização", "grafico",
        "gráfico", "graficos", "gráficos", "mapa", "mapas", "mapeamento", "mapeando",
        "tabela", "tabelas", "codigo", "código", "painel",
    ),
    "Public health": (
        "saudepublica", "saude", "saúde", "publica", "pública", "sus", "prevencao",
        "prevenção", "politica", "política", "queimadura", "queimaduras", "lesao",
        "lesão", "triagem", "internacao", "internação", "internacoes", "internações",
        "hospitais", "acesso", "nacional", "estado",
    ),
    "Teaching & guides": (
        "guia", "guias", "dica", "dicas", "aprender", "aprendizado", "ensino",
        "ensinar", "aula", "aulas", "curso", "cursos", "minicurso", "perguntas",
        "iniciantes", "passo",
    ),
    "Personal & reflection": (
        # No "eu"/"meu"/"minha": far too common in Portuguese posts to signal
        # a reflection, and they would pull every first-person post here.
        "reflexao", "reflexão", "reflexoes", "reflexões", "aprendi", "licoes",
        "lições", "jornada", "historia", "história", "rejeicoes", "rejeições",
        "mudou", "desabafo",
    ),
}

DEFAULT_TOPIC_RULES = tuple(
    TopicRule(rule.label, rule.keywords + _PT_KEYWORDS.get(rule.label, ()), rule.color)
    for rule in DEFAULT_TOPIC_RULES
)

#: Hashtag compounds that should read as words in the cloud.
DEFAULT_TERM_ALIASES: dict[str, str] = {
    "publichealth": "Public Health",
    "saudepublica": "Public Health",
    "globalhealth": "Global Health",
    "burncare": "Burn Care",
    "burns": "Burns",
    "openscience": "Open Science",
    "datasharing": "Data Sharing",
    "datavisualization": "Data Visualization",
    "datavisualisation": "Data Visualization",
    "clinicaltrials": "Clinical Trials",
    "researchfellow": "Research Fellowships",
    "postdoctoral": "Research Fellowships",
    "postdoc": "Research Fellowships",
    "fellowship": "Research Fellowships",
    "epidemiology": "Epidemiology",
    "biostatistics": "Biostatistics",
    "reproducibility": "Reproducibility",
    "randomization": "Randomization",
    "metaanalysis": "Meta-analysis",
    "systematic": "Systematic Reviews",
    "mentorship": "Mentorship",
    "mentoring": "Mentorship",
    "mentor": "Mentorship",
    "registry": "Registries",
    "registries": "Registries",
    "cohort": "Cohorts",
    "trauma": "Trauma",
    "injury": "Injury",
    "prevention": "Prevention",
    "triage": "Triage",
    "prehospital": "Prehospital Care",
    "peer": "Peer Review",
    "review": "Peer Review",
    "protocol": "Protocols",
    "protocols": "Protocols",
    "data": "Data",
    "dataset": "Data",
    "charts": "Charts",
    "plots": "Charts",
    "hiring": "Hiring",
    "course": "Courses",
    "courses": "Courses",
    "checklist": "Checklists",
    "methods": "Methods",
    "methodology": "Methods",
    "statistics": "Statistics",
    "policy": "Policy",
    "hospital": "Hospitals",
    "hospitals": "Hospitals",
    "communication": "Communication",
    "science": "Science",
    "students": "Students",
    "writing": "Writing",
}

#: Slug noise that should never reach the cloud.
CLOUD_STOPWORDS = frozenset(
    """a an the and or of to in on for with without from by at as is are was were be been am
    my our your their its it this that these those how why what when who whom new not no but
    more most than into over under about after before during we i you they he she them us
    can will just now out up down off again very also only even less has have had do does did
    if then so such own same too s t don should could would may might must shall here there
    one two three four five six seven eight nine ten first second third next last year years
    day days week weeks month months time times thing things way ways lot lots much many
    been being get got go goes going come comes came make makes made take takes took see sees
    saw know knows knew think thinks thought say says said tell tells told ask asks asked
    need needs needed want wants wanted like likes liked work works worked use uses used
    post posts linkedin share activity ugcpost nobody everything something anything nothing
    everyone someone anyone across whole where which while there their these those other
    others every still really finally never always often sometimes around through between
    among behind beyond within along above below since until unless though although because
    however therefore whether either neither both each any all some none nor yet own
    half quarter third last least best worst good better bad great big small long short
    full empty start started starting end ended ending begin began beginning""".split()
    # Portuguese, with and without accents (slugs drop them).
    + """de da do das dos um uma uns umas em no na nos nas para pra por pelo pela pelos
    pelas com sem que se sua seu suas seus meu minha meus minhas nosso nossa nossos
    nossas foi ser ter tem como mais menos muito muita muitos muitas sobre entre ate até
    ao aos as os quando onde porque tambem também ainda isso isto esse essa esses essas
    este esta estes estas aquele aquela nao não sim mas ele ela eles elas voce você
    voces vocês nos nós hoje ano anos dia dias mes mês meses vez vezes coisa coisas
    esta está estao estão estou era sao são vai vou fazer feito pode podem tudo todo
    toda todos todas cada outro outra outros outras primeiro primeira novo nova qual
    quais quem aqui agora depois antes sempre nunca""".split()
)


# --------------------------------------------------------------------------- #
# Tokenizing
# --------------------------------------------------------------------------- #
def _singular(word: str) -> str:
    """Collapse the obvious plural of a term so "charts"/"chart" count together.

    Deliberately conservative: ``str.rstrip("s")`` would turn "across" into
    "acro", which is how nonsense terms end up in a word cloud.
    """
    if len(word) <= 3 or word.endswith("ss"):
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    for ending in ("ses", "xes", "zes", "ches", "shes"):
        if word.endswith(ending):
            return word[: -len(ending) + 1]
    if word.endswith("s"):
        return word[:-1]
    return word


def _tokens(text: str) -> list[str]:
    return [token for token in re.split(r"[^0-9A-Za-zÀ-ÿ]+", (text or "").lower()) if token]


def post_tokens(title: str, hashtags: Iterable[str] = ()) -> tuple[list[str], list[str]]:
    """Return ``(all_tokens, hashtag_tokens)`` for one post."""
    tags = [tag.lstrip("#").lower() for tag in hashtags]
    return _tokens(title) + tags, tags


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #
def rules_from_config(config: Any) -> tuple[TopicRule, ...]:
    """Build rules from the ``topics.rules`` block of ``config.yaml``.

    Expected shape::

        topics:
          rules:
            - label: Clinical trials
              color: sky
              keywords: [ppcr, trial, protocol]
    """
    raw = (config or {}).get("rules") if isinstance(config, dict) else None
    if not raw:
        return DEFAULT_TOPIC_RULES
    rules: list[TopicRule] = []
    for entry in raw:
        label = str(entry.get("label", "")).strip()
        keywords = tuple(str(k).lower().strip() for k in entry.get("keywords", []) if str(k).strip())
        if label and keywords:
            rules.append(TopicRule(label, keywords, str(entry.get("color", "violet"))))
    return tuple(rules) or DEFAULT_TOPIC_RULES


def classify(
    title: str,
    hashtags: Iterable[str] = (),
    *,
    rules: tuple[TopicRule, ...] = DEFAULT_TOPIC_RULES,
    fallback: str = "Other",
    overrides: dict[str, str] | None = None,
    key: str | None = None,
) -> tuple[str, str]:
    """Return ``(topic_label, color)`` for a post.

    ``overrides`` (keyed by post URL or id) always wins, which is how the Claude
    skill applies a classification the user confirmed.
    """
    if overrides and key and key in overrides:
        label = overrides[key]
        color = next((rule.color for rule in rules if rule.label == label), "violet")
        return label, color
    tokens, tags = post_tokens(title, hashtags)
    token_set, tag_set = set(tokens), set(tags)
    best_rule, best_score = None, 0.0
    for rule in rules:
        score = 0.0
        for keyword in rule.keywords:
            if keyword in tag_set:
                score += 2.0  # an explicit hashtag is a stronger signal
            elif keyword in token_set:
                score += 1.0
        if score > best_score:
            best_rule, best_score = rule, score
    if best_rule is None:
        return fallback, "violet"
    return best_rule.label, best_rule.color


# --------------------------------------------------------------------------- #
# Word cloud
# --------------------------------------------------------------------------- #
def build_topic_cloud(
    posts: Iterable[dict[str, Any]],
    *,
    aliases: dict[str, str] | None = None,
    limit: int = 22,
    min_count: int = 1,
) -> list[dict[str, Any]]:
    """Term frequencies across post titles and hashtags, normalized for display.

    ``weight`` is 0..1 (relative to the most frequent term) and drives font size
    in the template, so the card never has to know the raw counts.
    """
    table = {**DEFAULT_TERM_ALIASES, **{k.lower(): v for k, v in (aliases or {}).items()}}
    counts: dict[str, int] = {}
    reach: dict[str, int] = {}
    for post in posts:
        tokens, tags = post_tokens(post.get("title", ""), post.get("hashtags", ()))
        impressions = post.get("impressions") or 0
        seen: set[str] = set()
        for token in tokens:
            if token in CLOUD_STOPWORDS or len(token) < 3 or token.isdigit():
                continue
            display = table.get(token)
            if display is None:
                stem = _singular(token)
                if stem in CLOUD_STOPWORDS:
                    continue
                if token not in tags and len(token) < 5:
                    continue  # short plain words rarely carry a topic
                display = table.get(stem, stem.title())
            if display in seen:
                continue  # count each term once per post
            seen.add(display)
            counts[display] = counts.get(display, 0) + 1
            reach[display] = reach.get(display, 0) + impressions
    # Frequency first; ties go to the term that reached the most people, so a
    # cloud of mostly once-seen terms still highlights what actually landed.
    ranked = sorted(
        ((term, count) for term, count in counts.items() if count >= min_count),
        key=lambda item: (-item[1], -reach.get(item[0], 0), item[0]),
    )[:limit]
    if not ranked:
        return []
    top = ranked[0][1]
    return [
        {
            "term": term,
            "count": count,
            "weight": round(count / top, 3),
            "impressions": reach.get(term, 0),
        }
        for term, count in ranked
    ]


# --------------------------------------------------------------------------- #
# Per-topic performance
# --------------------------------------------------------------------------- #
@dataclass
class _Bucket:
    label: str
    color: str
    impressions: int = 0
    engagements: int = 0
    impression_values: list[int] = field(default_factory=list)
    posts: int = 0


def summarize_topics(posts: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Posts, median impressions and aggregate rate (Σ eng ÷ Σ imp) per topic."""
    buckets: dict[str, _Bucket] = {}
    for post in posts:
        label = post.get("topic") or "Other"
        bucket = buckets.setdefault(label, _Bucket(label, post.get("topic_color", "violet")))
        bucket.posts += 1
        impressions = post.get("impressions") or 0
        engagements = post.get("engagements") or 0
        bucket.impressions += impressions
        bucket.engagements += engagements
        if impressions:
            bucket.impression_values.append(impressions)
    summary = [
        {
            "label": bucket.label,
            "color": bucket.color,
            "posts": bucket.posts,
            "impressions": bucket.impressions,
            "engagements": bucket.engagements,
            "median_impressions": int(statistics.median(bucket.impression_values))
            if bucket.impression_values
            else 0,
            "engagement_rate": (bucket.engagements / bucket.impressions)
            if bucket.impressions
            else None,
        }
        for bucket in buckets.values()
    ]
    summary.sort(key=lambda row: (row["engagement_rate"] or -1, row["posts"]), reverse=True)
    return summary


def top_topic(topics: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """The topic to call "best", shared by card 09 and the caption.

    ``topics`` is already sorted by engagement rate. A topic with a single post
    can top that list on one lucky post, so prefer topics with at least two;
    fall back to the full list only when no topic repeats.
    """
    topics = topics or []
    repeated = [topic for topic in topics if (topic.get("posts") or 0) >= 2]
    return (repeated or topics or [None])[0]
