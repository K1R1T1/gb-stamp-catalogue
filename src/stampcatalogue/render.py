"""PDF renderer (reportlab). All text, colours, fonts and sizes come from the
catalogue config and the CSV-backed data model; nothing here is monarch-specific."""
from __future__ import annotations
from pathlib import Path
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

LINE = (.82, .79, .76)     # light card border / rules
DASH = (.5, .45, .4)       # dotted mount box / empty image frame
FAINT = (.8, .75, .7)      # rule under a card's colour line


def _pair(line):
    """ "Name: text" -> ("Name", "text"); a line without ": " -> (line, "")."""
    name, sep, rest = line.partition(": ")
    return (name, rest) if sep else (line, "")


def _item(line):
    """List line "Name: text" -> bold name, then the text."""
    name, rest = _pair(line)
    return f"<b>{name}</b>  {rest}" if rest else line


def register_fonts(cfg, root):
    d = Path(root) / cfg["paths"]["fonts"]
    for key, short in (("regular", "CR"), ("semibold", "CSB"), ("bold", "CB"), ("italic", "CI")):
        pdfmetrics.registerFont(TTFont(short, str(d / cfg["fonts"][key])))
    registerFontFamily("CR", normal="CR", bold="CB", italic="CI", boldItalic="CB")


PAPER = {"a4": A4, "letter": LETTER}


class Renderer:
    def __init__(self, cat, out, cover=True):
        self.cat, self.cfg, self.root = cat, cat.config, cat.root
        register_fonts(self.cfg, self.root)
        L, col = self.cfg["layout"], self.cfg["colours"]
        # Binding margin for hole punching: the usable page is narrower by `binding_mm`, and each page is
        # shifted away from the punched edge (the left; with duplex, the right on back pages).
        self.binding = L.get("binding_mm", 0) * mm if L.get("border", True) else 0
        self.duplex = bool(L.get("duplex", False))
        self.pagesize = PAPER[L.get("paper", "A4").lower()]
        self.W, self.H = self.pagesize[0] - self.binding, self.pagesize[1]
        self.M = L["margin_mm"] * mm
        self.CH = L["card_height_mm"] * mm
        self.mount = tuple(v * mm for v in L["mount_box_mm"])
        self.frame_wh = tuple(v * mm for v in L["photo_frame_mm"])
        self.four_cols = set(L["four_column_counts"])
        self.INK, self.RED, self.GR = tuple(col["ink"]), tuple(col["accent"]), tuple(col["grey"])
        self.imgdir = self.root / self.cfg["paths"]["images"]
        self.cover = cover
        self.c = canvas.Canvas(str(out), pagesize=self.pagesize)
        self.c.setTitle(self.cfg["catalogue"]["title"])
        self.page = 0
        self.footnoted = set()
        self.decade = ""
        self.pack_space = L["pack_space_mm"] * mm           # kept clear at the foot of a presentation-pack page
        self.loose_space = L["loose_space_min_mm"] * mm     # kept clear below loose stamps / miniature sheets

    # ---- primitives -------------------------------------------------------
    def sp(self, x, y, t, f, s, spacing=1.2, al="l"):
        """Letter-spaced text; al='c' centres on x."""
        c = self.c
        w = pdfmetrics.stringWidth(t, f, s) + spacing * (len(t) - 1)
        if al == "c":
            x -= w / 2
        o = c.beginText(x, y); o.setFont(f, s); o.setCharSpace(spacing); o.textOut(t)
        o.setCharSpace(0); c.drawText(o)

    def body_style(self, fs=11.5, leading=17):
        return ParagraphStyle(f"body{fs}/{leading}", fontName="CR", fontSize=fs, leading=leading,
                              alignment=TA_JUSTIFY, textColor=self.INK)

    def page_title(self, text):
        """Large red letter-spaced title near the top of the page, with a rule under it (shrinks to fit)."""
        c, W, H, M = self.c, self.W, self.H, self.M
        fs = 28
        while pdfmetrics.stringWidth(text.upper(), "CB", fs) + 5*len(text) > W - 2*M - 10*mm and fs > 14:
            fs -= .5
        c.setFillColorRGB(*self.RED); self.sp(W/2, H-M-14*mm, text.upper(), "CB", fs, 5, "c")
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6)
        c.line(M+40*mm, H-M-20*mm, W-M-40*mm, H-M-20*mm)

    def frame(self):
        c, W, H = self.c, self.W, self.H
        self.page += 1
        if not self.duplex or self.page % 2 == 1:      # front pages are punched on the left
            c.translate(self.binding, 0)
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(1.4); c.rect(8*mm, 8*mm, W-16*mm, H-16*mm)
        c.setLineWidth(.4); c.rect(9.8*mm, 9.8*mm, W-19.6*mm, H-19.6*mm)

    # ---- pages ------------------------------------------------------------
    def build(self):
        if self.cover:
            self.cover_page()
        for m in self.cat.monarchs:
            self.inserts(m.id)
            self.monarch_page(m)
            for decade, groups in m.decades:
                self.decade_pages(decade, groups)
        self.inserts("end")
        for s in self.cat.sections:
            self.section_pages(s)
        self.c.save()

    def inserts(self, before):
        """Articles, then plates, that belong just before monarch `before` (or at the "end")."""
        for a in self.cat.articles:
            if a.before == before:
                self.article_pages(a)
        for pl in self.cat.plates:
            if pl.before == before:
                self.plate_page(pl)

    def cover_page(self):
        c, W, H, k = self.c, self.W, self.H, self.cfg["catalogue"]
        self.frame()
        c.setFillColorRGB(*self.RED)
        self.sp(W/2, H*.58, k["cover_line1"], "CB", 34, 6, "c")
        self.sp(W/2, H*.58-16*mm, k["cover_line2"], "CB", 24, 5, "c")
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.8)
        c.line(W/2-45*mm, H*.58-26*mm, W/2+45*mm, H*.58-26*mm)
        c.setFillColorRGB(*self.INK); self.sp(W/2, H*.58-38*mm, k["cover_tagline"], "CI", 14, 1.2, "c")
        c.showPage()

    def image_slot(self, cx, top, filename, lines, size=None):
        """Cover-cropped framed image (or dotted placeholder) with a 1-3 line caption."""
        c = self.c
        w, h = size or self.frame_wh
        x, yb = cx - w/2, top - h
        path = self.imgdir / filename if filename else None
        if path and path.exists():
            ir = ImageReader(str(path)); iw, ih = ir.getSize(); sc = max(w/iw, h/ih)
            dw, dh = iw*sc, ih*sc
            c.saveState(); p = c.beginPath(); p.rect(x, yb, w, h); c.clipPath(p, stroke=0, fill=0)
            c.drawImage(ir, cx-dw/2, yb+(h-dh)/2, dw, dh); c.restoreState()
            c.setStrokeColorRGB(*self.RED); c.setLineWidth(.8); c.rect(x, yb, w, h)
        else:
            c.setStrokeColorRGB(*DASH); c.setLineWidth(.6); c.setDash(2, 2); c.rect(x, yb, w, h); c.setDash()
            c.setFillColorRGB(*self.GR); c.setFont("CI", 10)
            c.drawCentredString(cx, yb+h/2, "Image to be added")
        fs = 11.5
        while pdfmetrics.stringWidth(lines[0], "CSB", fs) > 84*mm:
            fs -= .2
        c.setFillColorRGB(*self.INK); c.setFont("CSB", fs); c.drawCentredString(cx, yb-6*mm, lines[0])
        c.setFillColorRGB(*self.GR); c.setFont("CI", 10)
        for i, ln in enumerate(lines[1:]):
            c.drawCentredString(cx, yb-11*mm-i*4.6*mm, ln)

    def plate_page(self, pl):
        """Full-page illustration: title, whole image (never cropped), caption, credit."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        self.page_title(pl.title)
        top, maxw, maxh = H-M-32*mm, W-2*M-20*mm, 175*mm
        path = self.imgdir / pl.image
        yb = top - maxh
        if path.exists():
            ir = ImageReader(str(path)); iw, ih = ir.getSize(); sc = min(maxw/iw, maxh/ih)
            dw, dh = iw*sc, ih*sc; yb = top - dh
            c.drawImage(ir, W/2-dw/2, yb, dw, dh)
            c.setStrokeColorRGB(*self.RED); c.setLineWidth(.8); c.rect(W/2-dw/2, yb, dw, dh)
        yy = yb - 10*mm
        st = ParagraphStyle("pc", fontName="CI", fontSize=12, leading=17, alignment=1, textColor=self.INK)
        p = Paragraph(pl.caption, st); _, ph = p.wrap(W-2*M-60*mm, 60*mm)
        p.drawOn(c, M+30*mm, yy-ph)
        if pl.credit:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawCentredString(W/2, yy-ph-6*mm, pl.credit)
        c.showPage()

    def article_pages(self, a):
        """Title, italic subtitle, then justified paragraphs flowing onto continuation pages."""
        c, W, H, M = self.c, self.W, self.H, self.M
        x, tw, bottom = M + 22*mm, W - 2*M - 44*mm, M + 8*mm
        st = self.body_style(11.5, 16.5)

        def start(cont):
            self.frame()
            c.setFillColorRGB(*self.RED)
            if cont:
                self.sp(W/2, H-M-8*mm, a.title.upper()+" (CONTINUED)", "CB", 16, 3, "c")
                return H-M-16*mm
            self.page_title(a.title)
            if a.subtitle:
                c.setFillColorRGB(*self.GR); c.setFont("CI", 13)
                c.drawCentredString(W/2, H-M-28*mm, a.subtitle)
                return H-M-38*mm
            return H-M-30*mm

        y = start(False)
        queue = [Paragraph(t, st) for t in a.paragraphs]
        while queue:
            p = queue.pop(0)
            _, ph = p.wrap(tw, H)
            if y - ph < bottom:                     # split across the page break if possible
                parts = p.split(tw, y - bottom)
                if len(parts) == 2:
                    p, rest = parts; queue.insert(0, rest); _, ph = p.wrap(tw, H)
                else:
                    c.showPage(); y = start(True); queue.insert(0, p); continue
                p.drawOn(c, x, y - ph)
                c.showPage(); y = start(True)
                continue
            p.drawOn(c, x, y - ph); y -= ph + 3.5*mm
        if a.credit:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawString(x, max(y - 2*mm, bottom), a.credit)
        c.showPage()

    # ---- themed sections (pop culture, cricket, ...) ---------------------------
    def section_pages(self, s):
        if s.title_page:
            self.section_title_page(s)
        for t in s.topics:
            for i, iss in enumerate(t.issues):
                if i == 0 and not self.issue_fits(t, iss, with_intro=True):
                    self.topic_page(t)          # intro too long to share a page: give it its own
                    self.issue_page(t, iss, with_intro=False)
                else:
                    self.issue_page(t, iss, with_intro=(i == 0))

    def section_title_page(self, s):
        """Divider: title (a newline in the title starts a new line), rule, subtitle, then the intro.
        A short intro sits under a title two-thirds up the page; a long one moves the whole block up
        (centred on the page) and, if it must, shrinks the text a little."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        lines = [ln for part in s.title.upper().split("\n") if part.strip()
                 for ln in simpleSplit(part.strip(), "CB", 30, W - 2*M - 70*mm)]
        head_h = len(lines)*14*mm + (12*mm if s.subtitle else 0) + 8*mm     # title lines, subtitle, gap
        tw = W - 2*M - 40*mm

        def intro(fs):
            st = self.body_style(fs, fs*1.48)
            ps = [Paragraph(t, st) for t in s.intro]
            return ps, sum(p.wrap(tw, H)[1] + 3.5*mm for p in ps)

        fs = 11.5
        ps, ih = intro(fs)
        room = H - 2*M - 20*mm
        while head_h + ih > room and fs > 9:
            fs -= .25; ps, ih = intro(fs)
        y = H*.66 + (len(lines)-1)*7*mm                       # classic position
        if y - head_h - ih < M + 10*mm:                       # too long: centre the whole block instead
            y = H/2 + (head_h + ih)/2 - 10*mm
        c.setFillColorRGB(*self.RED)
        for ln in lines:
            self.sp(W/2, y, ln, "CB", 30, 5, "c"); y -= 14*mm
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.8)
        c.line(W/2-45*mm, y+4*mm, W/2+45*mm, y+4*mm)
        if s.subtitle:
            c.setFillColorRGB(*self.INK); self.sp(W/2, y-6*mm, s.subtitle, "CI", 14, 1.2, "c"); y -= 12*mm
        y -= 8*mm
        for p in ps:
            _, ph = p.wrap(tw, H); p.drawOn(c, (W - tw)/2, y-ph); y -= ph + 3.5*mm
        c.showPage()

    # Issue pages are built from blocks of (height, draw(y)) so they can be measured before drawing.
    ISSUE_MIN_FS = 9            # body text never shrinks below this
    INTRO_SHARE_MIN_FS = 10     # below this, the topic intro moves to a page of its own

    def _floor(self, iss):
        """Lowest y the text may reach: the bottom half is kept clear for a pack."""
        return self.M + (self.pack_space if iss.format == "pack" else self.loose_space) + 5*mm

    def _issue_blocks(self, t, iss, with_intro, fs):
        c, W, H, M = self.c, self.W, self.H, self.M
        k = self.cfg["catalogue"]
        tw, x = W - 2*M - 20*mm, M + 10*mm
        st = self.body_style(fs, fs*1.4)
        ls = ParagraphStyle("l", fontName="CR", fontSize=fs-1, leading=(fs-1)*1.3, textColor=self.INK)
        lb = ParagraphStyle("lb", parent=ls, fontName="CB")
        blocks = []

        def para(text, style=st, gap=3*mm):
            q = Paragraph(text, style); h = q.wrap(tw, H)[1]
            blocks.append((h + gap, lambda y, q=q, h=h: q.drawOn(c, x, y - h)))

        def label(text):
            def draw(y):
                c.setFillColorRGB(*self.GR); self.sp(x, y - 2.5*mm, text.upper(), "CSB", 7, 1.5)
            blocks.append((5.5*mm, draw))

        def table(rows, header=None, first_w=None):
            """Aligned two-column table; the first column is bold. header = (left, right) in small caps."""
            data = [[Paragraph(a, lb), Paragraph(b, ls)] for a, b in rows]
            if first_w is None:     # as wide as the longest first cell, within reason
                first_w = min(max(pdfmetrics.stringWidth(a, "CB", fs-1) for a, _ in rows) + 8*mm, tw*.7)
            style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                     ("RIGHTPADDING", (0, 0), (-1, -1), 2*mm), ("TOPPADDING", (0, 0), (-1, -1), .6*mm),
                     ("BOTTOMPADDING", (0, 0), (-1, -1), .6*mm)]
            if header:
                hs = ParagraphStyle("h", fontName="CSB", fontSize=6.8, leading=9, textColor=self.GR)
                data.insert(0, [Paragraph(header[0].upper(), hs), Paragraph(header[1].upper(), hs)])
                style += [("LINEBELOW", (0, 0), (-1, 0), .4, LINE), ("BOTTOMPADDING", (0, 0), (-1, 0), 1.2*mm)]
            tb = Table(data, colWidths=[first_w, tw - first_w], hAlign="LEFT"); tb.setStyle(TableStyle(style))
            h = tb.wrap(tw, H)[1]
            blocks.append((h + 3*mm, lambda y, tb=tb, h=h: tb.drawOn(c, x, y - h)))

        if with_intro:
            for q in t.intro:
                para(q)
            blocks.append((3*mm, lambda y: None))

        head_fs = 15 if with_intro else 20
        info = "  |  ".join(v for v in (iss.issued and k["issue_date_label"] + " " + iss.issued,
                                         iss.stampworld and k["stampworld_label"] + " " + iss.stampworld) if v)

        def heading(y):
            y -= head_fs*.45*mm
            c.setFillColorRGB(*self.RED); self.sp(W/2, y, iss.title.upper(), "CB", head_fs, 2 if with_intro else 3, "c")
            y -= 4*mm
            if not with_intro:
                c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6); c.line(M+40*mm, y, W-M-40*mm, y)
                y -= 2*mm
            if info:
                c.setFillColorRGB(*self.GR); self.sp(W/2, y-2.5*mm, info.upper(), "CSB", 7.5, 1.5, "c")
        blocks.append((head_fs*.45*mm + 4*mm + (0 if with_intro else 2*mm) + (6.5*mm if info else 0) + 3*mm, heading))

        for q in iss.description:
            para(q)
        if iss.items:
            blocks.append((2*mm, lambda y: None))
            label(iss.list_label or k["list_label"])
            if iss.list_style == "table":
                hdr = tuple(iss.list_columns.split("|", 1)) if "|" in iss.list_columns else None
                table([_pair(q) for q in iss.items], hdr)
            else:
                for q in iss.items:
                    para(_item(q), ls, .4*mm)
        if iss.facts:
            blocks.append((2*mm, lambda y: None))
            if iss.facts_label:
                label(iss.facts_label)
            table([_pair(q) for q in iss.facts], first_w=40*mm)
        return blocks

    def _top(self, with_intro):
        return self.H - self.M - (25*mm if with_intro else 10*mm)

    def _fit(self, t, iss, with_intro):
        """Largest body size (11 down to ISSUE_MIN_FS) whose blocks fit above the floor."""
        top, floor, fs = self._top(with_intro), self._floor(iss), 11
        while fs > self.ISSUE_MIN_FS and top - sum(h for h, _ in self._issue_blocks(t, iss, with_intro, fs)) < floor:
            fs -= .25
        return fs

    def issue_fits(self, t, iss, with_intro):
        return self._fit(t, iss, with_intro) >= self.INTRO_SHARE_MIN_FS

    def topic_page(self, t):
        """A page with just the topic title and its intro, when it is too long to share with an issue."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        self.page_title(t.title)
        y, st = self._top(True), self.body_style()
        for q in t.intro:
            p = Paragraph(q, st); _, ph = p.wrap(W - 2*M - 20*mm, H)
            p.drawOn(c, M + 10*mm, y - ph); y -= ph + 4*mm
        c.showPage()

    def issue_page(self, t, iss, with_intro):
        """One page per issue: (topic title and intro), issue heading with date and StampWorld numbers,
        description, list (lines or an aligned table), facts table, then empty space to paste the issue in:
        the bottom half of the page is kept clear for a presentation pack, loose stamps or sheets use the rest."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        if with_intro:
            self.page_title(t.title)
        else:
            c.setFillColorRGB(*self.GR); self.sp(W/2, H-M-6*mm, t.title.upper(), "CSB", 8, 2.5, "c")
        y = self._top(with_intro)
        for h, draw in self._issue_blocks(t, iss, with_intro, self._fit(t, iss, with_intro)):
            draw(y); y -= h
        c.showPage()

    def monarch_page(self, m):
        c, W, H, M, k = self.c, self.W, self.H, self.M, self.cfg["catalogue"]
        self.frame()
        self.page_title(m.name)
        c.setFillColorRGB(*self.GR); self.sp(W/2, H-M-30*mm, k["reigned_label"], "CSB", 8, 2.5, "c")
        c.setFillColorRGB(*self.INK); self.sp(W/2, H-M-37*mm, m.reign, "CR", 15, .8, "c")
        top = H-M-50*mm
        st = self.body_style()
        paras = [Paragraph(t, st) for t in m.about_paragraphs]
        text_h = sum(q.wrap(W-2*M-60*mm, 200*mm)[1] + 4*mm for q in paras) + (6*mm if m.credit else 0)
        # On shorter paper (Letter) shrink the photographs, keeping their shape, so the text still fits.
        fw, fh = self.frame_wh
        h = min(fh, top - 31*mm - text_h - (M + 4*mm)) if paras else fh
        size = (fw*h/fh, h)
        photo = [m.photo_name, m.photo_dates]
        if m.portrait_title:    # photograph left, painting right
            self.image_slot(W/2-45*mm, top, m.photo, photo, size)
            self.image_slot(W/2+45*mm, top, m.portrait, [m.portrait_title, m.portrait_caption], size)
        else:                   # single centred photograph (e.g. no coronation)
            self.image_slot(W/2, top, m.photo, photo, size)
        if paras:
            ty = top - h - 22*mm
            c.setFillColorRGB(*self.GR); self.sp(W/2, ty, m.about_heading, "CSB", 8, 2.5, "c")
            c.setStrokeColorRGB(*LINE); c.setLineWidth(.5)
            c.line(M+30*mm, ty-3*mm, W-M-30*mm, ty-3*mm)
            yy = ty - 9*mm
            for q in paras:
                _, ph = q.wrap(W-2*M-60*mm, 200*mm)
                q.drawOn(c, M+30*mm, yy-ph); yy -= ph + 4*mm
            if m.credit:
                c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawString(M+30*mm, yy-2*mm, m.credit)
        c.showPage()

    def head(self, cont):
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame(); y = H - M - 2*mm
        c.setFillColorRGB(*self.RED)
        self.sp(W/2, y-4*mm, "THE "+self.decade+(" (CONTINUED)" if cont else ""), "CB", 18 if cont else 26, 4, "c")
        if not cont:
            c.setFillColorRGB(*self.INK)
            self.sp(W/2, y-11*mm, self.cfg["catalogue"]["decade_tagline"], "CSB", 9, 2.5, "c")
            c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6)
            c.line(M+40*mm, y-15*mm, W-M-40*mm, y-15*mm)
            return y - 18*mm
        return y - 12*mm

    def decade_pages(self, decade, groups):
        self.decade = decade
        y = self.head(False)
        for g in groups:
            y = self.group(g, y)
        self.c.showPage()

    # ---- a group of stamps -------------------------------------------------
    def group(self, g, y):
        c, W, M, CH = self.c, self.W, self.M, self.CH
        d = dict(g.details)
        two = "Design" in d or "Engraving" in d
        TW = W - 2*M
        note = None
        if g.note:
            note = Paragraph(g.note, self.body_style(9.5, 12.5)); _, note_h = note.wrap(TW, 100*mm)
        need = (9*mm + 4.5*mm + (5*mm if g.subtitle else 0) + (21*mm if two else 11*mm) + CH
                + (note_h + 4*mm if note else 0)
                + (4*mm if any(s.description for s in g.stamps) else 0) + 5*mm)
        if y - need < 10.3*mm:
            c.showPage(); y = self.head(True)
        w1 = pdfmetrics.stringWidth(g.year, "CB", 22) + (len(g.year)-1)
        w2 = pdfmetrics.stringWidth(g.title, "CSB", 14) + .4*(len(g.title)-1)
        x0 = W/2 - (w1 + 5*mm + w2)/2
        c.setFillColorRGB(*self.RED); self.sp(x0, y-5*mm, g.year, "CB", 22, 1)
        c.setFillColorRGB(*self.INK); self.sp(x0+w1+5*mm, y-5*mm, g.title, "CSB", 14, .4)
        y -= 9*mm
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.5); c.line(M, y, W-M, y); y -= 4.5*mm
        if g.subtitle:
            c.setFillColorRGB(*self.INK); c.setFont("CI", 10.5)
            c.drawCentredString(W/2, y-3*mm, g.subtitle); y -= 5*mm
        for row, step in ((["Date", "WM", "Sheet size", "Perforation"], TW/4), (["Design", "Engraving"], TW/2)):
            labels = [k for k in row if k in d]
            yy = y - 10*mm if row[0] == "Design" else y
            for i, lab in enumerate(labels):
                cx = M + i*step
                c.setFillColorRGB(*self.GR); self.sp(cx, yy-2.5*mm, lab.upper(), "CSB", 6.5, 1.2)
                c.setFillColorRGB(*self.INK); c.setFont("CR", 10.5); c.drawString(cx, yy-6.8*mm, d[lab])
        y -= 21*mm if two else 11*mm
        if note:
            note.drawOn(c, M, y-note_h); y -= note_h + 4*mm

        n = len(g.stamps)
        cols = 4 if n in self.four_cols else 3
        cw = (W - 2*M) / cols
        dls = [simpleSplit(s.description, "CI", 8.5, cw-14*mm)[:2] if s.description else [] for s in g.stamps]
        ndl = max([len(x) for x in dls] + [0])
        ch = CH + ndl*3.8*mm
        for i, s in enumerate(g.stamps):
            r, k = divmod(i, cols)
            if k == 0 and r > 0:
                y -= ch + 3*mm
                if y - ch < 10.5*mm:
                    c.showPage(); y = self.head(True)
                    c.setFillColorRGB(*self.RED)
                    self.sp(W/2, y-4*mm, g.year+" (CONTINUED)", "CB", 13, 1.5, "c"); y -= 10*mm
            self.card(s, M + k*cw, y, cw, ch, dls[i], ndl)
        return y - ch - 5*mm

    def card(self, s, x, y, cw, ch, desc_lines, ndl):
        c, M = self.c, self.M
        c.setStrokeColorRGB(*LINE); c.setLineWidth(.5); c.setDash()
        c.roundRect(x+1*mm, y-ch, cw-2*mm, ch, 2*mm)
        c.setFillColorRGB(*self.RED); self.sp(x+5*mm, y-6*mm, "No. "+s.no, "CB", 12, .6)
        t = "TYPE " + s.type
        c.setFillColorRGB(*self.GR)
        self.sp(x+cw-4*mm-pdfmetrics.stringWidth(t, "CSB", 7)-1.2*(len(t)-1), y-5.8*mm, t, "CSB", 7, 1.2)
        c.setStrokeColorRGB(*DASH); c.setLineWidth(.6); c.setDash(1.6, 1.6)
        bw, bh = self.mount; bx = x + (cw-bw)/2; by = y - 10*mm - bh
        c.rect(bx, by, bw, bh); c.setDash()
        c.setFillColorRGB(*self.INK); self.sp(x+cw/2, by-7*mm, s.denomination, "CB", 17, .5, "c")
        c.setFont("CI", 10.5); c.drawCentredString(x+cw/2, by-12.5*mm, s.colour)
        c.setFillColorRGB(*self.GR); c.setFont("CI", 8.5)
        for q, ln in enumerate(desc_lines):
            c.drawCentredString(x+cw/2, by-16.3*mm-q*3.8*mm, ln)
        off = ndl*3.8*mm
        c.setStrokeColorRGB(*FAINT); c.setLineWidth(.4)
        c.line(x+6*mm, by-15.5*mm-off, x+cw-6*mm, by-15.5*mm-off)
        if s.issued:
            yy = by - 19*mm - off
            c.setFillColorRGB(*self.GR); self.sp(x+6*mm, yy, self.cfg["catalogue"]["issued_label"], "CSB", 6.3, 1)
            c.setFillColorRGB(*self.INK); c.setFont("CR", 10.5); c.drawString(x+6*mm, yy-4.4*mm, s.issued)
        if s.note:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawString(x+6*mm, y-ch+3.2*mm, s.note)
            if self.page not in self.footnoted:
                self.footnoted.add(self.page)
                c.drawString(M, 11.8*mm, self.cfg["catalogue"]["footnote"])


def build_pdf(cat, out, cover=True):
    Renderer(cat, out, cover).build()
