# 0003. The shared half stays one module through the consolidation

Date: 2026-09-09
Status: accepted
Proposal: `doc/proposal/design-documents.md`

## Context

Three of the six tools carry their own copy of the console, the option
plumbing and the per-source loop, roughly two hundred lines apiece. The
consolidation phase merges those copies into the shared module, whose gate is
that nothing changes behavior.

Requiring a design document per shared package raised the question of how
many packages there are. The shared module is 544 lines today and lands near
600 once the converter helpers move in with it.

## Decision

The shared half stays a single module through the consolidation. Whether to
split it into a package is revisited afterwards, as its own step, with the
consolidated file in front of whoever decides rather than an estimate of it.

The design documents for the shared half are cut by contract rather than by
file: the console and volume levels, the option set and environment, the tree
and manifest, and the gap machinery. Four documents, stable whichever way the
files are eventually arranged.

## Why

The consolidation's whole value is a diff a reviewer can read as pure
de-duplication: three copies deleted, one import added, nothing relocated.
Folding a structural split into the same phase destroys that property, in the
one phase whose gate is that behavior did not change.

Six hundred lines is unremarkable for a single Python module by any standard
the language sets for itself.

Nothing outside the distribution imports the shared module, because the
family publishes console scripts and no Python API. So its internal shape is
permanently reversible, which means deferring the decision costs nothing and
taking it early buys nothing.

Letting a documentation requirement drive a code layout is the failure this
avoids. Documents pinned to module names churn whenever an internal seam
moves, and internal seams move precisely because nothing external holds them
still. Documents cut by contract do not.

## Consequences

The packaging plan's layout, which names a single `common.py`, stands
unamended on this point.

If the dispatcher is ever built it must import each tool's per-source worker,
which would be a genuine internal interface with more than one consumer, and
the first real argument for structure rather than tidiness. That reopens this
record rather than being settled by it.

## Alternatives

A package of several modules, split at the consolidation. The layering is
genuinely acyclic -- the gap machinery and path translation are leaves, the
tree and option code depend on the console, the per-source loop sits on top --
so the split would be clean rather than forced. It loses on the review
property above.

Deciding at the consolidation itself, with the seams demonstrated rather than
predicted. Nearly the same as what was chosen, and it was chosen in the form
that keeps that phase's diff legible.
