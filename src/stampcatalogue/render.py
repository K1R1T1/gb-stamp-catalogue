"""PDF renderer (reportlab). All text, colours, fonts and sizes come from the
catalogue config and the CSV-backed data model; nothing here is monarch-specific."""
from __future__ import annotations
from pathlib import Path
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

LINE = (.82, .79, .76)     # light card border / rules
DASH = (.5, .45, .4)       # dotted mount box / empty image frame
FAINT = (.8, .75, .7)


def register_fonts(cfg, root):
    d = Path(root) / cfg["paths"]["fonts"]
    for key, short in (("regular", "CR"), ("semibold", "CSB"), ("bold", "CB"), ("italic", "CI")):
        pdfmetrics.registerFont(TTFont(short, str(d / cfg["fonts"][key])))
    registerFontFamily("CR", normal="CR", bold="CB", italic="CI", boldItalic="CB")


class Renderer:
    def __init__(self, cat, out, cover=True):
        self.cat, self.cfg, self.root = cat, cat.config, cat.root
        register_fonts(self.cfg, self.root)
        L, col = self.cfg["layout"], self.cfg["colours"]
        self.W, self.H = A4
        self.M = L["margin_mm"] * mm
        self.CH = L["card_height_mm"] * mm
        self.mount = tuple(v * mm for v in L["mount_box_mm"])
        self.frame_wh = tuple(v * mm for v in L["photo_frame_mm"])
        self.four_cols = set(L["four_column_counts"])
        self.INK, self.RED, self.GR = tuple(col["ink"]), tuple(col["accent"]), tuple(col["grey"])
        self.imgdir = self.root / self.cfg["paths"]["images"]
        self.cover = cover
        self.c = canvas.Canvas(str(out), pagesize=A4)
        self.c.setTitle(self.cfg["catalogue"]["title"])
        self.page = 0
        self.footnoted = set()
        self.decade = ""

    # ---- primitives -------------------------------------------------------
    def sp(self, x, y, t, f, s, spacing=1.2, al="l"):
        """Letter-spaced text; al='c' centres on x."""
        c = self.c
        w = pdfmetrics.stringWidth(t, f, s) + spacing * (len(t) - 1)
        if al == "c":
            x -= w / 2
        o = c.beginText(x, y); o.setFont(f, s); o.setCharSpace(spacing); o.textOut(t)
        o.setCharSpace(0); c.drawText(o)

    def frame(self):
        c, W, H = self.c, self.W, self.H
        self.page += 1
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(1.4); c.rect(8*mm, 8*mm, W-16*mm, H-16*mm)
        c.setLineWidth(.4); c.rect(9.8*mm, 9.8*mm, W-19.6*mm, H-19.6*mm)

    # ---- pages ------------------------------------------------------------
    def build(self):
        if self.cover:
            self.cover_page()
        for m in self.cat.monarchs:
            for pl in self.cat.plates:
                if pl.before == m.id:
                    self.plate_page(pl)
            self.monarch_page(m)
            for decade, groups in m.decades:
                self.decade_pages(decade, groups)
        for pl in self.cat.plates:
            if pl.before == "end":
                self.plate_page(pl)
        self.c.save()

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

    def image_slot(self, cx, top, filename, lines):
        """Cover-cropped framed image (or dotted placeholder) with a 1-3 line caption."""
        c, W, H = self.c, self.W, self.H
        w, h = self.frame_wh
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
        c.setFillColorRGB(*self.RED); self.sp(W/2, H-M-14*mm, pl.title.upper(), "CB", 28, 5, "c")
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6)
        c.line(M+40*mm, H-M-20*mm, W-M-40*mm, H-M-20*mm)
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
        p = Paragraph(pl.caption, st); pw, ph = p.wrap(W-2*M-60*mm, 60*mm)
        p.drawOn(c, M+30*mm, yy-ph)
        if pl.credit:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawCentredString(W/2, yy-ph-6*mm, pl.credit)
        c.showPage()

    def monarch_page(self, m):
        c, W, H, M, k = self.c, self.W, self.H, self.M, self.cfg["catalogue"]
        self.frame()
        c.setFillColorRGB(*self.RED); self.sp(W/2, H-M-14*mm, m.name.upper(), "CB", 28, 5, "c")
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6)
        c.line(M+40*mm, H-M-20*mm, W-M-40*mm, H-M-20*mm)
        c.setFillColorRGB(*self.GR); self.sp(W/2, H-M-30*mm, k["reigned_label"], "CSB", 8, 2.5, "c")
        c.setFillColorRGB(*self.INK); self.sp(W/2, H-M-37*mm, m.reign, "CR", 15, .8, "c")
        top = H-M-50*mm
        photo = [m.photo_name, m.photo_dates]
        if m.portrait_title:    # photograph left, painting right
            self.image_slot(W/2-45*mm, top, m.photo, photo)
            self.image_slot(W/2+45*mm, top, m.portrait, [m.portrait_title, m.portrait_caption])
        else:                   # single centred photograph (e.g. no coronation)
            self.image_slot(W/2, top, m.photo, photo)
        if m.about_paragraphs:
            ty = top - self.frame_wh[1] - 22*mm
            c.setFillColorRGB(*self.GR); self.sp(W/2, ty, m.about_heading, "CSB", 8, 2.5, "c")
            c.setStrokeColorRGB(*LINE); c.setLineWidth(.5)
            c.line(M+30*mm, ty-3*mm, W-M-30*mm, ty-3*mm)
            st = ParagraphStyle("t", fontName="CR", fontSize=11.5, leading=17, alignment=TA_JUSTIFY, textColor=self.INK)
            yy = ty - 9*mm
            for t in m.about_paragraphs:
                p = Paragraph(t, st); pw, ph = p.wrap(W-2*M-60*mm, 200*mm)
                p.drawOn(c, M+30*mm, yy-ph); yy -= ph + 4*mm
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
        need = (9*mm + 4.5*mm + (5*mm if g.subtitle else 0) + (21*mm if two else 11*mm) + CH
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
        TW = W - 2*M
        for row, step in ((["Date", "WM", "Sheet size", "Perforation"], TW/4), (["Design", "Engraving"], TW/2)):
            labels = [k for k in row if k in d]
            if row[0] == "Design":
                yy = y - 10*mm
            else:
                yy = y
            for i, lab in enumerate(labels):
                cx = M + i*step
                c.setFillColorRGB(*self.GR); self.sp(cx, yy-2.5*mm, lab.upper(), "CSB", 6.5, 1.2)
                c.setFillColorRGB(*self.INK); c.setFont("CR", 10.5); c.drawString(cx, yy-6.8*mm, d[lab])
        y -= (21*mm if ("Design" in d or "Engraving" in d) else 11*mm)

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
        c, M, W = self.c, self.M, self.W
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
                c.setFont("CI", 8); c.drawString(M, 11.8*mm, self.cfg["catalogue"]["footnote"])


def build_pdf(cat, out, cover=True):
    Renderer(cat, out, cover).build()
