"""Parse a LinkedIn analytics export (``AggregateAnalytics_*.xlsx``) into typed data.

Everything in the export arrives as *text* ("31572", "12/16/2025", "2%"), the
workbook carries no default style, and sheet names follow the language of the
LinkedIn UI the export was made in. This module hides all of that and hands the
rest of the pipeline clean Python objects.

Nothing here touches the network and nothing is cached: parsing is pure.
"""

from __future__ import annotations

import re
import unicodedata
import warnings
import zipfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import openpyxl

#: Ceiling on the total uncompressed size of an .xlsx, as a zip-bomb guard.
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024

__all__ = [
    "Export",
    "DailyPoint",
    "FollowerDay",
    "DemographicEntry",
    "PostRow",
    "ExportError",
    "MissingSheetError",
    "parse_export",
    "find_export",
    "title_from_url",
    "to_int",
    "to_date",
    "to_percentage",
]


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class ExportError(Exception):
    """The workbook is not a LinkedIn analytics export we can read."""


class MissingSheetError(ExportError):
    """A sheet the pipeline needs is absent from the workbook."""


# --------------------------------------------------------------------------- #
# Sheet / header vocabulary (English + Portuguese)
# --------------------------------------------------------------------------- #
def _norm(value: Any) -> str:
    """Upper-case, accent-free, whitespace-collapsed key for fuzzy matching."""
    if value is None:
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^0-9A-Za-z]+", " ", text)
    return " ".join(text.upper().split())


SHEET_ALIASES: dict[str, tuple[str, ...]] = {
    "discovery": ("DISCOVERY", "DESCOBERTA", "DESCOBRIMENTO"),
    "engagement": ("ENGAGEMENT", "ENGAJAMENTO"),
    "recent_posts": (
        "MOST RECENT POSTS",
        "PUBLICACOES MAIS RECENTES",
        "POSTS MAIS RECENTES",
    ),
    "top_posts": ("TOP POSTS", "PRINCIPAIS PUBLICACOES", "MELHORES PUBLICACOES"),
    "followers": ("FOLLOWERS", "SEGUIDORES"),
    "audience": (
        "AUDIENCE DEMOGRAPHICS",
        "DADOS DEMOGRAFICOS DO PUBLICO",
        "DEMOGRAFIA DO PUBLICO",
    ),
    "content": (
        "CONTENT DEMOGRAPHICS",
        "DADOS DEMOGRAFICOS DO CONTEUDO",
        "DEMOGRAFIA DO CONTEUDO",
    ),
}

#: Sheets the pipeline cannot run without.
REQUIRED_SHEETS = ("discovery", "engagement", "followers")

COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "url": ("POST URL", "URL DA PUBLICACAO", "URL DO POST"),
    "publish_date": (
        "POST PUBLISH DATE",
        "DATA DE PUBLICACAO DA PUBLICACAO",
        "DATA DE PUBLICACAO",
    ),
    "post_type": ("POST TYPE", "TIPO DE PUBLICACAO", "TIPO DE POST"),
    "impressions": ("IMPRESSIONS", "IMPRESSOES"),
    "impressions_in_network": (
        "IMPRESSIONS IN NETWORK",
        "IMPRESSOES NA REDE",
        "IMPRESSOES DENTRO DA REDE",
    ),
    "impressions_out_network": (
        "IMPRESSIONS OUT OF NETWORK",
        "IMPRESSOES FORA DA REDE",
    ),
    "members_reached": ("MEMBERS REACHED", "MEMBROS ALCANCADOS"),
    "followers_gained": ("FOLLOWERS GAINED", "SEGUIDORES GANHOS", "NOVOS SEGUIDORES"),
    "profile_viewers": (
        "PROFILE VIEWERS",
        "VISUALIZACOES DO PERFIL",
        "VISITANTES DO PERFIL",
    ),
    "reactions": ("REACTIONS", "REACOES"),
    "comments": ("COMMENTS", "COMENTARIOS"),
    "reposts": ("REPOSTS", "REPUBLICACOES", "COMPARTILHAMENTOS"),
    "saves": ("SAVES", "SALVAMENTOS", "ITENS SALVOS"),
    "sends": ("SENDS", "ENVIOS"),
    "custom_button_engagements": (
        "CUSTOM BUTTON ENGAGEMENTS",
        "ENGAJAMENTOS DO BOTAO PERSONALIZADO",
    ),
    "link_visits": ("VISITS TO LINKS", "VISITAS AOS LINKS", "VISITAS A LINKS"),
    "engagements": ("ENGAGEMENTS", "ENGAJAMENTOS"),
    "date": ("DATE", "DATA"),
    "new_followers": ("NEW FOLLOWERS", "NOVOS SEGUIDORES"),
    "demographic": ("TOP DEMOGRAPHICS", "PRINCIPAIS DADOS DEMOGRAFICOS", "DEMOGRAFIA"),
    "value": ("VALUE", "VALOR"),
    "percentage": ("PERCENTAGE", "PORCENTAGEM", "PERCENTUAL"),
}

_COLUMN_LOOKUP: dict[str, str] = {
    _norm(alias): canonical
    for canonical, aliases in COLUMN_ALIASES.items()
    for alias in aliases
}

DEMOGRAPHIC_CATEGORIES: dict[str, tuple[str, ...]] = {
    "company": ("COMPANY", "EMPRESA"),
    "location": ("LOCATION", "LOCALIZACAO", "LOCAL"),
    "company_size": ("COMPANY SIZE", "TAMANHO DA EMPRESA"),
    "seniority": ("SENIORITY", "SENIORIDADE", "NIVEL DE SENIORIDADE"),
    "job_title": ("JOB TITLE", "CARGO", "TITULO DO CARGO"),
    "industry": ("INDUSTRY", "SETOR", "AREA DE ATUACAO"),
}

_CATEGORY_LOOKUP: dict[str, str] = {
    _norm(alias): canonical
    for canonical, aliases in DEMOGRAPHIC_CATEGORIES.items()
    for alias in aliases
}

_TOTAL_FOLLOWERS_RE = re.compile(r"TOTAL FOLLOWERS ON|TOTAL DE SEGUIDORES EM")


# --------------------------------------------------------------------------- #
# Scalar coercion
# --------------------------------------------------------------------------- #
_NUMBER_CLEAN_RE = re.compile(r"[\s ,]")


def to_int(value: Any, default: int | None = None) -> int | None:
    """Coerce an exported cell to ``int``.

    Handles thousands separators, stray whitespace and the negative engagement
    counts LinkedIn occasionally reports when it retracts activity.
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(round(value))
    text = str(value).strip()
    if not text or text in {"-", "—", "N/A", "n/a"}:
        return default
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    text = _NUMBER_CLEAN_RE.sub("", text)
    # A European-style "1.234" is a thousands separator, "1.5" is a decimal.
    if text.count(".") == 1 and len(text.split(".")[1]) == 3 and len(text.split(".")[0]) <= 3:
        text = text.replace(".", "")
    try:
        number = int(round(float(text)))
    except ValueError:
        return default
    return -number if negative else number


def to_date(value: Any) -> date | None:
    """Coerce an exported cell to ``date``.

    LinkedIn writes ``M/D/YYYY`` in English exports; localized exports may write
    ``D/M/YYYY``. We prefer month-first and fall back to day-first only when
    month-first is impossible (e.g. ``25/12/2026``).
    """
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if iso:
        return date(int(iso[1]), int(iso[2]), int(iso[3]))
    slash = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", text)
    if not slash:
        return None
    first, second, year_part = int(slash[1]), int(slash[2]), int(slash[3])
    year = year_part + 2000 if year_part < 100 else year_part
    for month, day in ((first, second), (second, first)):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return None


def to_percentage(value: Any) -> tuple[str, float | None]:
    """Return ``(original_text, fraction)`` for a percentage cell.

    ``"< 1%"`` keeps its text and yields ``None`` rather than a made-up 0.5%:
    the pipeline never invents a number LinkedIn declined to give.
    """
    if value is None:
        return "", None
    text = str(value).strip()
    if not text:
        return "", None
    if text.startswith("<") or text.startswith(">"):
        return text, None
    match = re.search(r"-?\d+(?:[.,]\d+)?", text)
    if not match:
        return text, None
    number = float(match.group(0).replace(",", "."))
    return text, number / 100.0 if "%" in text else number


# --------------------------------------------------------------------------- #
# Post titles derived from the URL slug
# --------------------------------------------------------------------------- #
_SLUG_SUFFIX_RE = re.compile(
    r"-(?:share|ugcpost|activity|ugcPost)-\d+-[A-Za-z0-9_\-]+$", re.IGNORECASE
)

#: Function words that mark a slug as a sentence rather than a hashtag run.
_STOPWORDS = frozenset(
    """a an the and or of to in on for with without from by at as is are was were be been
    my our your their its it this that these those how why what when who new not no but
    more most than into over under about after before during we i you they he she them us
    can will just now out up down off again very also only even more less""".split()
)


def _slug_from_url(url: str) -> str:
    path = re.sub(r"[?#].*$", "", (url or "").strip().rstrip("/"))
    match = re.search(r"/posts/([^/]+)", path)
    if not match:
        return ""
    remainder = match.group(1)
    # linkedin.com/posts/<handle>_<slug>-share-<id>-<hash>
    slug = remainder.split("_", 1)[1] if "_" in remainder else remainder
    return _SLUG_SUFFIX_RE.sub("", slug)


def _looks_like_hashtags(tokens: list[str]) -> bool:
    """True when a slug is a run of hashtags (``publichealth-burncare``)."""
    if not 1 <= len(tokens) <= 6:
        return False
    if any(token.lower() in _STOPWORDS for token in tokens):
        return False
    return all(len(token) >= 6 for token in tokens)


def title_from_url(url: str, overrides: dict[str, str] | None = None) -> str:
    """Best-effort human title for a post.

    The export carries no post text, so the slug is all we have. Hashtag-only
    slugs come back as hashtags; sentence slugs come back as a sentence. Anything
    in ``overrides`` (keyed by full URL or by post id) wins.
    """
    if overrides:
        cleaned = (url or "").strip()
        if cleaned in overrides:
            return overrides[cleaned]
        post_id = re.search(r"(?:share|ugcPost|activity)-(\d+)", cleaned, re.IGNORECASE)
        if post_id and post_id.group(1) in overrides:
            return overrides[post_id.group(1)]
    slug = _slug_from_url(url)
    if not slug:
        return "Untitled post"
    tokens = [token for token in slug.split("-") if token]
    if not tokens:
        return "Untitled post"
    if _looks_like_hashtags(tokens):
        return " ".join("#" + token.lower() for token in tokens)
    words = ["I" if token == "i" else token for token in tokens]
    text = " ".join(words)
    return text[:1].upper() + text[1:]


def hashtags_from_url(url: str) -> list[str]:
    """Hashtags embedded in the slug, when the slug is a hashtag run."""
    tokens = [token for token in _slug_from_url(url).split("-") if token]
    if tokens and _looks_like_hashtags(tokens):
        return ["#" + token.lower() for token in tokens]
    return []


# --------------------------------------------------------------------------- #
# Data model
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DailyPoint:
    """One row of the ``ENGAGEMENT`` sheet."""

    date: date
    impressions: int
    engagements: int


@dataclass(frozen=True)
class FollowerDay:
    """One row of the ``FOLLOWERS`` sheet."""

    date: date
    new_followers: int


@dataclass(frozen=True)
class DemographicEntry:
    """One row of a demographics sheet. ``pct_num`` is ``None`` for ``"< 1%"``."""

    category: str
    value: str
    percentage_text: str
    pct_num: float | None


@dataclass
class PostRow:
    """A post, merged from every sheet that mentions its URL."""

    url: str
    publish_date: date | None = None
    impressions: int | None = None
    engagements: int | None = None
    post_type: str = ""
    members_reached: int | None = None
    followers_gained: int | None = None
    profile_viewers: int | None = None
    reactions: int | None = None
    comments: int | None = None
    reposts: int | None = None
    saves: int | None = None
    sends: int | None = None
    custom_button_engagements: int | None = None
    link_visits: int | None = None
    impressions_in_network: int | None = None
    impressions_out_network: int | None = None
    #: True when ``engagements`` was summed from components instead of reported.
    engagements_estimated: bool = False
    sources: set[str] = field(default_factory=set)

    @property
    def post_id(self) -> str:
        match = re.search(r"(?:share|ugcPost|activity)-(\d+)", self.url, re.IGNORECASE)
        return match.group(1) if match else self.url

    @property
    def engagement_rate(self) -> float | None:
        if not self.impressions or self.engagements is None:
            return None
        return self.engagements / self.impressions

    def title(self, overrides: dict[str, str] | None = None) -> str:
        return title_from_url(self.url, overrides)

    @property
    def hashtags(self) -> list[str]:
        return hashtags_from_url(self.url)


@dataclass
class Export:
    """Everything the pipeline reads out of one workbook."""

    source_path: Path
    period_label: str
    total_impressions: int
    total_members_reached: int
    engagement: list[DailyPoint]
    followers_total: int
    followers_total_date: date | None
    followers_daily: list[FollowerDay]
    posts: list[PostRow]
    audience: list[DemographicEntry]
    content: list[DemographicEntry]
    #: True when a TOP POSTS list hit LinkedIn's 50-row cap, so post counts are a floor.
    posts_truncated: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def period_start(self) -> date:
        return self.engagement[0].date

    @property
    def period_end(self) -> date:
        return self.engagement[-1].date

    @property
    def days(self) -> int:
        return len(self.engagement)

    def posts_in_period(self) -> list[PostRow]:
        """Posts published inside the export window.

        ``TOP POSTS`` also lists older posts that still earned impressions this
        year; year-level totals always come from ``ENGAGEMENT``/``DISCOVERY``.
        """
        start, end = self.period_start, self.period_end
        return [
            post
            for post in self.posts
            if post.publish_date and start <= post.publish_date <= end
        ]


# --------------------------------------------------------------------------- #
# Sheet readers
# --------------------------------------------------------------------------- #
def _rows(sheet) -> list[list[Any]]:
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def _cell(row: list[Any], index: int) -> Any:
    return row[index] if 0 <= index < len(row) else None


def _find_header_row(rows: list[list[Any]], wanted: str, limit: int = 12) -> int:
    """Index of the first row holding a cell matching the ``wanted`` column."""
    target = COLUMN_ALIASES[wanted]
    normalized = {_norm(alias) for alias in target}
    for index, row in enumerate(rows[:limit]):
        if any(_norm(cell) in normalized for cell in row):
            return index
    raise ExportError(f"Could not find a header row containing {target[0]!r}.")


def _map_columns(header: list[Any]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for index, cell in enumerate(header):
        canonical = _COLUMN_LOOKUP.get(_norm(cell))
        if canonical and canonical not in mapping:
            mapping[canonical] = index
    return mapping


def _read_discovery(rows: list[list[Any]]) -> tuple[str, int, int]:
    period_label, impressions, reached = "", 0, 0
    for row in rows:
        label = _norm(_cell(row, 0))
        value = _cell(row, 1)
        if label in {"OVERALL PERFORMANCE", "DESEMPENHO GERAL"}:
            period_label = str(value or "").strip()
        elif label in {_norm(a) for a in COLUMN_ALIASES["impressions"]}:
            impressions = to_int(value, 0) or 0
        elif label in {_norm(a) for a in COLUMN_ALIASES["members_reached"]}:
            reached = to_int(value, 0) or 0
    return period_label, impressions, reached


def _read_engagement(rows: list[list[Any]]) -> list[DailyPoint]:
    header_index = _find_header_row(rows, "date")
    columns = _map_columns(rows[header_index])
    for required in ("date", "impressions", "engagements"):
        if required not in columns:
            raise ExportError(f"ENGAGEMENT sheet has no {required!r} column.")
    points: list[DailyPoint] = []
    for row in rows[header_index + 1 :]:
        day = to_date(_cell(row, columns["date"]))
        if day is None:
            continue
        points.append(
            DailyPoint(
                date=day,
                impressions=to_int(_cell(row, columns["impressions"]), 0) or 0,
                # Engagements can legitimately be negative (LinkedIn retractions).
                engagements=to_int(_cell(row, columns["engagements"]), 0) or 0,
            )
        )
    if not points:
        raise ExportError("ENGAGEMENT sheet has no daily rows.")
    points.sort(key=lambda point: point.date)
    return points


def _read_followers(rows: list[list[Any]]) -> tuple[int, date | None, list[FollowerDay]]:
    total, total_date = 0, None
    for row in rows[:4]:
        label = str(_cell(row, 0) or "")
        if _TOTAL_FOLLOWERS_RE.search(_norm(label)):
            total = to_int(_cell(row, 1), 0) or 0
            total_date = to_date(re.sub(r"(?i)^[^0-9]*", "", label))
            break
    header_index = _find_header_row(rows, "date")
    columns = _map_columns(rows[header_index])
    daily: list[FollowerDay] = []
    for row in rows[header_index + 1 :]:
        day = to_date(_cell(row, columns.get("date", 0)))
        if day is None:
            continue
        daily.append(
            FollowerDay(
                date=day,
                new_followers=to_int(_cell(row, columns.get("new_followers", 1)), 0) or 0,
            )
        )
    daily.sort(key=lambda entry: entry.date)
    return total, total_date, daily


def _read_demographics(rows: list[list[Any]]) -> list[DemographicEntry]:
    if not rows:
        return []
    try:
        header_index = _find_header_row(rows, "demographic")
    except ExportError:
        header_index = 0
    columns = _map_columns(rows[header_index])
    category_col = columns.get("demographic", 0)
    value_col = columns.get("value", 1)
    percentage_col = columns.get("percentage", 2)
    entries: list[DemographicEntry] = []
    for row in rows[header_index + 1 :]:
        raw_category = _cell(row, category_col)
        value = str(_cell(row, value_col) or "").strip()
        if not value:
            continue
        canonical = _CATEGORY_LOOKUP.get(_norm(raw_category), _norm(raw_category).lower())
        text, number = to_percentage(_cell(row, percentage_col))
        entries.append(
            DemographicEntry(
                category=canonical,
                value=value,
                percentage_text=text,
                pct_num=number,
            )
        )
    return entries


def _read_recent_posts(rows: list[list[Any]]) -> list[dict[str, Any]]:
    header_index = _find_header_row(rows, "url")
    columns = _map_columns(rows[header_index])
    records: list[dict[str, Any]] = []
    for row in rows[header_index + 1 :]:
        url = str(_cell(row, columns["url"]) or "").strip()
        if not url:
            continue
        record: dict[str, Any] = {"url": url}
        for name, index in columns.items():
            if name == "url":
                continue
            raw = _cell(row, index)
            if name == "publish_date":
                record[name] = to_date(raw)
            elif name == "post_type":
                record[name] = str(raw or "").strip()
            else:
                record[name] = to_int(raw)
        records.append(record)
    return records


def _read_top_posts(rows: list[list[Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Read the two ranking tables that sit side by side on ``TOP POSTS``.

    Column A-C ranks by engagements, column E-G by impressions. The two lists
    have different lengths and do not contain the same posts, so each block is
    read independently and merged by URL later.
    """
    header_index = _find_header_row(rows, "url")
    header = rows[header_index]
    url_aliases = {_norm(alias) for alias in COLUMN_ALIASES["url"]}
    starts = [index for index, cell in enumerate(header) if _norm(cell) in url_aliases]
    records: list[dict[str, Any]] = []
    truncated = False
    for start in starts:
        metric = _COLUMN_LOOKUP.get(_norm(_cell(header, start + 2)), "impressions")
        block: list[dict[str, Any]] = []
        for row in rows[header_index + 1 :]:
            url = str(_cell(row, start) or "").strip()
            if not url:
                continue
            block.append(
                {
                    "url": url,
                    "publish_date": to_date(_cell(row, start + 1)),
                    metric: to_int(_cell(row, start + 2)),
                }
            )
        if len(block) >= 50:
            truncated = True
        records.extend(block)
    return records, truncated


# --------------------------------------------------------------------------- #
# Merge
# --------------------------------------------------------------------------- #
_ENGAGEMENT_COMPONENTS = (
    "reactions",
    "comments",
    "reposts",
    "saves",
    "sends",
    "custom_button_engagements",
    "link_visits",
)


def _normalize_url(url: str) -> str:
    cleaned = re.sub(r"[?#].*$", "", url.strip()).rstrip("/")
    match = re.search(r"(?:share|ugcPost|activity)-(\d+)", cleaned, re.IGNORECASE)
    return match.group(1) if match else cleaned.lower()


def _merge_posts(
    top_records: list[dict[str, Any]], recent_records: list[dict[str, Any]]
) -> list[PostRow]:
    merged: dict[str, PostRow] = {}
    for source, records in (("top_posts", top_records), ("recent_posts", recent_records)):
        for record in records:
            key = _normalize_url(record["url"])
            post = merged.get(key)
            if post is None:
                post = PostRow(url=record["url"])
                merged[key] = post
            post.sources.add(source)
            for name, value in record.items():
                if name == "url" or value is None:
                    continue
                current = getattr(post, name, None)
                # TOP POSTS is authoritative (it is read first); MOST RECENT POSTS
                # only fills gaps, so a reported 0 is never overwritten by an estimate.
                if current is None or current == "" or source == "top_posts":
                    setattr(post, name, value)
    for post in merged.values():
        if post.engagements is None:
            components = [getattr(post, name) for name in _ENGAGEMENT_COMPONENTS]
            if any(value is not None for value in components):
                post.engagements = sum(value or 0 for value in components)
                post.engagements_estimated = True
    return sorted(
        merged.values(),
        key=lambda post: (post.publish_date or date.min, post.url),
        reverse=True,
    )


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #
def _fallback_period_label(engagement: list[DailyPoint]) -> str:
    """Period label for exports whose DISCOVERY sheet does not carry one."""

    def _stamp(day: date) -> str:
        return f"{day:%b} {day.day}, {day.year}"

    return f"{_stamp(engagement[0].date)} - {_stamp(engagement[-1].date)}"


def find_export(where: str | Path = "private") -> Path:
    """Locate a single ``AggregateAnalytics_*.xlsx`` under ``where``.

    Accepts a direct file path, a directory, or a glob pattern.
    """
    candidate = Path(where)
    if candidate.is_file():
        return candidate
    if candidate.is_dir():
        matches = sorted(candidate.glob("AggregateAnalytics_*.xlsx"))
        if not matches:
            matches = sorted(p for p in candidate.glob("*.xlsx") if not p.name.startswith("~$"))
    else:
        matches = sorted(Path().glob(str(where)))
    matches = [p for p in matches if not p.name.startswith("~$")]
    if not matches:
        raise FileNotFoundError(
            f"No LinkedIn export found at {where!r}. Export 365 days of analytics from "
            "LinkedIn and drop the .xlsx into private/."
        )
    if len(matches) > 1:
        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


def _reject_zip_bomb(path: Path) -> None:
    """Refuse a workbook that would expand to absurd size.

    An .xlsx is a zip. Normally it is your own export, but the skill lets an
    agent point this at a file someone sent you, and openpyxl is explicit that
    it is not hardened against hostile input.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            expanded = sum(info.file_size for info in archive.infolist())
    except (zipfile.BadZipFile, OSError):
        return  # Let openpyxl produce the real error message.
    if expanded > MAX_UNCOMPRESSED_BYTES:
        raise ValueError(
            f"{path.name} expands to {expanded / 1_000_000:.0f} MB, over the "
            f"{MAX_UNCOMPRESSED_BYTES // 1_000_000} MB ceiling. A LinkedIn export is "
            "a few hundred kilobytes; refusing to open this one."
        )


def parse_export(path: str | Path, *, strict: bool = False) -> Export:
    """Read a LinkedIn analytics export into an :class:`Export`.

    Args:
        path: File, directory or glob pointing at the ``.xlsx``.
        strict: Raise instead of warning when an optional sheet is missing.
    """
    resolved = find_export(path)
    _reject_zip_bomb(resolved)
    with warnings.catch_warnings():
        # openpyxl warns on every LinkedIn export; the workbook is still valid.
        warnings.filterwarnings("ignore", message="Workbook contains no default style")
        workbook = openpyxl.load_workbook(resolved, data_only=True, read_only=True)
    try:
        available = {_norm(name): name for name in workbook.sheetnames}
        resolved_sheets: dict[str, str | None] = {}
        for key, aliases in SHEET_ALIASES.items():
            match = next((available[_norm(a)] for a in aliases if _norm(a) in available), None)
            resolved_sheets[key] = match

        missing_required = [key for key in REQUIRED_SHEETS if resolved_sheets[key] is None]
        if missing_required:
            raise MissingSheetError(
                "This workbook is missing the sheet(s) "
                + ", ".join(SHEET_ALIASES[key][0] for key in missing_required)
                + f". Sheets found: {', '.join(workbook.sheetnames)}. "
                "Export 'Content analytics' for the last 365 days from LinkedIn."
            )

        notes: list[str] = []
        sheet_rows: dict[str, list[list[Any]]] = {}
        for key, name in resolved_sheets.items():
            if name is None:
                message = f"Sheet {SHEET_ALIASES[key][0]!r} is missing; related cards will be thin."
                if strict:
                    raise MissingSheetError(message)
                notes.append(message)
                sheet_rows[key] = []
            else:
                sheet_rows[key] = _rows(workbook[name])

        period_label, impressions, reached = _read_discovery(sheet_rows["discovery"])
        engagement = _read_engagement(sheet_rows["engagement"])
        followers_total, followers_date, followers_daily = _read_followers(
            sheet_rows["followers"]
        )
        top_records, truncated = (
            _read_top_posts(sheet_rows["top_posts"]) if sheet_rows["top_posts"] else ([], False)
        )
        recent_records = (
            _read_recent_posts(sheet_rows["recent_posts"])
            if sheet_rows["recent_posts"]
            else []
        )
        posts = _merge_posts(top_records, recent_records)
        audience = _read_demographics(sheet_rows["audience"]) if sheet_rows["audience"] else []
        content = _read_demographics(sheet_rows["content"]) if sheet_rows["content"] else []
    finally:
        workbook.close()

    if truncated:
        notes.append(
            "A TOP POSTS ranking hit LinkedIn's 50-post cap, so the post count is a lower bound."
        )
    if impressions == 0:
        impressions = sum(point.impressions for point in engagement)
        notes.append("DISCOVERY had no impressions total; summed the daily series instead.")

    if followers_daily:
        expected_days = (engagement[-1].date - engagement[0].date).days + 1
        if len(engagement) != expected_days:
            notes.append(
                f"ENGAGEMENT covers {len(engagement)} rows for a "
                f"{expected_days}-day window; some days are missing."
            )

    return Export(
        source_path=resolved,
        period_label=period_label or _fallback_period_label(engagement),
        total_impressions=impressions,
        total_members_reached=reached,
        engagement=engagement,
        followers_total=followers_total,
        followers_total_date=followers_date or engagement[-1].date + timedelta(days=1),
        followers_daily=followers_daily,
        posts=posts,
        audience=audience,
        content=content,
        posts_truncated=truncated,
        warnings=notes,
    )
