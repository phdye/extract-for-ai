# 0002. Every manifest carries `format_version`, one number for the family

Date: 2026-09-09
Status: accepted
Proposal: `doc/proposal/design-documents.md`
Specification: `doc/design/Tree-Format.md`

## Context

A wheel can be yanked. The trees it wrote cannot. Once a distribution is
published, `manifest.json` is parsed by code whose authors will never see this
repository, and the shape of a tree stops being an implementation detail.

Nothing in the manifest said which version of the format it was. The
packaging plan had no slot for one: it does not appear among that plan's
eighteen defects, in any of its phases, or in any of its verification
criteria.

## Decision

Every manifest opens with `"format_version": 1`, an integer, written first.

It advances when a reader written against the previous shape would be wrong,
and not when a field is added that such a reader ignores. A manifest carrying
no such key was written before the format was versioned; absence is not
version zero and nothing may read it as a number.

## Why

**Top level, not nested.** Prevailing practice for a format version is a
top-level scalar found early in the document, and burying one inside a
sub-object is unusual enough to be missed. There is also a correctness
argument: `generator` records who wrote the tree, and the format version is a
fact about the document rather than about its writer.

**An integer, not a date.** A format version is compared, not parsed.
Monotonic integers are what comparable formats use.

**One number, not six.** Six independent numbers over one shared contract is
how the shared parts drift, and a reader would have to learn which of the six
governs the field in front of it. A change to any tool's block advances it
for all six; a reader of one format seeing the number move consults the
changelog, which is a smaller cost than the alternative.

**Not `generator.version`.** That is the tool's version, and it answers a
different question in both directions. Two tools at different versions write
the same shape. One tool can change shape without its version moving.

## Consequences

This is the one part of the design-documents change that is not reversible,
which is why that proposal was written at all rather than the documentation
being added directly.

`docx-extract` imports the shared module for the first time, for the constant
alone.

Nineteen cases hold it: that the key is named, named first, and comes from the
shared constant rather than a per-tool literal, statically for all six; on the
manifests the six actually write; and on the constant's own type.

## Alternatives

No version at all, letting readers key off `generator.version`. Rejected on
the two-directions argument above. It is the alternative that costs nothing
today and cannot be recovered from later.

A version per tool. Rejected: six numbers describing one shared contract.

A JSON Schema instead of a prose contract. Deferred rather than rejected. It
is better for a machine and worse for the person deciding what a field means,
and the prose has to exist either way.
