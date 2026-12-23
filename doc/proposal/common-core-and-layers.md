# A common core, and the layers beneath it

Status: accepted 2026-09-11, with the implementation plan that schedules
its phases
Date: 2026-09-10
Depends on: `doc/proposal/pypi-readiness.md`, accepted, through Phase 5b
Supersedes on one point: the compatibility section of
`doc/design/Tree-Format.md`, which at the time permitted the divergence
this proposal ends

## Context and scope

Phase 5 of the PyPI-readiness plan put all six tools on one command-line
implementation and, in doing so, turned up that some of them recorded
nothing about what they could not read. Fixing that one tool at a time was
the obvious next move. It is the wrong move, because there was nothing for
the tools to conform to: the design document described what the tools
happened to do rather than what they owe.

Two questions were asked before any of this was written, and the answers
shape everything below. Does one model make sense at all? And given one,
should the code beneath it be shared?

The answer to the first is yes for a small core and no for everything else,
which is where the field has independently landed. The answer to the second
is yes, but as facilities a tool picks from rather than a frame it submits
to, and the reason is not that duplication is untidy. A shared constructor
makes the core true by construction, which is worth more than a test that
catches it being false.

### What was found

A survey of the six tools at the time showed:

- Only about half wrote a `gaps` array. One recorded what it could not read
  in a vocabulary of its own (per-object flags such as `unreadable` and
  `missing_dependency`) instead of as gap rows.
- The `source` block was built by the shared helper in some tools and by
  hand in others, and one tool did not use the shared `generator` either.
  They agreed with the helpers by inspection only.
- Several tools carried private copies of small leaf functions (the
  timestamp formatter, the Markdown cell escaper) that the shared module
  also offered.
- `common.run` had grown a long parameter list, and a large share of those
  parameters had been added during the consolidation itself, each to
  preserve one tool's behavior.

`doc/design/Tree-Format.md`, in its compatibility section, told a reader
not to rely on any block outside the common keys, and noted in passing that
only some tools wrote `gaps`. That sentence was the problem stated in the
project's own words.

## The value proposition, stated so it can be tested

Every other tool in this field tells a reader **how much to trust a
document**. This one tells a reader **exactly what is missing from it**.

    For a folder of mixed documents, produce one tree per document that a
    machine can read, on a host with no network and no model weights, where
    anything the tools could not recover is named in the manifest rather
    than silently absent.

Each clause is checkable, and the last one is the differentiator. The survey
in the appendix found no comparable tool that records what was lost: the
nearest reports a quality grade per page and says in its own documentation
that the grade does not identify which content failed.

That is also why the claim has to be structural rather than aspirational. A
confidence score is a model's opinion, and a locked-down environment cannot
have one; a gap row is a fact about an access that was refused, and it costs
no dependency at all.

## Goals

Four keys in every manifest, true because one constructor writes them, not
because six tools remember to.

A gap row that means the same thing in every tree, while a tool keeps the
domain detail only it can supply.

Shared code that a tool selects from. A tool that does not fit the shared
flow composes the pieces rather than forcing a new parameter into it.

A conformance check that fails on the tool, names it, and produces a work
list rather than a defect somebody noticed by hand.

## Non-goals

One schema for six formats. The field tried it and the appendix records the
result; per-format blocks stay per-format and are not normalized.

Sharing anything with a format opinion. `read_sheet`, `walk_shapes`,
`recover_embedding` and `read_pages` are the product; they stay where they
are.

Splitting the shared module into a package. Decision record
`doc/design/decisions/0003-the-shared-half-stays-one-module.md` takes up
that question on its own; this proposal does not answer it.

Changing what any tool extracts. Every phase below is either mechanical or
additive.

## The design

### The core is four keys, not three

`format_version`, `generator`, `source` and `gaps`, in every manifest, from
every tool.

`gaps` joins them because it is not an optional block. `assets` genuinely is
optional (a message has no slides, and a workbook of numbers has no
pictures), and the design document should say so in the same edit, so that
"optional block" and "core claim" stop being the same category.

`gaps` is never optional, because every format hides something. A tool that
does not record gaps is not a tool missing a feature; it is a tool that does
not do the thing this family exists to do. Under the wording of the time,
part of the product did not ship and the document called that acceptable
variation.

The array is present and empty on a clean run. Absence of the key is not
zero and never was; after this proposal, absence of the key is a defect.

### Four layers, and what may depend on what

Dependencies point downward only. Nothing in a lower layer knows a format
exists.

**Layer 0, leaf facilities.** Pure or nearly so, blind to format, no
opinion about control flow. `sha256_of`, `slugify`, `native_path`,
`to_windows_path`, `write_text`, `write_json`, `iso`, `md_escape_cell`,
`safe_name`, `env_flag`, `env_value`, and the `Gaps` container with its
`record`, `declare` and `probe`.

A leaf earns its place by three tests: it can be certified on its own, it
would read the same in a repository that had never heard of documents, and
calling it twice with the same arguments does the same thing.

**Layer 1, the tree and the manifest.** Where a tree comes into being and
what a manifest promises. `prepare_destination`, `marker_text`,
`source_record`, `generator`, and a new `manifest_core`.

This layer is the one that turns the model from a rule into a property. It
is also the layer Phase 5 did not touch.

**Layer 2, the command line.** `build_parser`, `settle`, `resolve_volume`,
`Console`, and `run`, which is a convenience composed from the other four
rather than the only way in.

**Layer 3, format opinion.** Everything else, in each tool, shared with
nobody.

### `manifest_core`, and why it is the point

    def manifest_core(prog, version, source, native, gaps, body):
        """The four keys every manifest carries, written in one place."""

A tool builds its manifest by starting from that dict and adding its own
blocks. The four keys are then present because there is no other way to
begin, and a tool that omits one has to have gone out of its way.

The conformance suite still exists. Its job changes from holding the line
alone to catching a tool that walked around the constructor, which is a much
rarer and more visible mistake than forgetting a key.

Tools that hand-build their `source` block agree with the shared helpers
only by inspection. That is the same standing the `--soffice` translation
had before it turned out that several tools had quietly dropped it.

### The gap row is two-tier, like everything else that works

The shared fields (`unit`, `object`, `access`, `error`, `detail`, `scope`,
`kind`) mean the same thing in every tree, so one reader, one grep and any
later dispatcher can aggregate across a folder of mixed documents.

A tool keeps the domain detail only it can supply, in its own fields.
`accdb-extract`'s `missing_dependency` is more useful than a generic row and
is the whole point of that tool on a machine cut off from the network; it
stays, beside a gap row rather than instead of one.

An invented illustration: extracting `quarterly-report.xlsx`, whose sheet
`Forecast` is password-protected, yields one gap row with `unit: sheet`,
`object: Forecast`, `access: read` and an `error` naming the protection. A
reader aggregating a folder finds it with the same query that finds a
refused attachment in `status-update.msg`. Whatever the spreadsheet tool
adds beside it is detail for a reader who needs to act on that one sheet.

This is the pattern the prior art in the appendix arrived at. It is there
because it is worth not rediscovering.

### `run` stays, as a convenience, with a tripwire

`run` is a template method: it owns `main`, the parser and the loop, and
calls back into the tool. That is a frame, not an à la carte facility, and
its parameter count is the strain gauge: it had grown quickly, each new
parameter there because one tool differed.

Two rules keep that from becoming a problem.

Every piece `run` uses stays public and independently callable. A tool that
does not fit the shared flow composes `build_parser`, `settle`,
`resolve_volume` and `Console` itself. Without that, a tool with a different
shape has one option, which is to widen `run`.

**The tripwire:** when a change to a shared function adds a parameter whose
only job is to preserve one caller's behavior, that is the frame straining.
Record it in the commit body. When a function has collected three, split it
rather than widening it again. The count is not a limit, it is a signal that
the abstraction is one caller behind reality.

## Alternatives considered

**Fix the tools one at a time, as defects.** What was in progress before
this was written. It works, and it found the missing gap machinery by
accident during an unrelated consolidation, after the tools had been
miscounted until they were measured. Nothing in it stops the seventh tool
arriving with the same hole, and nothing tells anyone the hole is there.

**Write the conformance suite and leave the model implicit.** Cheaper by a
document. The suite then encodes the rules where nobody looking for the
rules will find them, and every argument about whether a tool must do
something becomes an argument about a test.

**One schema for all six formats.** The obvious reading of "one model", and
the appendix is the case against: the projects that tried a broad common
schema record the cost of insufficient namespacing, and the ones that work
keep format-specific fields unnormalized on purpose. A large mandatory core
is a core tools cheat on.

**Leave `gaps` optional and make the tools that have it excellent.** Honest,
and it concedes the differentiator. A consumer cannot write "show me
everything this folder lost" against a format where some of the tools may or
may not answer.

**Confidence scores rather than gap rows.** Cheaper to produce and much
cheaper to explain. It also requires a model to produce the score, which the
offline positioning forbids, and it answers a different question: a grade
says how much to trust a page, a gap row says which object is not in the
tree.

**Share everything, including the format layer.** A parser is a parser. Six
formats disagree about what a unit even is (slide, sheet, page, section,
table, message), and the tools that already tried to share their per-source
loop are why `--soffice` was broken in several places at once.

## Cross-cutting concerns

`doc/design/Tree-Format.md` changes in its compatibility section, its gaps
section, and its "Not verified" section. Those edits are the model; they are
not documentation of work done elsewhere.

`doc/design/Command-Line.md` gains the rule that `--strict` exists where and
only where gap machinery does.

The reliability defects in Phase 5b bound what a hostile document can cost.
Gap rows are per-object, and a document engineered to refuse a great many
accesses produces as many rows. Digital preservation, which records events
per file, reports event counts that dwarf the objects behind them, and that
is the warning. A ceiling on gap rows belongs with the other ceilings, and
this proposal assumes Phase 5b lands first.

Decision record 0003 deferred the question of splitting the shared module
until the consolidated file was in hand. Layer 0 through Layer 2 is a
natural seam if it is ever split, which is a reason to name the layers now
and a reason not to split anything yet.

The `iso` question is blocked on the timezone question parked at tier 8
"ask" of the decision ladder on 2026-09-10. Both land in the same manifest
field and touching it twice is worse than waiting.

## Verification criteria

Numbered from the accepted plan's own sequence.

23. Every manifest written by every tool carries `format_version`,
    `generator`, `source` and `gaps`, asserted by one test parametrized over
    all six tools against a fixture of each tool's own type.
24. `gaps` is a list, present and empty on a clean extraction, for all six.
25. Every gap row carries the seven shared fields with the declared types,
    whichever tool wrote it.
26. A search of the package source shows `sha256_of`, `source_record` and
    `generator` each defined once, and no tool builds a `source` block of
    its own.
27. A tool that bypasses `manifest_core` fails a test that says so by name.
28. `--strict` is accepted by exactly the tools that record gaps, asserted
    from the source rather than from `--help`.
29. `accdb-extract` writes a gap row for every unreadable table and every
    missing dependency, and keeps `missing_dependency` beside it.
30. The conformance suite fails, with a named list, on a tool that is
    deliberately regressed to omit `gaps`, so the check is load bearing
    rather than decorative.

## Implementation plan

After Phase 5b, before Phase 6. The restructure into `src/` is a layout
change, and layout should follow the layers rather than be redecided
afterwards.

| Phase | Work | Gate |
|---|---|---|
| 5c | The leaf sweep: `source_record`, `generator`, `md_escape_cell` shared across all six | 1, 26 |
| 5d | The model written down: `Tree-Format.md` gains the fourth key, declares `assets` optional, and drops the wording that tolerated missing `gaps`; `Command-Line.md` gains the `--strict` rule | 1 |
| 5e | The conformance suite, written to the model and landing red; its failures are the work list | 1, 23, 24, 25, 30 |
| 5f | `manifest_core`, and the conforming tools moved onto it | 1, 26, 27 |
| 5g | Gap machinery for the tools that lacked it, `accdb-extract` among them; `--strict` restored; `gaps=False` deleted | 1, 23, 24, 25, 28, 29 |

5e lands red on purpose. The size of the problem should be a number the
suite prints, not an estimate in a proposal, and every phase after it is
measured against a bar that already exists.

`iso` is not in the table. It joins 5f if the timezone question is answered
by then and waits if it is not.

## Decisions

Settled through the decision ladder, each naming the tier that
discriminated.

**`gaps` is core, not optional.** Tier 1 "correctness". The family's
contract is that a tree never implies content it did not read. A tool that
cannot say what it lost breaks that contract, so no arrangement in which
some tools record gaps and others do not can be made correct.

**`assets` stays optional, and says so.** Tier 1 "correctness" in the other
direction: a message has no slides, so requiring the key would force a tool
to write an array it has no meaning for.

**A small core with per-format blocks, not one schema.** Tier 4
"battle-tested". Independent implementations at scale converged on it, and
one of them records in its own roadmap what insufficient separation cost.

**Shared code is à la carte; `run` is a convenience.** Tier 6
"flexibility", with tier 1 "correctness" holding the door: flexibility that
costs nothing secured above is worth having, and a tool that cannot use the
shared flow must still be able to use the shared parts, or the frame
decides which tools can exist.

**The four keys come from a constructor.** Tier 2 "reliability".
Conformance held by six tools remembering degrades the moment a seventh is
added or a sixth is edited; conformance held by construction does not.

**The gap row is two-tier.** Tier 5 "diagnosability". One vocabulary is one
thing to read and to aggregate; the domain fields are the detail a reader
needs when the generic row tells them something is missing but not what to
do about it.

**The suite lands red.** Tier 5 "diagnosability" again. A failing check
that names the nonconforming tools is a better artifact than a proposal
that estimates the work.

## Still open

**The timezone shape**, parked at tier 8 "ask" on 2026-09-10 and unchanged
here. One of the underlying libraries returns an aware datetime and another
a naive one, so the same field is rendered two ways. It is what the format
promises about a timestamp, which is the operator's to say.

**A ceiling on gap rows.** Named under cross-cutting concerns, not designed.
It wants a number, and the number wants a hostile fixture that does not
exist yet.

**Whether the shared module becomes a package.** Decision record 0003 is
where that question is settled. The layers here are a candidate seam;
naming them is not the same as cutting along them, and nothing in this
proposal requires the cut.

**Whether the dispatcher aggregates gaps across a folder.** The enhancements
proposal's dispatcher was deferred. If it is built, "what did this folder
lose" is the query the shared vocabulary exists to answer, and that is the
first real consumer of the model. Worth knowing it is coming; not worth
designing for it now.

## Appendix: prior art, surveyed 2026-09-10

Public projects, read from their own documentation.

**Apache Tika.** Its metadata roadmap calls its support for content
metadata suboptimal for want of shared semantics and namespaces, and
proposes a two-tier remedy: common properties through standard vocabularies,
format-specific properties kept in their own namespaces rather than forced
into common categories.
<https://cwiki.apache.org/confluence/spaces/TIKA/pages/109454062/MetadataRoadmap>

**Unstructured.** A small common core of element metadata and a long list of
format-specific fields left unnormalized, per format. Its documentation does
not address recording what was not extracted.
<https://docs.unstructured.io/open-source/concepts/document-elements>

**Docling.** A unified document model across formats, with provenance, and
confidence scores graded per page and per document. Its own documentation
says the scores do not identify which content failed to extract.
<https://docling-project.github.io/docling/concepts/docling_document/> and
<https://docling-project.github.io/docling/concepts/confidence_scores/>

**Digital preservation, PREMIS.** The field that has long recorded what
happened to an object, failures included. A national library's account of
adopting it describes a flexible common framework realized differently per
context, and reports event volumes far larger than the objects they
describe, which is the warning this proposal carries.
<https://digitalpreservation.no/blog/2026-03-24-premis-without-a-single-right-answer-our-approach-to-preservation-metadata-and-events/>

The survey found no comparable tool that names what it could not recover.
That is the gap this family occupies, and it is the reason the model is
worth enforcing rather than describing.
