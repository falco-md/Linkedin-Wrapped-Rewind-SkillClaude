<div align="center">

# LinkedIn Wrapped

**Your LinkedIn analytics export → a 10-card, Spotify-Wrapped-style carousel.**
Ten 1080×1350 PNGs, a PDF ready to post as a LinkedIn document, and the post
text to go with it.

*LinkedIn Wrapped · LinkedIn Rewind · LinkedIn year in review · LinkedIn
analytics export to carousel · open-source Python + Claude Skill*

[![License: MIT](https://img.shields.io/badge/License-MIT-C6F432?style=flat-square&labelColor=0E0E12)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-5B2BFF?style=flat-square&labelColor=0E0E12)](pyproject.toml)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill%20included-FF5A36?style=flat-square&labelColor=0E0E12)](skills/linkedin-wrapped/SKILL.md)
[![Created with Claude Code](https://img.shields.io/badge/Created%20with-Claude%20Code-FF8AD8?style=flat-square&labelColor=0E0E12)](https://claude.com/claude-code)

[English](#english) · [Português](#português)

<img src="examples/sample_output/preview.png" alt="The ten generated cards" width="100%">

<sub>Example output, generated from the <strong>synthetic</strong> fixture in this repo. “Sam Rivera, MD” is invented — no real account's data ships here.</sub>

</div>

---

<a name="english"></a>

## English

### What it is

You export 365 days of LinkedIn content analytics. You get back a carousel that
reads like a year in review: reach, follower growth, your most-viewed and
most-engaged posts, the topics you actually wrote about, where your readers
are, and a summary card.

Everything on the cards is computed from the export. No number is typed by
hand, and every comparative sentence — *“twice my yearly average”* — is derived
from a ratio in `out/metrics.json`. If a card shows a figure you cannot find in
that file, it is a bug.

It runs entirely on your machine. The export never leaves it.

### How to run it

<img src="docs/flow-en.svg" alt="Flowchart: export, drop in private/, run the CLI or ask Claude, get PNGs and a PDF, post it" width="100%">

### Quickstart

**1 · Export your analytics.** On LinkedIn: **Analytics → Content → Export**,
with the range set to the last 365 days. You get
`AggregateAnalytics_<Name>_<start>_<end>.xlsx`.

**2 · Install.**

```bash
git clone https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude.git
```

```bash
cd Linkedin-Wrapped-Rewind-SkillClaude && pip install -e .
```

```bash
playwright install chromium
```

**3 · Drop the export into `private/`** — that folder is in `.gitignore`, so
nothing you put there can be committed.

**4 · Build.**

```bash
linkedin-wrapped build --input private/ --out out/
```

**5 · Post `out/linkedin-wrapped.pdf` on LinkedIn as a *document*** (not as
images). That is what turns it into a swipeable carousel.

Check your setup at any time with:

```bash
linkedin-wrapped doctor
```

### What you get

```
out/
├── cards/01.png … 10.png     1080×1350, one per card
├── linkedin-wrapped.pdf      10 pages — this is the carousel
├── linkedin-post.txt         the caption, with hashtags
└── metrics.json              every number, so you can check the cards
```

### The post text

A carousel still needs a caption. `build` writes one into
`out/linkedin-post.txt`, drawn from the same `metrics.json` as the cards, so
the post and the slides can never contradict each other:

```bash
linkedin-wrapped caption --input private/
```

It ends with searchable hashtags plus two that identify this template and link
every carousel built with it: **`#LinkedinRewind2026Y`** (the year's edition)
and **`#LinkedinRewindTemplateU`** (the template, across all years). Change the
topical tags, or drop the template ones, in `config.yaml`:

```yaml
caption:
  hashtags: [LinkedInWrapped, YearInReview, PersonalBranding]
  include_template_hashtags: true
```

The caption credits the tool to its author and counts only the cards you left
on, so it never says "ten cards" over an eight-card carousel.

### Using it with Claude

This repo ships a Claude Skill, so you can skip the CLI entirely.

**Claude Code** — copy the skill into your project or your home folder:

```bash
cp -r skills/linkedin-wrapped ~/.claude/skills/
```

Then put the `.xlsx` in the folder and say:

> Make my LinkedIn Wrapped.

**claude.ai** — build the self-contained zip and upload it under Skills, if
your plan or organization allows custom skills:

```bash
python scripts/package_skill.py
```

That writes `dist/linkedin-wrapped.zip`, with the code, templates and fonts
inside. (Zipping `skills/linkedin-wrapped/` alone is not enough: that folder
holds only the instructions and thin wrappers.) If the code is missing, the
skill tells Claude to install it itself.

The skill parses the export, shows you a five-line summary, **proposes a topic
for every post and asks you to confirm it**, asks which language you want, then
renders and inspects the cards before handing them over.

### The ten cards

| # | Card | What it shows |
|---|---|---|
| 01 | Cover | Your name, the period, the year |
| 02 | Reach | Total impressions and people reached |
| 03 | Followers | Followers gained, start vs. now, growth |
| 04 | Most-viewed post | Title, impressions, date, engagement rate |
| 05 | Most-engaged post | Engagements, rate, and how it compares to your average |
| 06 | Two more | Strong posts from two *different* topics |
| 07 | My topics | Word cloud from titles and hashtags |
| 08 | Where my readers are | Top locations and industries |
| 09 | Summary | Six numbers, the most-viewed post, a sign-off |
| 10 | Make your own | How anyone reading can build theirs |

Switch any of them off in `config.yaml` — the `NN / 10` counter adjusts itself.

### Configuring

Copy `config.example.yaml` to `config.yaml`. Everything in it is optional:

```yaml
author_name: "Your Name, MD"
lang: en                        # en | pt
profile_photo: private/me.jpg   # circular photo on the cover

post_titles:                    # the export carries no post text, only URLs
  "7300000006173579121": "The title the slug mangled"
post_topics:
  "7300000006173579121": "Clinical trials"
post_images:
  "7300000006173579121": private/cache/burns-map.png
```

**Why titles need help.** LinkedIn's export identifies a post only by its URL.
Titles are reconstructed from the slug, so punctuation is gone and a
hashtag-only slug (`publichealth-burncare`) comes back as
`#publichealth #burncare`. Override whatever reads badly.

**Topics** are keyword rules you can replace wholesale under `topics.rules`. A
hashtag match counts double; the highest-scoring rule wins. The built-in rules
match English and Portuguese posts, and their labels are translated on the
cards when `lang: pt`.

### Optional: real post text and images

Without this step, titles come from slugs and the picture frames on cards 04–06
are placeholders. If you want the real thing:

```bash
linkedin-wrapped enrich --input private/ --dry-run
```

It fetches your own posts through the Apify actor
`harvestapi/linkedin-profile-posts` — **no LinkedIn login or cookies** — using
your own `APIFY_TOKEN` in `.env`. It bills per post, so `--dry-run` prints the
estimate first. Comments and reactions are never scraped, so nobody else's name
is collected. Images are downloaded immediately into `private/cache/`, because
LinkedIn's media URLs expire.

### Privacy

- Your export lives in `private/`, which `.gitignore` excludes — along with
  `out/`, `.env` and every `*.xlsx` outside the test fixture.
- `build` makes no network calls. Fonts are vendored in `assets/fonts/`;
  rendering is a local headless Chromium. The one exception is an image you
  point at over `https://` yourself in `config.yaml` — Chromium fetches that at
  render time, so a `config.yaml` someone else wrote could phone home. Plain
  `http://` image URLs are refused outright.
- The only command that touches the network is `enrich`, which you run
  yourself, with your own token, on your own posts.
- The test fixture and the example cards are **synthetic**, generated by
  `scripts/make_synthetic_export.py`. No real data is in this repository.

### Development

```bash
pip install -e ".[dev]" && pytest
```

```bash
python scripts/make_synthetic_export.py tests/fixtures/synthetic_export.xlsx
```

The tests cover the awkward parts of the real export: negative engagement days,
`"< 1%"` percentages that must not become `1%`, posts published before the
window, the two different-length rankings packed side by side on the
`TOP POSTS` sheet, and Portuguese sheet names.

### Not affiliated with LinkedIn

An independent, unofficial project. Not endorsed by or connected to LinkedIn.
No third-party logos or brand assets are used on the cards.

---

<a name="português"></a>

## Português

### O que é

Você exporta 365 dias de analytics de conteúdo do LinkedIn. Recebe de volta um
carrossel de retrospectiva: alcance, crescimento de seguidores, o post mais
visto e o com mais engajamento, os temas sobre os quais você realmente
escreveu, onde estão seus leitores, e um card de resumo.

Tudo nos cards é calculado a partir do export. Nenhum número é digitado à mão,
e toda frase comparativa — *“o dobro da minha média do ano”* — vem de uma razão
registrada em `out/metrics.json`. Se um card mostrar um número que não está
nesse arquivo, é bug.

Roda inteiramente na sua máquina. O export nunca sai dela.

### Como executar

<img src="docs/flow-pt.svg" alt="Fluxograma: exportar, colocar em private/, rodar o CLI ou pedir ao Claude, gerar PNGs e PDF, publicar" width="100%">

### Começando

**1 · Exporte seus analytics.** No LinkedIn: **Análises → Conteúdo → Exportar**,
com o período nos últimos 365 dias. Você recebe
`AggregateAnalytics_<Nome>_<início>_<fim>.xlsx`.

**2 · Instale.**

```bash
git clone https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude.git
```

```bash
cd Linkedin-Wrapped-Rewind-SkillClaude && pip install -e .
```

```bash
playwright install chromium
```

**3 · Coloque o export em `private/`** — essa pasta está no `.gitignore`,
então nada que você puser lá pode ir parar no Git.

**4 · Gere o carrossel.**

```bash
linkedin-wrapped build --input private/ --out out/ --lang pt
```

**5 · Publique `out/linkedin-wrapped.pdf` no LinkedIn como *documento***
(não como imagens). É isso que vira um carrossel navegável.

Para conferir a instalação:

```bash
linkedin-wrapped doctor
```

### O que sai

```
out/
├── cards/01.png … 10.png     1080×1350, um por card
├── linkedin-wrapped.pdf      10 páginas — este é o carrossel
├── linkedin-post.txt         a legenda do post, com hashtags
└── metrics.json              todos os números, para você conferir os cards
```

### O texto do post

Um carrossel também precisa de legenda. O `build` grava uma em
`out/linkedin-post.txt`, tirada do mesmo `metrics.json` dos cards — então post
e slides nunca se contradizem:

```bash
linkedin-wrapped caption --input private/ --lang pt
```

A legenda termina com hashtags de busca mais duas que identificam este template
e conectam todos os carrosséis feitos com ele: **`#LinkedinRewind2026Y`** (a
edição do ano) e **`#LinkedinRewindTemplateU`** (o template, em qualquer ano).
Troque as hashtags temáticas, ou remova as do template, no `config.yaml`:

```yaml
caption:
  hashtags: [RetrospectivaLinkedIn, MarcaPessoal, AnaliseDeDados]
  include_template_hashtags: true
```

A legenda credita a ferramenta ao autor e conta só os cards que ficaram
ligados, então nunca diz "dez cards" num carrossel de oito.

### Usando com o Claude

O repositório traz uma Claude Skill, então dá para pular o terminal.

**Claude Code** — copie a skill para o projeto ou para a sua pasta pessoal:

```bash
cp -r skills/linkedin-wrapped ~/.claude/skills/
```

Depois coloque o `.xlsx` na pasta e peça:

> Make my LinkedIn Wrapped.

**claude.ai** — gere o zip autossuficiente e envie em Skills, se o seu plano
ou organização permitir skills personalizadas:

```bash
python scripts/package_skill.py
```

Isso grava `dist/linkedin-wrapped.zip`, já com código, templates e fontes.
(Compactar só `skills/linkedin-wrapped/` não basta: essa pasta tem apenas as
instruções e os wrappers.) Se o código faltar, a skill manda o Claude instalar
sozinho.

A skill lê o export, mostra um resumo de cinco linhas, **propõe um tema para
cada post e pede sua confirmação**, pergunta o idioma, e só então renderiza e
confere os cards antes de entregar.

### Os dez cards

| # | Card | O que mostra |
|---|---|---|
| 01 | Capa | Seu nome, o período, o ano |
| 02 | Alcance | Impressões totais e pessoas alcançadas |
| 03 | Seguidores | Novos seguidores, início vs. agora, crescimento |
| 04 | Post mais visto | Título, impressões, data, taxa de engajamento |
| 05 | Post com mais engajamento | Engajamentos, taxa, e comparação com sua média |
| 06 | Mais dois | Posts fortes de dois temas *diferentes* |
| 07 | Meus temas | Nuvem de palavras de títulos e hashtags |
| 08 | Onde estão meus leitores | Principais localidades e setores |
| 09 | Resumo | Seis números, o post mais visto, o fecho |
| 10 | Faça o seu | Como quem está lendo monta o próprio |

Desligue qualquer um no `config.yaml` — o contador `NN / 10` se ajusta sozinho.

### Configuração

Copie `config.example.yaml` para `config.yaml`. Tudo nele é opcional:

```yaml
author_name: "Seu Nome, MD"
lang: pt                        # en | pt
profile_photo: private/eu.jpg   # foto circular da capa

post_titles:                    # o export não traz o texto do post, só a URL
  "7300000006173579121": "O título que o slug estragou"
post_topics:
  "7300000006173579121": "Ensaios clínicos"
post_images:
  "7300000006173579121": private/cache/mapa-queimaduras.png
```

**Por que os títulos precisam de ajuda.** O export do LinkedIn identifica cada
post só pela URL. Os títulos são reconstruídos a partir do slug, então a
pontuação se perde e um slug só de hashtags (`publichealth-burncare`) vira
`#publichealth #burncare`. Sobrescreva o que ficar ruim.

**Temas** são regras de palavra-chave que você pode substituir por completo em
`topics.rules`. Hashtag vale o dobro; a regra com maior pontuação vence. As
regras padrão reconhecem posts em inglês e em português, e os nomes dos temas
saem traduzidos nos cards com `lang: pt`.

### Opcional: texto e imagens reais dos posts

Sem esta etapa, os títulos vêm do slug e as molduras de imagem dos cards 04–06
são placeholders. Se quiser o conteúdo real:

```bash
linkedin-wrapped enrich --input private/ --dry-run
```

Busca os seus próprios posts pelo ator Apify
`harvestapi/linkedin-profile-posts` — **sem login nem cookies do LinkedIn** —
usando o seu `APIFY_TOKEN` no `.env`. A cobrança é por post, então `--dry-run`
mostra a estimativa antes. Comentários e reações nunca são coletados, ou seja,
nenhum nome de terceiros é capturado. As imagens são baixadas na hora para
`private/cache/`, porque as URLs de mídia do LinkedIn expiram.

### Privacidade

- Seu export fica em `private/`, excluída pelo `.gitignore` — junto com `out/`,
  `.env` e todo `*.xlsx` fora do fixture de teste.
- O `build` não faz nenhuma chamada de rede. As fontes estão versionadas em
  `assets/fonts/`; a renderização é um Chromium headless local. A única exceção
  é uma imagem que você mesmo aponte por `https://` no `config.yaml` — o
  Chromium busca essa imagem na hora de renderizar, então um `config.yaml`
  escrito por outra pessoa poderia telefonar para casa. URLs de imagem em
  `http://` puro são recusadas.
- O único comando que acessa a rede é o `enrich`, que você roda por conta
  própria, com o seu token, nos seus próprios posts.
- O fixture de teste e os cards de exemplo são **sintéticos**, gerados por
  `scripts/make_synthetic_export.py`. Não há nenhum dado real neste repositório.

### Desenvolvimento

```bash
pip install -e ".[dev]" && pytest
```

```bash
python scripts/make_synthetic_export.py tests/fixtures/synthetic_export.xlsx
```

Os testes cobrem as partes chatas do export real: dias com engajamento
negativo, percentuais `"< 1%"` que não podem virar `1%`, posts publicados antes
do período, as duas listas de tamanhos diferentes lado a lado na aba
`TOP POSTS`, e abas com nomes em português.

### Sem vínculo com o LinkedIn

Projeto independente e não oficial. Sem endosso ou ligação com o LinkedIn.
Nenhum logo ou identidade visual de terceiros é usado nos cards.

---

<div align="center">

### Template created by Wilson Falco, M.D.

Physician-scientist · trauma, burns and public health epidemiology

**[Follow on LinkedIn →](https://www.linkedin.com/in/wilson-f-007774)**

Created with [Claude Code](https://claude.com/claude-code).

MIT licensed. Fonts: [Archivo](https://fonts.google.com/specimen/Archivo) and
[JetBrains Mono](https://fonts.google.com/specimen/JetBrains+Mono), both under
the SIL Open Font License.

</div>

---

<details>
<summary><strong>Keywords / Palavras-chave</strong></summary>

LinkedIn Wrapped · LinkedIn Rewind · LinkedIn Rewind template · LinkedIn year
in review · LinkedIn yearly recap · LinkedIn retrospective · LinkedIn analytics
export · AggregateAnalytics xlsx parser · LinkedIn carousel generator · LinkedIn
document carousel · LinkedIn PDF carousel · 1080x1350 carousel · Spotify
Wrapped for LinkedIn · personal branding · creator analytics · content
strategy · engagement rate · impressions · follower growth · data
visualization · data storytelling · infographic generator · Python · Jinja2 ·
Playwright · openpyxl · Pillow · headless Chromium · Claude Skill · Claude Code
· Anthropic Claude · open source · MIT.

Retrospectiva do LinkedIn · LinkedIn Rewind em português · relatório anual do
LinkedIn · exportar analytics do LinkedIn · gerar carrossel do LinkedIn ·
carrossel em PDF · marca pessoal · estratégia de conteúdo · taxa de engajamento
· impressões · crescimento de seguidores · visualização de dados ·
infográfico · código aberto · skill do Claude.

Hashtags: `#LinkedinRewind2026Y` `#LinkedinRewindTemplateU`

</details>
