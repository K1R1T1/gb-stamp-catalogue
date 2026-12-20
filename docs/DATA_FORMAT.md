# Data format

All content lives in three CSV files in `data/` (UTF-8, header row required). Row order is page order.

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
Groups are rendered in file order; a new decade page starts whenever `decade` changes within a monarch.

## stamps.csv  (one row per card)
`group_id`, `no` (catalogue number), `type`, `denomination` (`1d`, `½d`, `1p`…), `colour`, `issued` (blank hides the
*Stamps issued* line), `description` (optional italic line, max 2 wrapped lines), `note` (small italic line, e.g. `Not in the set total`).

## plates.csv  (optional: full-page illustrations)
`before` (monarch `id` whose page this plate precedes, or `end` for the back of the catalogue), `image` (file in `data/imgs/`, shown whole, never cropped),
`title`, `caption` (simple `<i>`/`<b>` tags allowed), `credit` (small source line, optional). Delete the file for no plates.

## Images
Put images in `data/imgs/` and refer to them by file name. Any size/format reportlab can read (JPEG/PNG); they are centre-cropped to the frame.
Keep long edges ≲1800 px to keep the PDF small.
