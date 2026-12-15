#!/usr/bin/env python3
"""Generate the how-it-runs flowchart in docs/, in English and Portuguese.

Both SVGs come from one layout so they can never drift apart.

    python scripts/make_flowchart.py
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

INK = "#0E0E12"
CREAM = "#F4F1EA"
VIOLET = "#5B2BFF"
LIME = "#C6F432"
CORAL = "#FF5A36"
SKY = "#6FD3FF"

W, H = 1000, 1112
FONT = "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, 'SFMono-Regular', Menlo, monospace"

TEXT = {
    "en": {
        "title": "How to run it",
        "step1_n": "1",
        "step1": ["LinkedIn → Analytics → Content", "Export the last 365 days"],
        "step1_out": "AggregateAnalytics_*.xlsx",
        "step2_n": "2",
        "step2": ["Drop the file into", "private/  (never committed)"],
        "fork": "pick one",
        "a_title": "A · Terminal",
        "a_lines": [
            "pip install -e .",
            "playwright install chromium",
            "linkedin-wrapped build \\",
            "  --input private/ --out out/",
        ],
        "b_title": "B · Claude",
        "b_lines": [
            "Copy skills/linkedin-wrapped/",
            "into .claude/skills/",
            "",
            "“Make my LinkedIn Wrapped.”",
        ],
        "step3_n": "3",
        "step3": ["out/cards/01.png … 10.png", "out/linkedin-wrapped.pdf", "out/metrics.json"],
        "step4_n": "4",
        "step4": ["Post the PDF on LinkedIn", "as a document → swipeable carousel"],
        "note": "Everything runs on your machine. The export never leaves it.",
    },
    "pt": {
        "title": "Como executar",
        "step1_n": "1",
        "step1": ["LinkedIn → Análises → Conteúdo", "Exporte os últimos 365 dias"],
        "step1_out": "AggregateAnalytics_*.xlsx",
        "step2_n": "2",
        "step2": ["Coloque o arquivo em", "private/  (nunca vai para o Git)"],
        "fork": "escolha um",
        "a_title": "A · Terminal",
        "a_lines": [
            "pip install -e .",
            "playwright install chromium",
            "linkedin-wrapped build \\",
            "  --input private/ --lang pt",
        ],
        "b_title": "B · Claude",
        "b_lines": [
            "Copie skills/linkedin-wrapped/",
            "para .claude/skills/",
            "",
            "“Make my LinkedIn Wrapped.”",
        ],
        "step3_n": "3",
        "step3": ["out/cards/01.png … 10.png", "out/linkedin-wrapped.pdf", "out/metrics.json"],
        "step4_n": "4",
        "step4": ["Publique o PDF no LinkedIn", "como documento → carrossel"],
        "note": "Tudo roda na sua máquina. O export nunca sai dela.",
    },
}


def box(x, y, w, h, fill, stroke=INK, radius=14, width=4) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'
    )


def text(x, y, value, *, size=22, weight=600, fill=INK, family=FONT, anchor="start") -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
        f'xml:space="preserve">{escape(value)}</text>'
    )


def badge(x, y, label) -> str:
    return (
        f'<circle cx="{x}" cy="{y}" r="22" fill="{INK}"/>'
        + text(x, y + 8, label, size=24, weight=800, fill=LIME, anchor="middle")
    )


def arrow(x, y1, y2) -> str:
    return (
        f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2 - 12}" stroke="{INK}" '
        f'stroke-width="4" marker-end="url(#tip)"/>'
    )


def elbow(x1, y1, x2, y2) -> str:
    mid = y1 + 34
    return (
        f'<path d="M {x1} {y1} L {x1} {mid} L {x2} {mid} L {x2} {y2 - 12}" fill="none" '
        f'stroke="{INK}" stroke-width="4" marker-end="url(#tip)"/>'
    )


def build(lang: str) -> str:
    s = TEXT[lang]
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}" role="img" aria-label="{escape(s["title"])}">',
        "<defs>"
        f'<marker id="tip" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" '
        f'markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{INK}"/></marker></defs>',
        f'<rect width="{W}" height="{H}" fill="{CREAM}"/>',
        f'<circle cx="{W - 40}" cy="46" r="92" fill="{LIME}"/>',
        f'<circle cx="{W - 24}" cy="{H - 18}" r="74" fill="{SKY}"/>',
        text(60, 74, s["title"], size=44, weight=800),
    ]

    # 1 - export
    parts += [
        box(60, 112, 880, 118, "#FFFFFF"),
        badge(104, 150, s["step1_n"]),
        text(146, 146, s["step1"][0], size=25, weight=700),
        text(146, 180, s["step1"][1], size=22, weight=500),
        text(146, 212, s["step1_out"], size=20, weight=500, family=MONO, fill=VIOLET),
        arrow(500, 230, 266),
    ]

    # 2 - private/
    parts += [
        box(60, 266, 880, 104, "#FFFFFF"),
        badge(104, 304, s["step2_n"]),
        text(146, 300, s["step2"][0], size=25, weight=700),
        text(146, 334, s["step2"][1], size=22, weight=500, family=MONO, fill=VIOLET),
    ]

    # fork into A and B, with the label punched through the connector
    parts += [
        elbow(500, 370, 280, 436),
        elbow(500, 370, 720, 436),
        f'<rect x="432" y="386" width="136" height="32" fill="{CREAM}"/>',
        text(500, 410, s["fork"], size=20, weight=700, fill=INK, anchor="middle"),
    ]

    a_x, b_x, fork_y, fork_h = 60, 520, 436, 206
    parts += [
        box(a_x, fork_y, 420, fork_h, LIME),
        text(a_x + 28, fork_y + 44, s["a_title"], size=25, weight=800),
    ]
    for i, line in enumerate(s["a_lines"]):
        parts.append(
            text(a_x + 28, fork_y + 86 + i * 30, line, size=17, weight=500, family=MONO)
        )

    parts += [
        box(b_x, fork_y, 420, fork_h, VIOLET),
        text(b_x + 28, fork_y + 44, s["b_title"], size=25, weight=800, fill="#FFFFFF"),
    ]
    for i, line in enumerate(s["b_lines"]):
        parts.append(
            text(
                b_x + 28,
                fork_y + 86 + i * 30,
                line,
                size=17,
                weight=600,
                family=MONO if i < 2 else FONT,
                fill=LIME if i == 3 else "#FFFFFF",
            )
        )

    # merge
    merge_y = fork_y + fork_h
    parts += [
        f'<path d="M 270 {merge_y} L 270 {merge_y + 36} L 730 {merge_y + 36} L 730 {merge_y}" '
        f'fill="none" stroke="{INK}" stroke-width="4"/>',
        arrow(500, merge_y + 36, merge_y + 86),
    ]

    # 3 - output
    out_y = merge_y + 86
    parts += [box(60, out_y, 880, 148, "#FFFFFF"), badge(104, out_y + 40, s["step3_n"])]
    for i, line in enumerate(s["step3"]):
        parts.append(
            text(146, out_y + 46 + i * 36, line, size=21, weight=600, family=MONO,
                 fill=VIOLET if i == 1 else INK)
        )
    parts.append(arrow(500, out_y + 148, out_y + 196))

    # 4 - post
    post_y = out_y + 196
    parts += [
        box(60, post_y, 880, 104, CORAL),
        badge(104, post_y + 38, s["step4_n"]),
        text(146, post_y + 36, s["step4"][0], size=25, weight=800),
        text(146, post_y + 70, s["step4"][1], size=21, weight=600),
        text(60, post_y + 168, s["note"], size=20, weight=600, fill=INK),
        "</svg>",
    ]
    return "\n".join(parts)


def main() -> None:
    docs = Path(__file__).resolve().parents[1] / "docs"
    docs.mkdir(exist_ok=True)
    for lang in ("en", "pt"):
        destination = docs / f"flow-{lang}.svg"
        destination.write_text(build(lang) + "\n", encoding="utf-8")
        print(f"wrote {destination}")


if __name__ == "__main__":
    main()
