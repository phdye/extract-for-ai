#!/usr/bin/env python3
"""Build the PDF fixtures for the pictures pdf-extract carries.

Usage: make.py [--serif TTF] <out-dir>

Written byte by byte, so that nothing but Pillow is needed and nothing of
the library under test goes into the fixture.  Pillow draws the one
scanned page.  The files are committed, because the font that drew the
scan is not on every host; `EXPECTED` below is what each holds, and the
suite reads it from expected.json rather than repeating the numbers.

  pixels.pdf
    page 1  text only
    page 2  a vector diagram: five labelled boxes joined by arrows, a loop
            back with a curve, a caption under it, and a white page-sized
            background of the kind Word paints
    page 3  a scanned page: one grey image of typeset text, no text layer
    page 4  a photograph-like image with a caption in real text
  drawn-scan.pdf
    page 1  a scanned drawing with no text layer: a heading over five
            labelled boxes joined by arrows.  Most of its ink is lines, so
            an OCR read of it covers little, and its labels are small and
            scattered, which the page reader skips and the label pass finds
  degraded.pdf
    page 1  the scanned text of pixels.pdf page 3, degraded: downsampled,
            blurred and washed out, so that Tesseract still reads most
            of its words but with low confidence
  huge.pdf
    page 1  a 200 by 200 inch page with a box on it: past the pixel
            ceiling at any useful resolution

Built with DejaVu Serif; rebuilt in full on 2026-12-21 when the sample
text moved to a parcel-shipping theme, passing `--serif` where the font is
not at the default path.  `--only` rebuilds the named fixtures and leaves
the others as they were.
"""

import argparse
import io
import json
import os
import random
import sys
import zlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

LABELS = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
SCAN_LINES = ["Parcel scanning procedure, revision four.",
              "Labels are checked on the first business day.",
              "Damaged labels are flagged with code D and",
              "reprinted when a clean scan is received.",
              "Exceptions go to the review queue within two days."]
DRAWN_HEADING = "Nightly shipping process"
# How degraded.pdf is degraded: the scan is shrunk by SHRINK and brought
# back, blurred by BLUR pixels, its ink contrast scaled by CONTRAST, and
# Gaussian noise of NOISE grey levels added from a fixed seed.  No noise:
# at 30 grey levels Tesseract did not finish the page in two minutes, at 8
# it read almost nothing, and between the two its confidence swung by
# forty points for a change of one; shrinking and blurring alone take it
# smoothly to about 70, below the floor, with most words still read.
SHRINK, BLUR, CONTRAST, NOISE = 5, 2.0, 0.45, 0
CAPTION = "Figure 1: Nightly shipping flow"
PHOTO_CAPTION = "Figure 2: Loading dock, north side"

EXPECTED = {
    "pixels": {"pages": 4, "text_pages": [1, 2, 4], "drawn_pages": [2],
               "scan_page": 3, "photo_page": 4, "labels": LABELS,
               "caption": CAPTION, "scan_words": ["procedure", "business",
                                                  "queue"],
               "figures": 1},
    "huge": {"pages": 1, "drawn_pages": [1]},
    "drawn-scan": {"pages": 1, "heading": DRAWN_HEADING, "labels": LABELS},
    "degraded": {"pages": 1, "scan_words": ["procedure", "business"]},
}
FIXTURES = ["pixels", "huge", "drawn-scan", "degraded"]


def flate_image(image):
    raw = image.tobytes()
    return zlib.compress(raw, 9)


def scanned(serif):
    page = Image.new("L", (1275, 1650), 250)
    draw = ImageDraw.Draw(page)
    font = ImageFont.truetype(serif, 34)
    for number, line in enumerate(SCAN_LINES):
        draw.text((150, 200 + number * 70), line, font=font, fill=20)
    return page


def drawn_scan(serif):
    """A drawing as a scanner sees it: a heading, five labelled boxes in a
    row joined by arrows, and a loop back under them."""
    page = Image.new("L", (1275, 1650), 250)
    draw = ImageDraw.Draw(page)
    draw.text((100, 180), DRAWN_HEADING,
              font=ImageFont.truetype(serif, 40), fill=20)
    font = ImageFont.truetype(serif, 24)
    top, height, width, gap = 520, 90, 170, 50
    for index, label in enumerate(LABELS):
        left = 70 + index * (width + gap)
        draw.rectangle((left, top, left + width, top + height),
                       outline=20, width=5)
        draw.text((left + 18, top + 30), label, font=font, fill=20)
        if index < len(LABELS) - 1:
            y = top + height // 2
            draw.line((left + width, y, left + width + gap, y), fill=20,
                      width=5)
            draw.polygon([(left + width + gap, y),
                          (left + width + gap - 14, y - 8),
                          (left + width + gap - 14, y + 8)], fill=20)
    first = 70 + width // 2
    last = 70 + (len(LABELS) - 1) * (width + gap) + width // 2
    draw.line((first, top + height, first, top + height + 220, last,
               top + height + 220, last, top + height), fill=20, width=5)
    draw.ellipse(((first + last) // 2 - 120, top + height + 150,
                  (first + last) // 2 + 120, top + height + 290),
                 outline=20, width=5)
    return page


def degraded(serif, shrink=None, blur=None, contrast=None, noise=None):
    shrink = SHRINK if shrink is None else shrink
    blur = BLUR if blur is None else blur
    contrast = CONTRAST if contrast is None else contrast
    noise = NOISE if noise is None else noise
    clean = scanned(serif)
    width, height = clean.size
    page = clean.resize((width // shrink, height // shrink),
                        Image.BILINEAR).resize((width, height),
                                               Image.BILINEAR)
    page = page.filter(ImageFilter.GaussianBlur(blur))
    rng = random.Random(11)
    page.putdata([max(0, min(255, int(round(
        250 - (250 - value) * contrast + rng.gauss(0, noise)))))
        for value in page.getdata()])
    return page


def gray_image(name, image):
    return (name, b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
                  b"/ColorSpace /DeviceGray /BitsPerComponent 8 "
                  b"/Filter /FlateDecode" % image.size, flate_image(image))


def photo():
    """No text anywhere: a sky, a ground, shapes on it."""
    rng = random.Random(4)
    image = Image.new("RGB", (300, 200), (120, 160, 210))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 120, 300, 200), fill=(90, 110, 70))
    for _ in range(12):
        x, y = rng.randint(0, 280), rng.randint(90, 180)
        draw.rectangle((x, y, x + rng.randint(8, 30), y + rng.randint(8, 40)),
                       fill=(rng.randint(40, 200), rng.randint(40, 200),
                             rng.randint(40, 200)))
    return image


def text_ops(lines, x, y, size=14, lead=22):
    ops = ["BT /F1 %d Tf %d %d Td" % (size, x, y)]
    for line in lines:
        ops.append("(%s) Tj 0 -%d Td" % (line, lead))
    ops.append("ET")
    return ops


def diagram_page():
    ops = ["1 1 1 rg 0 0 612 792 re f", "0 0 0 rg 0 0 0 RG"]
    ops += text_ops(["Process flow"], 72, 740, 18)
    ops += text_ops(["The nightly run posts shipments by six."], 72, 700, 11)
    ops.append("2 w")
    for index, label in enumerate(LABELS):
        x = 60 + index * 100
        ops.append("%d 500 80 50 re S" % x)
        ops.append("BT /F1 10 Tf %d 522 Td (%s) Tj ET" % (x + 8, label))
        if index < len(LABELS) - 1:
            ops.append("%d 525 m %d 525 l S" % (x + 80, x + 100))
            ops.append("%d 525 m %d 529 l %d 521 l h f"
                       % (x + 100, x + 94, x + 94))
    ops.append("100 500 m 100 440 l 500 440 l 500 500 l S")
    ops.append("300 440 m 330 440 350 420 350 400 c "
               "350 380 330 360 300 360 c S")
    ops += text_ops([CAPTION], 100, 330, 10)
    ops += text_ops(["Rejected records are queued for review."], 72, 280,
                    11)
    return "\n".join(ops)


def build(pages, width=612, height=792, images=()):
    """pages: (content, [image names]); images: (name, dictionary, data).
    Each page names only its own images: a reader that lists a page's
    resources would otherwise find every image on every page."""
    objects = []

    def add(body):
        objects.append(body)
        return len(objects)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    xobjects = {}
    for name, dictionary, data in images:
        number = add(dictionary + b" /Length %d >>\nstream\n" % len(data)
                     + data + b"\nendstream")
        xobjects[name] = "/%s %d 0 R" % (name, number)
    contents = []
    for content, _ in pages:
        data = content.encode("latin-1")
        contents.append(add(b"<< /Length %d >>\nstream\n" % len(data)
                            + data + b"\nendstream"))
    parent = len(objects) + len(pages) + 1
    kids = []
    for number, (_, names) in zip(contents, pages):
        kids.append(add((
            "<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %g %g] "
            "/Resources << /Font << /F1 %d 0 R >> /XObject << %s >> >> "
            "/Contents %d 0 R >>" % (parent, width, height, font,
                                     " ".join(xobjects[n] for n in names),
                                     number)).encode()))
    assert add(("<< /Type /Pages /Kids [%s] /Count %d >>" % (
        " ".join("%d 0 R" % k for k in kids), len(kids))).encode()) == parent
    catalog = add(("<< /Type /Catalog /Pages %d 0 R >>" % parent).encode())
    out = io.BytesIO()
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        out.write(b"%010d 00000 n \n" % offset)
    out.write(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n"
              b"%%%%EOF\n" % (len(objects) + 1, catalog, xref))
    return out.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="make.py", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output")
    parser.add_argument(
        "--serif",
        default="/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")
    parser.add_argument("--only", action="append", choices=FIXTURES,
                        help="rebuild only this fixture; repeatable")
    options = parser.parse_args(argv)
    chosen = options.only or FIXTURES

    def write(name, data):
        with open(os.path.join(options.output, name + ".pdf"), "wb") as out:
            out.write(data)

    if "pixels" in chosen:
        scan = scanned(options.serif)
        picture = photo()
        images = [
            gray_image("Scan", scan),
            ("Photo", b"<< /Type /XObject /Subtype /Image /Width %d "
                      b"/Height %d /ColorSpace /DeviceRGB "
                      b"/BitsPerComponent 8 /Filter /FlateDecode"
                      % picture.size, flate_image(picture)),
        ]
        pages = [
            ("\n".join(text_ops(["Shipping run overview",
                                 "The nightly run posts shipments by six.",
                                 "Rejected records are queued for review.",
                                 "Totals reconcile against the ledger."],
                                72, 720)), []),
            (diagram_page(), []),
            ("q 612 0 0 792 0 0 cm /Scan Do Q", ["Scan"]),
            ("q 360 0 0 240 126 420 cm /Photo Do Q\n"
             + "\n".join(text_ops([PHOTO_CAPTION], 126, 400, 11)),
             ["Photo"]),
        ]
        write("pixels", build(pages, images=images))
    if "huge" in chosen:
        write("huge", build([("2 w 100 100 5000 5000 re S", [])],
                            14400, 14400))
    for name, draw in (("drawn-scan", drawn_scan), ("degraded", degraded)):
        if name in chosen:
            write(name, build([("q 612 0 0 792 0 0 cm /Scan Do Q",
                                ["Scan"])],
                              images=[gray_image("Scan",
                                                 draw(options.serif))]))

    path = os.path.join(options.output, "expected.json")
    expected = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            expected = json.load(handle)
    for name in chosen:
        expected[name] = EXPECTED[name]
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(expected, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
