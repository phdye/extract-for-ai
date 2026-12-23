# extract-for-ai

## What this command is

Not an extractor. It takes files and folders, gives each file to the tool
that reads it, mirrors the folders into trees, skips what has not changed,
and leaves a map above the trees. It does nothing the eight tools cannot do
one at a time.

What it buys is the case none of them handles. A mirrored site waiting to be
imported holds ten `.docx`, two `.xlsx`, five `.html` and fifteen files that
are already text, in nested folders. Nothing walked that. What imported a
document was a written procedure a session followed by hand, one document at
a time: hash, copy, pick the tool, run it, compare digests. Each step was a
tool call somebody paid for.

## How it reaches a tool

As a process, through the tool's own command line, read back through
`--json`. Decision record 0008 carries the argument; the short version is
that in a checkout each tool has a virtualenv of its own built from its own
pins, so nothing can import two of them into one interpreter, and one
mechanism has to serve both the checkout and an installed distribution.

In an installed distribution that is `sys.executable -m
extract_for_ai.<module>`. In a checkout `bin/extract-for-ai` exports the
directory it sits in as `EXTRACT_FOR_AI_WRAPPERS` -- only where the caller
has not set it -- and the dispatcher runs the sibling wrapper.

## The extension table

Read off the tools. Every module declares `NATIVE`, and the three that
convert also declare `LEGACY`: `.doc`, `.xls`, `.ppt`. The dispatcher writes
no list of its own, because a second list is a list that drifts and the
failure it produces is a file reported as unreadable by a command that holds
the tool which reads it.

The modules are imported for those two names and nothing else. Each one's
third-party import sits inside the function that needs it, so importing a
module costs the standard library.

## The walk

Sorted, so two runs over one folder report in the same order and a diff of
two reports is about the documents. Symbolic links are not followed: a walk
that does leaves the paths it was given, and one that loops never finishes.
A directory whose name begins with a dot is not entered, and neither is one
that already holds a tree -- output is not input. Nor is one the caller
named with `--exclude`, by name and at any depth: not every directory under
a root is content, and the root's owner is the one who knows which. That
list goes to the map this command runs afterwards as well, so a directory
skipped here is not mapped either.

## Where the trees land

`--output DIR` names the root of a mirror. A file found at `<path>/sub/x.docx`
gets its tree at `DIR/sub/x/`: the dispatcher creates `DIR/sub` and passes it
to the tool as its `--output`. Without the option each tree lands beside its
source, which is what the tools do alone.

## Batches, and what happens when one dies

Each tool receives its documents in batches -- one batch per tool per
mirrored directory -- rather than one to a process.
`doc/design/measurement/dispatch-cost.md`: twelve documents cost 7,033 ms one
to a process and 1,928 ms in one, most of the difference being each process
importing its libraries again.

A batch that ends without a result for every document it was given has the
rest rerun one document to a process. So a document that exhausts memory
costs that document and not the eleven it travelled with, which is the
property the batching would otherwise give back.

## What a file no tool claims costs

It is reported as `no extractor`, listed under `unhandled` in the JSON
report, and under `--strict` it makes the run exit 5 -- for the reason a gap
does: the output does not hold it, and silence reads as absence.

## A collision is refused, not resolved

Two files that would land on one tree, `report.docx` beside `report.pdf`, are
both refused by name, and the rest of the run proceeds. Either alternative --
last writer wins, or an invented second slug -- puts a tree where a reader of
the other source expects to find theirs. The tools derive the slug and this
does not guess a second one.

`msg-extract` is outside this check: its tree is named for the message's
subject rather than the filename, so the dispatcher cannot know the slug
without opening the message. Two messages with one subject collide inside
that tool, where the reseed rule applies.

## `--jobs`, and why it is here and not in the tools

On the dispatcher alone, default 1. One place where processes race is one
place to get the wrapper warm-up and the report order right; eight tools each
carrying a pool, with a pool above them, is two answers to one question.

Before any parallel work every wrapper the run will need is started once,
alone, because a wrapper builds its virtualenv on first use and two first
runs of one wrapper would both build the same one into the same directory at
the same time.

The report keeps input order whatever finished first.

## One runner, and the ceiling it makes possible

Nothing here calls `subprocess.run`. The distribution has one runner,
`common.run_command`, because a timeout added at six call sites is a timeout
missing from the seventh, and `test_bounds.py` holds it to one -- which is
how the first draft of this command was caught starting processes without a
budget.

`--tool-timeout SECONDS` is the ceiling, per document in the batch, and it
defaults to 0. The family's rule is that work which can be unbounded carries
a ceiling with a documented default; here the thing that actually wedges is a
converter, and each tool already bounds its own. A wall clock at this level
would kill honest work instead: a recording takes minutes and a batch takes
that many times over. A batch that does run out of time has its documents
rerun one to a process, each with a budget of its own, so the document that
hangs is the one that is lost -- the same path a crash takes.

## Not verified

The dispatcher has not been run over a corpus of five hundred documents. The
batching measurement is twelve documents on one host on one day, and the
claim that a second run over an unchanged folder is a walk rests on the
`--if-changed` check happening before the parse, which is true for seven of
the eight tools and stated per tool in `doc/design/Command-Line.md`.
