"""Write the four-page PDF the pdf-pixels measurement reads.

    page 1  text only
    page 2  a vector diagram: five boxes, arrows, a label in each box
    page 3  a scanned page: one image of text, no text operators
    page 4  a photo-like image with a caption in real text

Hand-written so that nothing but Pillow is needed and the bytes are fixed.
"""
import io
import random
import sys

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = sys.argv[2]
OUT = sys.argv[1]


def jpeg(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def scanned():
    page = Image.new("L", (1275, 1650), 250)
    d = ImageDraw.Draw(page)
    font = ImageFont.truetype(FONT_DIR + "/times.ttf", 34)
    lines = ["Parcel scanning procedure, revision 4.",
             "Scans are taken at the dock before each wave.",
             "Unlabeled parcels are flagged with code H and",
             "relabeled when a fresh manifest is printed.",
             "Exceptions go to the review queue within 36 hours."]
    for n, line in enumerate(lines):
        d.text((150, 200 + n * 70), line, font=font, fill=20)
    return page.rotate(0.6, fillcolor=250)


def photo():
    rng = random.Random(4)
    return Image.frombytes("RGB", (600, 400), rng.randbytes(600 * 400 * 3))


def text_page():
    lines = ["Shipping run overview", "The nightly run posts shipments by 05:30.",
             "Rejected records are queued for review.",
             "Totals reconcile against the ledger."]
    ops = ["BT /F1 14 Tf 72 720 Td"]
    for n, line in enumerate(lines):
        ops.append("(%s) Tj 0 -22 Td" % line)
    ops.append("ET")
    return "\n".join(ops)


def diagram_page():
    ops = ["BT /F1 18 Tf 72 740 Td (Process flow) Tj ET", "2 w"]
    labels = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
    for n, label in enumerate(labels):
        x = 60 + n * 100
        ops.append("%d 500 80 50 re S" % x)
        ops.append("BT /F1 10 Tf %d 522 Td (%s) Tj ET" % (x + 8, label))
        if n < 4:
            ops.append("%d 525 m %d 525 l S" % (x + 80, x + 100))
            ops.append("%d 525 m %d 529 l %d 521 l h f" % (x + 100, x + 94, x + 94))
    ops.append("100 500 m 100 440 l 500 440 l 500 500 l S")
    ops.append("300 440 m 330 440 350 420 350 400 c 350 380 330 360 300 360 c S")
    return "\n".join(ops)


def scan_page():
    return "q 612 0 0 792 0 0 cm /Im1 Do Q"


def photo_page():
    return ("q 360 0 0 240 126 420 cm /Im2 Do Q\n"
            "BT /F1 11 Tf 126 400 Td (Figure 1: Loading dock, north side) Tj ET")


def build():
    objects = []

    def add(body):
        objects.append(body)
        return len(objects)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    scan_bytes = jpeg(scanned())
    im1 = add(b"<< /Type /XObject /Subtype /Image /Width 1275 /Height 1650 "
              b"/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /DCTDecode "
              b"/Length %d >>\nstream\n" % len(scan_bytes) + scan_bytes + b"\nendstream")
    photo_bytes = jpeg(photo())
    im2 = add(b"<< /Type /XObject /Subtype /Image /Width 600 /Height 400 "
              b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
              b"/Length %d >>\nstream\n" % len(photo_bytes) + photo_bytes + b"\nendstream")
    pages_id = len(objects) + 1 + 8  # placeholder, fixed below
    kids = []
    contents = [text_page(), diagram_page(), scan_page(), photo_page()]
    page_ids = []
    content_ids = []
    for c in contents:
        data = c.encode("latin-1")
        content_ids.append(add(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"))
    pages_id = len(objects) + len(contents) + 1
    for cid in content_ids:
        page_ids.append(add(("<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] "
                             "/Resources << /Font << /F1 %d 0 R >> /XObject << /Im1 %d 0 R /Im2 %d 0 R >> >> "
                             "/Contents %d 0 R >>" % (pages_id, font, im1, im2, cid)).encode()))
    assert add(("<< /Type /Pages /Kids [%s] /Count %d >>" % (
        " ".join("%d 0 R" % p for p in page_ids), len(page_ids))).encode()) == pages_id
    catalog = add(("<< /Type /Catalog /Pages %d 0 R >>" % pages_id).encode())
    out = io.BytesIO()
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % n + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
              % (len(objects) + 1, catalog, xref))
    with open(OUT, "wb") as handle:
        handle.write(out.getvalue())


build()
