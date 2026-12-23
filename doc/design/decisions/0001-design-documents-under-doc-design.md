# 0001. Design documents live under `doc/design/`, one document per unit

Date: 2026-09-09
Status: accepted
Proposal: `doc/proposal/design-documents.md`

## Context

The repository had proposals and no specification. Anyone wanting to know
what a tree held today reconstructed it from three accepted proposals and six
docstrings, and the answer depended on where they stopped reading. Publishing
makes that worse rather than better, because the audience stops being people
who can read the source.

## Decision

`doc/design/` holds a coordinating set -- what the family is, what it must do,
what counts as proof -- two contract documents for the tree format and the
command line, one document per tool, and one per shared package once the
consolidation has made those exist. Records live under `doc/design/decisions/`.

A set is a fixed section order inside one document per unit, not three
documents apiece. Each tool's document runs: what the format hides; what the
library refuses and what becomes a gap; the tree and this format's manifest
block; where the exit codes depart from the common contract; the bar its
cases hold it to; and what is not verified.

## Why

Three documents per unit would be eighteen files roughly two thirds
identical. These are not six systems. They are one contract with six format
readers behind it, and the contract has a home in the shared documents. A
per-tool requirements document would restate it, and a second copy is worse
than the first because it is free to drift.

The material largely exists already. The tool docstrings carry the format
hazards and the tree shape; the docstring at the top of each test module is a
per-tool verification plan filed in the wrong place.

## Consequences

The packaging plan's layout names a single `doc/design.md` and a
`doc/decisions/`. Both are superseded, and the amendment is recorded in that
proposal's addendum rather than by editing its body.

Documents for the shared packages wait for the consolidation, because until
then there is one module and three unconsolidated copies of it, and a set of
package specifications written now would describe a structure about to be
replaced.

## Alternatives

A single `doc/design.md`, which the packaging plan assumed. Adequate at this
size; it fails on audience, since the person integrating against a manifest
and the person adding a seventh extractor want different documents and giving
them one means both skim.

Docstrings as the specification, which is the status quo. They are good and
they are what `--help` prints, but a docstring cannot describe what is common
to six tools without being copied into all six, and six copies of a shared
description is how three of these tools came to hold three copies of the
shared module.

Documentation generated from source. The contract is not in the signatures;
it is in the bytes on disk after a run, which no generator reads.
