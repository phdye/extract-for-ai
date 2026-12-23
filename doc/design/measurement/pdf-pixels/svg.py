"""Open question 12: which producer writes a PDF drawing as SVG.

    python svg.py FIXTURE WORK [PDFTOCAIRO|-]

Two candidates, each run twice on page 2 of the fixture (the vector
diagram): poppler's `pdftocairo -svg`, and a small writer over pypdfium2's
path segments and text rectangles.  Each SVG is checked for being
well-formed XML, for carrying the five labels as <text>, for carrying the
drawing's paths, and for coming back byte-identical.
"""
import ctypes
import hashlib
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import pypdfium2 as pdfium
import pypdfium2.raw as raw

FIXTURE, WORK = sys.argv[1], sys.argv[2]
PDFTOCAIRO = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
LABELS = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
PAGE = 2
NS = "{http://www.w3.org/2000/svg}"


def fmt(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def colour(obj, getter):
    r, g, b, a = (ctypes.c_uint() for _ in range(4))
    if not getter(obj, r, g, b, a):
        return "none"
    return "#%02x%02x%02x" % (r.value, g.value, b.value)


def path_d(obj, height):
    """The path's segments in page space, y flipped for SVG."""
    m = raw.FS_MATRIX()
    raw.FPDFPageObj_GetMatrix(obj, m)
    out = []
    count = raw.FPDFPath_CountSegments(obj)
    pending = []
    for i in range(count):
        seg = raw.FPDFPath_GetPathSegment(obj, i)
        x, y = ctypes.c_float(), ctypes.c_float()
        raw.FPDFPathSegment_GetPoint(seg, x, y)
        px = m.a * x.value + m.c * y.value + m.e
        py = height - (m.b * x.value + m.d * y.value + m.f)
        kind = raw.FPDFPathSegment_GetType(seg)
        if kind == raw.FPDF_SEGMENT_MOVETO:
            out.append("M%s %s" % (fmt(px), fmt(py)))
        elif kind == raw.FPDF_SEGMENT_LINETO:
            out.append("L%s %s" % (fmt(px), fmt(py)))
        elif kind == raw.FPDF_SEGMENT_BEZIERTO:
            pending.append("%s %s" % (fmt(px), fmt(py)))
            if len(pending) == 3:
                out.append("C" + " ".join(pending))
                pending = []
        if raw.FPDFPathSegment_GetClose(seg):
            out.append("Z")
    return " ".join(out)


def own_writer(path):
    doc = pdfium.PdfDocument(FIXTURE)
    page = doc[PAGE - 1]
    width, height = page.get_size()
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" '
             'width="%s" height="%s">' % (fmt(width), fmt(height), fmt(width), fmt(height))]
    for obj in page.get_objects():
        if obj.type != raw.FPDF_PAGEOBJ_PATH:
            continue
        handle = obj.raw
        fill, stroke = ctypes.c_int(), ctypes.c_int()
        raw.FPDFPath_GetDrawMode(handle, fill, stroke)
        width_ = ctypes.c_float()
        raw.FPDFPageObj_GetStrokeWidth(handle, width_)
        parts.append('<path d="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (
            path_d(handle, height),
            colour(handle, raw.FPDFPageObj_GetFillColor) if fill.value else "none",
            colour(handle, raw.FPDFPageObj_GetStrokeColor) if stroke.value else "none",
            fmt(width_.value)))
    text = page.get_textpage()
    for i in range(text.count_rects()):
        left, bottom, right, top = text.get_rect(i)
        run = text.get_text_bounded(left, bottom, right, top).strip()
        if not run:
            continue
        # The first character's own origin and size, not the rectangle's:
        # a rectangle is as tall as its tallest glyph.
        index = text.get_index(left + 0.5, (top + bottom) / 2.0, 2, 2)
        x, y, size = left, bottom, top - bottom
        if index >= 0:
            ox, oy = ctypes.c_double(), ctypes.c_double()
            if raw.FPDFText_GetCharOrigin(text.raw, index, ox, oy):
                x, y = ox.value, oy.value
            size = raw.FPDFText_GetFontSize(text.raw, index) or size
        parts.append('<text x="%s" y="%s" font-size="%s" font-family="sans-serif">%s</text>'
                     % (fmt(x), fmt(height - y), fmt(size),
                        run.replace("&", "&amp;").replace("<", "&lt;")))
    parts.append("</svg>")
    doc.close()
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(parts) + "\n")


def cairo(path):
    stem = path[:-4]
    subprocess.run([PDFTOCAIRO, "-svg", "-f", str(PAGE), "-l", str(PAGE),
                    FIXTURE, stem + ".svg"], check=True, capture_output=True)


def judge(name, make):
    digests, info = [], None
    for attempt in (1, 2):
        path = os.path.join(WORK, "%s-%d.svg" % (name, attempt))
        try:
            make(path)
        except Exception as error:
            print("verdict q12_%s=fails" % name)
            print("  context: %s" % error)
            return
        data = open(path, "rb").read()
        digests.append(hashlib.sha256(data).hexdigest())
        if info is None:
            try:
                root = ET.fromstring(data)
            except ET.ParseError as error:
                print("verdict q12_%s=malformed" % name)
                print("  context: %s" % error)
                return
            texts = " ".join("".join(t.itertext()) for t in root.iter(NS + "text"))
            found = [l for l in LABELS if l in texts]
            paths = len(list(root.iter(NS + "path")))
            uses = len(list(root.iter(NS + "use")))
            info = (found, paths, uses, len(data))
    found, paths, uses, size = info
    print("verdict q12_%s=well-formed, labels as text %s, paths %s, %s" % (
        name, "all" if len(found) == 5 else "none" if not found else "some",
        "present" if paths else "absent",
        "deterministic" if digests[0] == digests[1] else "varies"))
    print("  context: %d bytes, %d <path>, %d <use>, labels found %s"
          % (size, paths, uses, found))


print("\n== Q12 which producer writes the drawing as SVG (page %d)" % PAGE)
judge("pypdfium2_writer", own_writer)
if PDFTOCAIRO:
    judge("pdftocairo", cairo)
else:
    print("verdict q12_pdftocairo=absent")
