# Data format

All content lives in CSV files in `data/` (UTF-8, header row required). Row order is page order.

## monarchs.csv
| column | meaning |
|---|---|
| order | sort key for the monarch pages |
| id | short slug, referenced by groups.csv (e.g. `queen-victoria`) |
| name | page title, e.g. `Queen Victoria` |
| reign | e.g. `20 June 1837 – 22 January 1901` |
| photo, portrait | file names inside `data/imgs/` (blank = placeholder frame) |
| photo_name, photo_dates | photograph caption: full name / `DOB – DOD` |
| portrait_title, portrait_caption | painting caption. **Leave `portrait_title` blank for a single centred photo** (e.g. Edward VIII) |
| about_heading | `ABOUT THE QUEEN` / `ABOUT THE KING` |
| about_text | paragraph(s); simple tags `<i>` and `<b>` allowed; separate paragraphs with a newline inside the cell |
| credit | small source line under the paragraph |

## groups.csv  (one row per issue shown under a decade heading)
`group_id` (unique, e.g. `g043`), `monarch_id`, `decade` (e.g. `1950s`), `year` (`1952-1954`), `title`
(heading text next to the year; blank uses `default_group_title` from the config), `subtitle` (optional italic line), then the
detail columns `date, wm, sheet_size, perforation, design, engraving`. **Blank detail = not shown.**
`note` (optional short paragraph shown under the details, above the cards; simple `<i>`/`<b>` tags allowed).
Groups are rendered in file order; a new decade page starts whenever `decade` changes within a monarch.

## stamps.csv  (one row per card)
`group_id`, `no` (catalogue number), `type`, `denomination` (`1d`, `½d`, `1p`…), `colour`, `issued` (blank hides the
*Stamps issued* line), `description` (optional italic line, max 2 wrapped lines), `note` (small italic line, e.g. `Not in the set total`).

## plates.csv  (optional: full-page illustrations)
`before` (monarch `id` whose page this plate precedes, or `end` for the back of the catalogue), `image` (file in `data/imgs/`, shown whole, never cropped),
`title`, `caption` (simple `<i>`/`<b>` tags allowed), `credit` (small source line, optional). Delete the file for no plates.

## articles.csv  (optional: text pages, e.g. the Penny Black introduction)
`before` (monarch `id` whose page this article precedes, or `end`), `title`, `subtitle` (optional italic line under the title),
`body` (paragraphs separated by a newline inside the cell; simple `<i>`/`<b>` tags allowed, e.g. a bold run-in heading),
`credit` (small source line, optional). Long text flows onto continuation pages. Articles come before any plates with the same `before`.
Delete the file for no articles.

## sections.csv  (optional: themed sections after the monarchs, e.g. pop culture, cricket)
`section_id` (short slug), `title` (a newline inside the cell starts a new title line, e.g. `Great Britain` / `Pop-Culture`),
`subtitle` (optional italic line), `title_page` (`yes` for a divider page with the title and intro; `no` when the
section's single topic page is title enough), `intro` (paragraphs separated by a newline inside the cell).
Sections follow the monarchs and any `end` plates/articles, in file order.

## topics.csv  (one row per subject, e.g. Sherlock Holmes)
`section_id`, `topic_id` (short slug, referenced by sets.csv), `title`, `intro` (paragraphs separated by a newline;
simple `<i>`/`<b>` tags allowed; usually why it matters to the world, then its link to Great Britain).
The intro is printed at the top of the topic's first issue page.

## sets.csv  (one row per issue; one A4 page each, in file order under its topic)
| column | meaning |
|---|---|
| topic_id | the topic it belongs to |
| title | the issue's heading, e.g. `2018 Miniature Sheet` |
| format | `pack` (presentation pack: the bottom half of the page is kept clear for it), `stamps` (loose stamps) or `sheet` (miniature sheet); loose stamps and sheets get all the space left on the page. The space is left empty, with no box or label, so items of any size can be pasted in |
| issued | issue date, e.g. `17 March 2020` (blank = not shown) |
| stampworld | StampWorld catalogue number(s), e.g. `4188-4193` (blank = not shown) |
| url | source page for your own reference; not printed |
| description | optional paragraphs about this issue, separated by a newline |
| list_label | heading over the list, e.g. `ON THE STAMPS` (blank uses `list_label` from the config) |
| list | optional, one line per item as `Name: one sentence`; the name is printed in bold, one item per line |
| list_style | `lines` (default: bold name, then the sentence) or `table` (an aligned two-column table, e.g. book title and year) |
| list_columns | for a table, its two column headers as `Left|Right`, e.g. `Full book title|Publication year` |
| facts_label, facts | optional second table under the list, e.g. `General book information`; one `Label: value` per line |

Text shrinks a little (down to 9 pt) if it would otherwise run into the mounting space. When a topic's intro is too
long to share a page with its first issue (it would need text smaller than 10 pt), the intro gets a page of its own
and the first issue starts on the next page.

## Images
Put images in `data/imgs/` and refer to them by file name. Any size/format reportlab can read (JPEG/PNG); they are centre-cropped to the frame.
Keep long edges ≲1800 px to keep the PDF small.
