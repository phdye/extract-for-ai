# Ceilings

Read when: a run stopped short of the whole document, or you are pointing a
tool at something large and want to know what it will do.

## The ceilings that exist

    xlsx-extract   --max-cells N          [default: 5000000]
    pdf-extract    --max-pages N          [default: 10000]
    pptx-extract   --max-slides N         [default: 5000]
    accdb-extract  --rows N               [default: 0, meaning all]
    screencast-extract  --max-duration SECONDS  [default: 14400]

Tools that run another program carry one on time rather than size:

    --convert-timeout SECONDS             [default: 300]

`docx-extract` and `msg-extract` have no size ceiling. Zero lifts any of
the size ceilings.

`screencast-extract`'s ceiling is on time read. The row it writes names the
access `time beyond the duration ceiling`, and
`recording.sampling.seconds_read` says how far it got.

## Why they are options rather than constants

A document decides how much work it asks for, and a document arrives from
whoever sent it. The ceiling is the operator's statement about what one
document may cost this host, and the operator is the only party who knows.
A tool that guessed would be wrong in both directions.

## Hitting one is never silent

What was not read is recorded as a gap naming the ceiling and the option
that raises it, so a reader of the tree can tell a truncated document from a
small one. Under `--strict` the run then exits 5.

    xlsx-extract --max-cells 0 huge.xlsx     # read all of it
    pdf-extract --max-pages 50 --strict a.pdf   # exit 5 if it had more

`--max-cells` bounds the workbook rather than the sheet. A ten-megabyte file
can describe a sheet with more cells than the host has memory, and a run that
dies to the allocator says nothing about why.

## The conversion budget

Legacy `.doc`, `.ppt` and `.xls` go through LibreOffice first, and a call
to another program is the thing in the family that can hang. The default is
generous on purpose: a legitimate hundred-megabyte deck on a slow machine is
real, and losing it to an impatient ceiling would be worse than the wait. Exceeding the budget is exit
3, not a hang.

The conversion runs against a profile directory of its own, so it does not
misbehave while the invoking user has LibreOffice open — which on a Windows
desktop is most of the time.

`screencast-extract` applies the budget to each ffmpeg and Tesseract call.
Its speech recognizer gets the budget plus six times the recording's length,
its diarizer the budget plus twice.
