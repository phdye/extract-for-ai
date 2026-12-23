"""Open question 4: which measure of "read" separates a slide whose content
is text from one whose content is mostly not.

Slides are synthesized from a fixed seed.  A measure *separates* when every
text slide scores at least 1.5 times the highest non-text slide.
"""
import argparse
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

W, H = 1280, 720
THEMES = {"light": ((255, 255, 255), (32, 32, 32)),
          "dark": ((30, 30, 30), (212, 212, 212))}
BODY = [
    "Scope: the shipping wave runs nightly and posts by 06:00.",
    "Inputs arrive as fixed-width files from three upstream systems.",
    "Each record is validated against the route table before posting.",
    "Rejected records are written to an exception queue for review.",
    "Totals are reconciled against the ledger at the end of the run.",
    "A failed reconciliation holds the batch and pages the on-call.",
    "Reruns are idempotent; posted records are never posted twice.",
    "The exception queue is cleared by analysts within two days.",
    "Monthly reports summarize volumes, rejects and reruns.",
    "Changes to the route table follow the release calendar.",
]
args = None


def font(name, size):
    return ImageFont.truetype(os.path.join(args.fonts, name), size)


def slide(kind, theme):
    bg, fg = THEMES[theme]
    image = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(image)
    d.text((60, 40), "Nightly shipping: %s" % kind.split("-")[0], font=font("segoeui.ttf", 36), fill=fg)
    body = font("segoeui.ttf", 20)
    rng = random.Random(kind + theme)
    if kind == "text-dense":
        for n, line in enumerate(BODY):
            d.text((60, 130 + n * 52), line, font=body, fill=fg)
    elif kind == "text-sparse":
        for n, line in enumerate(BODY[:3]):
            d.text((60, 160 + n * 60), line, font=body, fill=fg)
    elif kind == "diagram":
        labels = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
        for n, label in enumerate(labels):
            x = 60 + n * 240
            d.rectangle((x, 300, x + 170, 420), outline=fg, width=4)
            d.text((x + 30, 348), label, font=font("segoeui.ttf", 18), fill=fg)
            if n < 4:
                d.line((x + 170, 360, x + 240, 360), fill=fg, width=4)
                d.polygon([(x + 240, 360), (x + 226, 352), (x + 226, 368)], fill=fg)
        d.line((145, 420, 145, 560, 1105, 560, 1105, 420), fill=fg, width=4)
        d.ellipse((560, 520, 700, 600), outline=fg, width=4)
    elif kind == "chart":
        d.line((120, 640, 1200, 640), fill=fg, width=3)
        d.line((120, 140, 120, 640), fill=fg, width=3)
        for n in range(12):
            h = rng.randint(80, 460)
            d.rectangle((150 + n * 88, 640 - h, 200 + n * 88, 640), fill=fg)
        for n, v in enumerate((0, 50, 100)):
            d.text((70, 630 - n * 230), str(v), font=font("segoeui.ttf", 16), fill=fg)
    elif kind == "picture":
        noise = Image.frombytes("RGB", (1100, 480), rng.randbytes(1100 * 480 * 3))
        image.paste(noise, (90, 150))
    elif kind == "title-only":
        pass
    return image


def ink_mask(image, bg):
    grey = image.convert("L")
    ref = sum(bg) / 3.0
    return grey.point(lambda v: 255 if abs(v - ref) > 60 else 0)


def words(image, model, psm="6", floor=60, texts=False):
    grey = image.convert("L")
    if ImageStat.Stat(grey).mean[0] < 110:
        grey = ImageOps.invert(grey)
    grey = grey.resize((grey.width * 2, grey.height * 2), Image.LANCZOS)
    with tempfile.TemporaryDirectory() as scratch:
        path = os.path.join(scratch, "s.png")
        grey.save(path)
        out = subprocess.run(
            [args.tesseract, path, "stdout", "--psm", psm, "--oem", "1",
             "--tessdata-dir", os.path.join(args.tessdata, model), "-l", "eng",
             "-c", "tessedit_create_tsv=1"], capture_output=True, env=dict(os.environ, OMP_THREAD_LIMIT="1"),
            check=True).stdout.decode("utf-8", "replace")
    boxes = []
    for row in out.splitlines()[1:]:
        c = row.split("\t")
        if len(c) >= 12 and c[0] == "5" and c[11].strip() and float(c[10]) >= floor:
            l, t, w, h = (int(v) // 2 for v in c[6:10])
            boxes.append(c[11].strip() if texts else (l, t, l + w, t + h))
    return boxes


LABELS = ["Ingest", "Validate", "Post", "Reconcile", "Report"]


def labels():
    """Open question 11: does a sparse-text pass recover a diagram's labels
    that the block pass misses."""
    print("\n== Q11 a diagram's labels: block pass (psm 6), sparse pass (psm 11), sparse over tiles")
    for model in ("fast", "best"):
        for psm in ("6", "11"):
            found = set()
            for theme in THEMES:
                got = words(slide("diagram", theme), model, psm, floor=0, texts=True)
                found.update(l for l in LABELS if l in got)
            report("%s_psm%s" % (model, psm), found)
        found = set()
        for theme in THEMES:
            image = slide("diagram", theme)
            for tile in tiles(image):
                got = words(tile, model, "11", floor=0, texts=True)
                found.update(l for l in LABELS if l in got)
        report("%s_tiles" % model, found)


def tiles(image, across=4, down=3, overlap=0.25):
    """Overlapping tiles, each small enough that a line drawing no longer
    dominates what the page reader thinks the layout is."""
    tw, th = image.width / float(across), image.height / float(down)
    for row in range(down):
        for col in range(across):
            left = max(0, int((col - overlap) * tw))
            top = max(0, int((row - overlap) * th))
            right = min(image.width, int((col + 1 + overlap) * tw))
            bottom = min(image.height, int((row + 1 + overlap) * th))
            yield image.crop((left, top, right, bottom))


def report(name, found):
    share = len(found) / float(len(LABELS))
    print("verdict q11_%s=%s" % (name, "all" if share == 1 else
                                 "none" if share == 0 else "some"))
    print("  context: %s" % sorted(found))


def measures(image, theme, boxes):
    covered = Image.new("L", image.size, 0)
    d = ImageDraw.Draw(covered)
    for b in boxes:
        d.rectangle(b, fill=255)
    ink = ink_mask(image, THEMES[theme][0])
    total_ink = sum(1 for v in ink.getdata() if v)
    both = sum(1 for a, b in zip(ink.getdata(), covered.getdata()) if a and b)
    area = sum(1 for v in covered.getdata() if v)
    return {"ink": both / max(1, total_ink), "region": area / float(W * H),
            "words": len(boxes)}


def main():
    global args
    p = argparse.ArgumentParser()
    for name in ("tesseract", "tessdata", "fonts", "work"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    text_kinds = ["text-dense", "text-sparse", "title-only"]
    other_kinds = ["diagram", "chart", "picture"]
    print("\n== Q4 what 'read' means: share covered by words at conf >= 60")
    for model in ("fast", "best"):
        scores = {}
        for kind in text_kinds + other_kinds:
            for theme in THEMES:
                image = slide(kind, theme)
                scores[(kind, theme)] = measures(image, theme, words(image, model))
        if not any(s["words"] for s in scores.values()):
            raise SystemExit("coverage: tesseract returned no words at all; "
                             "the reader is broken, not the slides")
        for kind, theme in sorted(scores):
            s = scores[(kind, theme)]
            print("  context: %s %-12s %-5s ink %.2f region %.3f words %d"
                  % (model, kind, theme, s["ink"], s["region"], s["words"]))
        for measure in ("ink", "region"):
            low_text = min(scores[(k, t)][measure] for k in text_kinds for t in THEMES)
            high_other = max(scores[(k, t)][measure] for k in other_kinds for t in THEMES)
            separates = low_text >= 1.5 * high_other and low_text > 0
            print("verdict q4_%s_%s=%s" % (measure, model,
                                          "separates" if separates else "overlaps"))
            print("  context: lowest text slide %.3f, highest other slide %.3f"
                  % (low_text, high_other))
    labels()


if __name__ == "__main__":
    main()
