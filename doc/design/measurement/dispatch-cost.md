# Measurement: what a process per document costs a dispatcher

Taken 2026-09-17 on the designated host, for a decision in
`doc/proposal/one-command.md`: whether the dispatcher starts one tool
process for each document or one for each tool. Both are correct. The first
is simpler and isolates every document from its neighbors; the second is
worth its extra machinery only if starting a process is a large share of
the work, which is a fact about this host and these programs.

## What was run

`dispatch-cost/measure.sh` copies `test/fixture/pdf/pixels.pdf` twelve
times and reads the copies with `pdf-extract` from the checkout's `src/`,
in a venv of its own holding the pins `bin/pdf-extract` uses, with an empty
configuration file. One unmeasured run warms the caches. Then three timed
arms:

    start_only        twelve processes that print the version and exit
    one_per_process   twelve processes, one document each
    one_process       one process given all twelve documents

Both extracting arms must leave twelve trees. Both did.

## What came back

    start_only      1697 ms for 12 processes that print a version
    one_per_process 7033 ms, 0 failed
    one_process     1928 ms, exit 0

    verdict both_arms_wrote_every_tree=yes   (12 and 12 of 12)
    verdict batching_saves=more-than-a-fifth   (5105 ms of 7033)
    verdict process_start_share=more-than-a-fifth   (1697 ms of 7033)

Python 3.13.2 on Windows 11. A
second run minutes later gave 1693, 7150 and 1910 ms, the same three
verdicts.

## What it settles

A process per document costs about 590 ms here, against about 160 ms for a
document read inside a process that is already running. Only 140 ms of the
difference is the interpreter starting. The rest is each process importing
its PDF libraries again, which is why the saving is larger than
`start_only` alone predicts. It is 73 percent of the run.

So the dispatcher hands each tool its documents in batches, and splits a
tool's batch only as far as `--jobs` asks.

On the decision ladder the two arms tie until the end. A process per
document isolates a crash, which tier 2 "reliability" would prefer; a batch
that reruns whatever it left unread, one document to a process, isolates it
just as well. Nothing separates them after that until tier 7 "default",
where nearly four to one decides it. A folder of five hundred documents is
the case the command exists for.

## To run it again

    PYTHON=<a 3.12+ interpreter> LOGS=<a log directory> dispatch-cost/measure.sh

`COPIES` changes the count. The verdict words are what a rerun must
reproduce; the line between them is a fifth of the run, wide enough that a
loaded host moves the numbers without moving a word.

## Not verified

One tool only. `pdf-extract` imports two compiled libraries, which is the
expensive end of the family; `msg-extract` would show a smaller saving, and
`screencast-extract`, whose work is minutes of other programs, almost none.
The decision holds for the family because batching is never slower.

One host, and Windows, where starting a process costs more than it does on
Linux. Nothing here was run on Rocky Linux 8.

The documents are copies of one small file, so the arm that reads them in
one process also benefits from whatever the operating system cached after
the first. The warm-up run gives the other arm the same benefit for the
file's bytes, not for anything the libraries cache per process.

What happens to a batch when one document kills the process was not
measured. The proposal handles it by rerunning what the batch left unread,
one document to a process.
