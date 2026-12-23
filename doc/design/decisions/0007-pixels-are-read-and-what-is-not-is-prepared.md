# 0007. Pixels are read where they can be, and what cannot be is prepared for description

Date: 2026-09-17
Status: accepted
Proposal: `doc/proposal/reading-pixels-and-describing-them.md`
Measurements: `doc/design/measurement/ocr-reading.md`, `pdf-pixels.md`

## Context

Two tools meet content that exists only as pixels. `screencast-extract`
read every screen with Tesseract but kept only the text. It treated a
screen as read if any text came back, so a diagram under a one-line
heading was recorded as read. Its diagram then appeared nowhere, not even
in the gap rows. `pdf-extract` read a text layer and nothing else. A
drawing stored as vector commands is neither text nor an embedded image,
so it never reached the tree at all.

Decision 0004 keeps models out of the package: a description enters the
tree from outside the run. What that decision did not settle is what the
run owes the pass that writes the description.

## Decision

A region's text is read by one shared reader, `reading.py`, and the
reader records how the text was read:

- which Tesseract and which model digests;
- which language and scale;
- line-level boxes and confidences, written under `ocr/`.

A region counts as read when at least half of its ink lies inside words
read with confidence 60 or more. A region below that threshold:

- keeps its picture;
- carries an `interpretation` row;
- is read a second time with its long straight lines erased, and the
  labels that pass finds are kept apart from the text.

A region whose words average below a floor carries a `recognition` row.

`pdf-extract` renders, by default, every page that draws vector content.
Each drawing on such a page is written twice:

- as a PNG, which is a picture of the drawing;
- as an SVG, which is the drawing as the file stores it, with its labels
  as text.

The SVG carries no `interpretation` row, for the same reason a CSV does
not. A page that is only a scan is not rendered, because its image is
already in the tree. With `--ocr`, which is off by default, a page with no
text layer is read by the same reader, and its text is marked as OCR.

Every picture a tree carries gets two things:

- a context bundle under `context/`, holding what the tree already knows
  about the picture;
- a description record whose schema covers what a describer writes, and
  which names its bundle by path and digest.

The manifest lists the records still owed, least-read first.

## Why

Each choice rests on a measurement taken on the designated host, and each
measurement reproduced on a second run.

- **Model set.** The three LSTM model sets read the material within half a
  point of each other, so none is required. The one used is recorded
  instead.
- **Enlargement.** 2x read as well as anything tried.
- **Coverage measure.** Ink coverage separated every text slide from every
  other slide. Area coverage could not tell a title alone from a diagram
  under a title.
- **Diagram labels.** A diagram read whole gave up none of its labels;
  read with its lines erased, it gave up all of them, on a slide and on a
  scanned page alike, where tiles found one in five on the page.
- **Renderer and drawings.** pypdfium2 renders pages and finds drawings
  with their bounds and inner text, with no dependency beyond itself.
- **SVG writer.** `pdftocairo` writes labels as glyph outlines, which is
  why the SVG writer is the package's own.
- **OCR for PDFs.** Run as a separate pass before the tool, OCRmyPDF
  changes the file, and the manifest would then name the copy instead of
  the operator's document.

Rendering by default and keeping both SVG and PNG were the operator's
calls. The goal is maximal capture of everything a document contains, and
without these a vector drawing is simply absent from the tree.

## Consequences

`pdf-extract` gains a dependency, pypdfium2. Its trees grow by one
rendering and two files per drawing.

OCR stays out of the default path for the document tools, as agreed on
2026-09-08. It is an option in `pdf-extract`.

The format version stays 1. Every addition is a key, a directory or a gap
access that a reader written against the previous shape can ignore.

The measurements were taken on synthesized material. Real captures and
real documents may move the thresholds; each threshold is either an
option or a named constant beside its evidence.

Amended 2026-09-17, on review: the operator's `--vocabulary` reaches
Tesseract as its user words and is recorded in the `ocr` block as a count
and a digest, measured in `doc/design/measurement/ocr-vocabulary.md`; the
re-read of a cropped state the proposal described is not built, measured
unnecessary on the fixtures in `crop-check.md`; the label pass reads a
region once with its long straight lines erased, in place of twelve tiles,
which found one label in five on a scanned page (`label-pass.md`); and an
image OCR ran on whose ink was too faint to measure carries `read: null`
and a row that says what was read. The proposal's decision log carries
each, with the tier that discriminated.
