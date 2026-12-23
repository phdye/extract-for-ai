# One command, from a folder to trees a reader can route

Author: Philip Dye
Date: 2026-09-17
Status: accepted 2026-09-17; implemented and landed. The map section is
amended by `doc/proposal/map-description.md`
Takes up, from `doc/proposal/enhancements.md` (deferred 2026-09-08): the
dispatcher, extents, reproducible trees, `--if-changed` and `--jobs`. The
rest of that proposal stays where its disposition left it.
Measured on: the designated host, in
`doc/design/measurement/dispatch-cost.md`

`extract-for-ai` should exist: one command that takes files and folders,
gives each file to the tool that reads it, mirrors the folders into trees,
skips what has not changed, and leaves a map above the trees so that a
reader finds the right one without opening any. Four of the deferred
enhancements are what make that command correct, and they land with it.
The fifth thing it needs, the map, was first proposed for a corpus's own
tooling rather than for this repository.

## Context

Each tool reads one kind of file and refuses the others with exit 2. Take
an illustrative shared folder, `team-handbook/`, holding a dozen `.docx`, a
couple of `.xlsx`, a few `.html` pages and twenty files that are already
text, in nested folders. Nothing walks that. Bringing such a folder into a
document corpus today is a procedure a session follows by hand, one
document at a time: hash, copy, pick the tool, run it, compare digests.
Each step is a tool call somebody pays for, and a real collection runs to
hundreds of documents of several types.

`enhancements.md` designed most of the answer on 2026-09-08 and was
deferred whole. Four of its sections belong to this command:

- the dispatcher itself;
- `--if-changed`, without which a second run over a large folder is a full
  re-extraction;
- `--jobs`;
- a timestamp that can be pinned, without which two runs never produce the
  same tree.

The last is also a defect today. `Requirements.md` says
`SOURCE_DATE_EPOCH` is honored; no line of `src/` reads it, and
`common.generator` calls `datetime.now()`. The consequence is that a
re-extracted tree always differs from the one before it.

A fifth section, extents, is what lets a reader budget before opening a
unit. `pdf-extract` and `msg-extract` record `characters`; the others
record nothing.

The map is new. Looking over a corpus of extracted trees showed that for
many of them the manifest is as large as the body, that many have a single
unit, and that one row per tree for the whole corpus is small enough to
read at once. A layer above the tree is what a reader with a question and
no tree in mind is missing. The first proposal for that layer put its
generator in the corpus's own tools. With one command owning the run, the
map belongs to the command: the run that writes the trees writes the maps,
and a stale map stops being something a gate has to catch.

## Goals

1. One command turns a folder of mixed documents into a mirrored folder of
   trees, and says for every file which tool read it or that none could.
2. A second run over an unchanged folder writes nothing.
3. Two runs with the same pinned timestamp produce identical bytes,
   manifests included.
4. A reader reaches the right unit through at most two small maps, and
   knows each unit's size before opening it.
5. The tools stay usable alone, and nothing the command does is
   unavailable to someone who runs them one at a time.

## Non-goals

**Filing originals, choosing a subject directory, committing.** Those are a
corpus's rules. This command reads where it is pointed and writes where it
is told.

**Front matter in the body, the `--describe-command` hook, virtualenv
reaping, the entity-resolution case, new formats.** All remain in
`enhancements.md`. Front matter in particular changes every body in every
corpus, and nothing here needs it.

**Summaries in the map.** No program here can write one, and a
model-written sentence is a claim. The map carries what documents say of
themselves.

**Concurrency inside a tool.** One place runs things in parallel.

## The design

### The command

    extract-for-ai [options] <path>...

A path is a file or a directory. A directory is walked in sorted order,
symbolic links not followed; a directory holding a marker is a tree and is
not entered, nor is one whose name begins with a dot.

Each file is matched by its extension, lowercased, against a table built
from the tools themselves: every module already declares `NATIVE`, and
gains `LEGACY` for the formats it converts first, `.doc`, `.xls`, `.ppt`.
The dispatcher writes no list of its own, so a new tool joins by existing.

A file no tool claims is not an error and is not silence. It is reported as
`no extractor`, listed in the `--json` report under `unhandled`, and under
`--strict` it makes the run exit 5, for the reason a gap does: the output
does not hold it.

Two files that would land on one tree, `minutes.docx` beside
`minutes.pdf`, are both refused by name with exit 1. The tools derive the
slug, and the dispatcher does not guess a second one.

### How a tool is run

As a process, through its public command line, read back through `--json`.

In an installed distribution that is `sys.executable -m
extract_for_ai.<module>`. In a checkout each tool has a virtualenv of its
own with its own pins, so nothing can import two of them into one
interpreter; `bin/extract-for-ai` exports the directory it sits in, and the
dispatcher runs the sibling wrapper. Before any parallel work it runs each
wrapper it will need once, alone, because two first runs of one wrapper
would both build the same virtualenv.

Decision 0003 said a dispatcher would have to import each tool's
per-source worker, and that this would reopen the question of one shared
module. It does not arise. The dispatcher's only interface to a tool is the
one every other caller has.

Each tool receives its documents in batches and not one to a process.
`doc/design/measurement/dispatch-cost.md` measured twelve documents at
7,033 ms one to a process and 1,928 ms in one, most of the difference
being each process importing its libraries again. A batch that ends
without a result for every document it was given, because one of them
killed the process, has the rest rerun one document to a process, so a
crash costs the document that caused it.

Options the tools share pass through: `--force`, `--dry-run`, `--strict`,
`--redact`, the volume flags, `--color`, `--if-changed`, `--timestamp`.
Options that belong to one tool do not, and need not: each tool reads its
own layered configuration files and its own environment, which is what
they were built for. The dispatcher has the same, under `extract-for-ai`
and `EXTRACT_FOR_AI_`.

### Where trees land

`--output DIR` names the root. A file found at `<path>/sub/x.docx` gets its
tree at `DIR/sub/x/`: the dispatcher creates `DIR/sub` and passes it to the
tool as `--output`. Without the option each tree lands beside its source,
as the tools do alone. A corpus that keeps originals in one place and
trees in another is this layout, which such a corpus would call
`mirrored`.

### `--if-changed`

On every tool, and so on the dispatcher. A tree is left alone when its
marker names this tool, its manifest parses, `source.sha256` equals the
source's digest, `generator.version` equals the running version, and
`generator.settings` equals the settings this run would use.

`generator.settings` is new: the settled value of every option that
changes what a tree holds, where it differs from the default. Volume,
color, output, `--force`, `--dry-run`, `--json` and the configuration
options are not among them. A redaction pattern is recorded as its SHA-256,
since the pattern is often the secret.

A skipped document is reported as `unchanged`. `--force` wins over
`--if-changed`. The reseed rule is untouched: a tree that is rebuilt is
rebuilt whole.

### A timestamp that can be pinned

`--timestamp WHEN`, seconds since the epoch or ISO 8601, with
`<NAME>_EXTRACT_TIMESTAMP` and the key `timestamp`. Below those in
precedence sits `SOURCE_DATE_EPOCH`, the variable other build tools already
set, and below that the clock. `generator.generated` stays in the manifest
either way.

This makes the sentence in `Requirements.md` true. The idempotency cases
stop setting one field aside and compare whole trees.

### `--jobs N`

On the dispatcher alone, default 1. Up to N tool processes run at once; a
tool's batch is split only as far as that asks. The report keeps input
order whatever finished first.

### Extents

Every unit entry carries `characters`, the length of its markdown file's
text as written, and the format block carries their sum for the body.
`pdf-extract` and `msg-extract` already write the key with a nearby
meaning, the length of the text they extracted; they move to the shared
one. Characters and not bytes: a character count does not change when a
checkout converts line endings, and a byte count recorded in a manifest
would.

Divide by four for tokens, to first order, for English prose.

### The map

`extract-for-ai-map`, a second console script, run by the dispatcher at the
end of every run that wrote or skipped a tree, and usable alone over trees
the tools wrote one at a time.

    extract-for-ai-map DIR           write MAP.md here and below
    extract-for-ai-map --check DIR   write nothing; exit 1 naming each map
                                     that is missing, stale or unwanted
    extract-for-ai --no-map ...      extract without it

`DIR/MAP.md` lists the directories below it that hold anything: path,
trees, other files, characters in all bodies. Each such directory's
`MAP.md` has two tables, either omitted when empty.

Trees: slug, title, body path, characters in the body, units, characters in
the largest unit, gaps. In an illustrative pair, a reader who sees one unit
of about a thousand characters opens the body, never the manifest; one who
sees two hundred units opens the manifest next.

Files: every other file, by name and size, with the first heading of a
`.md`. A corpus that keeps authored notes or text originals beside its
trees has them routed to as well.

The title is the body's first heading. It has to be, since a usable title
is in the manifest of only a small minority of trees; where the heading is
what Office writes for a document nobody titled, the slug stands in. The
map counts characters itself and does not read them from the manifest, so
it is right for a tree written by any release.

A map opens with a comment line saying what wrote it, then three lines
telling a reader the order to read in. A `MAP.md` without that first line
is someone's document: it is refused, exit 1, unless `--force`. A directory
that no longer holds anything loses the map written there. No clock, no
absolute path, sorted rows.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder.

1. The dispatcher runs tools as processes. Tier 1 "correctness": in a
   checkout the tools cannot share an interpreter, and one mechanism has to
   serve both launchers.
2. Batches, with the unread remainder rerun singly.
   `doc/design/measurement/dispatch-cost.md`, 2026-09-17: 7,033 ms against
   1,928. The two tie through tier 2 "reliability" once the rerun exists;
   tier 7 "default" takes the faster.
3. The extension table is derived from the tools. Tier 2 "reliability": a
   second list is a list that drifts, and the failure is a file silently
   reported as unreadable.
4. An unclaimed file is reported, and counts under `--strict`. Tier 1
   "correctness", from the family's own rule that silence reads as absence.
5. A slug collision refuses both files. Tier 1 "correctness": either
   alternative, last writer wins or an invented slug, puts a tree where a
   reader of the other source expects to find theirs. It is rare in
   practice; a check over one real collection found none, and was not
   recorded.
6. `--if-changed` compares digest, version and settings. Digest alone
   leaves every tree looking current after an upgrade; digest with version
   skips a document whose options changed. Tier 1 "correctness" for both
   eliminations. Recording the settings also serves tier 5
   "diagnosability", since a tree then says how it was made.
7. `--timestamp` above `SOURCE_DATE_EPOCH` above the clock. The family's
   rule gives every environment setting an option; the standard variable
   keeps working for callers who already set it. Tier 6 "flexibility", at
   no cost above.
8. `--jobs` on the dispatcher only. Tier 3 "robustness": one place where
   processes race is one place to get the wrapper warm-up and the report
   order right.
9. `characters`, as written to the unit file. Tier 2 "reliability" over
   bytes, for the line-ending reason; tier 7 "default" for counting the
   file a reader will open over the text before its heading.
10. The map generator lives here, not in a corpus's own tooling. Both are
    correct. Tier 2 "reliability": a map written by the run that wrote the
    trees cannot be forgotten, and one generator serves every corpus. What
    a corpus-side version could add, a provenance column from its own
    conventions, its own tools already report.
11. A second console script for the map, not a mode of the first. Tier 3
    "robustness": `extract-for-ai map` would make a folder named `map`
    ambiguous, and `--check` has nothing to do with extracting.

## Alternatives considered

**Import each tool's worker and call it.** Faster still, and no JSON to
parse. It cannot work from a checkout, it makes a second consumer of an
internal function, and one document that exhausts memory ends the run for
every other.

**Put `--jobs` and the walk into each tool's own loop**, as
`enhancements.md` first had it. Then every tool carries a process pool and
the dispatcher carries another. A folder of one format is
`extract-for-ai folder/`, which costs the same.

**Leave the dispatcher out and script it per corpus.** That is today. The
script is a procedure followed by hand, its cost is paid again on every
import, and the second corpus writes it again.

**Make trees reproducible by dropping `generated`.** `enhancements.md`
settled this: a diagnosis wants the field.

**Write the map only from manifests.** Looked at and not possible: the
titles are not there.

**Join recorded links between trees in the map.** Looked at over a real
collection: the links recorded in its trees named no file any tree was
made from.

## Cross-cutting

### Compatibility

Additive throughout. `generator.settings` and `characters` are new keys a
reader of version 1 ignores, so `format_version` stays. `characters` in the
two tools that have it may shift by whatever the unit file adds around the
text, a number `Tree-Format.md` never promised. `MAP.md` is a new file
outside every tree. Two names join PATH.

### Migration

None is forced. Existing trees lack `generator.settings`, so the first
`--if-changed` run rebuilds them once; after that an unchanged folder is a
walk. A corpus that commits its trees sees one deliberate diff.

### Idempotency

Goal 2 and goal 3 are the property. The map is a function of the files
under it.

### Failure

A tool's exit code is reported for each of its documents; the run's is the
worst. A tool that is not installed, or whose extra is missing, fails its
documents with the message the tool already prints, and the rest of the
run proceeds. A map that cannot be written is exit 1 after the trees are
safely down.

### Security

The walk never follows a link and never leaves the paths it was given. Tool
processes are started from a list, never through a shell. The map reads
headings from bodies the tools wrote; it treats them as text and escapes
the pipe character.

### Dependencies

None. The dispatcher and the map need the standard library only.

## Verification criteria

1. Over a folder holding one fixture of each supported type in two
   subfolders, with a `.txt` and a `.one` beside them, `extract-for-ai
   --output OUT` writes one tree per supported file at the mirrored path,
   names the tool for each, reports the other two as `no extractor`, and
   exits 0; with `--strict` it exits 5.
2. A second run with `--if-changed` writes no file, reports every document
   `unchanged`, and leaves every mtime under `OUT` as it was.
3. After one source changes, only its tree is rewritten. After one tool's
   configuration file changes an option that affects output, only that
   tool's trees are.
4. With `--timestamp 0`, and separately with `SOURCE_DATE_EPOCH=0`, two
   runs into two roots produce identical bytes, `diff -r` clean. With both
   set, the option wins.
5. `minutes.docx` beside `minutes.pdf` refuses both by name, exit 1, and
   extracts the rest.
6. `--jobs 4` over twelve documents yields the same trees and the same
   report order as `--jobs 1`.
7. A fixture tool that kills its process on one named document loses that
   document alone; the others in its batch have trees.
8. Every unit entry in every tool's manifest carries `characters` equal to
   the length of the file it names, held by `test/test_conformance.py`.
9. `extract-for-ai-map` over `OUT` writes a root map and one per folder;
   rows match the trees; a second run changes no byte; `--check` exits 0,
   and exits 1 after a tree is added, removed or retitled.
10. A hand-written `MAP.md` is refused without `--force`. A folder emptied
    of trees loses its generated map.
11. From a checkout, `bin/extract-for-ai` runs the sibling wrappers; from
    an installed distribution, the console entry runs the modules. Both
    suites are green on the designated host, logged.
12. `Requirements.md`, `Tree-Format.md`, `Command-Line.md`,
    `Architecture.md`, a page for each new command under `doc/design/tool/`
    and `doc/ai/cli/tool/`, and decision records for the dispatcher and the
    map move in the same commits as the code; `ai-docs-check` passes.
13. Outside this suite: over a real collection of originals, one command
    reproduces that collection's trees at the mirrored paths, and a second
    run is a walk.

## Implementation plan

1. The pinned timestamp. It is a defect against a stated requirement, it
   is small, and criteria 2 to 4 cannot be written without it.
2. `generator.settings`, then `--if-changed` on the tools.
3. `characters`, with the conformance case.
4. The dispatcher: table, walk, mirroring, batches, the rerun, the report.
5. `--jobs`, with the wrapper warm-up.
6. The map.
7. The documents, each with the code it describes; then the release.

## Open questions

None needs the operator. One consequence needs saying aloud: decision 10
reverses an earlier proposal, made the same day, to put the map in a
corpus's own tooling. That draft is amended to the part the corpus still
owns.

## Decision log

2026-09-17. Drafted, on the question of whether importing a folder of
mixed documents needed an orchestrator. It did, and `enhancements.md` had
designed most of one nine days earlier.

2026-09-17, accepted, and implemented in one session. The decisions the
implementation had to settle, with the tier that discriminated, in the order
they arose.

**Scope.** The acceptance named four documents. Two are proposals to
implement -- this one and `large-sheets.md` -- and two are the context they
rest on: `enhancements.md`, whose own status line and whose addendum of this
date say that everything not taken up here stays where its disposition left
it, and the earlier map proposal, which was not reachable from this
repository. Tier 1 "correctness" eliminates the wider reading: implementing
the rest of `enhancements.md` would reverse the operator's recorded
deferral and would build items whose own questions that proposal leaves
open, which the change-design process forbids before a decision. The map's
design is here in full, so nothing was lost by not reading the draft it
supersedes.

**Where `--if-changed` asks its question.** As soon as the destination is
settled, and before the document is opened. Every tool but one derives its
slug from the filename, so the check costs a stat and a digest; a check at
write time would have met criterion 2 while leaving a second run over a
large folder a full re-parse that writes nothing, which is the cost the
option exists to remove. Tier 2 "reliability" against a
correct-but-pointless placement. `msg-extract` is the exception and is
later than the rest: its tree is named for the message's subject, so the
message must be open before the destination is known. Opening a `.msg` is
cheap; writing the tree is not.

**A path or a pattern in `generator.settings` is a digest.** Four candidates:
the value verbatim, its basename, its digest, or nothing. Tier 1 discards
the value verbatim -- the family's own rule keeps host paths out of a
manifest, which is why `source` carries `filename` and never `path`, and a
path under another key is the same lie. Tier 1 also discards leaving them
out: `--tessdata` and `--model-path` name data that changes the text a tree
holds, so a tree written under a different one is not current, and a missed
rebuild is a stale tree reported as fresh. A basename discriminates no
better than a digest and leaks half the path. The cost is a rebuild when a
converter moves, which is unnecessary rather than wrong.

**`--strict` is not in `generator.settings`.** Tier 1, from the option's own
help text: the gaps reach the manifest either way and it decides only the
exit status. `--timestamp` is in, by the same test read the other way: it
decides a byte of every manifest.

**The timestamp and the settings are settled once and read, not passed.**
`run()` pins both after `settle`, and `generator()` reads them. Threading
them through every tool's manifest builder would let a tool forget one and
fall back to the clock silently, which is the failure this replaces. Tier 2
"reliability". A tool that goes around `run()` gets today's behavior.

**A collision refuses the pair and the run continues.** The design section
said both files are refused; criterion 5 also says the rest is extracted.
The criterion is the checkable statement, so it governs. One pair of names
must not cost a whole folder.

**A defect found on the way, and repaired at its root.** Two pinned runs of
one deck differed by a second in `core_properties.modified`. python-pptx,
python-docx and openpyxl each synthesize a core-properties part stamped with
the clock when a package carries none, and all three tools asked the library
and recorded what it invented -- a manifest reporting, as the document's own,
a modification time the document never had. Wrong before it was unstable.
The package is asked instead of the library. Reproduced on demand, watched
red with the guard disabled, and kept as
`test/test_reproducible.py::test_a_package_with_no_core_properties_records_none`
with a control beside it. Recorded in `Tree-Format.md` and `Requirements.md`
as a rule rather than as a bug fixed.

**Deviation from the change-design process: one commit per logical phase.**
The first six steps of the plan were built before any of them was
committed, and the edits to `common.py` interleave across four of them, so
they land as one commit naming each. The remaining work -- large sheets,
then the documents -- is committed separately. Recorded here rather than
absorbed silently.

2026-09-18. The map section is amended, not here but in
`doc/proposal/map-description.md`. The map row was reviewed against what a
reader unfamiliar with the corpus could do with it, and a look over real
trees found the title empty, or the slug again, in most of them. The row
gains a description read from the body or from a sidecar; everything else
in the section stands.
