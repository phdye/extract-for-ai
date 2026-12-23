# Reading pixels, and preparing what is left for description

Author: Philip Dye
Date: 2026-09-17
Status: accepted 2026-09-17; landed, and amended on review -- the decision
log below is the record of each
Measured on: the designated host;
`doc/design/measurement/ocr-reading.md` and `pdf-pixels.md`

Two tools meet content that is only pixels. `screencast-extract` reads every
screen with Tesseract and leaves what it could not read to a later
description pass. `pdf-extract` reads a text layer and nothing else: a
scanned page, or a page drawn as vector outlines, is counted in
`pages_without_text` and not otherwise present. This proposal covers both
halves of one job: getting the most accurate text a pinned, offline
recognizer can give, and handing the rest to the description record of
decision 0004 in a shape a describer can use on the first attempt.

## Context

The screencast tool runs Tesseract with whatever model set the host has, at
a fixed enlargement, at page segmentation mode 6, and keeps only the text.
Tesseract also reports a box and a confidence for every word; the tool
throws both away. Whether a frame was "read" is decided by
`bool(text.strip())`, so a slide that is a diagram under a one-line title
counts as read, carries no `interpretation` row, and its diagram is nowhere
in the tree and nowhere in the gaps. That is the silence the contract in
`AGENTS.md` forbids.

Nothing in the tree records which Tesseract model set read a frame.

Each screen is read from the frame in the middle of its hash run. A
compressed capture renders the same text slightly differently from frame to
frame, and the middle frame is chosen for its position, not its sharpness.

`pdf-extract` already has decisions around it. OCR and layout models are a
non-goal *by default* (`doc/proposal/enhancements.md`). OCRmyPDF was
identified as the one OCR route that fits, as an opt-in. The shared reading
layer was kept apart from the screencast tool so that a tool over scanned
pages would use it rather than a copy (`reading.py`, head comment). The
description record exists only in the screencast tree.

A describer handed a bare PNG gets the pixels. The tree knows more: where
the image sat, what text surrounded it, what was said while it was on
screen, which words inside it were already read. None of that is handed
over.

## Goals

1. Text read from pixels is as accurate as a pinned, offline recognizer can
   make it on this family's material, and each choice that bought the
   accuracy is a measurement, not a recollection.
2. Every piece of read text says how it was read (engine, model set,
   language, scale, treatment) and how confident the reader was.
3. No image, page or frame whose content is not wholly in the tree is left
   without a gap row. "Some text came back" is not "the content is here."
4. Every asset a describer may be asked about is on disk at full
   resolution, keyed by digest, with a context bundle of its own, and the
   manifest says which are still owed a description.
5. `pdf-extract` gains the pixels it cannot read today: rendered pages and
   figure crops, and, behind an explicit option, OCR text through the shared
   layer.

## Non-goals

**OCR by default in the document tools.** Settled earlier and not reopened.
In `pdf-extract` it is an option, off unless given. The screencast tool is
different by nature: its screen half is nothing without OCR, which its own
proposal accepted.

**A model in the package.** Decision 0004 stands. The package never calls
one. Describing is done by something the operator invokes, against the
record this proposal makes richer.

**Layout models, table-structure models, handwriting.** Other projects own
that ground and bring the weights with them.

**Reading order.** Nothing here certifies the order a human would read a
page in, for the reason `doc/design/tool/pdf.md` gives.

## The design

### The shared reading layer (`reading.py`)

**Words, not a string.** Tesseract runs with TSV output. A read returns
lines built from words, each word with its box and confidence. The unit's
text keeps its shape; beside it, the tree carries `ocr.lines[]` with
`text`, `box` and `confidence`, and `ocr.confidence`, the mean over words
weighted by length.

**Provenance on every read.** `ocr.engine`, `ocr.models` (the digest of the
traineddata used), `ocr.language`, `ocr.scale`, `ocr.psm`,
`ocr.treatment`. The tool reads with the host's model set, and
`--tessdata PATH` names another; `--ocr-language` names the language,
default `eng`. Each has its environment counterpart. No set is required
(question 1).

**The enlargement stays 2x** (question 2).

**Coverage, not truthiness.** A region's *ink coverage* is the share of its
ink (pixels far from the background) that falls inside the boxes of words
read at confidence 60 or more. A region is *read* when its ink coverage is
at least 0.5. Below that the unit still carries what was read,
`ocr.coverage` carries the number, and the asset carries an
`interpretation` row that states it. Ink coverage, not area coverage: area
cannot tell a title alone from a diagram under a title (question 4).

**A second pass for what the page reader skips.** A region below the
coverage threshold is read again, and the words found that the first pass
did not return are recorded as `ocr.labels`, with their boxes, apart from
the body text (questions 11 and 16 settle how).

**Low confidence is a gap.** A region whose `ocr.confidence` is below
`--ocr-floor` (default 80) writes a `declared` row with access
`recognition`, naming the number (question 3).

**Vocabulary.** `--vocabulary`, already the speech recognizer's prompt, is
passed to Tesseract as `--user-words` too (question 13).

### `screencast-extract`

**One frame per screen, as now** (question 5). The kept frame is the one
read.

**Crops that check themselves.** A cropped read whose coverage falls far
below the whole-frame read of the same state is re-read whole, and
`ocr.treatment` says so (question 14 settled against building it).

**Capture guidance.** `doc/ai/cli/tool/screencast.md` gains the settings
that help the reader most: native resolution, 100 percent display scaling,
a high bitrate. Advice, not a check.

### `pdf-extract`

**Rendered pages.** A drawing stored as vector commands (lines, boxes,
curves) is neither text nor an embedded image, so today nothing of it
reaches the tree. A page that draws vector paths is therefore rendered, by
default, to `asset/NNN-page.png`: an image the PDF does not contain, made
so that the drawing exists in the tree in a form a describer can read.
`--no-render` turns it off (question 10). A scan-only page is not rendered:
its scan is already written out as an embedded image. Under `--ocr` it is
rendered at 300 dpi for the reader, and that rendering is not kept unless
the page also draws paths. pypdfium2 renders and finds the paths; its path
objects come with bounds, and the page's text inside a bound comes with
them (questions 6 and 7). The resolution is `--render-dpi`, default 150,
with the page geometry recorded beside it.

**Figure crops.** Each embedded image's placement box and each cluster of
vector drawing is cropped from the rendered page to
`asset/NNN-fig-KK.png`. The vector text inside a figure's box is recorded
with it: the diagram's labels, exactly, with no recognizer in the way.

**Drawings as SVG too.** Each cluster of vector drawing is also written as
`asset/NNN-fig-KK.svg`: its paths as `<path>`, with stroke, fill and width,
and the page text inside its box as `<text>`, clipped to the box by
`viewBox`. The SVG is the drawing as the file stores it, readable as text;
the PNG is the picture of it. Both are kept (question 12).

**OCR, when asked.** `--ocr` (off by default; `PDF_EXTRACT_OCR`) renders the
pages that have no text layer at 300 dpi and reads them through
`reading.py`, into the page unit, marked `source: ocr` so that no reader
confuses it with text the file carried (question 8).

**The description record.** `pdf-extract` writes the 0004 record for every
image, rendered page and figure crop, in its never-attempted state, as the
screencast tool does.

### What a describer is given

For every asset owed a description, `context/<asset name>.json`:

    asset, sha256, unit, box, render_dpi
    ocr            the lines already read inside the box, with confidence
    labels         vector text inside the box (pdf)
    caption        the nearest line matching a caption pattern, if any
    before, after  up to N lines of body text either side
    spoken         speech segments overlapping the screen's time (screencast)
    coverage       the share of the asset the reader covered

The 0004 record gains a schema for what a describer writes: `kind`
(diagram, chart, table, screenshot, photo, other), `transcribed_text`,
`entities`, `relationships`, `data` (rows, for a chart or a table),
`summary`, and provenance: `writer`, `model` where known, `written`, and
the digest of the context bundle it was given. The manifest gains
`descriptions_owed`: digests in `never_attempted` or `failed`, ordered by
coverage, lowest first, so the pass that fills them starts where the most
is missing.

The bundles live in a directory of their own (question 9). The description
record names its bundle by path and digest.

For illustration only: a PDF `site-plan.pdf` whose page 2 draws a floor
plan labelled `Lobby`, `Stair A` and `Plant room` gets
`asset/002-page.png`, `asset/002-fig-01.png`, `asset/002-fig-01.svg` and
`context/002-fig-01.png.json`, whose `labels` hold the three names exactly
as the file stores them and whose `coverage` is null, since no recognizer
read the drawing.

## Alternatives considered

**A vision model in the package.** Eliminated by decision 0004.

**PyMuPDF for rendering and drawing extraction.** The strongest single
library for both, and AGPL; excluded by the family's license policy.

**Ghostscript as the renderer.** A second heavy converter for a job a
permissive wheel does. Not measured: two renderers already tied, and a
third could only have tied.

**poppler's `pdftoppm` as the renderer.** Rendered the fixture correctly and
deterministically. A separate program with its own install on every host,
and it answers only the rendering half. See the decision log.

**pdfplumber for drawn content.** Found the drawing and its labels as
pypdfium2 did. It depends on pypdfium2, and requires a newer Pillow than
the family pins. See the decision log.

**Leaving `pdf-extract` alone and pointing operators at OCRmyPDF.** Keeps
the tool small. Its output is a different file, so a tree made from it
names the copy's digest, not the operator's document, and vector diagrams
stay where they are. See the decision log.

**Voting across frames, or the sharpest frame.** Measured, and no better
than the middle frame.

**Scaling to a measured text height.** Measured, and no better than 2x.

## Cross-cutting

### Compatibility

Every new manifest field is additive. `ocr` blocks appear only where a
reader ran. `context/` is a new top-level directory in both trees, and the
layout table in `doc/design/Tree-Format.md` gains its row. The design
proposed one format version bump for the lot, per decision 0002; the
decision log reverses that.

### Dependencies

Tesseract's model set is recorded rather than required. `pdf-extract` gains
one library, pypdfium2 (Apache-2.0 or BSD-3-Clause), which publishes wheels
for the interpreters the wrappers choose. Tesseract becomes an optional
converter of `pdf-extract`, required only under `--ocr`, exit 3 when that
is given and it is absent. The measurement fetched and pinned the three
English model sets by digest; the tool fetches nothing.

### Idempotency

Assets are named by position and keyed by digest. A reseed that renders
the same bytes keeps its description records; one that does not starts
them in `never_attempted`.

### Failure and rollback

A page that fails to render is a gap row and costs that page. `--ocr`
failing on a page is a gap row and leaves the text layer as it was. Each
phase lands behind its own criteria and reverts on its own.

## Verification criteria

1. `python -m pytest test -q` exits 0 on the designated host.
2. A fixture slide that is a diagram under a one-line title yields an
   `interpretation` row that states the coverage, in both tools.
3. Every OCR'd unit carries `ocr.engine`, `ocr.models`, `ocr.language`,
   `ocr.scale` and a confidence.
4. A fixture of deliberately degraded text writes a `recognition` row; the
   same text rendered cleanly does not.
5. For a PDF fixture with a scanned page, a vector diagram with labels and
   an embedded image: three rendered or cropped assets, each with a context
   bundle and a never-attempted record, the diagram's labels in its bundle
   verbatim, and `--no-ocr` output identical to the previous release's
   apart from the new assets.
6. With `--ocr` and Tesseract absent, `pdf-extract` exits 3 naming it.
7. `descriptions_owed` lists exactly the records not written, lowest
   coverage first.
8. Every choice in the decision log that rests on a measurement cites a
   page under `doc/design/measurement/` whose rerun reproduces its
   verdicts.
9. A fixture diagram whose labels the page reader misses has them in
   `ocr.labels` after the label pass, in both tools.

## Implementation plan

Construction runs leaves first, the riskiest leaf first.

1. **`reading.py`**, the shared reader (riskiest: every screencast case
   depends on it, and the coverage rule may change which fixture frames
   count as read). Contract: TSV reading into lines with boxes in source
   pixels and length-weighted confidence; the model set, language and
   traineddata digest resolved from the host or `--tessdata`, exit 3 when
   the language is absent; `ink_coverage` over grey bytes, pure; a label
   pass returning words the page pass missed; strips and states read as
   today. Bar: `test/test_reading.py` imports the pure half, as
   `test/test_recording.py` does, with property cases for coverage
   (bounded, monotone in boxes, undefined without ink); the program half is
   certified through the tool. Governing doc:
   `doc/design/tool/screencast.md`, `AGENTS.md`.
2. **`drawing.py`**, the PDF drawing leaf over pypdfium2: path objects
   gathered into clusters with bounds, page backgrounds excluded; a page
   rendered at a dpi under a pixel ceiling; a crop; the text inside a box;
   an SVG of a box. Bar: through `pdf-extract`, on hand-built fixtures; the
   fuzz cases extended to the rendering path. Governing doc:
   `doc/design/tool/pdf.md`.
3. **The description record and context bundle**, shared: the record's
   schema, `descriptions_owed`, and the bundle writer, in `common.py`. Bar:
   import cases in the style of `test/test_gaps.py`. Governing doc:
   `doc/design/Tree-Format.md`.
4. **`screencast-extract`** on the new reader: coverage rows, labels,
   recognition rows, bundles, the new options, and a `diagram` fixture.
   Gate: criteria 1, 2, 3, 4, 7, 9 for this tool.
5. **`pdf-extract`**: rendering by default, figures as PNG and SVG,
   `--ocr`, bundles, records, and the new options. Gate: criteria 1 to 9
   for this tool.
6. **Land**: `doc/design/Tree-Format.md`, both tool pages, the `doc/ai/`
   pages, decision record 0007, `CHANGELOG.md`; the whole suite on the
   designated host, against the checkout and an installed distribution.

## Open questions

None is open. Each is settled in the decision log below; they are kept
here, numbered, because the log cites them.

1. Which Tesseract model set.
2. Fixed enlargement, or scale from the text height.
3. Does word confidence track error.
4. What "read" means.
5. Which frame, or frames.
6. Which renderer.
7. How drawn content is counted.
8. OCR in `pdf-extract`: built in, or OCRmyPDF.
9. Where the context bundle lives.
10. Whether pages that draw vector content are rendered by default.
11. How a diagram's labels are read. Added by the measurement.
12. Whether drawn content is kept as SVG, a picture, or both, and what
    writes the SVG.
13. Whether the vocabulary reaches Tesseract. Added on review.
14. Whether a crop checks itself against the whole frame. Added on review.
16. How the label pass is cut. Added on review.

What the measurements did not reach, each stated on its page: real
captures and real documents, SVG from drawings with nested transforms,
clipping, dashes, shadings or glyph-outline text, text heights outside 11
to 15 pixels, the confidence floor at region rather than line granularity,
and Rocky Linux 8.

## Decision log

Each entry names the tier of the decision ladder that discriminated: tier 1
"Correctness", 2 "Reliability", 3 "Robustness", 4 "Battle-tested", 5
"Diagnosability", 6 "Flexibility", 7 "A reasonable default", 8 "Ask".

**The model set (question 1).** No set required; the host's set is used and
its digest recorded, and `--tessdata` names another. The three LSTM sets,
`fast`, `best` and `standard`, read the material within half a point of
each other (1.93, 2.09 and 2.01 percent error) and tie at tier 1
"Correctness". The legacy engine read worse at every scale (3.38 percent at
its best, 44 at 1x). Among the three, the set the host already has asks
nothing of an install: tier 7 "A reasonable default".
`doc/design/measurement/ocr-reading.md`.

**The enlargement (question 2).** 2x, unchanged. 1x is out at tier 1
"Correctness": several times the error. 2x, 3x, 4x and scaling to a
measured capital height then tie. Scaling costs a second read for every
region, and 3x and 4x cost larger images, for nothing measured; where
nothing above separates the candidates, the cheaper one is tier 7 "A
reasonable default". `doc/design/measurement/ocr-reading.md`.

**Confidence (question 3).** Kept: per-line confidence in the tree, and a
`recognition` row below a floor. The confidence tracks error (Spearman
0.64), so the row is evidence, not noise: tier 1 "Correctness". The floor,
80, is tier 7 "A reasonable default" and provisional: at line level it
caught most bad lines while flagging few good ones, where 90 flagged far
more good ones. It is an option, and the region-level floor is unmeasured.
`doc/design/measurement/ocr-reading.md`.

**What "read" means (question 4).** Ink coverage. Area coverage is out at
tier 1 "Correctness": it scored a title alone at 0.012 and a diagram under
a title at 0.015. Ink coverage put every text slide at 0.999 or more and
every other slide far below. The threshold, 0.5, sits in that gap and is
tier 7 "A reasonable default". `doc/design/measurement/ocr-reading.md`.

**Which frame (question 5).** The middle frame, unchanged. The middle
frame, the sharpest of nine, and agreement over five or nine frames all
read within an eighth of a point of each other: tier 1 "Correctness" does not
discriminate. The alternatives cost extra reads for nothing measured: tier
7 "A reasonable default". The material is synthesized, and real captures
may separate them. `doc/design/measurement/ocr-reading.md`.

**The renderer (question 6).** pypdfium2. It and `pdftoppm` both rendered
every page identically on two runs, and both survive tiers 1 to 4.
pypdfium2 also answers question 7 with the same dependency, where
`pdftoppm` would be a second one, a separate install on every host, and
another exit-3 path: tier 7 "A reasonable default".
`doc/design/measurement/pdf-pixels.md`.

**Drawn content (question 7).** pypdfium2's path objects. pypdf counts the
operators and found the drawing, but gives no box, and a figure crop needs
one: out at tier 1 "Correctness". pdfplumber and pypdfium2 both found the
drawing, its bounds, and all five labels inside them. pdfplumber depends
on pypdfium2 and requires a newer Pillow than the family pins, to answer
what pypdfium2 answers alone: tier 7 "A reasonable default".
`doc/design/measurement/pdf-pixels.md`.

**OCR in `pdf-extract` (question 8).** Built in, through `reading.py`.
OCRmyPDF read the scanned page. As a pass run before the tool, it is out at
tier 1 "Correctness": its output is a different file, and the manifest's
`source.sha256` would name the copy, not the operator's document. Run by
the tool itself, it survives, as does the built-in reader. At tier 5
"Diagnosability" the built-in reader leaves the per-word boxes,
confidences and model digest in the tree; OCRmyPDF's text layer carries
none of them. `doc/design/measurement/pdf-pixels.md`.

**Where the context bundle lives (question 9).** A directory of its own,
`context/`. The manifest is out at tier 1 "Correctness" by the contract in
`AGENTS.md`: it records provenance and an index of the parts, and a bundle
of lines and boxes per asset is neither. `asset/` is out at tier 1 too:
`test/test_conformance.py` requires every file there to be linked from the
markdown that owns it, and a bundle is not content a reader follows.

**A diagram's labels (question 11).** First settled as a tile pass at
sparse mode, only for regions below the coverage threshold: read whole,
the measured diagram gave up none of its labels, and read as overlapping
tiles it gave up all of them. Superseded by question 16.
`doc/design/measurement/ocr-reading.md`.

**Rendering by default (question 10).** On, for pages that draw vector
content; `--no-render` turns it off. The operator's call at tier 8 "Ask":
the goal is maximal capture, and a vector drawing is otherwise absent from
the tree. Scan-only pages are not rendered, because their image is already
extracted.

**Drawings as SVG (question 12).** Both forms, SVG and PNG, by the
operator's call at tier 8 "Ask": an AI reads SVG as text, and the picture
covers what text cannot carry. The SVG writer is the package's own, over
pypdfium2. `pdftocairo -svg` wrote well-formed, deterministic SVG, but
with every label as glyph outlines and no `<text>`, so a reader of the SVG
gets none of the words: out at tier 1 "Correctness". The own writer
carried all five labels as `<text>` and the fifteen paths,
deterministically, in 1,978 bytes against 28,734.
`doc/design/measurement/pdf-pixels.md`.

**Accepted.** The operator accepted this document by `/make-it-so`, which
authorizes the implementation and the landing without further
confirmation.

**The ref moved.** `main` gained layered configuration files (decision
0006) between the analysis and the implementation. Every option this
document adds is a value or a flag passed to `common.run`, so it gains its
configuration key and environment variable with no further work. The
decision record this change owes is 0007.

**No format version bump.** Decision 0002 advances the version only when a
reader written against the previous shape would be wrong, and every
addition here is a key or a directory such a reader ignores; the one
behavior that changes, a read frame with little ink covered now carrying
an `interpretation` row, is a row a previous reader already handles. Tier
1 "Correctness": the version stays 1.

**Where per-region OCR evidence lives.** In a new directory, `ocr/`, one
JSON file per read region (`ocr/screen-NNN.json`, `ocr/page-NNN.json`),
holding the lines with boxes and confidences; the manifest's unit entry
carries a summary and the path. The design section put the lines in "the
screen or page JSON", which neither tool writes. The manifest is out at
tier 1 "Correctness" by the contract in `AGENTS.md`; a JSON file beside the
unit's markdown is out by the operator's standing preference against
mixing formats in one folder; the context bundles alone would drop the
evidence for every region no one owes a description, which tier 5
"Diagnosability" does not accept.

**The SVG carries no interpretation row.** A figure's SVG is the drawing
the file stores, transposed, as a CSV is a table transposed, and
`doc/design/Tree-Format.md` exempts the CSV for that reason. Its asset
`kind` is `vector`. The PNG of the same figure carries the row. Tier 1
"Correctness", by the existing rule.

**Where the suite runs.** On the designated host's Python 3.12, with the
suite's requirements; an older interpreter on the same host is ruled out by
`AGENTS.md` ("Everything here needs 3.12"). Tier 1 "Correctness".

**Serial construction.** The two leaves, `reading.py` and `drawing.py`,
share no edge and could be built in parallel. They are built one after the
other, because each certifies on the one designated host and the OCR cases
hold its CPU for minutes at a time; two certification runs at once are two
loaded runs, which is how a pass or a failure stops meaning anything. Tier
2 "Reliability".

**The drawings are found whatever the options say.** The first run of
`test/test_pdf_pixels.py` failed `--no-render`: the pixel pass returned
before opening the document when neither rendering nor OCR was asked for,
so the drawings it should have declared missing were never found. The
document is now opened on every run. Tier 1 "Correctness": the gap row is
the contract.

**The version is 1.3.0.** A 1.2.0 build without these changes can already
be installed, and `--version` has to tell the two apart. Tier 5
"Diagnosability".

**`doc/ai/` brought to its standard.** The operator invoked the AI usage
documentation standard during the run. Its gates were not in the suite and
the tree failed several of its checks. The pages this change touches were
fixed with the rest, the route tables are generated, and
`test/test_ai_docs.py` runs `ai-docs-check` and holds every option a tool
accepts to the pages. Tier 1 "Correctness", by that standard.
`doc/ai/cli/tool/pdf.md` had said the tool writes per-page JSON; it never
has, and the page and the design page now say so.

**The import graph gains two edges.** `drawing` imports nothing from the
package; `pdf_extract` imports `common`, `drawing` and `reading`. The table
in `test/test_recording.py` holds both. Tier 1 "Correctness".

**The new cases were watched failing.** Against `main` before the change:
all of `test/test_reading.py` and `test/test_descriptions.py`,
`test/test_drawing.py` at collection, every case in
`test/test_pdf_pixels.py` but the usage errors `main` also returns, the
structure gate in `test/test_ai_docs.py`, and every new screencast case.

**The wrappers compare their requirements by content.** The first full run
on the change failed every case through `pdf-extract`: pypdfium2 was not
installed. Another checkout's wrapper had reseeded the shared venv from its
own, newer requirements file, and this checkout's file was then older than
the stamp, so its wrapper did not rebuild. The root is the comparison by
time in all seven wrappers, which a shared venv makes wrong; they now
compare by content, and `test/test_packaging.py` holds the line it rests
on. Watched failing before the fix. Tier 1 "Correctness".

**The gates.** The whole suite passed on the designated host, against the
checkout and against an installed 1.3.0 distribution through its console
scripts, with one skip in each, recorded before this change.

**The criteria as written.** 1, 3, 6, 7 and 8 are met. 2 is met for
`screencast-extract`; for `pdf-extract` a drawing's PNG carries its row,
but the row does not state a coverage, because drawings are not read by OCR
and their labels come from the file. 4 is met by a floor of 100 over the
clean fixture, not by a degraded fixture. 5 is met but for its last clause.
9 is met for `screencast-extract`; for `pdf-extract` no case drives the
label pass.

**Reviewed after landing.** The tree matches the design section except in
three places the log had not recorded -- the vocabulary as user words, the
crop's second read, the capture guidance -- each settled in its own entry
below. Smaller points, corrected here rather than in the text above, which
an accepted proposal keeps as written: "the tool fetches nothing" is
decision 0005's rule; `ocr.models` carries the digests alone, the set's
name recoverable through the measurement's pinned table; a run writes every
description record `never_attempted` whatever was there, and the digest key
is what lets the describing pass re-apply what it wrote, as decision 0004
has it.

**The vocabulary as user words (question 13).** Kept: `--vocabulary` goes
to Tesseract as `--user-words`, through the shared reader, and the `ocr`
block of every unit read with it carries the list's count and digest,
never the terms. No `--user-patterns` option. With every token of the
truth as the list, all four engines took it, changing the text on 29 to 37
of 48 images; mean error over all lines moved by a seventh to under three
tenths of a point, a tie; error on the identifier lines a list is written
for fell by about a point or more with every LSTM set, and nothing got
worse. The pattern file
moved the error by hundredths. The candidates tie through tier 5
"Diagnosability". The pass-through is preferred at tier 6 "Flexibility":
it costs nothing secured above it and hands an operator a measured lever.
No pattern option, at tier 7 "A reasonable default": an option that moves
nothing measured is not added. `doc/design/measurement/ocr-vocabulary.md`.

**The crop's second read (question 14).** Not built. Over the 33 states of
the committed fixtures, 29 of them cropped and one inverted, no treated
read fell far below its whole read, and on one fixture the crop covered
more than the whole frame on every state, which is what it is for. Both
candidates are correct, and tier 5 "Diagnosability" is already held: every
state's `ocr` block carries its coverage and treatment, so the case would
show itself in a real capture. Tier 7 "A reasonable default": the read
that reads each state once is the default over one that reads most states
twice for a case not observed. `doc/design/measurement/crop-check.md`.

**Capture guidance.** Written into `doc/ai/cli/tool/screencast.md` as
advice the tool does not check: native resolution, 100 percent display
scaling, a high bitrate. Nothing to measure and nothing found against it;
the accepted design called for it. No tier.

**Where measurements live.** The project gathers its measurements under
`doc/design/measurement/`. The candidates were to move them to a top-level
`spike/`, or to name the root the project has. Both are correct at tier 1
"Correctness" and equal through tier 6. A move renames paths this
proposal, decision 0007, `doc/design/Tree-Format.md` and both tool pages
cite, for no property the contract asks: tier 7 "A reasonable default"
keeps the root. `AGENTS.md` now names the location and the contract;
`test/spike-regen.tsv` registers the runnable measurements, and
`test/test_measurements.py` holds every row to its page, script and
transcript and, under `EXTRACT_MEASURE_RERUN=1`, reruns each and requires
its verdict lines back unchanged.

**Costs read as tier 7.** Several entries reject a candidate for costing
more: a second read, a second install, larger images, extra dependencies.
The decision ladder has no cost tier, and tier 6 "Flexibility" prefers
flexibility that costs nothing secured above it; those readings are tier 7
"A reasonable default": where nothing above separates the candidates, the
one that costs less is the default. The entries above are written so.

**The fixtures for what remained.** Criterion 4 and criterion 9 for
`pdf-extract` gained fixtures built by `test/fixture/pdf/make.py`:
`degraded.pdf` and `drawn-scan.pdf`, each driven by a case under `--ocr`.
Noise did not degrade the page usefully: heavy noise stalled the reader,
light noise left almost nothing, and in between confidence swung wildly
for a small change. Shrinking and blurring, with no noise, took the read
smoothly to a moderate confidence with most words intact, and that is what
`degraded.pdf` is. Tier 1 "Correctness": a fixture that does not do what
its case says is not a fixture.

**A scan too faint to measure.** `degraded.pdf` exposed a case the design
had not named: OCR read several lines from the page, and the page's
`ocr.coverage` was null, because no pixel sat far enough from the
background to count as ink, so its image was declared "not in the body" --
a row that was false. The asset now carries `read: null`, the value a
screen already carries where no ink was measured, and its
`interpretation` row says how many lines were read at what confidence and
that whether they are all of it is not known. The ink threshold is not
changed: it was measured on slides, and a faint scan is a case for a
measurement of its own. Tier 1 "Correctness": a row that says the content
is absent when part of it is in the body is wrong.

**The label pass (question 16).** Reworked, by measurement. The tile pass
gave `drawn-scan.pdf` one of its five labels. Every cut of the tile pass
was then measured on the slide of question 11 and on the scanned page; none
found every label on every picture, and the failure is not one of
resolution. One read of the whole region with its long straight lines
erased first -- a long horizontal or vertical run of ink painted to the
background -- found all five labels on all four pictures, at every span,
scale and page mode tried. The tile pass is out at tier 1 "Correctness":
it cannot be cut to do the job on a page. Among the erased candidates, all
correct, the reader's existing 2x and sparse mode are kept, so nothing else
changes: tier 7 "A reasonable default". `reading.py` now erases and reads
once where it tiled; the tree's `labels` keep their meaning and place.
`doc/design/measurement/label-pass.md`.

**The previous release's tree (criterion 5, last clause).** Verified by
measurement rather than by a case: the previous release and the current
checkout are run over `pixels.pdf` with the same interpreter, pins and an
empty configuration, and the trees compared. Nothing is removed;
everything added is a rendered page, a figure, a bundle or evidence; every
file in common is identical once the lines linking new assets are set
aside; every key the old manifest had keeps its value. A permanent fixture
of an old tree would fail the next time the body's extraction improved,
which the criterion does not ask. Tier 7 "A reasonable default".
`doc/design/measurement/tree-compat.md`.

**The criteria, again.** 2 for `pdf-extract` stands as read on review, a
criterion rather than code: a drawing's row says its labels are the file's
and its picture undescribed. 4 is met by `degraded.pdf` at the default
floor against the clean scan, and for `screencast-extract` still by a floor
of 100 -- a degraded recording is not built, and is the one clause still
open. 5 is met in full. 9 is met for `pdf-extract` by `drawn-scan.pdf` and
the reworked label pass, and for `screencast-extract` by the diagram
fixture through the same pass. Every measurement this proposal cites is
registered in `test/spike-regen.tsv` and reproduced on a second run.
