"""Load pages.csv, issues.csv and stamps.csv into plain dataclasses."""
from __future__ import annotations
import csv
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DETAIL_FIELDS = [("issued", "Date"), ("wm", "WM"), ("sheet_size", "Sheet size"),
                 ("perforation", "Perforation"), ("design", "Design"), ("engraving", "Engraving")]


@dataclass
class Stamp:
    no: str
    denomination: str
    colour: str
    issued: str = ""
    description: str = ""
    note: str = ""


@dataclass
class Group:
    """Stamps under a monarch, headed by the year. A watermark-only change is a Group
    with `watermark` = (old, new) and no stamps: it is shown as a short note with the new watermark."""
    id: str
    year: str
    subtitle: str
    details: list          # [(label, value)] in canonical order, blanks dropped
    note: str = ""         # optional short paragraph under the details
    stamps: list = field(default_factory=list)
    watermark: tuple = ()  # (from, to) for a watermark change
    issued: str = ""


@dataclass
class Monarch:
    id: str
    name: str
    lifespan: str          # e.g. 24 May 1819 – 22 January 1901, under the name
    reign: str
    photo: str
    photo_name: str        # full name, under the photograph
    portrait: str
    portrait_title: str
    portrait_caption: str
    about_heading: str
    about_paragraphs: list
    credit: str
    groups: list = field(default_factory=list)


@dataclass
class Plate:
    """A full-page illustration shown just before the monarch page `before` (or at the end if `before` is "end")."""
    before: str
    image: str
    title: str
    caption: str
    credit: str


@dataclass
class Article:
    """A text page (flowing onto more pages if needed) shown just before the monarch page `before` (or at the end)."""
    before: str
    title: str
    subtitle: str
    paragraphs: list
    credit: str


@dataclass
class Issue:
    """One stamp issue under a topic, with empty space below its text to mount it."""
    title: str
    issued: str
    stampworld: str       # StampWorld number(s), printed
    text: list            # lines: paragraphs, "## heading", "- Name: sentence", "Left | Right" table rows


@dataclass
class Topic:
    """A subject such as Sherlock Holmes: a title and intro paragraphs, then its issues. A topic with an
    `image` (e.g. Henry VIII) gets a portrait page like a monarch's, with the text wrapped around the image."""
    id: str
    title: str
    intro: list
    lifespan: str = ""
    reign: str = ""
    heading: str = ""
    image: str = ""
    caption: str = ""      # two lines: title, then description
    issues: list = field(default_factory=list)


@dataclass
class Section:
    """A themed section after the monarchs: an optional title page, then its topics in file order."""
    id: str
    title: str
    subtitle: str
    title_page: bool
    intro: list
    topics: list = field(default_factory=list)


@dataclass
class Catalogue:
    config: dict
    root: Path
    monarchs: list
    plates: list = field(default_factory=list)
    articles: list = field(default_factory=list)
    sections: list = field(default_factory=list)


def _rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:      # UTF-8, with or without Excel's BOM
        return list(csv.DictReader(f))


def _paras(text):
    """Split a cell on newlines, dropping blank lines."""
    return [p.strip() for p in text.split("\n") if p.strip()]


def load_config(root, config_file="catalogue.toml"):
    with open(Path(root) / config_file, "rb") as f:
        return tomllib.load(f)


SOURCE = "Source:"


def _source(text):
    """Split off "Source: ..." lines: (the rest of the cell, the source text for the small credit line)."""
    keep, src = [], []
    for ln in text.split("\n"):
        if ln.strip().startswith(SOURCE):
            src.append(ln.strip()[len(SOURCE):].strip())
        else:
            keep.append(ln)
    return "\n".join(keep).strip("\n"), " ".join(src)


def load_catalogue(root=".", config_file="catalogue.toml") -> Catalogue:
    """Read the three data files:
    pages.csv   one row per page-level item, by `kind`: monarch, article, plate, section, topic
    issues.csv  one row per issue, by `kind`: group (penny stamps under a monarch), watermark (a
                watermark-only change, shown as a note) or set (under a topic)
    stamps.csv  one row per stamp card, keyed by its StampWorld number; each group lists its numbers
    Rows of each kind keep their file order."""
    root = Path(root).resolve()
    cfg = load_config(root, config_file)
    data = root / cfg["paths"]["data"]
    monarchs, sections, topics, plates, articles = {}, {}, {}, [], []
    for r in _rows(data / "pages.csv"):
        kind = r["kind"].strip().lower()
        text, credit = _source(r["text"])
        if kind == "monarch":
            title2, _, caption2 = r["caption_2"].partition("\n")
            monarchs[r["id"]] = Monarch(
                id=r["id"], name=r["title"], lifespan=r["subtitle"], reign=r["date"], photo=r["image"],
                photo_name=r["caption"].strip(), portrait=r["image_2"],
                portrait_title=title2, portrait_caption=caption2,
                about_heading=r["heading"], about_paragraphs=_paras(text), credit=credit)
        elif kind == "article":
            articles.append(Article(r["parent"], r["title"], r["subtitle"], _paras(text), credit))
        elif kind == "plate":
            caption, credit = _source(r["caption"])
            plates.append(Plate(r["parent"], r["image"], r["title"], caption, credit))
        elif kind == "section":     # a section with an introduction gets a divider page
            sections[r["id"]] = Section(r["id"], r["title"], r["subtitle"], bool(_paras(text)), _paras(text))
        elif kind == "topic":
            t = topics[r["id"]] = Topic(r["id"], r["title"], _paras(text), r["subtitle"], r["date"],
                                        r["heading"], r["image"], r["caption"])
            sections[r["parent"]].topics.append(t)
        else:
            raise ValueError(f"pages.csv: unknown kind {r['kind']!r} (row id {r['id']!r})")
    stamps = {}
    for r in _rows(data / "stamps.csv"):
        stamps[r["no"].strip()] = Stamp(
            no=r["no"].strip(), denomination=r["denomination"], colour=r["colour"],
            issued=r["number_issued"], description=r["description"], note=r["note"])
    used, wm = set(), ""        # wm: the watermark in use so far, in file order
    for r in _rows(data / "issues.csv"):
        kind = r["kind"].strip().lower()
        if kind == "watermark":
            monarchs[r["parent"]].groups.append(Group(
                id=r["id"], year=r["year"], subtitle="", details=[], note=r["text"],
                watermark=(wm, r["wm"]), issued=r["issued"]))
            wm = r["wm"]
        elif kind == "group":
            nos = [n.strip() for n in r["stampworld"].split(",") if n.strip()]
            missing = [n for n in nos if n not in stamps]
            if missing:
                raise ValueError(f"issues.csv: group {r['id']!r} lists StampWorld numbers not in stamps.csv: {missing}")
            used.update(nos)
            wm = r["wm"] or wm
            g = Group(
                id=r["id"], year=r["year"], subtitle=r["subtitle"],
                details=[(label, r[key]) for key, label in DETAIL_FIELDS if r.get(key)], note=r["text"],
                stamps=[stamps[n] for n in nos])
            monarchs[r["parent"]].groups.append(g)
        elif kind == "set":     # under a topic, or straight under a section (an untitled topic holds it)
            if r["parent"] not in topics:
                topics[r["parent"]] = Topic(r["parent"], "", [])
                sections[r["parent"]].topics.append(topics[r["parent"]])
            topics[r["parent"]].issues.append(Issue(r["title"], r["issued"], r["stampworld"], _paras(r["text"])))
        else:
            raise ValueError(f"issues.csv: unknown kind {r['kind']!r} (row id {r['id']!r})")
    unused = [n for n in stamps if n not in used]
    if unused:
        raise ValueError(f"stamps.csv: StampWorld numbers not listed by any group in issues.csv: {unused}")
    return Catalogue(cfg, root, list(monarchs.values()), plates, articles, list(sections.values()))
