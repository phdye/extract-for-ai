# Measurement: the default speech model

Taken 2026-09-15 on the designated host, for the question the screencast
proposal left open: whether `screencast-extract` transcribes with `large-v3`
or with `small` when `--model` is not given.

This measurement was made over a private document corpus: one recorded
meeting and a vocabulary of terms spoken in it. Neither is public, so the
page records the rule and the outcome and none of the figures, and a rerun
from this repository is not possible.

## The rule, fixed before the run

Flip the default to `small` if both hold:

- at most two of the terms `large-v3` recovered at least once are never
  recovered by `small`, and
- `small` recovers at least 90 percent as many occurrences of the terms as
  `large-v3` does.

The terms are the vocabulary the `large-v3` run was given: names, product
terms and acronyms known to be spoken in the recording.

## What was run

One recording from that corpus, mixed to 16 kHz mono. `small` through
`faster-whisper` 1.2.1, int8, English, beam 5, voice activity filtering with
500 ms minimum silence, word timestamps, no conditioning on previous text,
and the vocabulary as the initial prompt: the settings the `large-v3`
transcript was produced with, by the same library. Each transcript was
searched for each term as a whole word, ignoring case.

## What came back

The first condition held and the second did not: `small` lost no more than
the allowed number of terms, but recovered well under 90 percent of the
occurrences `large-v3` did.

## What it settles

`large-v3` stays the default. Tier 1 "correctness" of the decision ladder: a
transcript that loses a substantial share of the names the meeting was about
is wrong in the one way this tool cannot record as a gap, since nothing on
the screen witnesses speech. The wall clock `large-v3` costs is visible and
`--model` trades it away.

## Not verified

The comparison ran under `faster-whisper`, not under the whisper.cpp program
the tool runs, because the `large-v3` transcript it compared against was
made that way. The weights are the same model; the decoders are not, and the
two could rank differently.

Most of the terms were recovered by neither model, so the result rests on a
handful of terms and one recording.
