# Measurement: whether a word list changes what Tesseract reads

Taken 2026-09-17 on the designated host, and taken again on 2026-12-21
after the sample lines were rewritten, for question 13 of
`doc/proposal/reading-pixels-and-describing-them.md`. The proposal's design
section said `--vocabulary` would go to Tesseract as `--user-words` and that
a `--user-patterns` option would take the shapes of an operator's
identifiers; the implementation did neither and the decision log did not
say why. Whether either moves the read is a fact about the recognizer on
this family's material, so it was measured, every candidate.

## What was run

`ocr-vocabulary/measure.sh` reads the same material as `ocr-reading.md`,
rendered by the same script: 24 stills of twelve screen-like lines in four
fonts at three sizes, light and dark, each clean and as the middle frame of
a noisy H.264 encoding; 2x enlargement, page segmentation mode 6, the three
English LSTM sets pinned in `ocr-reading/tessdata.tsv`, and the legacy
engine.

- The word list is every token of the truth, 87 words. That is the most a
  vocabulary could know; if it moves nothing, no operator's list will.
- The pattern file is six shapes in Tesseract's pattern language: an
  eight-digit parcel number, a lane code, a `tmp_` identifier, a date, a
  letter-digit pair, an underscored constant.
- Four candidates per set: no list, the words, the patterns, both.

Character error rate is edit distance over the length of the truth, with
whitespace folded, over all twelve lines and separately over the two lines
a list is written for: the one with a lane code and a parcel number, and the
one of confusable shapes. A candidate within half a point of no list is a
tie, the sibling's margin. Whether the output text changed at all, on how
many of the 48 images, is reported beside it: that is whether the engine
took the list, apart from whether it helped.

## What came back

    q13_words_fast=tie             q13_effect_words_fast=some
    q13_words_best=tie             q13_effect_words_best=some
    q13_words_standard=tie         q13_effect_words_standard=some
    q13_words_standard-legacy=tie  q13_effect_words_standard-legacy=some
    q13_patterns_*=tie             q13_effect_patterns_*=some
    q13_both_*=tie                 q13_effect_both_*=some

**Words.** Every engine took the list: the text changed on 29 to 37 of
the 48 images. Over all lines, mean error moved by a seventh to under three
tenths of a point, inside the tie margin: 1.93 to 1.78 for `fast`, 2.09 to
1.81 for `best`, 2.01 to 1.75 for `standard`. Over the identifier lines it
moved by about one point to one and three quarters with the LSTM sets:
8.97 to 8.01, 8.41 to 6.67, 8.31 to 6.64. Nothing got worse.

**Patterns.** The text changed on 5 to 9 images with the LSTM sets and the
error did not move: at most two hundredths of a point over all lines and a
tenth over the identifier lines. The legacy engine changed 39 images for
seven hundredths of a point the wrong way.

**Both.** The same as the words alone, within a few hundredths.

Tesseract wrote nothing to stderr about either file.

## What it settles

Recorded in the proposal's decision log, with the tier that discriminated:
the vocabulary goes to Tesseract as user words, and there is no
`--user-patterns` option.

## To run it again

`ocr-vocabulary/measure.sh`, with the environment `ocr-reading/measure.sh`
takes. It seeds its own venv, fetches the sibling's pinned models if they
are missing, renders the material into the sibling's work directory, and
writes `ocr-vocabulary/results-<date>.txt`. Each verdict line of the
committed transcript was reproduced by a second run.

## Not verified

Real captures, and a real operator's list. The list measured is the truth
itself, so the identifier figure is an upper bound: a list that names what
the screen does not show, or misses what it does, was not measured, and a
list that names a word close in shape to an unlisted one could pull a
correct read toward it. Other scripts and languages. Pattern shapes other
than the six written.
