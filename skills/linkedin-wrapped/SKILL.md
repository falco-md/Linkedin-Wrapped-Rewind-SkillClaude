---
name: linkedin-wrapped
description: Turns a LinkedIn analytics export (AggregateAnalytics_*.xlsx) into a 10-card "Wrapped"-style carousel (PNGs + PDF, 1080×1350). Use when the user uploads a LinkedIn analytics export or asks for a LinkedIn Wrapped/Rewind/year-in-review.
---

# LinkedIn Wrapped

Turn one `AggregateAnalytics_*.xlsx` into ten 1080×1350 cards and a PDF the
user can post as a LinkedIn document carousel.

**The export is private data.** It stays on this machine. Never upload it,
paste its contents into a web request, or send it to any service — including
for "formatting help" — unless the user explicitly asks you to.

## 0. Find the tooling

The scripts in `scripts/` work whether or not the package is installed. If
`linkedin-wrapped` is on PATH, use it directly; otherwise run the scripts with
`python`. They find the code in this order: an installed package,
`$LINKEDIN_WRAPPED_HOME`, the `project/` folder bundled next to `scripts/` (in
the zip built by `scripts/package_skill.py`), then the repo around them.

Set things up yourself; do not hand these steps to the user, who often has no
terminal (on claude.ai, for one):

1. **Python packages.** If an import fails, install them:
   `pip install openpyxl defusedxml Jinja2 PyYAML playwright Pillow`
   (add `--break-system-packages` if pip refuses). If `project/` is bundled,
   `pip install -e <skill>/project` does the same and also puts
   `linkedin-wrapped` on PATH.
2. **The code.** If the scripts print `Could not find the linkedin_wrapped
   package` and nothing is bundled, clone it yourself:
   `git clone --depth 1 https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude`
   and set `LINKEDIN_WRAPPED_HOME` to that folder. Only if you cannot reach
   GitHub, tell the user what is missing.
3. **Chromium.** `playwright install chromium`. If that download is blocked,
   carry on: the renderer falls back to a Chrome or Chromium already on the
   machine, or one named in `LINKEDIN_WRAPPED_CHROMIUM`.
   `linkedin-wrapped doctor` (or `python -m linkedin_wrapped.cli doctor`)
   confirms all of this.

## 1. Locate the export and show a summary

Look for `AggregateAnalytics_*.xlsx` in `private/`, then the working directory,
then wherever the user said. Then:

```bash
python scripts/summarize.py --input <path-to-xlsx>
```

This parses the workbook and computes every metric **without rendering
anything**. Show the user the five-line digest it prints: totals and
engagement rate, follower growth, posts published, best month, most-viewed
post. Stop and report plainly if the script warns (a missing sheet, a
50-post cap, a gap in the daily series) rather than papering over it.

## 2. Propose the topic classification, then ask

The export carries no post text, so topics are inferred from URL slugs and
hashtags. `summarize.py --topics` prints the proposed label for every post.

Show that table and **ask the user to confirm or correct it before
rendering.** Write their corrections into `config.yaml`:

```yaml
post_topics:
  "7300000006173579121": "Clinical trials"
post_titles:
  "7300000006173579121": "The title the slug mangled"
```

Do the same for any title that reads badly: slugs lose punctuation, and a
hashtag-only slug becomes `#publichealth #burncare`.

## 3. Ask two questions

1. **Language** — English or Portuguese (`--lang en` / `--lang pt`). The cards,
   number formats and date formats all follow it.
2. **Enrichment** — only if `APIFY_TOKEN` is already set (check `.env` and the
   environment). It fetches the real post text and images through Apify, which
   costs the user money per post. Never run it unasked; `--dry-run` prints the
   estimate first. Without it, titles come from slugs and the picture frames
   are placeholders, which is a perfectly good carousel.

Do not ask about anything else. Everything else has a sane default.

## 4. Render

```bash
python scripts/build.py --input <path-to-xlsx> --out out/ --lang en
```

This writes `out/cards/01.png … 10.png`, `out/linkedin-wrapped.pdf`,
`out/metrics.json` and `out/linkedin-post.txt`, and prints a warning for any
text it could not fit.

## 5. Look at the cards before handing them over

**Open the PNGs and actually look at them.** The renderer catches text that
overflows its own box, but not everything:

- a number whose comma dips into the line below it;
- a title that pushed something else off the bottom of the card;
- a decoration disc sitting behind text it makes unreadable;
- a placeholder frame where the user expected a real image.

`python scripts/check_cards.py --out out/` confirms every PNG is exactly
1080×1350 and that the PDF has one page per card. The build itself prints the
fitter's warnings, including text sitting behind an image frame
(`behind-image`); re-read them before you look. Fix what you find — usually a
shorter title in `config.yaml`, or a card switched off — then re-render. Do not
hand over cards you have not looked at.

## 6. Hand over the post text too

`build` already wrote `out/linkedin-post.txt`. To regenerate or preview it:

```bash
python scripts/caption.py --input <path-to-xlsx> --lang en
```

It carries the same figures as the cards (because it is built from the same
`metrics.json`), a line crediting the tool, and hashtags: topical SEO tags plus
the two that identify this template, `#LinkedinRewind<year>Y` and
`#LinkedinRewindTemplateU`. Show it to the user and offer to adjust the tone —
but if they want to change a *number*, fix the data, not the text.

Swap the topical tags or drop the template ones in `config.yaml`:

```yaml
caption:
  hashtags: [LinkedInWrapped, YearInReview, PersonalBranding]
  include_template_hashtags: true
```

## 7. Deliver

Give the user `out/linkedin-wrapped.pdf`, the ten PNGs **and**
`out/linkedin-post.txt`, and tell them:

> Post the PDF as a *document* on LinkedIn (not as images) — that is what makes
> it a swipeable carousel. The PNGs are there if you want to post them
> individually or edit one.

## Numbers are never typed by hand

Every figure and every comparative phrase ("twice my yearly average") is
derived in `metrics.py` from the export and rendered from `metrics.json`. If a
card shows a number you cannot find in `out/metrics.json`, that is a bug —
report it rather than editing the HTML.

## Common snags

| What you see | What it means |
|---|---|
| `Could not start Chromium` | `playwright install chromium`, or set `LINKEDIN_WRAPPED_CHROMIUM`. |
| `missing the sheet(s) DISCOVERY` | Wrong export. The user needs *Content analytics → Export*, 365 days. |
| `hit LinkedIn's 50-post cap` | More than 50 posts; the post count is a floor. Say so. |
| A card shows `—` | The export had no value for it. Leave it; do not invent one. |
| Negative engagements on a day | Real: LinkedIn retracts activity. They are summed as-is. |
