# Great Britain Stamp Catalogue

A printable A4 album catalogue, built as a PDF, for a personal Great Britain stamp collection. It has two parts:

1. **Penny stamps by monarch.** Every monarch from Queen Victoria to King Charles III gets a portrait page, then
   its issues, each headed by its year, with stamp cards (½d and 1d, later ½p and 1p). Each card has a dotted
   mount box to paste the stamp in, and each stamp page has a "Great Britain | <monarch>" footer. The Penny Black introduction opens the Victoria section, and the Four Generations photographs close the part.
2. **Themed sections.** *Great Britain Pop-Culture* (Sherlock Holmes, Harry Potter, James Bond, Game of Thrones,
   Star Wars, DC Comics), *Cricket* and *Henry VIII and His Six Wives*. Each subject opens with an introduction,
   then one page per issue (title, issue date, StampWorld numbers, notes), with empty space to paste in the
   presentation pack, loose stamps or miniature sheet.

Everything (text, numbers, images, styling) is data; the Python only draws it.

```
catalogue.toml      titles, labels, fonts, colour palette, layout and print settings
data/
  pages.csv         monarchs, text pages (Penny Black), illustrations (Four Generations),
                    themed sections and their subjects: one row each, told apart by `kind`
  issues.csv        penny-stamp issue groups (kind `group`) and themed-section packs, stamps
                    and miniature sheets (kind `set`)
  stamps.csv        one row per stamp card
  imgs/             photographs, coronation portraits and watermark pictures
  fonts/            Crimson Text (OFL)
src/stampcatalogue/ loader.py (CSV -> dataclasses), render.py (reportlab), pptx_canvas.py (PowerPoint), cli.py
docs/DATA_FORMAT.md every column of every file
```

## Quick start
Needs Python 3.11 or newer.
```bash
pip install -r requirements.txt      # reportlab, and python-pptx for PowerPoint
make pdf                             # -> build/Great Britain Stamp Catalogue.pdf
make pptx                            # -> build/Great Britain Stamp Catalogue.pptx (editable slides)
make clean                           # remove build/ and Python caches
```
To build only part of it, for example one monarch without the cover:
```bash
PYTHONPATH=src python -m stampcatalogue --only queen-victoria --no-cover -o build/victoria.pdf
```
`--only` filters the monarchs; the themed sections are always included.

## PowerPoint
`make pptx` (or `--pptx` on the command line) builds the same pages as a PowerPoint deck, one slide per page,
with the same paper size (A4 by default; `PAPER` and `BORDER` work as for the PDF). The renderer is shared:
`pptx_canvas.py` turns each drawing call into a PowerPoint shape, so layout changes apply to both outputs.
* Text is editable: each paragraph is one text box, and titles, labels and captions are text boxes too.
  Photographs, watermark pictures, borders, rules and stamp boxes are ordinary shapes and pictures.
* Install the Crimson Text fonts from `data/fonts/` (double-click each `.ttf`) on any computer that opens the
  deck; PowerPoint can't carry the fonts inside the file, and substitutes another serif font without them.
* PowerPoint wraps lines itself, so a justified paragraph can break a word earlier or later than the PDF.
  Shapes are placed individually, so editing a paragraph doesn't move what's below it.

## Printing
Two build options, set in `catalogue.toml` under `[layout]` or overridden for one build:

| Option | Values | Make | Command line |
|---|---|---|---|
| Hole-punch margin | `border = true` (default) or `false` | `make pdf BORDER=false` | `--border` / `--no-border` |
| Paper size | `paper = "A4"` (default), `"Letter"` or `"Sleeve"` | `make pdf PAPER=sleeve` | `--paper a4` / `letter` / `sleeve` |

```bash
make pdf PAPER=letter BORDER=false   # US Letter, no binding margin
make pdf PAPER=sleeve BORDER=false   # 19.5 x 26.3 cm, to slide into a display sleeve
```

* **Binding margin (`border = true`).** Every page gets an extra 12 mm on the left (`binding_mm`), so standard
  2- and 4-hole punch holes clear the border. With `border = false` the page is laid out as before, with the
  border 8 mm from every edge.
* **Single-sided by default**, since packs and stamps are pasted onto the pages. To print double-sided, set
  `duplex = true`: back pages then get the binding margin on the right.
* **Letter paper** is wider but 18 mm shorter than A4, so the stamp pages break differently (67 pages instead
  of 55), and monarch photographs shrink where needed to keep the text on the page.
* **Sleeve** is 19.5 x 26.3 cm (7.67 x 10.35 in), to fit a display sleeve: 69 pages. Print it on A4 at
  *actual size* (not "fit to page"): each page sits in the top-right corner of the A4 sheet, with thin grey cut
  lines along its left and bottom edges, so two cuts trim it to size. (The PowerPoint keeps sleeve-sized slides.) A sleeve keeps the page out of the punched strip, so
  `BORDER=false` is usually what you want. On narrow pages, photographs, illustrations and card headings shrink to fit.
* Every option writes to the same file, `build/Great Britain Stamp Catalogue.pdf`. Add `-o` on the command line
  to keep more than one version.

## Adding things
Every row in `pages.csv` and `issues.csv` starts with `kind`, `id`, `parent` (what it belongs to) and `title`.
Stamps and issues use StampWorld's numbering; dates are written `6 May 1840`. The CSVs are UTF-8 with BOM,
which Excel opens and saves as "CSV UTF-8".
* **A stamp:** add a row to `stamps.csv` (its StampWorld number in `no`), and add that number to its group's
  `stampworld` list in `issues.csv`.
* **An issue group:** add a `group` row to `issues.csv` (`id` = StampWorld group, `parent` = the monarch), then its stamps.
* **A monarch:** add images to `data/imgs/` and a `monarch` row to `pages.csv`, then its groups and stamps.
* **A text page or illustration:** add an `article` or `plate` row to `pages.csv`, with `parent` set to the
  monarch it comes before, or to `end`.
* **A pack or set in a themed section:** add a `set` row to `issues.csv` with `parent` = the topic. Its `text`
  can hold paragraphs, `## headings`, `- Name: sentence` lists and `Left | Right` tables. The bottom half of
  every set page is left empty to paste in the pack, stamps or sheet.
* **A new subject:** add a `topic` row to `pages.csv` with its introduction, then its sets in `issues.csv`.
* **A new themed section:** add a `section` row to `pages.csv`. Give it `text` (an introduction) for a divider
  page, or leave `text` blank when the subject's own page is title enough.
* **A source line:** add a line starting `Source:` to a `text` or `caption` cell; it prints small at the foot.
* **Restyle or retitle:** edit `catalogue.toml` (colours, fonts, cover text, labels, card height, column rule, spacing).
* **Another country or theme:** copy the repo, then replace the CSVs and `catalogue.toml`. The renderer has no GB-specific code.

Layout is automatic. Text on a themed-section page shrinks slightly (never below 9 pt) rather than run into the
space kept for mounting. If a subject's introduction is too long to share a page with its first issue, it gets a
page of its own. See `docs/DATA_FORMAT.md` for every column.

## Colours
The palette is in `catalogue.toml` under `[palette]`, and `[colours]` says where each colour is used:
* **Royal burgundy** `#78151C`: the thick outer page border, titles and rules.
* **Antique gold** `#AD915E`: the thin inner page border.
* **Warm black** `#29231F`: the labels in each issue's details table (Date, Design, … and WM); the values are black.
* **Ivory** `#FAF7F0`: defined for later, not used yet.

## Sources and conventions
* **Penny stamps:** StampWorld decade pages (numbers are StampWorld's, not Stanley Gibbons').
  * Only the lowest values per monarch are shown (½d and 1d, later ½p and 1p); Edward VIII is shown as a full set.
  * Watermark-only varieties (inverted, lying, without watermark) and same-colour perforation or imperforate
    varieties are left out; design or colour changes get their own card.
  * Issues that only change the watermark get no cards, just the old and new watermark pictures with an arrow
    between them, since a watermark can't be seen on a mounted stamp. Watermarks are shown as pictures, in a
    WM column at the right of each issue's details table (`data/imgs/gb_WM3.png` and so on), with a
    placeholder marked `WM13` etc. until the picture is added. Die varieties (e.g. Nos. 121A and 122A) keep
    their own cards.
* **Themed-section issues:** issue dates and catalogue numbers come from each issue's StampWorld page: an issue's `id`
  (e.g. `g4269`) is its StampWorld group, at `stampworld.com/stamps/Great-Britain/Postage-stamps/g4269/`. The Henry VIII set is a Gibraltar issue and has no StampWorld reference.
* **Texts:** the monarch About texts and the Penny Black introduction are summaries of Wikipedia articles
  (CC BY-SA), and the themed-section introductions draw on Wikipedia. The Pop-Culture introduction is the collector's own.

## Licence
Code MIT. Images and data have their own sources and licences; see `LICENSE`.
