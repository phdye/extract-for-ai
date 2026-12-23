# Measurement: how Tesseract reads screen-like text

Taken 2026-09-17 on the designated host, and taken again on 2026-12-21
after the sample lines were rewritten, for open questions 1 to 5 and 11
of `doc/proposal/reading-pixels-and-describing-them.md`. Which model set,
which enlargement, which frame, what "read" means, and whether a confidence
is worth a gap row are facts about the recognizer on this family's material,
so they were measured, every candidate.

## What was run

`ocr-reading/measure.sh` renders its own material from fixed inputs and
reads it with Tesseract 5.4.0 through the same preparation `reading.py`
uses: grey, inverted when dark, enlarged with Lanczos.

- Twelve lines of the kinds a captured desktop shows (amounts, identifiers,
  SQL, a URL, a status bar, the `lIl1 O0o` confusables), drawn in Segoe UI,
  Calibri, Consolas and Arial at 11, 13 and 15 pixels, light and dark: 24
  stills. That range was set from the body text of a recording that is not
  part of this repository.
- Each still encoded as 30 frames of H.264 at CRF 30 with temporal noise,
  so that frames differ the way a compressed capture's do, then cut back to
  PNG.
- Three English model sets, pinned by digest in `ocr-reading/tessdata.tsv`
  and fetched by `fetch-tessdata.sh`: `tessdata_fast` (the set the host's
  installer shipped, digest identical), `tessdata_best`, and `tessdata`,
  the last also read with the legacy engine.
- Six synthesized 1280 by 720 slides for coverage: dense text, sparse text,
  a title alone, a box-and-arrow diagram, a bar chart, a block of noise.

Character error rate is edit distance over the length of the truth, with
whitespace folded. Verdicts are words; the numbers beside them are context
and move between runs.

## What came back

    q1_model=tie:best,fast,standard
    q1_fast_vs_best=tie
    q2_scale_fast=tie            q2_scale_best=tie
    q3_confidence=tracks
    q4_ink_fast=separates        q4_region_fast=overlaps
    q4_ink_best=separates        q4_region_best=overlaps
    q5_frame_fast=tie:middle,sharpest,vote5,vote9
    q5_frame_best=tie:middle,sharpest,vote5,vote9
    q11_*_psm6=none   q11_*_psm11=none   q11_*_tiles=all

**Model set.** At the best scale for each, mean error was 1.93 percent for
`fast`, 2.01 for `standard`, 2.09 for `best`, and 3.38 for the legacy
engine. The three LSTM sets sit inside the half-point margin the script
calls a tie. The legacy engine is worse at every scale and unusable at 1x
(44 percent).

**Scale.** 1x is poor for every set (4 to 6 percent). 2x, 3x and 4x are
within a quarter point of each other, and 2x, the present default, is best
for every LSTM set. Scaling to a 32-pixel capital from a first pass came
within a third of a point of 2x, never better, and costs a second read.

**Confidence.** Spearman 0.64 between a line's shortfall from 100 and its
error, over 2,304 lines. A per-line floor of 80 caught 187 of the 260 lines
over 10 percent error and flagged 105 of the 1,534 lines at or under 2
percent; a floor of 90 caught 255 and flagged 485.

**Coverage.** The share of ink pixels inside confidently read word boxes
was at least 0.999 on every text slide, including a title alone, and at most
0.14 on every other slide. The share of the region covered by word boxes
was 0.012 on the title-only slide and 0.015 on the diagram: it cannot tell
them apart.

**Frame choice.** On compressed video every strategy landed within an
eighth of a point: middle frame, sharpest of nine, agreement over five,
agreement over nine.

**A diagram's labels.** Reading the whole diagram slide, at either page
mode, returned the title and none of the five box labels, with either model
and no confidence floor. Reading the same slide as twelve overlapping tiles
at sparse mode returned all five.

## What it settles

Recorded in the proposal's decision log, with the tier that discriminated.

## To run it again

`ocr-reading/measure.sh`. It takes every path from the environment and
refuses to start without them, fetches the pinned models if they are
missing, and writes `ocr-reading/results-<date>.txt`. Each verdict line of
the committed transcript was reproduced by a second run.

## Not verified

Real captures. Everything here is synthesized. The noise that makes frames
differ is not a cursor, a scroll or an animation, which is what makes real
frames of one state differ; the tie in frame choice may not survive them.
The recording that set the body-size range is not part of this repository,
and no ground truth for it exists here, so it was not scored.

The model-set tie is on this material only: short lines of UI and document
text in four Windows fonts. Other scripts, other languages and other fonts
were not read.

Text heights outside 11 to 15 pixels at capture size were not drawn, which
is where scaling from the text might begin to matter.

The label finding rests on one diagram in two themes. Whether tiling
duplicates or splits lines on a page of ordinary text was not measured.

The confidence evidence is per line. The row the proposal writes is per
region; the floor for a region is not measured.
