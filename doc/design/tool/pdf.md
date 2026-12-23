# pdf-extract

## What this format hides

A PDF describes marks on a page. It does not describe a document. There is no
reading order, no notion of a paragraph, and frequently no text at all: a
scanned page is an image of words, and a page drawn as vector outlines has
the same shape as one whose glyphs carry no encoding.

So extraction here is reconstruction, and the honest limit is reached
earlier than for the OOXML formats. Where `docx-extract` recovers a structure
the author actually created, this tool recovers a plausible order over marks
somebody's layout engine emitted.

A drawing is a third kind of content, neither text nor image: a sequence of
path commands, lines and curves and fills. Nothing that reads a text layer
or lists a page's images reaches it. The only way to put it in the tree is
to find it and draw it, and the only way to keep what the file actually
says about it is to write those commands out.

Page geometry is the one structural fact worth keeping. A MediaBox of 960 by
540 is a slide deck exported to PDF, and read as prose it appears to change
subject every few sentences.

## What the library refuses, and which refusals become gaps

`pypdf` raises on malformed cross-reference tables, on encryption it cannot
open, and on XObjects whose filters it does not implement. A page that raises
during text extraction costs that page and not the document.

Rows are written for:

- an image whose decode fails, which is usually a missing Pillow or a filter
  `pypdf` does not implement
- every image it does write out, declared as carried but not read, except a
  scan `--ocr` read
- every rendering of a page and every drawing cropped from one, likewise;
  the SVG of a drawing carries none, being the drawing transposed
- `--no-render`, declared per page with drawings, since those drawings are
  then nowhere in the tree
- a page past the pixel ceiling, access `rendering`
- a page `--ocr` read whose words average below `--ocr-floor`, access
  `recognition`
- pdfium refusing the document or a page, or a drawing whose SVG could not
  be written, as the refused access
- `--no-images`, declared once for the document, because a tree written
  without images is indistinguishable from one whose document had none
- pages beyond `--max-pages`, declared with the count that was declared

A page whose file carries no text layer is counted rather than rowed:
`document.pages_without_text`. A scan, a page of diagrams and a genuinely
empty page are indistinguishable here, and the count is what the tool can
honestly say. Whether that should become a row is open; the amendment of
2026-09-12 in `doc/proposal/gaps-not-aborts.md` says why it was not settled
with the rest.

An encrypted document with an owner password and an empty user password opens
normally, which is what Word writes for "read only". One that needs a real
password is exit 4.

## The tree, and this format's block

    document.md              every page in order
    page/NNN.md              one page
    asset/NNN-img-KK.*       embedded images
    asset/NNN-page.png       a page that draws, rendered
    asset/NNN-fig-KK.png     one drawing, cropped from that rendering
    asset/NNN-fig-KK.svg     the same drawing as the file stores it
    context/<asset stem>.json  what a describer of each image is shown
    ocr/page-NNN.json        under --ocr, one page's lines and confidences
    manifest.json

No per-page JSON is written; an earlier version of this page said there
was.

`document` carries `page_count`, `pages_without_text`,
`pages_read_by_ocr`, `pages_rendered`, `figures`, `render {enabled, dpi}`,
`ocr` under `--ocr`, and the shapes; each page entry carries its geometry,
`text_source` (`file`, `ocr` or null), `figures`, `rendered`, its assets and,
where OCR read it, an `ocr` block naming its evidence file.
`pages_without_text` less `pages_read_by_ocr` is the number a reader should
look at first: pages with no text in this tree.

## Drawings

pypdfium2 lists each page's path objects with their bounds. A filled,
unstroked path covering nine tenths of the page is a background and is
dropped; the rest are merged wherever two come within 6 points of each
other, and a cluster under 12 points on both sides is a rule or a bullet,
not a figure. A page with a figure left is rendered at `--render-dpi`, 150
by default, unless the rendering would pass 60 million pixels, which a
crafted MediaBox can ask for. Each figure is cropped from the rendering, and
written as SVG: the paths that touch its box, each segment through the
object's matrix, with fill, stroke and width; and the page's text runs whose
centre lies inside the box, each at its first character's origin and font
size. The viewBox clips to the figure. The PNG is saved with no metadata
chunks, so the same page renders to the same bytes and a description keyed
on the digest survives a reseed.

Rendering is on by default, which was the operator's call: the goal is
everything the document holds, and a vector drawing is otherwise absent.
A page that is only a scan is not rendered, because its scan is already an
embedded image. Both forms are kept, again the operator's call: the SVG is
what the file says and reads as text, the PNG is what a reader sees.

pypdfium2 was measured against poppler's `pdftoppm` and `pdftocairo`, and
pdfplumber: all rendered or found the drawing, but `pdftocairo -svg` writes
every label as glyph outlines, `pdftoppm` is a separate program on every
host, and pdfplumber depends on pypdfium2 and a newer Pillow than the
family pins. `../measurement/pdf-pixels.md`.

The SVG writer does not reproduce nested form transforms, clipping paths,
dash patterns or shadings, and text drawn as glyph outlines reaches it as
paths.

## OCR

`--ocr`, off by default as OCR is for every document tool, renders each page
with no text layer at 300 dpi and reads it through `reading.py`, the reader
`screencast-extract` uses, with the same coverage rule, label pass, evidence
file and confidence floor. The page's text is marked in the body and in the
manifest as read by OCR. The rendering is not kept. Tesseract is looked for
only when `--ocr` is given, and its absence, or a missing model for
`--ocr-language`, is exit 3 for each document, before it is read.

Built in rather than run as OCRmyPDF over a copy: a copy is a different
file, so the manifest's digest would name it and not the document, and
OCRmyPDF's text layer carries no box-level confidence to put in the tree.

## Pictures a describer is shown

Every image gets a description record and a context bundle, as in
`../Tree-Format.md`. A figure's bundle carries its box in points, the
resolution, the text inside it, a caption line starting "Figure", "Table",
"Diagram", "Chart", "Exhibit" or "Illustration" within an inch above or
below, and up to ten text runs either side. An embedded image's or a page
rendering's bundle carries the page's first twenty lines.

## Where it departs from the common contract

Nowhere, except that `--images` defaults on and needs a decoder. Without
Pillow, `pypdf` drops every image and says nothing, which is why the extra
pins it: that defect shipped once and was invisible at every verbosity.

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency. A page
that yields no text is counted rather than rendered as empty. An image that
cannot be decoded is a row and not a silence. The fuzz cases cover a
truncated file, a corrupted byte range, and a header that outlived its body.

In `test_pdf_pixels.py`, over the committed `test/fixture/pdf/`: the drawn
page rendered and its drawing written as PNG and as an SVG carrying its five
labels as text; a text page and a scan page not rendered; one row per PNG
and none for the SVG; the links from page and body; `--no-render` as one
extraction row; a page past the ceiling as one rendering row; two runs
writing the same bytes; `--render-dpi` setting the pixel size and refusing
0, 601 and a word; a bundle per image, named by digest, with the figure's
labels, caption and surroundings; `--ocr` reading the scan, marking it and
dropping its row; `--ocr` without Tesseract exiting 3 and no Tesseract
needed without it. Directly, in `test_drawing.py`: clustering, backgrounds,
coordinates, the ceiling, captions and the SVG document.

Deliberately not certified: the *quality* of the reconstructed reading order.
Nothing here asserts that page text comes back in the order a human would
read it, because nothing in the file says what that order is.

## Not verified

Drawing detection and the SVG writer on real documents: the fixture is one
hand-made page. Rocky Linux 8, where pypdfium2's manylinux wheel was not
tried. pypdfium2 under the pinned Pillow 11.0.0 is exercised by the suite;
the measurement ran with 12.3.0.

No case runs a real scanned PDF; the no-text path is exercised with a page
that genuinely has no text operators, which is the same code path and not the
same document.

Encrypted-document handling is asserted for the empty-user-password case
only.
