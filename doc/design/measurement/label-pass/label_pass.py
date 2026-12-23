"""Measure how a diagram's labels are best recovered once the page reader
has skipped them, on a slide and on a scanned page alike, for question 16
of doc/proposal/reading-pixels-and-describing-them.md.

The tile pass was measured on a 1280 by 720 slide (`ocr-reading.md`,
question 11) and cut as a fixed grid of four by three.  Over a scanned
drawing rendered at 300 dpi, `test/fixture/pdf/drawn-scan.pdf`, that grid
found one of five labels.  Two families are run over every material: the
tile pass cut several ways, and one read of the whole region with its long
straight lines erased first -- a run of ink at least SPAN pixels long,
horizontal or vertical, painted to the background, which is what a box, an
arrow or a rule is and a word is not.  Verdicts are words; the numbers
beside them are context.

    python label_pass.py --tesseract EXE --fonts DIR --fixtures DIR --work DIR
"""
import argparse
import os
import subprocess
import tempfile

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, \
    ImageOps, ImageStat

VERSION = "1.1"
LABELS = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
W, H = 1280, 720
THEMES = {"light": ((255, 255, 255), (32, 32, 32)),
          "dark": ((30, 30, 30), (212, 212, 212))}
OCR_DPI = 300
# Tiles: cut as a grid, or as tiles of a size in pixels of the image read,
# at an enlargement, with an overlap.
TILED = [
    ("tiles_grid4x3_x2_o25", dict(grid=(4, 3), size=None, scale=2,
                                  overlap=0.25)),
    ("tiles_grid8x6_x2_o25", dict(grid=(8, 6), size=None, scale=2,
                                  overlap=0.25)),
    ("tiles_320x240_x2_o25", dict(grid=None, size=(320, 240), scale=2,
                                  overlap=0.25)),
    ("tiles_320x240_x2_o50", dict(grid=None, size=(320, 240), scale=2,
                                  overlap=0.5)),
]
# Erased: the span in pixels a run must reach to count as a line, the
# enlargement of the read, and the page segmentation mode.
ERASED = [("erased_span%d_x%d_psm%s" % (span, scale, psm),
           dict(span=span, scale=scale, psm=psm))
          for span in (40, 60) for scale in (1, 2) for psm in ("11", "6")]

args = None


def slide(theme):
    bg, fg = THEMES[theme]
    image = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(image)
    big = ImageFont.truetype(os.path.join(args.fonts, "segoeui.ttf"), 36)
    small = ImageFont.truetype(os.path.join(args.fonts, "segoeui.ttf"), 18)
    d.text((60, 40), "Nightly shipping: diagram", font=big, fill=fg)
    for n, label in enumerate(LABELS):
        x = 60 + n * 240
        d.rectangle((x, 300, x + 170, 420), outline=fg, width=4)
        d.text((x + 30, 348), label, font=small, fill=fg)
        if n < 4:
            d.line((x + 170, 360, x + 240, 360), fill=fg, width=4)
            d.polygon([(x + 240, 360), (x + 226, 352), (x + 226, 368)],
                      fill=fg)
    d.line((145, 420, 145, 560, 1105, 560, 1105, 420), fill=fg, width=4)
    d.ellipse((560, 520, 700, 600), outline=fg, width=4)
    return image


def rendered_page(path, dpi=OCR_DPI):
    page = pdfium.PdfDocument(path)[0]
    return page.render(scale=dpi / 72.0).to_pil().convert("RGB")


def is_dark(image):
    return ImageStat.Stat(image.convert("L")).mean[0] < 110


def grey_of(image, invert):
    grey = image.convert("L")
    return ImageOps.invert(grey) if invert else grey


def enlarge(grey, scale):
    if scale == 1:
        return grey
    return grey.resize((grey.width * scale, grey.height * scale),
                       Image.LANCZOS)


def erase_lines(grey, span, dark=100):
    """Dark ink on a light ground with its long straight runs painted out.

    Shrinking the ink mask by SPAN along one axis with a box filter turns a
    run that fills the span into a pixel still near full and a word into
    one washed out by its gaps; the pixels that stay full, widened by two
    pixels each way, are the lines.
    """
    width, height = grey.size
    ink = grey.point(lambda v: 255 if v < dark else 0)
    masks = []
    for shape in ((max(1, width // span), height),
                  (width, max(1, height // span))):
        small = ink.resize(shape, Image.BOX)
        keep = small.point(lambda v: 255 if v > 200 else 0)
        masks.append(keep.resize((width, height), Image.NEAREST)
                     .filter(ImageFilter.MaxFilter(5)))
    return ImageChops.lighter(grey, ImageChops.lighter(*masks))


def tesseract(image, psm):
    with tempfile.TemporaryDirectory(prefix="label-pass-") as scratch:
        path = os.path.join(scratch, "in.png")
        image.save(path)
        result = subprocess.run(
            [args.tesseract, path, "stdout", "--psm", psm,
             "-c", "tessedit_create_tsv=1"], capture_output=True,
            env=dict(os.environ, OMP_THREAD_LIMIT="1"), timeout=300)
    words = []
    for row in result.stdout.decode("utf-8", "replace").splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) >= 12 and cells[0] == "5" and cells[11].strip():
            words.append(cells[11])
    return words


def tiles(width, height, grid, size, overlap):
    if grid:
        across, down = grid
    else:
        across = max(1, int(round(width / float(size[0]))))
        down = max(1, int(round(height / float(size[1]))))
    w, h = width / float(across), height / float(down)
    boxes = []
    for row in range(down):
        for column in range(across):
            left = max(0, int((column - overlap) * w))
            top = max(0, int((row - overlap) * h))
            right = min(width, int(round((column + 1 + overlap) * w)))
            bottom = min(height, int(round((row + 1 + overlap) * h)))
            if column == across - 1:
                right = width
            if row == down - 1:
                bottom = height
            boxes.append((left, top, max(right, left + 1),
                          max(bottom, top + 1)))
    return boxes


def labels_in(words):
    return {label for label in LABELS
            for word in words if label.lower() in word.lower()}


def tiled(image, spec):
    grey = grey_of(image, is_dark(image))
    got = set()
    boxes = tiles(grey.width, grey.height, spec["grid"], spec["size"],
                  spec["overlap"])
    for box in boxes:
        got |= labels_in(tesseract(enlarge(grey.crop(box), spec["scale"]),
                                   "11"))
    return got, len(boxes)


def erased(image, spec):
    grey = erase_lines(grey_of(image, is_dark(image)), spec["span"])
    return labels_in(tesseract(enlarge(grey, spec["scale"]),
                               spec["psm"])), 1


def main():
    global args
    parser = argparse.ArgumentParser()
    for name in ("tesseract", "fonts", "fixtures", "work"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    os.makedirs(args.work, exist_ok=True)
    scan = os.path.join(args.fixtures, "drawn-scan.pdf")
    materials = [("slide-light", slide("light")),
                 ("slide-dark", slide("dark")),
                 ("scan-300dpi", rendered_page(scan)),
                 # The fixture's image is 150 dpi: this render is the
                 # scan pixel for pixel, as a tool reading the embedded
                 # image itself would see it.
                 ("scan-150dpi", rendered_page(scan, 150))]
    for name, image in materials:
        image.save(os.path.join(args.work, name + ".png"))
    print("material  %s" % "  ".join("%s %dx%d" % (n, i.width, i.height)
                                      for n, i in materials))
    print()
    print("== Q16 labels found of %d, by candidate and material; reads"
          % len(LABELS))
    survivors = []
    for family, candidates in (("tiles", TILED), ("erased", ERASED)):
        run = tiled if family == "tiles" else erased
        for name, spec in candidates:
            line, every = [], True
            for material, image in materials:
                got, reads = run(image, spec)
                word = ("all" if len(got) == len(LABELS)
                        else "none" if not got else "some")
                every = every and word == "all"
                line.append("%s %d/%d (%d)" % (material, len(got),
                                               len(LABELS), reads))
                print("verdict  q16_%s_%s=%s" % (name, material, word))
            print("  %-24s %s" % (name, "  ".join(line)))
            if every:
                survivors.append(name)
    print("verdict  q16_all_materials=%s"
          % (",".join(survivors) if survivors else "none"))


if __name__ == "__main__":
    main()
