# 0009. The run that writes the trees writes the maps

Date: 2026-09-17
Status: accepted
Proposal: `doc/proposal/one-command.md`

## Context

A tree says everything about one document and nothing about which document to
open. A reader arriving with a question and no tree in mind has to open trees
to choose between them, and the manifest is the expensive way to do that: in
a measurement over a private document corpus, a good share of the manifests
were at least as large as the bodies they described.

A map above the trees answers that, and it was first proposed for the corpus
that consumes the trees rather than for the family that writes them. Both
places are correct. Only one of them can keep the map current without a gate.

## Decision

`extract-for-ai-map` ships here, as a second console script, and the
dispatcher runs it at the end of every run that wrote or skipped a tree.
`--no-map` turns it off; `--check` reports a map that is missing, out of
date, or left behind by content that has gone.

It counts characters from the files themselves rather than reading them out
of the manifests, so a map is right for a tree written by any release.

## Why

A map written by the run that wrote the trees cannot be forgotten, and a
stale map stops being something a gate has to catch. That is reliability, and
it is the only thing separating two otherwise correct homes.

One generator serves every corpus. What the corpus-side version could have
added -- a provenance column from its own conventions -- its own tools
already report.

A second console script rather than a mode of the first: `extract-for-ai map`
would make a folder named `map` ambiguous, and `--check` has nothing to do
with extracting.

Titles are the reason the map reads bodies at all. They are not in the
manifests: in the same measurement, few trees carried a usable title. So the map takes
the body's first heading, and falls back to the slug where that heading says
no more than the slug already does -- which is what Office writes for a
document nobody titled.

## Consequences

`MAP.md` is a new file outside every tree, so nothing about the tree format
moves and `format_version` stays where it is.

A `MAP.md` this tool did not write is somebody's own document: it is refused
rather than replaced, unless `--force` says otherwise, by the same rule that
stops a tool reseeding a directory it did not create.

A map is a function of the files below it -- no clock, no absolute path,
sorted rows -- so two runs write the same bytes and a committed map diffs
only when the trees do.

This reverses, for the generator's location, an earlier draft that put the
map on the corpus side. That draft is amended to the part the corpus still
owns.

## Alternatives

**Write the map only from the manifests.** Measured and not possible: the
titles are not there.

**Join the recorded links between trees into the map.** Measured over the
same private corpus: none of the recorded links named a file any tree was made
from.

**Summaries in the map.** No program here can write one, and a model-written
sentence is a claim. The map carries what documents say of themselves.
