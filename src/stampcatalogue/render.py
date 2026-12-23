"""Renderer (reportlab). All text, colours, fonts and sizes come from the catalogue config and the
CSV-backed data model; nothing here is monarch-specific. It draws on a reportlab canvas: a real one for
the PDF, or pptx_canvas.PptxCanvas, which turns the same drawing into editable PowerPoint slides."""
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
from reportlab.platypus import Flowable, Frame, ImageAndFlowables, Paragraph, Table, TableStyle

LINE = (.82, .79, .76)     # light card border / rules
DASH = (.5, .45, .4)       # dotted mount box / empty image frame
FAINT = (.8, .75, .7)      # rule under a card's colour line


def _item(line):
    """List line "Name: text" -> bold name, then the text."""
    name, sep, rest = line.partition(": ")
    return f"<b>{name}</b>  {rest}" if sep else line


def register_fonts(cfg, root):
    d = Path(root) / cfg["paths"]["fonts"]
    for key, short in (("regular", "CR"), ("semibold", "CSB"), ("bold", "CB"), ("italic", "CI")):
        pdfmetrics.registerFont(TTFont(short, str(d / cfg["fonts"][key])))
    registerFontFamily("CR", normal="CR", bold="CB", italic="CI", boldItalic="CB")


def _colour(value, palette):
    """A palette name, a hex string like "#78151C", or an [r, g, b] list (0-1) -> (r, g, b)."""
    if isinstance(value, str):
        value = palette.get(value, value)
    if isinstance(value, str):
        h = value.lstrip("#")
        return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    return tuple(value)


class FramedImage(Flowable):
    """An image in a thin frame, with a centred caption under it: a bold title line, then italic lines."""
    def __init__(self, path, w, h, lines, frame_rgb, title_style, caption_style):
        super().__init__()
        self.path, self.w, self.h, self.frame_rgb = path, w, h, frame_rgb
        self.caps = [Paragraph(t, title_style if i == 0 else caption_style) for i, t in enumerate(lines) if t]
        self.cap_h = sum(q.wrap(w + 10*mm, 100*mm)[1] for q in self.caps) + (3*mm if self.caps else 0)

    def wrap(self, aw, ah):
        return self.w, self.h + self.cap_h

    _restrictSize = wrap        # ImageAndFlowables sizes its image with these two

    def _unRestrictSize(self):
        pass

    def draw(self):
        c = self.canv
        c.drawImage(str(self.path), 0, self.cap_h, self.w, self.h)
        c.setStrokeColorRGB(*self.frame_rgb); c.setLineWidth(.8); c.rect(0, self.cap_h, self.w, self.h)
        y = self.cap_h - 3*mm
        for q in self.caps:
            _, qh = q.wrap(self.w + 10*mm, 100*mm); q.drawOn(c, -5*mm, y - qh); y -= qh


PAPER = {"a4": A4, "letter": LETTER, "sleeve": (195*mm, 263*mm)}   # sleeve: 19.5 x 26.3 cm display sleeve


class Renderer:
    def __init__(self, cat, out, cover=True, canvas_cls=canvas.Canvas):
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
        rgb = lambda key: _colour(col[key], self.cfg.get("palette", {}))
        self.INK, self.RED, self.GR = rgb("ink"), rgb("accent"), rgb("grey")
        self.BORDER_OUT, self.BORDER_IN = rgb("border_outer"), rgb("border_inner")
        self.LABEL, self.VALUE = rgb("detail_label"), rgb("detail_value")
        self.imgdir = self.root / self.cfg["paths"]["images"]
        self.cover = cover
        # A smaller page (Sleeve) is printed on A4: it sits in the top-right corner of the sheet, with thin cut
        # lines along its left and bottom edges. Pages that don't fit on A4 (Letter) keep their own paper size.
        pw, ph = self.pagesize
        fits = self.pagesize != A4 and pw <= A4[0] and ph <= A4[1]
        self.sheet = (A4[0] - pw, A4[1] - ph) if fits and canvas_cls is canvas.Canvas else None
        self.c = canvas_cls(str(out), pagesize=A4 if self.sheet else self.pagesize)
        self.c.setTitle(self.cfg["catalogue"]["title"])
        self.page = 0
        self.footnoted = set()
        self.mount_space = L["mount_space_mm"] * mm         # kept clear at the foot of every issue page

    # ---- primitives -------------------------------------------------------
    def sp(self, x, y, t, f, s, spacing=1.2, al="l"):
        """Letter-spaced text; al='c' centres on x."""
        c = self.c
        c.saveState(); c.setFont(f, s)
        (c.drawCentredString if al == "c" else c.drawString)(x, y, t, charSpace=spacing)
        c.restoreState()

    def body_style(self, fs=11.5, leading=17):
        return ParagraphStyle(f"body{fs}/{leading}", fontName="CR", fontSize=fs, leading=leading,
                              alignment=TA_JUSTIFY, textColor=self.INK)

    def text_column(self):
        """(x, width) of the centred text column on monarch and plate pages."""
        avail = self.W - 2*self.M
        tw = max(avail - 60*mm, min(avail - 20*mm, 110*mm))
        return self.M + (avail - tw)/2, tw

    def page_title(self, text):
        """Large red letter-spaced title near the top of the page, with a rule under it (shrinks to fit)."""
        c, W, H, M = self.c, self.W, self.H, self.M
        fs = 28
        room, sp = W - 2*M - 10*mm, 5
        while pdfmetrics.stringWidth(text.upper(), "CB", fs) + sp*len(text) > room and fs > 14:
            fs -= .5
        while pdfmetrics.stringWidth(text.upper(), "CB", fs) + sp*len(text) > room and sp > 1:
            sp -= .25       # a long title: tighten the letter spacing once the size is at its minimum
        c.setFillColorRGB(*self.RED); self.sp(W/2, H-M-14*mm, text.upper(), "CB", fs, sp, "c")
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6)
        c.line(M+40*mm, H-M-20*mm, W-M-40*mm, H-M-20*mm)

    def frame(self):
        c, W, H = self.c, self.W, self.H
        self.page += 1
        if self.sheet:
            ox, oy = self.sheet
            c.translate(ox, oy)
            c.saveState(); c.setStrokeColorRGB(.6, .6, .6); c.setLineWidth(.25)
            c.line(0, -oy, 0, self.pagesize[1]); c.line(-ox, 0, self.pagesize[0], 0)
            c.restoreState()
        if not self.duplex or self.page % 2 == 1:      # front pages are punched on the left
            c.translate(self.binding, 0)
        c.setStrokeColorRGB(*self.BORDER_OUT); c.setLineWidth(1.4); c.rect(8*mm, 8*mm, W-16*mm, H-16*mm)
        c.setStrokeColorRGB(*self.BORDER_IN); c.setLineWidth(.6); c.rect(9.8*mm, 9.8*mm, W-19.6*mm, H-19.6*mm)

    # ---- pages ------------------------------------------------------------
    def build(self):
        if self.cover:
            self.cover_page()
        for m in self.cat.monarchs:
            self.inserts(m.id)
            self.monarch_page(m)
            if m.groups:
                self.stamp_pages(m)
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
        tx, tw = self.text_column()
        st = ParagraphStyle("pc", fontName="CI", fontSize=12, leading=17, alignment=1, textColor=self.INK)
        p = Paragraph(pl.caption, st); _, ph = p.wrap(tw, 60*mm)
        top, maxw = H-M-32*mm, W-2*M-20*mm
        maxh = min(175*mm, top - 10*mm - ph - (8*mm if pl.credit else 0) - (M + 4*mm))
        path = self.imgdir / pl.image
        yb = top - maxh
        if path.exists():
            ir = ImageReader(str(path)); iw, ih = ir.getSize(); sc = min(maxw/iw, maxh/ih)
            dw, dh = iw*sc, ih*sc; yb = top - dh
            c.drawImage(ir, W/2-dw/2, yb, dw, dh)
            c.setStrokeColorRGB(*self.RED); c.setLineWidth(.8); c.rect(W/2-dw/2, yb, dw, dh)
        yy = yb - 10*mm
        p.drawOn(c, tx, yy-ph)
        if pl.credit:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawCentredString(W/2, yy-ph-6*mm, pl.credit)
        c.showPage()

    def article_pages(self, a):
        """Title, italic subtitle, then justified paragraphs. The text shrinks (down to 9.5 pt) and widens to
        fit on one page; if it still doesn't fit, it flows onto continuation pages at full size."""
        c, W, H, M = self.c, self.W, self.H, self.M
        bottom = M + 8*mm
        top = H-M-(38*mm if a.subtitle else 30*mm)
        room = top - bottom - (6*mm if a.credit else 0)
        x, tw, gap = M + 8*mm, W - 2*M - 16*mm, 3.5*mm
        fs = 11.5
        while fs >= 9.5:
            st = self.body_style(fs, fs*1.4); gap = fs*.3*mm
            if sum(Paragraph(t, st).wrap(tw, H)[1] + gap for t in a.paragraphs) <= room:
                break
            fs -= .25
        else:                                       # too long for one page: original layout, continued
            x, tw, gap = M + 22*mm, W - 2*M - 44*mm, 3.5*mm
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
            p.drawOn(c, x, y - ph); y -= ph + gap
        if a.credit:
            c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawString(x, max(y - 2*mm, bottom), a.credit)
        c.showPage()

    # ---- themed sections (pop culture, cricket, ...) ---------------------------
    def section_pages(self, s):
        if s.title_page:
            self.section_title_page(s)
        for t in s.topics:
            if t.image:                         # a person, e.g. Henry VIII: a portrait page like a monarch's
                self.portrait_page(t)
                for iss in t.issues:
                    self.issue_page(t, iss, with_intro=False)
                continue
            for i, iss in enumerate(t.issues):
                if not t.title:                 # sets straight under the section: no topic heading or intro
                    self.issue_page(t, iss, with_intro=False)
                elif i == 0 and not self.issue_fits(t, iss, with_intro=True):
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

    def _floor(self):
        """Lowest y the text may reach: the bottom of the page is kept clear to mount the issue."""
        return self.M + self.mount_space + 5*mm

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

        head_fs, head_sp = (15, 2) if with_intro else (20, 3)
        title = iss.title.upper()
        while pdfmetrics.stringWidth(title, "CB", head_fs) + head_sp*(len(title)-1) > W - 2*M - 10*mm and head_fs > 10:
            head_fs -= .5; head_sp = max(head_sp - .2, 1)      # long titles shrink to fit the width
        info = "  |  ".join(v for v in (iss.issued and k["issue_date_label"] + " " + iss.issued,
                                         iss.stampworld and k["stampworld_label"] + " " + iss.stampworld) if v)

        def heading(y):
            y -= head_fs*.45*mm
            c.setFillColorRGB(*self.RED); self.sp(W/2, y, title, "CB", head_fs, head_sp, "c")
            y -= 4*mm
            if not with_intro:
                c.setStrokeColorRGB(*self.RED); c.setLineWidth(.6); c.line(M+40*mm, y, W-M-40*mm, y)
                y -= 2*mm
            if info:
                c.setFillColorRGB(*self.GR); self.sp(W/2, y-2.5*mm, info.upper(), "CSB", 7.5, 1.5, "c")
        blocks.append((head_fs*.45*mm + 4*mm + (0 if with_intro else 2*mm) + (6.5*mm if info else 0) + 3*mm, heading))

        lines, i = iss.text, 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("## "):                # small heading
                blocks.append((2*mm, lambda y: None)); label(ln[3:])
            elif ln.startswith("- "):               # list item: bold name, then the sentence
                para(_item(ln[2:]), ls, .4*mm)
            elif " | " in ln:                       # table: consecutive "Left | Right" rows
                rows = []
                while i < len(lines) and " | " in lines[i]:
                    rows.append(tuple(c.strip() for c in lines[i].split(" | ", 1))); i += 1
                header = None
                if len(rows) > 1 and set("".join(rows[1])) <= set("-: "):   # "--- | ---" marks a header row
                    header, rows = rows[0], rows[2:]
                table(rows, header)
                continue
            else:
                para(ln)
            i += 1
        return blocks

    def _top(self, with_intro):
        return self.H - self.M - (25*mm if with_intro else 10*mm)

    def _fit(self, t, iss, with_intro):
        """Largest body size (11 down to ISSUE_MIN_FS) whose blocks fit above the floor."""
        top, floor, fs = self._top(with_intro), self._floor(), 11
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
        then its text (paragraphs, headings, lists, tables), then empty space to paste the issue in: the bottom
        of the page (`mount_space_mm`) is always kept clear, enough for a presentation pack."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        if with_intro:
            self.page_title(t.title)
        elif t.title:
            c.setFillColorRGB(*self.GR); self.sp(W/2, H-M-6*mm, t.title.upper(), "CSB", 8, 2.5, "c")
        y = self._top(with_intro)
        for h, draw in self._issue_blocks(t, iss, with_intro, self._fit(t, iss, with_intro)):
            draw(y); y -= h
        c.showPage()

    def reign_head(self, name, lifespan, reign):
        """Monarch-style heading: the name, then the lifespan and reign on one line,
        e.g. "24 May 1819 – 22 January 1901; R. 20 June 1837 – 22 January 1901" (label: `reigned_label`)."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.page_title(name)
        parts = [lifespan] if lifespan else []
        if reign:
            parts.append(f"{self.cfg['catalogue']['reigned_label']} {reign}")
        line, fs = "; ".join(parts), 12
        while pdfmetrics.stringWidth(line, "CR", fs) + .4*len(line) > W - 2*M - 10*mm and fs > 8:
            fs -= .25
        c.setFillColorRGB(*self.INK); self.sp(W/2, H-M-31*mm, line, "CR", fs, .4, "c")

    def monarch_page(self, m):
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        self.reign_head(m.name, m.lifespan, m.reign)
        top = H-M-44*mm
        st = self.body_style()
        tx, tw = self.text_column()
        paras = [Paragraph(t, st) for t in m.about_paragraphs]
        text_h = sum(q.wrap(tw, 200*mm)[1] + 4*mm for q in paras) + (6*mm if m.credit else 0)
        # On shorter paper (Letter) shrink the photographs, keeping their shape, so the text still fits.
        fw, fh = self.frame_wh
        h = min(fh, top - 31*mm - text_h - (M + 4*mm)) if paras else fh
        w = fw*h/fh
        if m.portrait_title:    # two frames side by side must fit inside the border (narrow paper)
            w = min(w, (W - 2*M - 8*mm)/2)
        h = w*fh/fw; size = (w, h)
        off = min(45*mm, (W - 2*M - w)/2)     # centre of each frame from the middle of the page
        photo = [m.photo_name]
        if m.portrait_title:    # photograph left, painting right
            self.image_slot(W/2-off, top, m.photo, photo, size)
            self.image_slot(W/2+off, top, m.portrait, [m.portrait_title, m.portrait_caption], size)
        else:                   # single centred photograph (e.g. no coronation)
            self.image_slot(W/2, top, m.photo, photo, size)
        if paras:
            ty = top - h - 22*mm
            c.setFillColorRGB(*self.GR); self.sp(W/2, ty, m.about_heading, "CSB", 8, 2.5, "c")
            c.setStrokeColorRGB(*LINE); c.setLineWidth(.5)
            c.line(tx, ty-3*mm, tx+tw, ty-3*mm)
            yy = ty - 9*mm
            for q in paras:
                _, ph = q.wrap(tw, 200*mm)
                q.drawOn(c, tx, yy-ph); yy -= ph + 4*mm
            if m.credit:
                c.setFillColorRGB(*self.GR); c.setFont("CI", 8); c.drawString(tx, yy-2*mm, m.credit)
        c.showPage()

    def portrait_page(self, t):
        """A topic about a person, laid out like a monarch page: name, lifespan and reign, then the text
        wrapped around a framed portrait on the right. The text shrinks (down to 9 pt) to fit the page."""
        c, W, H, M = self.c, self.W, self.H, self.M
        self.frame()
        self.reign_head(t.title, t.lifespan, t.reign)
        x, tw = M + 8*mm, W - 2*M - 16*mm
        y = H - M - 42*mm
        if t.heading:
            c.setFillColorRGB(*self.GR); self.sp(W/2, y, t.heading, "CSB", 8, 2.5, "c")
            c.setStrokeColorRGB(*LINE); c.setLineWidth(.5); c.line(x, y-3*mm, x+tw, y-3*mm)
            y -= 9*mm
        room = y - (M + 6*mm)
        path = self.imgdir / t.image
        iw, ih = ImageReader(str(path)).getSize()
        pw = min(62*mm, tw*.42); ph = pw*ih/iw
        cap_title = ParagraphStyle("ct", fontName="CSB", fontSize=11, leading=14, alignment=1, textColor=self.INK)
        cap_text = ParagraphStyle("cc", fontName="CI", fontSize=9.5, leading=12, alignment=1, textColor=self.GR)
        fs = 11.5
        while True:
            st = self.body_style(fs, fs*1.45)
            st.spaceAfter = 3.5*mm
            img = FramedImage(path, pw, ph, t.caption.split("\n"), self.RED, cap_title, cap_text)
            block = ImageAndFlowables(img, [Paragraph(q, st) for q in t.intro], imageSide="right",
                                      imageLeftPadding=6*mm, imageRightPadding=0, imageBottomPadding=2*mm)
            _, bh = block.wrapOn(c, tw, H)
            if bh <= room or fs <= 9:
                break
            fs -= .25
        Frame(x, y - room, tw, room, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0).addFromList([block], c)
        c.showPage()

    def new_page(self):
        """Start a stamp page: the frame, and a centred footer "<footer_label> | <monarch>"."""
        c, W = self.c, self.W
        self.frame()
        c.setFillColorRGB(*self.GR); c.setFont("CR", 9)
        c.drawCentredString(W/2, 12.3*mm, f"{self.cfg['catalogue']['footer_label']}  |  {self.monarch_name}")
        return self.H - self.M + 2*mm

    def stamp_pages(self, m):
        self.monarch_name = m.name      # for the footer of each of this monarch's stamp pages
        y = self.new_page()
        for g in m.groups:
            y = self.group(g, y)
        self.c.showPage()

    HEAD_H = 11*mm      # year heading, down to the rule under it
    FLOOR = 21*mm       # lowest point stamp-page content may reach, clear of the footnote and footer

    def group_head(self, year, subtitle, y):
        """Left-aligned: the year in red, the subtitle beside it in italics, then a rule across the page."""
        c, W, M = self.c, self.W, self.M
        w1 = pdfmetrics.stringWidth(year, "CB", 22) + (len(year)-1)
        c.setFillColorRGB(*self.RED); self.sp(M, y-8*mm, year, "CB", 22, 1)
        if subtitle:
            room, fs = W - 2*M - w1 - 5*mm, 11
            while pdfmetrics.stringWidth(subtitle, "CI", fs) > room and fs > 8:
                fs -= .25
            c.setFillColorRGB(*self.INK); c.setFont("CI", fs); c.drawString(M + w1 + 5*mm, y-8*mm, subtitle)
        y -= self.HEAD_H
        c.setStrokeColorRGB(*self.RED); c.setLineWidth(.5); c.line(M, y, W-M, y)
        return y - 4.5*mm

    def wm_picture(self, n, x, top, h, box_w=None):
        """Watermark `n` from (x, top): data/imgs/gb_WM<n>.png, or a placeholder box marked WM<n>.
        Without `box_w` it is drawn `h` tall and returns its width. With `box_w` it fits inside a box_w x h
        space, keeping its shape, centred in it, and returns box_w (pictures come in different shapes)."""
        c, img = self.c, self.imgdir / f"gb_WM{n}.png"
        if box_w:
            ratio = .75
            if img.exists():
                iw, ih = ImageReader(str(img)).getSize(); ratio = iw/ih
            ph = min(h, box_w / ratio)
            self.wm_picture(n, x + (box_w - ph*ratio)/2, top - (h - ph)/2, ph)
            return box_w
        if img.exists():
            ir = ImageReader(str(img)); iw, ih = ir.getSize(); w = h * iw/ih
            c.drawImage(ir, x, top - h, w, h, mask="auto")
            return w
        w = h * .75
        c.setStrokeColorRGB(*self.INK); c.setLineWidth(.6); c.rect(x + w*.06, top - h*.97, w*.88, h*.85)
        label = f"WM{n}"
        fs = min(h / mm * 1.2, w * .7 / pdfmetrics.stringWidth(label, "CSB", 1))   # fits inside the box
        c.setFillColorRGB(*self.GR); c.setFont("CSB", fs)
        c.drawCentredString(x + w/2, top - h*.55 - fs*.3, label)
        return w

    def watermark_note(self, g, y):
        """A watermark-only change: the old and new watermarks with an arrow between, then the date."""
        c, M = self.c, self.M
        old, new = g.watermark
        ph = 22*mm
        note = Paragraph(g.note, self.body_style(9.5, 12.5)) if g.note else None
        nh = note.wrap(self.W - 2*M - 75*mm, 50*mm)[1] if note else 0
        need = self.HEAD_H + 4.5*mm + max(ph, 6*mm + (5*mm if g.issued else 0) + nh) + 6*mm
        if y - need < self.FLOOR:
            c.showPage(); y = self.new_page()
        y = self.group_head(g.year, "", y)
        x = M
        if old:
            x += self.wm_picture(old, x, y, ph, box_w=ph*.8) + 3*mm
            ay = y - ph*.55
            c.setStrokeColorRGB(*self.RED); c.setFillColorRGB(*self.RED); c.setLineWidth(1)
            c.line(x, ay, x + 9*mm, ay)
            pth = c.beginPath(); pth.moveTo(x + 10.5*mm, ay); pth.lineTo(x + 8*mm, ay + 1.4*mm)
            pth.lineTo(x + 8*mm, ay - 1.4*mm); pth.close(); c.drawPath(pth, stroke=0, fill=1)
            x += 13.5*mm
        x += self.wm_picture(new, x, y, ph, box_w=ph*.8) + 7*mm
        c.setFillColorRGB(*self.INK); c.setFont("CSB", 12); c.drawString(x, y - 8*mm, "Watermark updated")
        yy = y - 8*mm
        if g.issued:
            yy -= 5.5*mm; c.setFillColorRGB(*self.GR); c.setFont("CI", 10.5); c.drawString(x, yy, g.issued)
        if note:
            note.drawOn(c, x, yy - 3*mm - nh); yy -= 3*mm + nh
        return min(y - ph, yy) - 6*mm

    # ---- a group of stamps -------------------------------------------------
    DETAIL_ROWS = ["Date", "Design", "Engraving", "Perforation", "Sheet size"]   # table order
    ROW_H, WM_COL, WM_MIN = 6.2*mm, 34*mm, 21*mm

    def details_table(self, d, top=None):
        """An issue's details as a three-column table without rules: label | value | the watermark.
        Labels and values are the same size; labels in the `detail_label` colour, values in `detail_value`.
        The WM column has its heading in the first row and the watermark picture filling the rows below
        (text such as "None" when the watermark isn't numbered). With `top` None it only measures.
        Returns the table's height."""
        c, W, M = self.c, self.W, self.M
        FS = 10.5
        rows = [(k, d[k]) for k in self.DETAIL_ROWS if d.get(k)]
        wm = d.get("WM", "").strip()
        if wm.lower() == "none":    # no watermark: leave the WM column out
            wm = ""
        lw = 28*mm
        vw = W - 2*M - lw - (self.WM_COL if wm else 0)
        lines = [simpleSplit(v, "CR", FS, vw - 3*mm) or [""] for _, v in rows]
        hs = [self.ROW_H + (len(ls)-1)*4.4*mm for ls in lines]
        h = max(sum(hs), self.ROW_H + self.WM_MIN if wm else 0)
        if top is None:
            return h
        y = top
        for (lab, _), ls, rh in zip(rows, lines, hs):
            c.setFillColorRGB(*self.LABEL); c.setFont("CSB", FS); c.drawString(M, y - 4.3*mm, lab)
            c.setFillColorRGB(*self.VALUE); c.setFont("CR", FS)
            for q, ln in enumerate(ls):
                c.drawString(M + lw, y - 4.3*mm - q*4.4*mm, ln)
            y -= rh
        if wm:
            x0 = W - M - self.WM_COL
            c.setFillColorRGB(*self.LABEL); c.setFont("CSB", FS)
            c.drawCentredString(x0 + self.WM_COL/2, top - 4.3*mm, "WM")
            room = h - self.ROW_H
            if wm.isdigit():
                bw, bh = self.WM_COL - 6*mm, room - 3*mm
                self.wm_picture(wm, x0 + 3*mm, top - self.ROW_H - 1.5*mm, bh, box_w=bw)
            else:
                c.setFillColorRGB(*self.VALUE); c.setFont("CR", FS)
                c.drawCentredString(x0 + self.WM_COL/2, top - self.ROW_H - room/2 - 1.5*mm, wm)
        return h

    def group(self, g, y):
        if g.watermark:
            return self.watermark_note(g, y)
        c, W, M = self.c, self.W, self.M
        d = dict(g.details)
        details_h = self.details_table(d) + 5*mm
        note, note_h = None, 0
        if g.note:
            note = Paragraph(g.note, self.body_style(9.5, 12.5)); note_h = note.wrap(W - 2*M, 100*mm)[1] + 4*mm
        n = len(g.stamps)
        cols = 4 if n in self.four_cols else 3
        cw = (W - 2*M) / cols
        dls = [simpleSplit(s.description, "CI", 8.5, cw-14*mm)[:2] if s.description else [] for s in g.stamps]
        ndl = max([len(x) for x in dls] + [0])
        short = not any(s.issued or s.note for s in g.stamps)   # nothing to show below the rule
        ch = self.CH - (self.SHORT_CARD if short else 0) + ndl*3.8*mm
        # Keep the group on one page: start a new page unless all its rows fit here. A group too tall for any
        # page starts here if its first row fits, and carries on under a "(CONTINUED)" heading.
        head = self.HEAD_H + 4.5*mm + details_h + note_h
        rows = -(-n // cols)
        whole = head + rows*ch + (rows-1)*3*mm + 5*mm
        need = whole if whole <= self.H - self.M + 2*mm - self.FLOOR else head + ch + 5*mm
        if y - need < self.FLOOR:
            c.showPage(); y = self.new_page()
        y = self.group_head(g.year, g.subtitle, y)
        self.details_table(d, y + 1.5*mm)
        y -= details_h
        if note:
            note.drawOn(c, M, y - note_h + 4*mm); y -= note_h
        for i, s in enumerate(g.stamps):
            r, k = divmod(i, cols)
            if k == 0 and r > 0:
                y -= ch + 3*mm
                if y - ch < self.FLOOR:
                    c.showPage(); y = self.new_page() - 4*mm
                    c.setFillColorRGB(*self.RED)
                    self.sp(W/2, y-4*mm, g.year+" (CONTINUED)", "CB", 13, 1.5, "c"); y -= 10*mm
            self.card(s, M + k*cw, y, cw, ch, dls[i], ndl)
        return y - ch - 5*mm

    SHORT_CARD = 10*mm      # cards are this much shorter in a group with no "Stamps issued" figures or notes

    def card(self, s, x, y, cw, ch, desc_lines, ndl):
        c, M = self.c, self.M
        c.setStrokeColorRGB(*LINE); c.setLineWidth(.5); c.setDash()
        c.roundRect(x+1*mm, y-ch, cw-2*mm, ch, 2*mm)
        n = "No. " + s.no
        c.setFillColorRGB(*self.RED); self.sp(x+5*mm, y-6*mm, n, "CB", 12, .6)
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
                c.drawString(M, 17*mm, self.cfg["catalogue"]["footnote"])


def build_pdf(cat, out, cover=True):
    Renderer(cat, out, cover).build()


def build_pptx(cat, out, cover=True):
    """The same pages as editable PowerPoint slides (needs python-pptx)."""
    from .pptx_canvas import PptxCanvas
    Renderer(cat, out, cover, canvas_cls=PptxCanvas).build()
