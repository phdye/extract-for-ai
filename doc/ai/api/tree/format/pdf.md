# The pdf block

Read when: you are parsing a manifest whose `generator.name` is
`pdf-extract`.

Body file `document.md`. Units under `page/`, numbered from 001.
`generator.libraries` names `pypdf` and `pypdfium2`.

## `document`

    page_count           how many pages the tree holds
    pages_without_text   how many carry no text layer in the file
    pages_read_by_ocr    how many of those --ocr read
    pages_rendered       how many were rendered for their drawings
    figures              drawings found, across all pages
    render               {enabled, dpi}
    ocr                  under --ocr only: engine, models (language to
                         traineddata digest), language, floor,
                         render_dpi, coverage_read
    characters           total characters in the tree, OCR included
    shapes               the distinct page geometries, sorted
    encrypted            whether the file was encrypted
    information          the PDF information dictionary; emptied under --redact

`pages_without_text` less `pages_read_by_ocr` is the number to read first:
pages with no text in this tree. A scan, a page of diagrams and a genuinely
blank page are indistinguishable from the text layer, which is why it is a
count rather than a gap row. The drawings on such a page are in `assets`.

`shapes` settles what the document is. A MediaBox of 960 by 540 is a slide
deck exported to PDF, and read as prose it appears to change subject every
few sentences. A document with several shapes was assembled from more than
one source.

## `pages`

    number       001 upward
    characters   how many characters this page holds in the tree
    geometry     the page box, and its derived shape
    markdown     "page/NNN.md"
    text_source  "file", "ocr", or null where the page has no text
    figures      drawings found on the page; null if pdfium could not
                 open it
    rendered     whether the page was rendered for its drawings
    assets       the asset names belonging to this page
    ocr          under --ocr, for a page it read: engine, models,
                 language, scale, psm, treatment, confidence, coverage,
                 read, lines, labels, evidence ("ocr/page-NNN.json"),
                 render_dpi

There is no `json` key here: `pdf-extract` writes the page markdown and the
images, and no per-page JSON.

## Also at the top level

`assets`: kind `image` with `role` `embedded`, `page` or `figure`, and kind
`vector` for each drawing's SVG. Every entry carries `page` and `sha256`.
An embedded image carries `read`; a rendering carries `render_dpi` and
`box`; a figure carries `figure`, its number on the page; an SVG carries
`paths` and `labels`, the counts it holds.

`descriptions` and `descriptions_owed`, for every image; see `../asset.md`.

## `ocr/page-NNN.json`

Written under `--ocr` for each page it read:

    region      [left, top, right, bottom] in pixels of the 300 dpi
                rendering
    provenance  engine, models, language, scale, psm, treatment
    confidence  length-weighted mean over the page's words
    coverage    share of the page's ink inside confident words
    lines       [{text, box, confidence}], Tesseract's reading order
    labels      words the label pass found apart from the text

## Encryption

An owner password with an empty user password opens normally, which is what
Word writes for "read only", and `encrypted` is true for it. A document
needing a real password never reaches a manifest; the run exits 4.
