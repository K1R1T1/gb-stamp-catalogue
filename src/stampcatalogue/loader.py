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
class Catalogue:
    config: dict
    root: Path
    monarchs: list
    plates: list = field(default_factory=list)


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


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
            about_paragraphs=[p for p in r["about_text"].split("\n") if p.strip()],
            credit=r["credit"])
    groups = {}
    for r in _rows(data / "groups.csv"):
        g = Group(id=r["group_id"], decade=r["decade"], year=r["year"],
                  title=r["title"] or cfg["catalogue"]["default_group_title"],
                  subtitle=r["subtitle"],
                  details=[(label, r[key]) for key, label in DETAIL_FIELDS if r.get(key)])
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
    return Catalogue(cfg, root, list(monarchs.values()), plates)
