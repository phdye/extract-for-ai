"""What a PDF page draws, as opposed to what it writes.

A drawing stored as vector commands -- lines, boxes, curves -- is neither
text nor an embedded image, so a text layer and an image list both pass it
by.  This module finds it, renders the page it is on, crops it, and writes
it as SVG with its labels as text, through pypdfium2.

Two halves, as in `reading.py`.  The pure half -- clustering boxes,
converting coordinates, finding a caption -- takes values and returns them,
and `test/test_drawing.py` holds it to its contract.  The half that opens
pages needs pypdfium2, which publishes no wheel for the interpreter the
suite runs on, and is certified through `pdf-extract`.

The choices were measured, in `doc/design/measurement/pdf-pixels.md`:
pypdfium2 renders and finds drawings with their bounds and the text inside
them; `pdftocairo -svg` writes every label as glyph outlines, which is why
the SVG writer is this module's own.
"""

import ctypes
import re

# Two paths this close, in points, belong to one drawing: a box and the
# arrow leaving it are separate objects that touch.
CLUSTER_GAP = 6.0
# A filled, unstroked path covering this much of the page is a background,
# not a drawing.  Word and PowerPoint both paint one.
BACKGROUND_SHARE = 0.9
# A cluster smaller than this, in points on either side, is a rule or a
# bullet, not a figure.
MIN_FIGURE = 12.0
# Rendering allocates width x height x 3 bytes.  A crafted MediaBox can
# claim any size, so a page past this many pixels is not rendered and the
# loss is a gap row.
MAX_PIXELS = 60 * 1000 * 1000
DEFAULT_DPI = 150
OCR_DPI = 300
MAX_DPI = 600

CAPTION = re.compile(r"^\s*(figure|fig\.|table|diagram|chart|exhibit|"
                     r"illustration)\s*[\dIVXivx]", re.IGNORECASE)
CAPTION_REACH = 72.0     # points: an inch above or below the figure


class Ceiling(Exception):
    """A page whose rendering would pass the pixel ceiling."""


# --------------------------------------------------------------------------
# The pure half
# --------------------------------------------------------------------------

def overlaps(a, b, gap=0.0):
    """Whether two boxes (left, bottom, right, top) come within `gap`."""
    return (a[0] - gap <= b[2] and b[0] - gap <= a[2]
            and a[1] - gap <= b[3] and b[1] - gap <= a[3])


def merge(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]),
            max(a[2], b[2]), max(a[3], b[3]))


def clusters(boxes, gap=CLUSTER_GAP, minimum=MIN_FIGURE):
    """Boxes that touch, within `gap`, merged until none do; those smaller
    than `minimum` on both sides dropped.  Ordered top of page first, then
    left to right, in PDF coordinates where y grows upward."""
    merged = [tuple(float(v) for v in b) for b in boxes]
    changed = True
    while changed:
        changed = False
        out = []
        while merged:
            box = merged.pop()
            joined = True
            while joined:
                joined = False
                for index in range(len(merged) - 1, -1, -1):
                    if overlaps(box, merged[index], gap):
                        box = merge(box, merged.pop(index))
                        joined = changed = True
            out.append(box)
        merged = out
    kept = [b for b in merged
            if (b[2] - b[0]) >= minimum or (b[3] - b[1]) >= minimum]
    kept.sort(key=lambda b: (-b[3], b[0]))
    return kept


def is_background(box, fill, stroke, width, height,
                  share=BACKGROUND_SHARE):
    if stroke or not fill or width <= 0 or height <= 0:
        return False
    left, bottom, right, top = box
    covered = max(0.0, min(right, width) - max(left, 0.0)) * \
        max(0.0, min(top, height) - max(bottom, 0.0))
    return covered >= share * width * height


def to_pixels(box, page_height, dpi, page_width=None):
    """A PDF box (left, bottom, right, top, points, y up) as a pixel box
    (left, top, right, bottom, y down) in a rendering at `dpi`."""
    scale = dpi / 72.0
    left, bottom, right, top = box
    pixels = [int(left * scale), int((page_height - top) * scale),
              int(round(right * scale)), int(round((page_height - bottom)
                                                   * scale))]
    limit_w = int(round(page_width * scale)) if page_width else None
    limit_h = int(round(page_height * scale))
    pixels[0] = max(0, pixels[0])
    pixels[1] = max(0, pixels[1])
    if limit_w is not None:
        pixels[2] = min(limit_w, pixels[2])
    pixels[3] = min(limit_h, pixels[3])
    pixels[2] = max(pixels[2], pixels[0] + 1)
    pixels[3] = max(pixels[3], pixels[1] + 1)
    return tuple(pixels)


def pixel_count(width, height, dpi):
    scale = dpi / 72.0
    return int(round(width * scale)) * int(round(height * scale))


def inside(box, frame):
    """Whether the centre of `box` is within `frame`."""
    x = (box[0] + box[2]) / 2.0
    y = (box[1] + box[3]) / 2.0
    return frame[0] <= x <= frame[2] and frame[1] <= y <= frame[3]


def caption_near(runs, box, reach=CAPTION_REACH):
    """The nearest run within `reach` above or below `box`, horizontally
    overlapping it, whose text reads as a caption; or None."""
    best = None
    for run in runs:
        if not CAPTION.match(run["text"]):
            continue
        r = run["box"]
        if r[2] < box[0] or r[0] > box[2]:
            continue
        if r[3] <= box[1]:
            distance = box[1] - r[3]
        elif r[1] >= box[3]:
            distance = r[1] - box[3]
        else:
            continue
        if distance <= reach and (best is None or distance < best[0]):
            best = (distance, run["text"])
    return best[1] if best else None


def around(runs, box, count=10):
    """Up to `count` runs of text above and below `box`, nearest last and
    first respectively, excluding what lies inside it."""
    above = [r for r in runs if r["box"][1] >= box[3]]
    below = [r for r in runs if r["box"][3] <= box[1]]
    above.sort(key=lambda r: (-r["box"][3], r["box"][0]))
    below.sort(key=lambda r: (-r["box"][3], r["box"][0]))
    return ([r["text"] for r in above[-count:]],
            [r["text"] for r in below[:count]])


def _num(value):
    return ("%.2f" % value).rstrip("0").rstrip(".")


def escape(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def svg_document(box, page_height, paths, texts):
    """An SVG of one figure.

    `box` is the figure in PDF points; `paths` are (d, fill, stroke,
    width) with `d` already in page coordinates with y down; `texts` are
    (x, y, size, text) the same way.  The viewBox clips to the figure.
    """
    left, bottom, right, top = box
    width, height = right - left, top - bottom
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s %s %s %s"'
             ' width="%s" height="%s">' % (
                 _num(left), _num(page_height - top), _num(width),
                 _num(height), _num(width), _num(height))]
    for d, fill, stroke, stroke_width in paths:
        parts.append('<path d="%s" fill="%s" stroke="%s" '
                     'stroke-width="%s"/>' % (d, fill, stroke,
                                              _num(stroke_width)))
    for x, y, size, text in texts:
        parts.append('<text x="%s" y="%s" font-size="%s" '
                     'font-family="sans-serif">%s</text>'
                     % (_num(x), _num(y), _num(size), escape(text)))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------
# The half that opens pages
# --------------------------------------------------------------------------

def open_document(path):
    import pypdfium2 as pdfium
    return pdfium.PdfDocument(path)


def _colour(handle, getter):
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    if not getter(handle, r, g, b, a):
        return "none"
    return "#%02x%02x%02x" % (r.value, g.value, b.value)


class Page(object):
    """One pdfium page, with its drawings and its text read once."""

    def __init__(self, document, index):
        import pypdfium2.raw as raw
        self.raw = raw
        self.page = document[index]
        self.width, self.height = self.page.get_size()
        self._text = None
        self._runs = None
        self.paths = []
        for obj in self.page.get_objects():
            if obj.type != raw.FPDF_PAGEOBJ_PATH:
                continue
            handle = obj.raw
            fill, stroke = ctypes.c_int(), ctypes.c_int()
            raw.FPDFPath_GetDrawMode(handle, fill, stroke)
            box = tuple(obj.get_bounds())
            if is_background(box, fill.value, stroke.value, self.width,
                             self.height):
                continue
            self.paths.append({"handle": handle, "box": box,
                               "fill": bool(fill.value),
                               "stroke": bool(stroke.value)})
        self.figures = clusters(p["box"] for p in self.paths)

    @property
    def textpage(self):
        if self._text is None:
            self._text = self.page.get_textpage()
        return self._text

    def runs(self):
        """The page's text as runs with boxes, in PDF points."""
        if self._runs is not None:
            return self._runs
        found = []
        text = self.textpage
        for index in range(text.count_rects()):
            left, bottom, right, top = text.get_rect(index)
            value = text.get_text_bounded(left, bottom, right, top).strip()
            if value:
                found.append({"text": value,
                              "box": (left, bottom, right, top),
                              "index": index})
        self._runs = found
        return found

    def render(self, dpi=DEFAULT_DPI, max_pixels=MAX_PIXELS):
        if pixel_count(self.width, self.height, dpi) > max_pixels:
            raise Ceiling("%g by %g points at %d dpi is %d pixels, past the "
                          "ceiling of %d" % (
                              self.width, self.height, dpi,
                              pixel_count(self.width, self.height, dpi),
                              max_pixels))
        return self.page.render(scale=dpi / 72.0).to_pil()

    def pixel_box(self, box, dpi):
        return to_pixels(box, self.height, dpi, self.width)

    def _path_d(self, handle):
        raw = self.raw
        matrix = raw.FS_MATRIX()
        raw.FPDFPageObj_GetMatrix(handle, matrix)
        out, pending = [], []
        for i in range(raw.FPDFPath_CountSegments(handle)):
            segment = raw.FPDFPath_GetPathSegment(handle, i)
            x, y = ctypes.c_float(), ctypes.c_float()
            raw.FPDFPathSegment_GetPoint(segment, x, y)
            px = matrix.a * x.value + matrix.c * y.value + matrix.e
            py = self.height - (matrix.b * x.value + matrix.d * y.value
                                + matrix.f)
            kind = raw.FPDFPathSegment_GetType(segment)
            point = "%s %s" % (_num(px), _num(py))
            if kind == raw.FPDF_SEGMENT_MOVETO:
                out.append("M" + point)
            elif kind == raw.FPDF_SEGMENT_LINETO:
                out.append("L" + point)
            elif kind == raw.FPDF_SEGMENT_BEZIERTO:
                pending.append(point)
                if len(pending) == 3:
                    out.append("C" + " ".join(pending))
                    pending = []
            if raw.FPDFPathSegment_GetClose(segment):
                out.append("Z")
        return " ".join(out)

    def svg(self, box):
        """The figure in `box` as SVG: the paths that touch it, and the text
        whose centre lies inside it, each run at its first character's own
        origin and size."""
        raw = self.raw
        paths = []
        for path in self.paths:
            if not overlaps(path["box"], box):
                continue
            handle = path["handle"]
            width = ctypes.c_float()
            raw.FPDFPageObj_GetStrokeWidth(handle, width)
            paths.append((
                self._path_d(handle),
                _colour(handle, raw.FPDFPageObj_GetFillColor)
                if path["fill"] else "none",
                _colour(handle, raw.FPDFPageObj_GetStrokeColor)
                if path["stroke"] else "none",
                width.value))
        texts = []
        text = self.textpage
        for run in self.labels(box):
            left, bottom, right, top = run["box"]
            x, y, size = left, bottom, top - bottom
            index = text.get_index(left + 0.5, (top + bottom) / 2.0, 2, 2)
            if index >= 0:
                ox, oy = ctypes.c_double(), ctypes.c_double()
                if raw.FPDFText_GetCharOrigin(text.raw, index, ox, oy):
                    x, y = ox.value, oy.value
                size = raw.FPDFText_GetFontSize(text.raw, index) or size
            texts.append((x, self.height - y, size, run["text"]))
        return svg_document(box, self.height, paths, texts)

    def labels(self, box):
        """The text runs whose centre lies inside `box`."""
        return [run for run in self.runs() if inside(run["box"], box)]
