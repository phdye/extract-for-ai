# pdf-extract

Read when: you are running pdf-extract, or want what it alone does:
rendered drawings as PNG and SVG, OCR of scanned pages, page geometry.

Shared behavior is in `../option.md`.

    pdf-extract [options] <document>...

    reads      .pdf
    writes     <slug>/ with document.md, page/NNN.md, asset/*, context/*,
               and ocr/* under --ocr
    marker     .pdf-extract
    env        PDF_EXTRACT_
    extra      pip install "extract-for-ai[pdf]"
    json key   results
    config     .pdf-extract.toml and the rest in ../config.md

## Its own options

    --images                write embedded images to asset/  [default]
    --no-images             skip them; text only
    --source                keep a copy of the PDF as source.pdf
    --no-source             do not; the original is usually beside it [default]
    --max-pages N           stop after N pages  [default: 10000, 0 lifts it]
    --render                render each page that draws vector content, and
                            write each drawing as PNG and SVG  [default]
    --no-render             do not; the drawings are then an extraction row
    --render-dpi N          resolution of those renderings, 1 to 600
                            [default: 150]
    --ocr                   read pages with no text layer with Tesseract
    --no-ocr                do not  [default]
    --tesseract PATH        Tesseract, if not on PATH; needed only with --ocr
    --tessdata DIR          Tesseract's model directory
                            [default: the one Tesseract was installed with]
    --ocr-language NAME     Tesseract language, or several joined with +
                            [default: eng]
    --ocr-floor N           a page whose OCR words average below this, 0 to
                            100, is a recognition row  [default: 80]

No conversion, so no `--soffice` and no `--convert-timeout`.

pypdfium2 renders the pages and finds the drawings; the extra pins it.
Tesseract is a converter only under `--ocr`: absent then, or without a model
for the language, each document is exit 3 before it is read. Without
`--ocr` it is never looked for.

`--images` needs a decoder. Without Pillow, `pypdf` drops every image and
says nothing, which is why the extra pins it; that defect shipped once and
was invisible at every verbosity.

## What extraction can and cannot be here

A PDF describes marks on a page, not a document. There is no reading order,
no notion of a paragraph, and frequently no text at all. So extraction is
reconstruction, and the honest limit arrives earlier than for the OOXML
formats: where `docx-extract` recovers a structure the author created, this
recovers a plausible order over marks somebody's layout engine emitted.

Text arrives kerned. A line is written as an array of fragments with
adjustments between them, and a reader that takes the fragments without
rejoining them produces `U s e o r d i s c`. `pypdf` rejoins them, which is
why this tool delegates rather than walking the content streams itself.

## The number to look at first

`document.pages_without_text`: pages whose file carries no text layer. A scan
and a page of diagrams both count. It is a count rather than a gap row,
because a scan, a diagram page and a genuinely blank page are
indistinguishable from the text layer alone. `pages_read_by_ocr` says how
many of them `--ocr` then read.

## Drawings

A drawing stored as vector commands -- boxes, arrows, curves -- is neither
text nor an image, and nothing but a rendering puts it in the tree. So by
default a page that draws one is written as `asset/NNN-page.png`, and each
drawing on it twice:

    asset/NNN-fig-KK.png   the drawing, cropped from the rendering
    asset/NNN-fig-KK.svg   the drawing as the file stores it: paths as
                           <path>, the text inside its box as <text>

An AI can read the SVG as text, labels included; the PNG is the picture of
it. A page-sized fill is a background, not a drawing, and a rule or bullet
under 12 points is not a figure. A page that is only a scan is not rendered:
its scan is already an embedded image. A page larger than 60 million pixels
at `--render-dpi` is not rendered either; a `rendering` row says so.

The SVG writer handles lines, curves, fills, strokes and text. Nested
transforms, clipping, dashes and shadings are not reproduced, and text drawn
as glyph outlines arrives as paths, not words.

## Pictures and what a describer is shown

Every PNG the tree carries -- embedded image, page rendering, drawing -- gets
a description record in its never-attempted state and a context bundle under
`context/`: its box, the labels inside it, a caption near it, the text before
and after it. `descriptions_owed` lists the records not yet written. See
`../../api/tree/asset.md`.

## OCR

`--ocr` renders each page with no text layer at 300 dpi and reads it with
Tesseract. The text goes into the page as usual, under a line saying it was
read by OCR and with what confidence; the page's manifest entry says
`text_source: ocr` and carries an `ocr` block, and `ocr/page-NNN.json` holds
every line with its box and confidence. A scan OCR read carries no
`interpretation` row, because its content is now in the page. The rendering
used for OCR is not kept. OCR is off by default: it is the one step here that
guesses.

## Page geometry settles what the document is

`document.shapes` and the per-page geometry are worth a glance. A MediaBox of
960 by 540 is a slide deck exported to PDF, and read as prose it appears to
change subject every few sentences.

## Encryption

An owner password with an empty user password opens normally, which is what
Word writes for "read only". One that needs a real password is exit 4.

## Gaps you will see

An image whose decode fails. Every PNG it writes, declared `interpretation`,
except a scan `--ocr` read; an SVG carries none. `--no-images`, declared once
for the document. `--no-render`, as an `extraction` row per page with
drawings. `rendering` for a page past the pixel ceiling. `recognition` for a
page whose OCR words average below `--ocr-floor`. Pages beyond
`--max-pages`.

## Not certified

The quality of the reconstructed reading order. Nothing here asserts that
page text comes back in the order a human would read it, because nothing in
the file says what that order is. Drawing detection, the SVG writer and OCR
are certified on hand-built fixtures only; the measurements behind the
defaults are in `../../../design/measurement/pdf-pixels.md` and
`../../../design/measurement/ocr-reading.md`.
