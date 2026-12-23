# 0004. A description enters the tree from outside the run

Date: 2026-09-09
Status: accepted
Proposal: `doc/proposal/enhancements.md`, addendum of 2026-09-09

## Context

Some content in a document is not text and no parsing recovers it: a grouped
diagram with no text frame, a scanned page, an image carrying the only version
of a process. The tools record these as gaps, correctly and emptily.

Describing them means asking a model. The obvious route -- building that into
the package -- was eliminated on a documented restriction: a published package
cannot use a subscription login, and requiring an API key contradicts the
offline positioning that makes the family worth publishing at all.

## Decision

The package never calls a model. It opens no socket, reads no key, and carries
no backend.

A description is written into an existing tree, after the run that made it, by
something the operator invoked himself. The first such writer is a Claude
session already holding the corpus; the `--describe-command` hook is a second,
for an operator who wants one on his own machine.

The tree therefore owns a description record rather than a description
mechanism: a field keyed on the asset digest, carrying what wrote the text and
when, and three states -- never attempted, attempted and failed, written.

## Why

It makes the offline claim structural. Today the claim rests on a default; the
tool would reach the network only if switched on. With no caller in the
package the claim holds by construction, which is the stronger sentence and
the one worth having.

The read side costs nothing. A manifest already lists assets with
`kind: "image"`, which is the whole of what a later session must find.

The three states exist because nothing guarantees a description ever arrives.
A field that is simply absent conflates never asked with asked and failed, and
a reader a year later cannot tell an unfinished tree from a tree whose model
gave up. Absence has to be legible or it is not a record.

Keying on the asset digest is what makes the whole arrangement survive a
reseed: the description belongs to the bytes, not to the run.

## Consequences

Provenance is weaker for this writer than for the hook. A command is
reproducible; a session is not. The record claims only what it can -- that a
session wrote the text, when, and against which digest -- and invents nothing
beyond that.

The trigger is a convention. A tree cannot make a session happen. It can only
be unambiguous about what is still owed when one does.

Phase 16 splits: the record and its states first, the hook after.

## Alternatives

Pluggable backends -- a Claude adapter, an Ollama adapter, a local model.
Carries every backend's authentication shape and version drift inside a family
whose value is having almost no dependencies.

Descriptions inline in the body. Rejected on the family's central contract:
the tree never implies content it did not read.

A cache outside the tree, in a user-level directory. Survives a reseed, which
is the point of a cache, but a tree then stops being self-contained and a
stale entry outlives the run that made it.
