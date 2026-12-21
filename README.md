# Great Britain Stamp Catalogue

A printable A4 album catalogue, built as a PDF, for a personal Great Britain stamp collection. It has two parts:

1. **Penny stamps by monarch.** Every monarch from Queen Victoria to King Charles III gets a portrait page, then
   decade → issue pages of stamp cards (½d and 1d, later ½p and 1p). Each card has a dotted mount box to paste the
   stamp in. The Penny Black introduction opens the Victoria section, and the Four Generations photographs close the part.
2. **Themed sections.** *Great Britain Pop-Culture* (Sherlock Holmes, Harry Potter, James Bond, Game of Thrones,
   Star Wars, DC Comics), *Cricket* and *Henry VIII and His Six Wives*. Each subject opens with an introduction,
   then one page per issue (title, issue date, StampWorld numbers, notes), with empty space to paste in the
   presentation pack, loose stamps or miniature sheet.

Everything (text, numbers, images, styling) is data; the Python only draws it.

```
catalogue.toml      titles, labels, fonts, colours, layout and print settings
data/
  monarchs.csv      one row per monarch (reign, captions, About text, image names)
  groups.csv        one row per issue group (year, subtitle, date/WM/perforation/design/engraving)
  stamps.csv        one row per stamp card
  articles.csv      text pages placed before a monarch or at the end (the Penny Black)
  plates.csv        full-page illustrations (Four Generations)
  sections.csv      themed sections after the monarchs (Pop-Culture, Cricket, Henry VIII)
  topics.csv        one row per subject (Sherlock Holmes, Harry Potter...): title and introduction
  sets.csv          one row per issue: a presentation pack, loose stamps or a miniature sheet
  imgs/             photographs and coronation portraits
  fonts/            Crimson Text (OFL)
src/stampcatalogue/ loader.py (CSV -> dataclasses), render.py (reportlab), cli.py
tests/              data checks and a smoke build
docs/DATA_FORMAT.md every column of every file
```

## Quick start
Needs Python 3.11 or newer.
```bash
pip install -r requirements.txt      # just reportlab
make pdf                             # -> build/Great Britain Stamp Catalogue.pdf
make test
make clean                           # remove build/ and Python caches
```
To build only part of it, for example one monarch without the cover:
```bash
PYTHONPATH=src python -m stampcatalogue --only queen-victoria --no-cover -o build/victoria.pdf
```
`--only` filters the monarchs; the themed sections are always included.

## Printing
Two build options, set in `catalogue.toml` under `[layout]` or overridden for one build:

| Option | Values | Make | Command line |
|---|---|---|---|
| Hole-punch margin | `border = true` (default) or `false` | `make pdf BORDER=false` | `--border` / `--no-border` |
| Paper size | `paper = "A4"` (default) or `"Letter"` | `make pdf PAPER=letter` | `--paper a4` / `--paper letter` |

```bash
make pdf PAPER=letter BORDER=false   # US Letter, no binding margin
```

* **Binding margin (`border = true`).** Every page gets an extra 12 mm on the left (`binding_mm`), so standard
  2- and 4-hole punch holes clear the border. With `border = false` the page is laid out as before, with the
  border 8 mm from every edge.
* **Single-sided by default**, since packs and stamps are pasted onto the pages. To print double-sided, set
  `duplex = true`: back pages then get the binding margin on the right.
* **Letter paper** is wider but 18 mm shorter than A4, so the stamp pages break differently (63 pages instead
  of 56), and monarch photographs shrink where needed to keep the text on the page.
* Every option writes to the same file, `build/Great Britain Stamp Catalogue.pdf`. Add `-o` on the command line
  to keep more than one version.

## Adding things
* **A stamp:** append a row to `stamps.csv` with the `group_id` of an existing group.
* **An issue group:** append a row to `groups.csv` (new `group_id`), then its stamps.
* **A monarch:** add images to `data/imgs/`, add a row to `monarchs.csv`, then groups and stamps with that `monarch_id`.
* **A text page or illustration:** add a row to `articles.csv` or `plates.csv`, with `before` set to a monarch id, or to `end`.
* **A pack or set in a themed section:** add a row to `sets.csv` under an existing topic. Set `format` to `pack`
  (keeps the bottom half of the page clear), `stamps` or `sheet` (keep whatever is left below the text clear).
* **A new subject:** add a row to `topics.csv` with its introduction, then its issues in `sets.csv`.
* **A new themed section:** add a row to `sections.csv`. Use `title_page = yes` for a divider page, or `no` when
  the subject's own page is title enough.
* **Restyle or retitle:** edit `catalogue.toml` (colours, fonts, cover text, labels, card height, column rule, spacing).
* **Another country or theme:** copy the repo, then replace the CSVs and `catalogue.toml`. The renderer has no GB-specific code.

Layout is automatic. Text on a themed-section page shrinks slightly (never below 9 pt) rather than run into the
space kept for the pack. If a subject's introduction is too long to share a page with its first issue, it gets a
page of its own. See `docs/DATA_FORMAT.md` for every column.

## Sources and conventions
* **Penny stamps:** StampWorld decade pages (numbers and types are StampWorld's, not Stanley Gibbons').
  * Only the lowest values per monarch are shown (½d and 1d, later ½p and 1p); Edward VIII is shown as a full set.
  * Watermark-only varieties (inverted, lying, without watermark) and same-colour perforation or imperforate
    varieties are left out; design or colour changes get their own card.
  * "Different Watermark" issues are kept as separate issues.
* **Themed-section issues:** issue dates and catalogue numbers come from each issue's StampWorld page, linked in
  the `url` column of `sets.csv`. The Henry VIII set is a Gibraltar issue and has no StampWorld reference.
* **Texts:** the monarch About texts and the Penny Black introduction are summaries of Wikipedia articles
  (CC BY-SA), and the themed-section introductions draw on Wikipedia. The Pop-Culture introduction is the collector's own.

## Licence
Code MIT. Images and data have their own sources and licences; see `LICENSE`.
