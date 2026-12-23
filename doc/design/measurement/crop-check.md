# Measurement: whether a treated read ever covers less than a whole read

Taken 2026-09-17 on the designated host, for question 14 of
`doc/proposal/reading-pixels-and-describing-them.md`. The proposal's design
section said a cropped read whose coverage falls far below the whole-frame
read of the same state would be re-read whole; the implementation reads
each state once, with its treatment, and the decision log did not say why.
Whether the case arises is a fact about the reader on captured frames, so
it was measured on the frames the suite has.

## What was run

`crop-check/measure.sh` reads the eight committed screencast fixtures,
`test/fixture/screencast/*.mp4`, through the package itself: the states are
the ones `screencast-extract` finds, each read once with the treatment the
tool applies -- an Office window cropped to its document, a dark frame
inverted, anything else whole -- and once more whole, with no crop and
inversion decided by the frame's own luminance. For every treated state the
two ink coverages and confidences are printed side by side. A treated read
is *far below* the whole read when the whole read covers at least a quarter
more of the ink.

## What came back

    q14_agreed=none      q14_deck=none       q14_diagram=none
    q14_over=none        q14_redact=none     q14_retention=none
    q14_under=none       q14_voices=none
    q14_treated_below_whole=never

Thirty-three states, 29 cropped, one inverted, three whole. No treated read
fell far below its whole read; the widest gap was three hundredths, on the
deck's slides, where both reads cover under a third of the ink because the
slide is mostly picture. On the `over` fixture the cropped read covered
more than the whole read on every state, by a hundredth and a half, which
is what the crop is for. The one inverted state had no ink to cover either
way.

## What it settles

Recorded in the proposal's decision log, with the tier that discriminated:
no second read. The coverage and treatment in every state's `ocr` block are
the evidence an operator would need to see the case if a real capture
produces it.

## To run it again

`crop-check/measure.sh`. It takes Tesseract, ffmpeg, an interpreter and a
log directory from the environment, reads the fixtures and the package from
the checkout it sits in, and writes `crop-check/results-<date>.txt`. Each
verdict line of the committed transcript was reproduced by a second run.

## Not verified

Real captures. The fixtures are drawn by one painter at one size, and the
crop fractions were measured on one recording; a window laid out otherwise
-- a collapsed ribbon, a second rail, a different resolution -- is where a
crop could miss the document, and no such frame is in the suite. Coverage
compares ink inside words; a crop that reads the right region at a worse
confidence would not show here as a gap.
