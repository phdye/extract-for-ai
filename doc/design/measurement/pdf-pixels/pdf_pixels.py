"""Open questions 6, 7 and 8 of reading-pixels-and-describing-them.md,
measured on the fixture make_fixture.py writes.

    python pdf_pixels.py FIXTURE WORK [PDFTOPPM|-] [TESSERACT]
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time

FIXTURE, WORK = sys.argv[1], sys.argv[2]
PDFTOPPM = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
TESSERACT = sys.argv[4] if len(sys.argv) > 4 else None
DRAWN = [False, True, False, False]        # which fixture pages carry a drawing
LABELS = ["Ingest", "Validate", "Post", "Reconcile", "Report"]
os.makedirs(WORK, exist_ok=True)


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def q6():
    print("\n== Q6 which renderer: all four pages at 150 dpi, twice")
    import pypdfium2 as pdfium
    outcome = {}
    try:
        runs = []
        for attempt in (1, 2):
            start = time.time()
            doc = pdfium.PdfDocument(FIXTURE)
            names = []
            for n in range(len(doc)):
                path = os.path.join(WORK, "pdfium-%d-%d.png" % (attempt, n + 1))
                doc[n].render(scale=150 / 72).to_pil().save(path)
                names.append(digest(path))
            doc.close()
            runs.append((names, time.time() - start))
        same = runs[0][0] == runs[1][0]
        outcome["pypdfium2"] = "renders" if len(runs[0][0]) == 4 else "incomplete"
        print("verdict q6_pypdfium2=%s, %s" % (outcome["pypdfium2"],
              "deterministic" if same else "varies"))
        print("  context: %.2fs per run" % runs[0][1])
    except Exception as error:  # the verdict is the point
        outcome["pypdfium2"] = "fails"
        print("verdict q6_pypdfium2=fails")
        print("  context: %s" % error)
    if not PDFTOPPM:
        print("verdict q6_pdftoppm=absent")
    else:
        runs = []
        for attempt in (1, 2):
            stem = os.path.join(WORK, "poppler-%d" % attempt)
            result = subprocess.run([PDFTOPPM, "-r", "150", "-png", FIXTURE, stem],
                                    capture_output=True)
            files = sorted(f for f in os.listdir(WORK) if f.startswith("poppler-%d" % attempt))
            runs.append([digest(os.path.join(WORK, f)) for f in files])
        print("verdict q6_pdftoppm=%s, %s" % (
            "renders" if len(runs[0]) == 4 else "incomplete",
            "deterministic" if runs[0] == runs[1] else "varies"))


def q7():
    print("\n== Q7 how drawn content is counted, and whether labels come with boxes")
    # pypdf: operators in the content stream
    from pypdf import PdfReader
    from pypdf.generic import ContentStream
    reader = PdfReader(FIXTURE)
    counts = []
    for page in reader.pages:
        ops = ContentStream(page.get_contents(), reader).operations
        counts.append(sum(1 for _, op in ops if op in (b"re", b"l", b"c", b"v", b"y")))
    flags = [c > 0 for c in counts]
    print("verdict q7_pypdf=%s, boxes no" % ("detects" if flags == DRAWN else "misses"))
    print("  context: path operators per page %s" % counts)
    # pdfplumber: objects with boxes, words with boxes
    import pdfplumber
    with pdfplumber.open(FIXTURE) as pdf:
        counts, labelled = [], None
        for n, page in enumerate(pdf.pages):
            objs = page.lines + page.rects + page.curves
            counts.append(len(objs))
            if n == 1 and objs:
                x0 = min(o["x0"] for o in objs); x1 = max(o["x1"] for o in objs)
                top = min(o["top"] for o in objs); bottom = max(o["bottom"] for o in objs)
                inside = page.within_bbox((x0 - 1, top - 1, x1 + 1, bottom + 1)).extract_words()
                labelled = sorted(w["text"] for w in inside)
    flags = [c > 0 for c in counts]
    print("verdict q7_pdfplumber=%s, boxes yes, labels %s" % (
        "detects" if flags == DRAWN else "misses",
        "all" if labelled == sorted(LABELS) else "partial"))
    print("  context: objects per page %s; labels in the drawing's box %s" % (counts, labelled))
    # pypdfium2: page objects of type path, text in a box
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    doc = pdfium.PdfDocument(FIXTURE)
    counts, labelled = [], None
    for n in range(len(doc)):
        page = doc[n]
        paths = [o for o in page.get_objects() if o.type == raw.FPDF_PAGEOBJ_PATH]
        counts.append(len(paths))
        if n == 1 and paths:
            boxes = [o.get_bounds() for o in paths]
            left = min(b[0] for b in boxes); bottom = min(b[1] for b in boxes)
            right = max(b[2] for b in boxes); top = max(b[3] for b in boxes)
            text = page.get_textpage().get_text_bounded(left, bottom, right, top)
            labelled = sorted(t for t in text.split() if t in LABELS)
    doc.close()
    flags = [c > 0 for c in counts]
    print("verdict q7_pypdfium2=%s, boxes yes, labels %s" % (
        "detects" if flags == DRAWN else "misses",
        "all" if labelled == sorted(LABELS) else "partial"))
    print("  context: path objects per page %s; labels in the drawing's box %s" % (counts, labelled))


def q8():
    print("\n== Q8 OCR in pdf-extract: OCRmyPDF on the scanned page, and can the tree tell")
    exe = shutil.which("ocrmypdf") or os.path.join(os.path.dirname(sys.executable), "ocrmypdf.exe")
    out = os.path.join(WORK, "ocrmypdf.pdf")
    if os.path.exists(out):
        os.remove(out)
    result = subprocess.run([exe, "--pages", "3", "--output-type", "pdf",
                             FIXTURE, out], capture_output=True)
    err = result.stderr.decode("utf-8", "replace").strip().splitlines()
    if result.returncode != 0 or not os.path.exists(out):
        print("verdict q8_ocrmypdf=fails")
        print("  context: exit %d: %s" % (result.returncode, " | ".join(err[-3:])))
    else:
        from pypdf import PdfReader
        reader = PdfReader(out)
        text = reader.pages[2].extract_text() or ""
        got = "procedure" in text.lower()
        streams, fonts = [reader.pages[2].get_contents().get_data()], []

        def walk(resources, depth=0):
            if not resources or depth > 4:
                return
            for font in (resources.get("/Font") or {}).values():
                fonts.append(str(font.get_object().get("/BaseFont")))
            for xobj in (resources.get("/XObject") or {}).values():
                xobj = xobj.get_object()
                if xobj.get("/Subtype") == "/Form":
                    streams.append(xobj.get_data())
                    walk(xobj.get("/Resources"), depth + 1)
        walk(reader.pages[2].get("/Resources"))
        invisible = any(b"3 Tr" in data for data in streams)
        glyphless = any("GlyphLess" in f for f in fonts)
        print("verdict q8_ocrmypdf=%s, ocr text %s" % (
            "reads" if got else "no text",
            "marked" if invisible or glyphless else "unmarked"))
        print("  context: render mode 3 %s, fonts %s; stderr: %s" % (
            invisible, sorted(set(fonts)), " | ".join(err[-2:])))
        print("  context: source digest changes: %s" % (digest(out) != digest(FIXTURE)))
    if not TESSERACT:
        print("verdict q8_builtin=untested")
        return
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(FIXTURE)
    png = os.path.join(WORK, "scan-300.png")
    doc[2].render(scale=300 / 72).to_pil().convert("L").save(png)
    doc.close()
    result = subprocess.run([TESSERACT, png, "stdout", "--psm", "6"], capture_output=True)
    text = result.stdout.decode("utf-8", "replace")
    print("verdict q8_builtin=%s" % ("reads" if "procedure" in text.lower() else "no text"))
    print("  context: %d characters" % len(text.strip()))


q6()
q7()
q8()
