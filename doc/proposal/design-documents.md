# Design documents, and a version on the format they describe

Status: accepted 2026-09-09
Date: 2026-09-09
Depends on: `doc/proposal/pypi-readiness.md`, accepted 2026-09-08
Amends: that proposal's repository layout and gate 18, both of which name a
single design document at the top of `doc/`; its Phase 9, which defers all documentation to a
point after packaging; and its phase table, which has no slot for the format
version

## Context and scope

This repository has proposals and no specification. The documents under
`doc/proposal/` record transitions; nothing records state. A reader who wants
to know what a tree holds today has to piece it together from several
accepted proposals, an addendum, and the tool docstrings, and the answer
changes depending on which of them they stop at.

Publishing changes who that reader is. Today the readers are the maintainer
and the sessions working for them, all of whom can read source. After an
upload, `manifest.json` is parsed by code written by people who will never
see this repository, and the shape of a tree becomes a compatibility surface
rather than an implementation detail. A wheel can be yanked. The trees on a
stranger's disk cannot.

This proposal settles what documents exist, where they live, what each is
for, and one change to the manifest that has to happen before the first
upload rather than after it.

## Goals

1. A reader with no history can learn what this family is, what one tool
   does, and what a tree holds, without opening a proposal.
2. The output tree and the command line each have one authoritative
   description. Neither is defined only by tool docstrings that happen to
   agree today.
3. Every manifest says which version of the format it is.
4. Adding a tool means filling in a known set rather than inventing one, and
   a missing document fails a checker rather than going unnoticed.
5. The proposals stop serving as the de facto specification, the role they
   are worst at: each is correct as of its own date and none is correct as
   of today.

## Non-goals

**Documenting how the tools work inside.** These documents describe the
contract a caller can hold a tool to, and the hazards of the format it
reads. Call graphs and module structure are readable from the source, which
is shorter than a document about it and cannot drift from itself.

**A machine-readable schema for the manifest.** JSON Schema is a plausible
successor and is not this change. The prose has to exist either way, because
a schema says a field is a string and never says what it means.

**Moving the proposals.** `doc/proposal/` stays where it is.

**A generated documentation site.** Sphinx, mkdocs and their kin solve a
problem this project does not have; nothing here has an API surface worth
generating.

**Shrinking the tool docstrings.** `--help` prints the docstring, and a
`--help` that says "see the documentation" is a worse `--help`. The
duplication between a docstring and a design document is real, and it is
accepted in exchange for a tool that explains itself with no network and no
repository.

## The design

### Three layers, under `doc/design/`

    doc/design/
      Architecture.md          what the family is, and where the line between
                               a tool and the shared half falls
      Requirements.md          what every tool must do; what none of them will
      Verification-Plan.md     the bar, the gates, and what counts as proof
      Tree-Format.md           the output tree and the manifest, in full
      Command-Line.md          the options, the environment, the exit codes
      tool/<format>.md         one per tool
      common/<package>.md      one per shared package
      decisions/index.md       and the records

The coordinating set is the first three. `Architecture.md` is a map over the
accepted proposals rather than a summary of them: where a proposal settles
something in detail, the section here says what the shape is and points at
it. `Requirements.md` carries the contract every tool keeps, which until now
lived only in the agent instructions and was invisible to anyone reading the
project on its own terms. `Verification-Plan.md` says what proof looks like,
and most of it is already written as the bar at the top of each test module.

`Tree-Format.md` and `Command-Line.md` are separate documents rather than
sections of `Architecture.md` because they are the two things a stranger
integrates against. A section inside a longer document is cited by anchor and
moves; a document has a name that survives being reorganized.

Every document ends with a section headed `Not verified`, naming what it
claims that nothing checks. A document with nothing to put there says so
explicitly.

### A set is a section order, not a file count

Each tool gets one document with a fixed section order:

1. What this format hides, and why extraction from it is reconstruction
2. What the library refuses, and which refusals become gap rows
3. The tree, and this format's block in the manifest
4. Where the exit codes or options depart from the common contract
5. The bar: what the cases certify, and what they deliberately do not
6. Not verified

The alternative, three documents per tool mirroring the coordinating set,
multiplies the file count and fills most of the new files with the same
sentences repeated per tool. These are not separate systems. They are one
contract with a format reader per tool behind it, and the contract already
has a home in the shared documents above. A per-tool requirements document
would restate it, and a second copy is worse than the first because it is
free to drift.

Most of this material exists. Sections 1 and 3 are in the tool docstrings;
section 5 is the docstring at the top of each test module, which is a
per-tool verification plan filed in the wrong place. This is largely a
relocation.

### The manifest says which format it is

Add one key naming the version of the tree format the run wrote.

`generator.version` does not answer this. It is the tool's version, which is
a different fact in both directions: two tools at different versions write
the same shape, and one tool can change shape without its version moving.
A reader that wants to know whether a manifest has the field it is about to
read would otherwise need a table mapping every tool's version history onto
format changes, maintained by someone who does not have it.

The version changes when a reader written against the old shape would be
wrong, and not when a field is added that such a reader ignores. Its exact
name and form are open below.

A tree written before this change carries no such key. Absent means "written
before the format was versioned", never version zero, and the documents say
so in those words.

### What ships

`doc/` belongs in the sdist and not in the wheel, stated in `pyproject.toml`
at Phase 7. A wheel is unpacked into a site-packages directory where nobody
reads prose; an sdist is what someone downloads to see how the thing works.

`README.md` is the long description and must stand alone. It may point at
these documents; it may not require them.

### Sequencing against the accepted plan

The common-package documents cannot honestly be written yet. The shared code
has not been consolidated, so package specifications written now would
describe a structure that Phase 5 is about to replace. They wait for it.

    now, before Phase 4     Tree-Format.md, Command-Line.md
    with Phase 4            the rename, inside those two documents
    after Phase 4           Architecture, Requirements, Verification-Plan,
                            and the tool documents
    after Phase 5           common/<package>.md
    Phase 7                 the sdist and wheel split

The two contract documents come first because they are what Phase 4's rename
edits, and because the manifest version belongs in `Tree-Format.md` on the
day it is added. The governing document moves in the same commit as the code
it governs.

## Alternatives considered

**A single design document at the top of `doc/`, as gate 18 has it.** Adequate at this size, and
it is what the accepted plan assumes. It fails on audience rather than on
length: the person integrating against a manifest and the person adding an
extractor want different documents, and giving them one means both skim. It
is also the shape that quietly becomes an index over its own sections.

**Three documents per unit.** Uniform, and it mirrors the coordinating set
exactly, which has some pull. Rejected on drift, as above.

**Leave the docstrings as the specification.** They are good, they are what
`--help` prints, and they are already maintained. But a docstring cannot
describe what is common to every tool without being copied into each, and
copying a shared description is precisely how shared code ends up in
several diverging copies.

**Generate documentation from the source.** The contract is not in the
signatures. It is in the bytes on disk after a run, which no generator reads.

**A JSON Schema for the manifest, instead of prose.** Better for a machine
and worse for the person deciding what a field means. Deferred rather than
rejected; if it lands, it lands beside `Tree-Format.md` and not instead of
it.

**No format version; let readers use `generator.version`.** Rejected on the
two-directions argument above. This is the alternative that costs nothing
today and cannot be recovered from later, which is why it is named here
rather than assumed away.

**A format version per tool.** Several independent numbers describing one
shared contract. The shared parts would drift apart, and a reader would have
to learn which number governs the field it is looking at.

## Cross-cutting concerns

**Compatibility.** The manifest key is additive; a reader that does not know
it is unaffected. Trees already written carry no key, and nothing may read
its absence as a version.

**The accepted plan.** Four amendments, recorded in the addendum to
`doc/proposal/pypi-readiness.md` rather than by editing its body.

Its repository layout names a single design file at the top of `doc/`, and a
records directory directly under `doc/`; both become the set above, with records under
`doc/design/decisions/`. Gate 18 changes with the first of those.

Its Phase 9 defers spec, decision records and changelog to a point after
packaging and CI. That holds for the coordinating set and the per-tool
documents. It does not hold for the two contract documents: one of them
governs the format version, which has to be in trees before anything is
published, and both are what the rename phase edits.

Its phase table has no slot for the format version, which appears in none of
its defects, phases or criteria. It lands with `Tree-Format.md`.

Its layout also omits `CHANGELOG.md` and `CONTRIBUTING.md`, which its own
Phase 9 names, and says nothing about what ships in the sdist.

**Material outside the committed tree.** Nothing under `doc/design/` may
name a path outside the committed tree. The agent instructions still have to
tell a newcomer that machine-specific facts live somewhere local, which pulls
the other way; see the open question below.

**Phase 4.** The rename touches both contract documents. They move in the
same commit as the constants, not in a follow-up.

**Rollback.** Deleting a directory, for the documentation half. The manifest
key is the half that is not free to undo once anything has been published,
which is why the two are proposed together rather than the documents alone.

## Verification criteria

1. `doc/design/` holds `Architecture.md`, `Requirements.md`,
   `Verification-Plan.md`, `Tree-Format.md`, `Command-Line.md`, and one
   document per tool.
2. A checker enumerates the tools from the tree and fails when a tool has no
   document; it is run by the suite, and has been seen to fail.
3. Every document under `doc/design/` ends with a `## Not verified` section.
4. Each tool document's headings match the six-section order, asserted by a
   test rather than by review.
5. No document under `doc/design/` names a path outside the committed tree,
   checked by the same rule that governs the rest of the committed tree.
6. From Phase 4 onward, no document under `doc/design/` uses a tool name or
   environment prefix that the rename retired.
7. Every manifest written by every tool carries the format version, checked
   by a test that runs each tool over its fixtures.
8. A manifest with no format version is read without error by whatever reads
   manifests, and is not reported as version zero.
9. `README.md` is intelligible with `doc/` unread.
10. `python -m build` produces an sdist containing `doc/design/` and a wheel
    containing no part of `doc/`.
11. `python3 -m pytest test -q` exits 0.

## Open questions

**The format version's name and form.** Settled: a top-level
`format_version`, an integer, written first, starting at 1. Prevailing
practice for a format version is a top-level scalar found early in the
document, and there is a correctness argument beside it: `generator` records
who wrote the tree, and the version is a fact about the document rather than
about its writer. Record 0002 carries the reasoning.

**Whether the shared half is one module or several.** Settled: one module
through the consolidation, revisited afterwards as its own step; the
documents for it are cut by contract rather than by file, so the answer does
not gate them either way. Record 0003.

**How the agent instructions point at local, machine-specific facts.** One
convention says no committed file names anything outside the tree; another
requires the agent instructions to send a newcomer to those facts. This
proposal writes around the conflict rather than settling it: `AGENTS.md`
says the facts live in notes outside the tree and names no path, which is
why criterion 5 is phrased the way it is.

**Whether a history directory under `doc/` is wanted**, as a home for narrative that has been
superseded but is worth keeping out of the design set. Not created for now;
nothing in `doc/` has been superseded yet.

**Whether the dispatcher, if built, gets its own tool document** or a
section in `Architecture.md`. It reads a mixed batch rather than a format,
so the six-section order does not fit it.
