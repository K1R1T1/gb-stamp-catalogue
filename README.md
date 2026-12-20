# Great Britain Stamp Catalogue

A printable, A4 PDF album catalogue of Great Britain's **penny and half-penny (and 1p/½p)** stamps, arranged by
monarch → decade → issue, with a dotted mount box on every card to paste your stamp in.
Everything (text, numbers, images, styling) is data; the Python only draws it.

```
catalogue.toml      titles, labels, fonts, colours, layout constants
data/
  monarchs.csv      one row per monarch (reign, captions, About text, image names)
  groups.csv        one row per issue group (year, subtitle, date/WM/perforation/design/engraving)
  stamps.csv        one row per stamp card
  plates.csv        optional full-page illustrations (e.g. Four Generations)
  articles.csv      optional text pages (e.g. the Penny Black introduction)
  sections.csv      optional themed sections after the monarchs (pop culture, cricket, Henry VIII)
  topics.csv        one row per subject (Sherlock Holmes, Harry Potter...): title and background text
  sets.csv          one page per issue: presentation pack, loose stamps or miniature sheet, with space to mount it
  imgs/             photographs and coronation portraits
  fonts/            Crimson Text (OFL)
src/stampcatalogue/ loader.py (CSV -> dataclasses), render.py (reportlab), cli.py
tests/              data-integrity + smoke-build tests
docs/DATA_FORMAT.md column reference
```

## Quick start
```bash
pip install -r requirements.txt      # just reportlab
make pdf                             # -> build/Great Britain Stamp Catalogue.pdf
make test
# or: PYTHONPATH=src python -m stampcatalogue --only queen-victoria -o build/victoria.pdf --no-cover
```

## Adding things
* **A stamp:** append a row to `stamps.csv` with the `group_id` of an existing group.
* **An issue group:** append a row to `groups.csv` (new `group_id`), then its stamps.
* **A monarch:** add images to `data/imgs/`, add a row to `monarchs.csv`, then groups and stamps with that `monarch_id`.
* **Restyle / retitle:** edit `catalogue.toml` (colours, fonts, cover text, card height, columns rule).
* **Another country or theme:** copy the repo, replace the CSVs and `catalogue.toml`; the renderer has no GB-specific code.

See `docs/DATA_FORMAT.md` for every column.

## Conventions used for this data
* Source: StampWorld decade pages (numbers/types are StampWorld's, not Stanley Gibbons).
* Only the lowest values per monarch (½d and 1d, later ½p and 1p); Edward VIII is shown as a full set.
* Watermark-only varieties (inverted, lying, without watermark) and same-colour perforation/imperforate
  varieties are omitted; design or colour changes get their own card. "Different Watermark" issues are kept as separate issues.
* Monarch About texts are summaries of the opening of each Wikipedia article (CC BY-SA); the Penny Black
  introduction summarises the Wikipedia article on the Penny Black.

## Licence
Code MIT. Images and data have their own sources/licences; see `LICENSE`.
