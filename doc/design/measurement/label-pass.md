# Measurement: how a diagram's labels are recovered

Taken 2026-09-17 on the designated host, and taken again on 2026-12-21
after the slide's title was rewritten, for question 16 of
`doc/proposal/reading-pixels-and-describing-them.md`. The tile pass was
measured on a slide (`ocr-reading.md`, question 11) and cut as a fixed
grid of four by three. The first run over a scanned drawing,
`test/fixture/pdf/drawn-scan.pdf`, found one of its five labels, which is
what verification criterion 9 exists to catch. How labels are best
recovered on a page as well as a slide is a fact about Tesseract, so it
was measured, every candidate, on both.

## What was run

`label-pass/measure.sh` reads four pictures: the `ocr-reading` diagram
slide, 1280 by 720, light and dark, drawn in Segoe UI; and the scanned
drawing, a heading over five labelled boxes joined by arrows in DejaVu
Serif, rendered at 300 dpi as `pdf-extract --ocr` renders it, and at 150
dpi, which is the embedded image pixel for pixel. Two families of
candidate, each scored by how many of the five labels came back:

- The tile pass, cut four ways: the present grid of four by three; a grid
  of eight by six; tiles of 320 by 240 pixels of the image read, with a
  quarter overlap; the same with half. Each tile read at sparse mode, at
  2x.
- One read of the whole picture with its long straight lines erased
  first: every run of ink at least SPAN pixels long, horizontal or
  vertical, painted to the background, which a box, an arrow or a rule is
  and a word is not. The erasure shrinks the ink mask along one axis by
  SPAN with a box filter, keeps the pixels still near full, widens them by
  two each way and paints them out. SPAN of 40 and 60, read at 1x and 2x,
  at sparse mode and block mode.

## What came back

    q16_tiles_grid4x3_x2_o25_slide-light=all   q16_tiles_grid4x3_x2_o25_scan-300dpi=some
    q16_tiles_grid8x6_x2_o25_slide-light=all   q16_tiles_grid8x6_x2_o25_scan-300dpi=some
    q16_tiles_320x240_x2_o25_slide-light=all   q16_tiles_320x240_x2_o25_scan-300dpi=some
    q16_tiles_320x240_x2_o50_slide-light=some  q16_tiles_320x240_x2_o50_scan-300dpi=all
    q16_erased_*=all, every span, scale, mode and material
    q16_all_materials=erased_span40_x1_psm11,... all eight erased candidates

**Tiles.** No cut of the tile pass found every label on every picture.
The present grid found five of five on both slides and one of five on the
scanned page at either resolution; a finer grid, two at 300 dpi and one
at 150 (two at both in the first run). Tiles of a fixed
size found all five on the page only at half overlap, 112 reads of the
300 dpi render, and that cut lost one label on each slide. What defeats
the page is not resolution: the drawing's boxes are of a size with the
slide's, and a tile that holds a whole box with its label returns the
label on the slide and not on the page.

**Erased.** Every candidate found all five labels on all four pictures in
one read. The choice among them is cost: SPAN 40 at 1x and sparse mode is
the cheapest, and the tool reads at 2x already, so 2x is kept and nothing
else changes.

## What it settles

Recorded in the proposal's decision log, with the tier that discriminated:
the label pass reads the region once with its long straight lines erased,
in place of twelve tiles.

## To run it again

`label-pass/measure.sh`. It takes Tesseract, an interpreter, a fonts
directory holding `segoeui.ttf` and a log directory from the environment,
reads the fixture from the checkout it sits in, seeds its own venv with
Pillow and pypdfium2, and writes `label-pass/results-<date>.txt`. Each
verdict line of the committed transcript was reproduced by a second run.

## Not verified

Real diagrams. Two drawings, one font each, boxes and arrows only. A
label whose word touches a line -- an underlined label, text inside a
table rule -- loses the pixels under the eraser's two-pixel margin, and
whether Tesseract still reads it was not measured. A drawing with long
runs of text set close, a dense table, a form, was not drawn; a bold
word wider than SPAN with no gap in its ink would be erased. Other
scripts.
