# Data format

All content lives in three CSV files in `data/`, saved as **UTF-8 with BOM** (Excel's "CSV UTF-8" format, so
characters like ½, – and “ ” open correctly). A header row is required.

| file | one row per | `kind` values |
|---|---|---|
| `pages.csv` | page-level item | `monarch`, `article`, `plate`, `section`, `topic` |
| `issues.csv` | stamp issue | `group` (penny stamps under a monarch), `watermark` (a watermark-only change), `set` (pack, stamps or sheet under a topic) |
| `stamps.csv` | stamp card | (no `kind`: every row is one stamp, keyed by its StampWorld number) |

## Conventions used everywhere
* **The first columns are always `kind, id, parent, title`.** `parent` is the `id` the row belongs to, or the
  monarch it is placed before (or `end`). Columns a kind doesn't use stay blank. Rows keep their file order,
  and that is page order.
* **Numbering follows StampWorld.** A stamp's `no` is its StampWorld number. An issue's `id` is its StampWorld
  group, e.g. `g4269` (the page `stampworld.com/stamps/Great-Britain/Postage-stamps/g4269/`), which is "g"
  followed by the first stamp number in the group. Issues without a StampWorld page (the Gibraltar Henry VIII
  set) use a short slug.
* **Dates are written `6 May 1840`**: day, month in full, four-digit year. Use `August 1912` when only the
  month is known, and just the year when only that is known. Ranges use an en dash: `1858–1864` for years,
  `20 June 1837 – 22 January 1901` for full dates (spaces around the dash).
* **Text cells** hold one item per line (a newline inside the cell). Simple `<i>` and `<b>` tags are allowed:

  | line | prints as |
  |---|---|
  | `Any plain line` | a paragraph |
  | `## On the stamps` | a small letter-spaced heading |
  | `- Name: one sentence` | a list line, with the name in bold |
  | `Left \| Right` | a row of an aligned two-column table; consecutive rows form one table |
  | `--- \| ---` | placed under the first table row, makes that row the table's column headings |
  | `Source: …` | the small source line at the foot of the text (or under a caption) |

## pages.csv
`kind,id,parent,title,subtitle,date,heading,text,image,caption,image_2,caption_2`

**monarch**: a portrait page, then that monarch's issues. Monarchs appear in file order.
| column | use |
|---|---|
| id | referenced by `issues.csv` and as `parent` of articles and plates |
| title | e.g. `Queen Victoria` |
| subtitle | the lifespan, under the name, e.g. `24 May 1819 – 22 January 1901` (`b. 14 November 1948` for a living monarch) |
| date | the reign, printed after the lifespan on one line: `24 May 1819 – 22 January 1901; R. 20 June 1837 – 22 January 1901` (the `R.` is `reigned_label` in the config) |
| heading | over the text, e.g. `Life and Legacy` |
| text | the About paragraphs (and an optional `Source:` line) |
| image, caption | photograph; caption is the full name, e.g. `Alexandrina Victoria` |
| image_2, caption_2 | coronation portrait; caption is two lines: title, then description. **Leave `caption_2` blank for one centred photo** (e.g. Edward VIII) |

**article**: a text page (e.g. the Penny Black). `parent` = the monarch `id` it comes before, or `end`. Uses
`title`, `subtitle`, `text`. The text shrinks (down to 9.5 pt) and widens to fit on one page; longer text flows
onto continuation pages. Articles come before plates with the same `parent`.

**plate**: a full-page illustration. `parent` = monarch `id` or `end`. Uses `title`, `image` (shown whole,
never cropped) and `caption`, whose `Source:` line is printed small underneath.

**section**: a themed section after the monarchs (e.g. pop culture, cricket). `title` (a newline in the cell
starts a new line, e.g. `Great Britain` / `Pop-Culture`), `subtitle`, `text`. A section with text gets a divider
page with its title and that introduction; leave `text` blank when the subject's own page is title enough.

**topic**: a subject within a section (e.g. Sherlock Holmes). `parent` = section `id`. Uses `title` and `text`
(usually why it matters to the world, then its link to Great Britain), printed at the top of its first issue
page, or on a page of its own when it is too long to share.
A topic about a person (e.g. Henry VIII) can have a **portrait page** laid out like a monarch's: give it an
`image` and it uses `subtitle` (lifespan), `date` (reign), `heading` (over the text, e.g. `LIFE & LEGACY`) and
`caption` (two lines: title, then description, e.g. `Portrait by Hans Holbein the Younger`). The text wraps
around the portrait on the right and shrinks (down to 9 pt) to fit the page; its issues follow on their own pages.

## issues.csv
`kind,id,parent,title,subtitle,year,issued,stampworld,wm,sheet_size,perforation,design,engraving,text`

**group**: penny stamps under a monarch. Each monarch's issues follow the portrait page and flow from page to page; there are no decade headings.
| column | use |
|---|---|
| id | StampWorld group, e.g. `g1` |
| parent | monarch `id` |
| subtitle | optional italic text beside the year in the left-aligned heading, e.g. `New Daily Stamp` |
| year | heading year, e.g. `1840` or `1858–1864` |
| issued | issue date, printed as **Date**, e.g. `6 May 1840` |
| stampworld | the StampWorld numbers of its stamps, in card order, e.g. `121, 121A, 122, 122A`. Each must be a row in `stamps.csv` |
| wm, sheet_size, perforation, design, engraving | the rest of the details. **Blank = not shown**. The details print as a table without rules: Date, Design, Engraving, Perforation and Sheet size down the left, and a **WM** column on the right with the watermark's picture (see below); `None` (no watermark) leaves the WM column out, like a blank; any other `wm` that isn't a number prints as text there |
| text | optional short paragraph under the details, e.g. why the 1841 stamp became reddish brown |

**watermark**: a watermark-only change, which you can't see on the stamp, so it gets no cards. It is printed as
the year, then the old watermark → the new one as pictures, with "Watermark updated" and the date.
| column | use |
|---|---|
| id, parent, year | as for a group |
| wm | the new watermark number. The old one is the watermark in use just before it, in file order |
| issued | optional date, printed under the sentence, e.g. `August 1912` |
| text | optional extra line, e.g. which stamps it applies to |

Watermark pictures are `data/imgs/gb_WM<number>.png` (e.g. `gb_WM3.png`). Until a picture is added, a placeholder
box marked with the number (e.g. `WM13`) is drawn in its place.

**set**: one issue under a topic, one page each, in file order.
| column | use |
|---|---|
| id | StampWorld group, e.g. `g4269` |
| parent | topic `id`, or a section `id` for a set with no topic page of its own |
| title | e.g. `2018 Miniature Sheet` |
| issued | issue date |
| stampworld | numbers to print, e.g. `4188-4193` (blank = not shown) |
| text | paragraphs about the issue, then any `## heading`, `- list` lines and `Left \| Right` tables (see above) |

The bottom of every set page (`mount_space_mm` in the config, about half an A4 page) is left empty to paste in a
presentation pack, loose stamps or a miniature sheet. Text shrinks a little (down to 9 pt) rather than run into
it. When a topic's introduction is too long to share a page with its first issue (it would need text smaller
than 10 pt), the introduction gets a page of its own.

## stamps.csv
`no,denomination,colour,number_issued,description,note`

`no` (StampWorld number, unique), `denomination` (`1d`, `½d`, `1p`…), `colour`, `number_issued`
(blank hides the *Stamps issued* line), `description` (optional italic line, at most 2 wrapped lines), `note`
(small italic line, e.g. `Not in the set total`). Every stamp must be listed in exactly one group's `stampworld`.

## Images
Put images in `data/imgs/` and refer to them by file name. Any size or format reportlab can read (JPEG/PNG);
monarch photos are centre-cropped to the frame. Keep long edges under about 1800 px to keep the PDF small.
