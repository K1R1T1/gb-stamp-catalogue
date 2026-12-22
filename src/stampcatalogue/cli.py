import argparse
from pathlib import Path
from .loader import load_catalogue
from .render import build_pdf, build_pptx


def main(argv=None):
    ap = argparse.ArgumentParser(prog="stampcatalogue", description="Build the stamp catalogue PDF from CSV data.")
    ap.add_argument("--root", default=".", help="repo root holding catalogue.toml and data/ (default: .)")
    ap.add_argument("--config", default="catalogue.toml")
    ap.add_argument("-o", "--output", help="output PDF (overrides paths.output)")
    ap.add_argument("--only", help="comma-separated monarch ids to build (e.g. queen-victoria)")
    ap.add_argument("--paper", type=str.lower, choices=["a4", "letter", "sleeve"],
                    help="paper size: a4, letter or sleeve (19.5 x 26.3 cm); overrides layout.paper")
    ap.add_argument("--border", action=argparse.BooleanOptionalAction, default=None,
                    help="--border adds the hole-punch binding margin, --no-border leaves it out (overrides layout.border)")
    ap.add_argument("--no-cover", action="store_true", help="omit the cover page")
    ap.add_argument("--pptx", action="store_true", help="write editable PowerPoint slides (.pptx) instead of the PDF")
    a = ap.parse_args(argv)
    cat = load_catalogue(a.root, a.config)
    layout = cat.config.setdefault("layout", {})
    if a.paper: layout["paper"] = a.paper
    if a.border is not None: layout["border"] = a.border
    if a.only:
        keep = set(a.only.split(","))
        cat.monarchs = [m for m in cat.monarchs if m.id in keep]
    out = Path(a.output) if a.output else cat.root / cat.config["paths"]["output"]
    if a.pptx and not a.output:
        out = out.with_suffix(".pptx")
    out.parent.mkdir(parents=True, exist_ok=True)
    (build_pptx if a.pptx else build_pdf)(cat, out, cover=not a.no_cover)
    print("wrote", out)


if __name__ == "__main__":
    main()
