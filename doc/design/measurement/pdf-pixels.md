# Measurement: rendering, drawn content, SVG and OCR for PDF pages

Taken 2026-09-17 on the designated host, and taken again on 2026-12-21
after the fixture's sample lines were rewritten, for open questions 6, 7, 8 and 12 of
`doc/proposal/reading-pixels-and-describing-them.md`.

## What was run

`pdf-pixels/make_fixture.py` writes a four-page PDF by hand, so that its
bytes are fixed and nothing but Pillow is needed to make it: a page of
text; a vector diagram of five boxes, arrows and a curve, with a text label
in each box; a scanned page, one grey JPEG of typeset text and no text
operators; and a noise image with a caption in real text.

`pdf-pixels/measure.sh` then, in a Windows Python 3.13 virtual environment:

- renders every page at 150 dpi twice with pypdfium2 5.13.0, and twice
  with poppler's `pdftoppm` 26.09.0 (installed for the measurement from
  winget), comparing digests;
- counts drawn content per page three ways: path operators in the content
  stream through pypdf 5.1.0, line, rect and curve objects through
  pdfplumber 0.11.10, path page objects through pypdfium2; for the last
  two, collects the words inside the drawing's bounding box;
- writes the diagram page as SVG twice with each of two producers,
  poppler's `pdftocairo -svg` and a small writer over pypdfium2's path
  segments, text rectangles and character origins (`pdf-pixels/svg.py`),
  and checks each for well-formed XML, the five labels as `<text>`, the
  paths, and identical bytes;
- runs OCRmyPDF 17.12.1 on the scanned page, then asks whether its text
  is recoverable and whether anything marks it as OCR; and reads the same
  page rendered at 300 dpi with Tesseract directly.

Before that, every interpreter the wrappers may choose was asked for the
candidate wheels.

## What came back

    q6_pypdfium2=renders, deterministic
    q6_pdftoppm=renders, deterministic
    q7_pypdf=detects, boxes no
    q7_pdfplumber=detects, boxes yes, labels all
    q7_pypdfium2=detects, boxes yes, labels all
    q8_ocrmypdf=reads, ocr text marked
    q8_builtin=reads
    q12_pypdfium2_writer=well-formed, labels as text all, paths present, deterministic
    q12_pdftocairo=well-formed, labels as text none, paths present, deterministic

pypdfium2, pdfplumber, OCRmyPDF and pikepdf all publish wheels for the two
Windows interpreters. On an interpreter older than 3.12 the picture is
worse, and the wrappers never choose one for a package that requires 3.12.

pdfplumber 0.11.10 requires Pillow 12.2 or later and OCRmyPDF 17.12.1
requires Pillow 12; `pdf-extract` pins 11.0.0. pdfplumber itself depends on
pypdfium2. OCRmyPDF brings pikepdf, cryptography, lxml, pydantic, fpdf2,
uharfbuzz and a dozen more.

OCRmyPDF ran with no Ghostscript on PATH. Its text is drawn in render mode
3, which marks it as invisible OCR text, and its output is a different file:
the digest changes, and it rewrote the page's image.

`pdftocairo` writes every glyph as a path and places it with `<use>`: 45
of them on the diagram page, 28,734 bytes, and no `<text>` element. The
own writer wrote 15 paths and 5 text elements in 1,978 bytes. Both SVGs,
opened in Chromium outside the script, drew the page as pypdfium2 renders
it; the own writer's first version sized text from its rectangle and drew
labels at uneven sizes, and taking each run's size and origin from its
first character fixed that. That visual comparison was by eye and is not
in the transcript.

pdftoppm is not on the host until installed; it is a separate program with
its own install step on each platform.

## What it settles

Recorded in the proposal's decision log, with the tier that discriminated.

## To run it again

`pdf-pixels/measure.sh`, with `PYTHON`, `FONTS`, `TESSERACT` and `LOGS`
set, and `PDFTOPPM` where one is installed. Each verdict line of the
committed transcript was reproduced by a second run.

## Not verified

Rocky Linux 8. No such host was reachable. pypdfium2 publishes manylinux
wheels; whether they load on Rocky 8's glibc was not tried.

Real documents. The fixture is one hand-made file. Drawings built from
shading, patterns or form XObjects, and scans with a text layer already
behind them, were not in it.

The own SVG writer on anything but the fixture. It ignores nested form
XObject transforms, clipping paths, dash patterns, shadings and images,
and text drawn as glyph outlines reaches it as paths, not words.

Whether OCRmyPDF uses Ghostscript when one is present, and whether its
output then differs, was not tried.

pypdfium2 against the Pillow 11.0.0 that `pdf-extract` pins: the
measurement ran with 12.3.0 because pdfplumber and OCRmyPDF required it.
pypdfium2 declares no Pillow requirement.

Rendering speed on long documents. The fixture renders in well under a
second with pypdfium2; no timing was taken for pdftoppm.
