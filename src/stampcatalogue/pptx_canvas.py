"""A reportlab canvas that builds editable PowerPoint slides instead of PDF pages.

The renderer draws exactly as it does for the PDF; each canvas call becomes a PowerPoint shape (text box,
rectangle, line, picture). Paragraphs, including those inside tables and wrapped around images, become one
wrapping text box each, so their text stays editable and reflows. reportlab still does every measurement:
the class inherits Canvas and writes its own PDF output to a throwaway buffer.
"""
import io
import re
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Emu, Pt
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

FONTS = {   # reportlab font name -> (PowerPoint font, bold, italic)
    "CR": ("Crimson Text", False, False),
    "CB": ("Crimson Text", True, False),
    "CI": ("Crimson Text", False, True),
    "CSB": ("Crimson Text SemiBold", False, False),
}
ALIGN = {0: PP_ALIGN.LEFT, 1: PP_ALIGN.CENTER, 2: PP_ALIGN.RIGHT, 4: PP_ALIGN.JUSTIFY}


def emu(pt):
    return Emu(int(round(pt * 12700)))


def _rgb(colour):
    """(r, g, b) in 0-1, or a reportlab Color -> RGBColor."""
    if hasattr(colour, "red"):
        colour = (colour.red, colour.green, colour.blue)
    return RGBColor(*(max(0, min(255, int(round(v * 255)))) for v in colour[:3]))


def _style_run(run, fontname, size, colour, char_space=0):
    face, bold, italic = FONTS.get(fontname, (fontname, False, False))
    f = run.font
    f.name, f.size, f.bold, f.italic = face, Pt(size), bold, italic
    f.color.rgb = _rgb(colour)
    if char_space:
        f._rPr.set("spc", str(int(round(char_space * 100))))    # letter spacing, in 1/100 pt


def _no_margins(tf):
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.auto_size = MSO_AUTO_SIZE.NONE


class PptxCanvas(Canvas):
    def __init__(self, filename, pagesize, **kw):
        super().__init__(io.BytesIO(), pagesize=pagesize, **kw)
        self._out = filename
        self._pw, self._ph = pagesize
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = emu(self._pw), emu(self._ph)
        self._new_slide()

    # ---- state the shapes need: offset, clip, colours, line, dash ------------
    def _new_slide(self):
        self.slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])     # blank
        self._st = {"ox": 0, "oy": 0, "clip": None, "fill": (0, 0, 0), "stroke": (0, 0, 0), "lw": 1, "dash": None}
        self._stack = []

    def saveState(self):
        super().saveState(); self._stack.append(dict(self._st))

    def restoreState(self):
        super().restoreState(); self._st = self._stack.pop()

    def translate(self, dx, dy):
        super().translate(dx, dy); self._st["ox"] += dx; self._st["oy"] += dy

    def setFillColorRGB(self, r, g, b, alpha=None):
        super().setFillColorRGB(r, g, b, alpha); self._st["fill"] = (r, g, b)

    def setStrokeColorRGB(self, r, g, b, alpha=None):
        super().setStrokeColorRGB(r, g, b, alpha); self._st["stroke"] = (r, g, b)

    def setLineWidth(self, width):
        super().setLineWidth(width); self._st["lw"] = width

    def setDash(self, array=[], phase=0):
        super().setDash(array, phase)       # setDash(2, 2) means 2 on, 2 off
        self._st["dash"] = [array, phase] if isinstance(array, (int, float)) else (list(array) or None)

    def _xy(self, x, y):
        """A point in page coordinates (y up from the bottom) -> PowerPoint (x, y down from the top), in pt."""
        return self._st["ox"] + x, self._ph - (self._st["oy"] + y)

    def _outline(self, shape, stroke):
        if not stroke:
            shape.line.fill.background(); return
        ln = shape.line
        ln.color.rgb = _rgb(self._st["stroke"]); ln.width = emu(self._st["lw"])
        if self._st["dash"]:
            ln.dash_style = MSO_LINE_DASH_STYLE.SQUARE_DOT if self._st["dash"][0] <= 1.7 else MSO_LINE_DASH_STYLE.DASH

    def _fill(self, shape, fill):
        if fill:
            shape.fill.solid(); shape.fill.fore_color.rgb = _rgb(self._st["fill"])
        else:
            shape.fill.background()

    # ---- text --------------------------------------------------------------
    def _string(self, x, y, text, char_space, align):
        """One line of text, anchored at x on its left edge, centre or right edge. The box is wider than the
        text so a substitute font (if Crimson Text isn't installed) stays on one line, in the same place."""
        if not text:
            return
        name, size = self._fontname, self._fontsize
        w = pdfmetrics.stringWidth(text, name, size) + char_space * len(text)
        box = w * 1.6 + 6
        left = {PP_ALIGN.LEFT: x, PP_ALIGN.CENTER: x - box / 2, PP_ALIGN.RIGHT: x - box}[align]
        left, base = self._xy(left, y)
        top = base - pdfmetrics.getAscent(name, size)
        tb = self.slide.shapes.add_textbox(emu(left), emu(top), emu(box), emu(size * 1.3))
        tf = tb.text_frame; _no_margins(tf); tf.word_wrap = False
        para = tf.paragraphs[0]; para.alignment = align
        run = para.add_run(); run.text = text
        _style_run(run, name, size, self._st["fill"], char_space)

    def drawString(self, x, y, text, mode=None, charSpace=0, **kw):
        self._string(x, y, text, charSpace, PP_ALIGN.LEFT)

    def drawCentredString(self, x, y, text, mode=None, charSpace=0, **kw):
        self._string(x, y, text, charSpace, PP_ALIGN.CENTER)

    def drawRightString(self, x, y, text, mode=None, charSpace=0, **kw):
        self._string(x, y, text, charSpace, PP_ALIGN.RIGHT)

    def paragraph(self, p, x, y):
        """A wrapped platypus Paragraph as one text box, bottom-left at (x, y), keeping bold and italic runs."""
        st, h = p.style, p.height
        left, top = self._xy(x, y + h)
        tb = self.slide.shapes.add_textbox(emu(left), emu(top), emu(p.width + 3), emu(h + 2))
        tf = tb.text_frame; _no_margins(tf); tf.word_wrap = True
        para = tf.paragraphs[0]
        para.alignment = ALIGN.get(st.alignment, PP_ALIGN.LEFT)
        para.line_spacing = Pt(st.leading)
        for text, font, size, colour in self._runs(p):
            run = para.add_run(); run.text = text
            _style_run(run, font, size, colour or st.textColor)

    @staticmethod
    def _runs(p):
        """(text, font, size, colour) runs from a wrapped paragraph's lines (its `frags` are per-word by then),
        merging neighbours in the same font so each style change is one run."""
        bl, out = p.blPara, []
        if bl.kind == 0:        # one font: lines are (spare width, [words])
            out = [(" ".join(w for _, words in bl.lines for w in words), bl.fontName, bl.fontSize, None)]
        else:
            for i, line in enumerate(bl.lines):
                for j, w in enumerate(line.words):
                    text = (" " if i and not j else "") + (getattr(w, "text", "") or "")
                    out.append((text, w.fontName, w.fontSize, getattr(w, "textColor", None)))
        runs = []
        for t, f, s, c in out:
            if runs and runs[-1][1:] == (f, s, c):
                runs[-1] = (runs[-1][0] + t, f, s, c)
            elif t:
                runs.append((t, f, s, c))
        return [(re.sub(r"\s+", " ", t), f, s, c) for t, f, s, c in runs]

    # ---- shapes ------------------------------------------------------------
    def rect(self, x, y, width, height, stroke=1, fill=0):
        self._box(MSO_SHAPE.RECTANGLE, x, y, width, height, stroke, fill)

    def roundRect(self, x, y, width, height, radius, stroke=1, fill=0):
        s = self._box(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, width, height, stroke, fill)
        s.adjustments[0] = radius / min(width, height)

    def _box(self, kind, x, y, w, h, stroke, fill):
        left, top = self._xy(x, y + h)
        s = self.slide.shapes.add_shape(kind, emu(left), emu(top), emu(w), emu(h))
        self._fill(s, fill); self._outline(s, stroke)
        return s

    def line(self, x1, y1, x2, y2):
        (a, b), (c, d) = self._xy(x1, y1), self._xy(x2, y2)
        s = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(a), emu(b), emu(c), emu(d))
        self._outline(s, True)

    @staticmethod
    def _points(path):
        return [tuple(map(float, m)) for m in re.findall(r"([-\d.]+) ([-\d.]+) [ml]\b", " ".join(path._code))]

    def drawPath(self, aPath, stroke=1, fill=0, fillMode=None):
        pts = [self._xy(*p) for p in self._points(aPath)]
        if len(pts) < 2:
            return
        fb = self.slide.shapes.build_freeform(emu(pts[0][0]), emu(pts[0][1]), scale=1.0)
        fb.add_line_segments([(emu(a), emu(b)) for a, b in pts[1:]], close=True)
        s = fb.convert_to_shape()
        self._fill(s, fill); self._outline(s, stroke)

    def clipPath(self, aPath, stroke=1, fill=0, fillMode=None):
        super().clipPath(aPath, stroke=0, fill=0, fillMode=fillMode)
        m = re.search(r"([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) re", " ".join(aPath._code))
        if m:
            x, y, w, h = map(float, m.groups())
            left, top = self._xy(x, y + h)
            self._st["clip"] = (left, top, w, h)

    def drawImage(self, image, x, y, width=None, height=None, mask=None, **kw):
        path = getattr(image, "fileName", image)
        left, top = self._xy(x, y + height)
        pic = self.slide.shapes.add_picture(str(path), emu(left), emu(top), emu(width), emu(height))
        clip = self._st["clip"]
        if clip:    # crop to the clip rectangle, as in the PDF (cover-cropped photographs)
            cl, ct, cw, ch = clip
            pic.crop_left, pic.crop_top = (cl - left) / width, (ct - top) / height
            pic.crop_right, pic.crop_bottom = (left + width - cl - cw) / width, (top + height - ct - ch) / height
            pic.left, pic.top, pic.width, pic.height = emu(cl), emu(ct), emu(cw), emu(ch)

    # ---- pages -------------------------------------------------------------
    def setTitle(self, title):
        super().setTitle(title); self.prs.core_properties.title = title

    def showPage(self):
        super().showPage(); self._new_slide()

    def save(self):
        slides = self.prs.slides
        if len(slides) and not len(slides[-1].shapes):     # the empty slide opened by the last showPage
            sid = slides._sldIdLst[-1]
            self.prs.part.drop_rel(sid.rId); slides._sldIdLst.remove(sid)
        for slide in slides:        # no shadows: an empty effect list overrides the theme's shape effects
            for shape in slide.shapes:
                shape._element.spPr.get_or_add_effectLst()
        self.prs.save(self._out)


_draw_on = Paragraph.drawOn


def _paragraph_draw_on(self, canvas, x, y, _sW=0):
    if isinstance(canvas, PptxCanvas):
        canvas.paragraph(self, x, y)
    else:
        _draw_on(self, canvas, x, y, _sW)


Paragraph.drawOn = _paragraph_draw_on
