"""Load monarchs / groups / stamps CSV files into plain dataclasses."""
from __future__ import annotations
import csv
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DETAIL_FIELDS = [("date", "Date"), ("wm", "WM"), ("sheet_size", "Sheet size"),
                 ("perforation", "Perforation"), ("design", "Design"), ("engraving", "Engraving")]


@dataclass
class Stamp:
    no: str
    type: str
    denomination: str
    colour: str
    issued: str = ""
    description: str = ""
    note: str = ""


@dataclass
class Group:
    id: str
    decade: str
    year: str
    title: str
    subtitle: str
    details: list          # [(label, value)] in canonical order, blanks dropped
    note: str = ""         # optional short paragraph under the details
    stamps: list = field(default_factory=list)


@dataclass
class Monarch:
    id: str
    name: str
    reign: str
    photo: str
    photo_name: str
    photo_dates: str
    portrait: str
    portrait_title: str
    portrait_caption: str
    about_heading: str
    about_paragraphs: list
    credit: str
    groups: list = field(default_factory=list)

    @property
    def decades(self):
        """[(decade, [Group, ...])] preserving CSV order."""
        out = []
        for g in self.groups:
            if not out or out[-1][0] != g.decade:
                out.append((g.decade, []))
            out[-1][1].append(g)
        return out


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
    """One stamp issue under a topic, with empty space to mount it.
    format: "pack" (presentation pack: bottom half of the page), "stamps" (loose stamps) or "sheet" (miniature sheet)."""
    title: str
    format: str
    issued: str
    stampworld: str       # catalogue number(s), printed
    url: str              # source page, not printed
    description: list     # paragraphs
    list_label: str       # heading over `items`, e.g. ON THE STAMPS
    items: list           # one line each, "Name: sentence"
    list_style: str = "lines"   # "lines" (bold name, then text) or "table" (aligned columns)
    list_columns: str = ""      # table headers, "Left|Right"
    facts_label: str = ""       # heading over `facts`
    facts: list = field(default_factory=list)   # "Label: value" lines, shown as an aligned table


@dataclass
class Topic:
    """A subject such as Sherlock Holmes: a title and intro paragraphs, then its issues."""
    id: str
    title: str
    intro: list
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
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _paras(text):
    """Split a cell on newlines, dropping blank lines."""
    return [p.strip() for p in text.split("\n") if p.strip()]


def load_config(root, config_file="catalogue.toml"):
    with open(Path(root) / config_file, "rb") as f:
        return tomllib.load(f)


def load_catalogue(root=".", config_file="catalogue.toml") -> Catalogue:
    root = Path(root).resolve()
    cfg = load_config(root, config_file)
    data = root / cfg["paths"]["data"]
    monarchs = {}
    for r in sorted(_rows(data / "monarchs.csv"), key=lambda r: int(r["order"])):
        monarchs[r["id"]] = Monarch(
            id=r["id"], name=r["name"], reign=r["reign"], photo=r["photo"],
            photo_name=r["photo_name"], photo_dates=r["photo_dates"], portrait=r["portrait"],
            portrait_title=r["portrait_title"], portrait_caption=r["portrait_caption"],
            about_heading=r["about_heading"],
            about_paragraphs=_paras(r["about_text"]),
            credit=r["credit"])
    sections = {}
    if (data / "sections.csv").exists():    # optional
        for r in _rows(data / "sections.csv"):
            sections[r["section_id"]] = Section(
                r["section_id"], r["title"], r.get("subtitle", ""),
                r.get("title_page", "").strip().lower() in ("yes", "y", "true", "1"),
                _paras(r.get("intro", "")))
    groups = {}
    for r in _rows(data / "groups.csv"):
        g = Group(id=r["group_id"], decade=r["decade"], year=r["year"],
                  title=r["title"] or cfg["catalogue"]["default_group_title"],
                  subtitle=r["subtitle"],
                  details=[(label, r[key]) for key, label in DETAIL_FIELDS if r.get(key)],
                  note=r.get("note", ""))
        groups[g.id] = g
        monarchs[r["monarch_id"]].groups.append(g)
    for r in _rows(data / "stamps.csv"):
        groups[r["group_id"]].stamps.append(Stamp(
            no=r["no"], type=r["type"], denomination=r["denomination"], colour=r["colour"],
            issued=r["issued"], description=r["description"], note=r["note"]))
    plates = []
    if (data / "plates.csv").exists():      # optional
        plates = [Plate(r["before"], r["image"], r["title"], r["caption"], r.get("credit", ""))
                  for r in _rows(data / "plates.csv")]
    articles = []
    if (data / "articles.csv").exists():    # optional
        articles = [Article(r["before"], r["title"], r.get("subtitle", ""), _paras(r["body"]), r.get("credit", ""))
                    for r in _rows(data / "articles.csv")]
    topics = {}
    if (data / "topics.csv").exists():      # optional
        for r in _rows(data / "topics.csv"):
            t = topics[r["topic_id"]] = Topic(r["topic_id"], r["title"], _paras(r.get("intro", "")))
            sections[r["section_id"]].topics.append(t)
    if (data / "sets.csv").exists():        # optional
        for r in _rows(data / "sets.csv"):
            topics[r["topic_id"]].issues.append(Issue(
                r["title"], (r.get("format") or "pack").strip().lower(), r.get("issued", ""), r.get("stampworld", ""),
                r.get("url", ""), _paras(r.get("description", "")), r.get("list_label", ""), _paras(r.get("list", "")),
                (r.get("list_style") or "lines").strip().lower(), r.get("list_columns", ""),
                r.get("facts_label", ""), _paras(r.get("facts", ""))))
    return Catalogue(cfg, root, list(monarchs.values()), plates, articles, list(sections.values()))
