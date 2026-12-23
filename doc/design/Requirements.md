# Requirements

What every tool must do, and what none of them will.

This is the contract every format keeps, and the one the seventh,
screencast, was held to on arrival. It lived in `AGENTS.md`, where it was
invisible to anyone reading the project on its own terms.

## Must

**Say what was not recovered.** Every manifest carries `gaps`, present and
empty on a clean run. A tool that cannot record a loss is not finished.

**Never imply content it did not read.** A tree holds what the document held.
An absent section is an absent section, not a rendering of nothing.

**Write one tree per document**, named for the document, reseeded whole on
every run. Nothing in a tree is incremental, so nothing in it can be stale.

**Carry the four core keys**, from `manifest_core` and not by hand:
`format_version`, `generator`, `source`, `gaps`.

**Write a marker** naming the tool and the body file. It is the one file a
tree is guaranteed to have; a manifest can be absent or unparseable.

**Refuse a tree it did not write**, without `--force`, and refuse a
destination that is a symbolic link under any circumstances.

**Accept the common option set** and document every option it accepts in its
own `Usage:` block. The documented set and the accepted set are compared by a
test, in both directions.

**Use the common exit codes.** 0 success; 1 general failure; 2 usage; 3 a
converter was needed and missing or failed; 4 the document would not parse;
5 gaps were recorded, under `--strict` only.

**Continue the batch.** One unreadable document does not take the run down.
The run reports the worst exit code it saw.

**Bound what one document may cost.** A tool that can be asked for an
unbounded amount of work carries a ceiling on it, as an option with a
documented default, and records a gap when it bites.

**Translate paths it is handed.** The tools run on a native interpreter and
are often called from a POSIX-emulating shell.

## What the two commands beside the tools must do

`extract-for-ai` and `extract-for-ai-map` are not extractors and keep no
part of the contract above that does not apply to them.  What they owe:

**Do nothing a tool cannot do alone.** The dispatcher's only interface to a
tool is the command line every other caller has.  A person running the eight
tools one at a time can reach every result it produces.

**Name the tool that read each file**, per file, in the report.  A batch that
says only that eleven of twelve succeeded is a batch nobody can debug.

**Report a file no tool claims** rather than passing over it, and count it
under `--strict`: the output does not hold that file, and silence reads as
absence.

**Refuse a collision rather than resolving one.** Two files that would land
on one tree are both refused by name, and the rest of the run proceeds.

**Write a map that is a function of the files below it.** No clock, no
absolute path, sorted rows, counted from the files rather than read out of
the manifests.  A `MAP.md` the tool did not write is somebody's own document
and is refused without `--force`.

**Be deterministic.** Two runs over the same document produce the same tree,
the manifest included.  The one field that cannot be a function of the source
is `generator.generated`, so it can be pinned: `--timestamp WHEN` on every
tool, with its environment counterpart and its configuration key, and
`SOURCE_DATE_EPOCH` below those.  With none of them set the field is the
clock, which is what a diagnosis wants and what the option exists to
override.

This was a claim before it was true.  Until 2026-09-17 nothing in the package
read `SOURCE_DATE_EPOCH` and the field came off `datetime.now()`, so an
extracted tree could not be committed beside the document it came from
without a diff on every regeneration.

**Record only what the document says.**  A property the source does not carry
is absent from the manifest rather than defaulted.  This is not abstract: all
three OOXML libraries synthesize a core-properties part, stamped with the
clock, for a package that has none, and the manifest reported it as the
document's own modification time.

**Say how it was made.** `generator.settings` carries the settled value of
every option that changes what the tree holds, where it differs from the
default -- so a tree answers "would this run write something else?" without
the run.  A path or a redaction pattern is recorded as its digest: a path is
a fact about the extracting machine, and a pattern is often the secret.

**Say what a unit costs to read.** Every unit entry carries `characters`, the
length of the file it names as written, and the format block carries their
sum.  A retrieval layer deciding what to pull into a context window is the
reader this family exists for, and it should not have to open every file to
size it.

**Leave a current tree alone when asked.** `--if-changed` skips a document
whose tree this tool wrote, at this version, from a source with this digest,
under these settings.  `--force` wins over it.

## Must not

**Open a socket, fetch a model, or need an API key.** The default path
reaches nothing. This is what makes the family installable in environments
where the alternatives are not permitted at all, and it is not negotiable for
convenience.

A model that runs locally, from weights the operator put on disk, through a
program the tool starts like any other converter, is inside this rule;
`screencast-extract` runs two. A missing weights file is exit 3 naming its
path, never a download. Decision 0005 records the reading, and decision 0004
the part that stays absolute: the package never asks a model to describe
anything.

**Put anything a machine guessed in the body.** If a description is ever
written into a tree, it goes in its own field with what produced it and when.
What a document said and what something inferred do not share a field.

Text a program reads off the source -- OCR of a frame, a speech recognizer's
transcript -- is not a guess in this sense. The same program over the same
bytes gives it again, so it is extracted content and it is in the body, where
the tree says which program produced it. A description of what a picture
shows is not, and stays out.

**Depend on anything in the base install.** Each format's libraries live in
that format's extra.

**Run a shell.** Every subprocess is a list of arguments.

**Start a process without a timeout.** There is one place that starts
processes and it cannot be called without one.

**Let a document-supplied name become a path.** Names are sanitised, and a
name that cannot be made safe is replaced with a generated one while the
manifest records what the document called it.

**Fail silently.** A tool that exits non-zero says why on stderr.

## May

Add a block to the manifest named for its format, holding whatever only that
format has. Nothing tries to reconcile these across tools.

Add options of its own, following the same rules as the common set.

Write `assets`, where the format has any.

## Not verified

"Never imply content it did not read" is the whole point and is not
mechanically checkable; the conformance suite checks that the gap machinery
is present and shaped correctly, not that every loss reaches it.

Determinism is asserted for two consecutive runs on the same host, which is
weaker than reproducibility across hosts. Nothing checks that a tree built on
Linux matches one built on Windows.

Determinism is unchecked for `screencast-extract`: two runs of its speech
models over one recording are expected to agree and nothing asserts it.

The exit-code table is asserted per tool for the codes each tool can produce,
and no case produces 5 for every tool.
