# Bundled fonts

Vendored so the renderer works offline and the cards look identical on every
machine. Both families are licensed under the SIL Open Font License 1.1; the
full licence text sits next to the files.

| File | Family | Axes | Source |
|---|---|---|---|
| `archivo-latin.woff2`, `archivo-latin-ext.woff2` | Archivo | `wght 100..900`, `wdth 62..125` | Google Fonts (`fonts.gstatic.com`), Omnibus-Type |
| `jetbrains-mono-latin.woff2`, `jetbrains-mono-latin-ext.woff2` | JetBrains Mono | `wght 100..800` | Google Fonts (`fonts.gstatic.com`), JetBrains |

Licences: `OFL-Archivo.txt`, `OFL-JetBrainsMono.txt`.

To refresh them, re-download the `latin` and `latin-ext` subsets from the
Google Fonts CSS API with a modern browser User-Agent (that is what returns
`woff2` variable fonts rather than static fallbacks).
