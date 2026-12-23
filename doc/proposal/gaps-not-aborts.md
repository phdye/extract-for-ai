# Gaps, not aborts

Status: accepted 2026-09-08; amended 2026-09-12 for content the tree
carries but does not read -- see the amendment at the end
Date: 2026-09-08
Note: the PowerPoint tool is `pptx-extract` throughout, the name it carries
after `doc/proposal/pypi-readiness.md`. When this was written it went by an
older name, and three of the six tools did not yet use the shared module.

## Context and scope

`pptx-extract` could discard a whole deck because one shape refused one
property lookup. This document settles what replaces that pattern, for all
six document tools rather than the one where the failure was caught.

Three facts about the code as it stood shape the design.

Only `accdb-extract`, `msg-extract` and `pdf-extract` imported the shared
module. The other three carried their own copies of `main()`, the console,
the option plumbing and the per-source loop. So "a fix lands once for six
tools" was not true: a mechanism added to the shared module reached half the
family, and the half without it was the half holding the defect.

Document-level scoping already worked, in all six. Each wrapped its
per-source call in `except Exception`, recorded the worst exit code and moved
to the next source. One unreadable document, whatever its trouble, did not
take the batch down. What was missing was every scope below that one.

The chart branch failed earlier, and differently, than a reading of the code
suggested. Given a chart whose type tag the library cannot map, its plot list
comes back empty, and asking for the chart type then raises `IndexError`
before any `NotImplementedError` is reached, from a line outside every `try`.
The `NotImplementedError` sites are real and equally uncaught; they are just
not the first thing to bite. That is itself the argument: the exception
surface cannot be predicted by reading it.

Both `python-pptx` and `python-docx` raise `TypeError` and
`NotImplementedError` from many places, undocumented, and `python-docx`
defines exception classes of its own besides.

## Goals

A library refusing one access costs that access. Not the object that carried
it. Never the document.

Whatever was lost is countable from the tree alone, months later, without the
terminal that produced it.

One implementation. The next instance of this pattern then costs one fix, not
six.

A reader can tell a value that was read from a value that was missing,
because nothing substitutes a plausible default for either.

## Non-goals

Moving the three standalone tools onto the shared module wholesale. Their
duplicate console, argument parsing and volume handling are a real problem,
and a separate change. This one takes the gap machinery across, nothing else.

Recovering the content behind a gap. A gap says what could not be read and
why. Reaching into the XML to get it anyway is a different project. The
manifest is what would tell you whether it is worth starting.

Redefining `context.notes`. Notes record deliberate omissions, such as
embedded media the tool does not extract; gaps record unintended ones. Both
belong in the manifest, and they are not the same thing.

Reconciling copies of these tools kept in other repositories.

## The design

Four parts. One is the idea; three are consequences.

### The probe

A single helper in the shared module wraps one library access, catches
`Exception`, records a row and returns a sentinel.

    ABSENT = _Absent()      # falsy, not None, never written to the tree

    def probe(gaps, unit, obj, path, label=None):
        """Read a dotted attribute path off a library object.  Any exception
        becomes a gap row and ABSENT; the caller decides what a missing value
        means to it."""

It returns `ABSENT` on a miss. Never a default.

Called as one line, with the access spelled once:

    link = probe(gaps, unit, shape, "click_action.hyperlink.address")

The path is a string, walked with `getattr`. That is not decoration. A string
cannot contain logic belonging to this repository, so the helper is
structurally incapable of swallowing a defect in the tool; the usual
objection to a broad catch dies there rather than on an argument about
intent. The string is also the label, which means the gap row cannot drift
out of step with the access it describes.

Indexing, iteration and calls do not fit a dotted path. The second form takes
its label as a required argument:

    series = probe_call(gaps, unit, "chart.series",
                        lambda: [read_series(s) for s in chart.series])

This one can wrap repository logic. The rule is that it must not: the thunk
holds library reads, nothing else. Every use gets read on that basis.

### A gap is a row

Each miss appends to a `gaps` array carried in `manifest.json`. An
illustrative row, for an invented deck `quarterly-review.pptx`:

    {"unit": {"kind": "slide", "number": 3},
     "object": "Callout 12",
     "access": "click_action.hyperlink.address",
     "error": "TypeError",
     "detail": "a group shape cannot have a click action",
     "scope": "shape"}

Six fields, all flat.

`unit` is structured rather than a sentence, because the tree exists to be
read by something that will want slide three without parsing English.
`scope` is one of `shape`, `unit` or `document`; it says how much was lost.
The manifest gains a count beside the existing figures, and the run report
prints it: `12 slides, 1 gap`.

The array is always present, empty when the run was clean. A manifest with no
`gaps` key predates this change and means unknown, which is why the key is
mandatory rather than omitted when it would be empty.

### Failure scoped to the unit of meaning

A shape, paragraph or cell fails: record the gap, keep the unit, and carry
whatever else that object gave up. A slide, section or sheet fails: record
the gap, write the unit with what it has, and mark it partial in the manifest
index. A document fails: keep the batch. That already happens.

The middle scope is new. For `pptx-extract` that means the per-slide
`except Exception` stops raising the tool's fatal error and starts recording
a `scope: "unit"` gap. The per-shape work inside the shape walk gets probes,
so reaching the per-slide handler at all becomes the unusual case rather than
the first one.

### The exit status stays as published

Gaps do not change the exit code. Nothing else moves. Zero still means the
tool rendered the document; four still means it could not parse it. A caller
written against `AGENTS.md` keeps working unchanged.

For callers that want the stronger guarantee there is `--strict`, with
`<NAME>_EXTRACT_STRICT` beside it, which turns any recorded gap into exit 5.
Off by default. It is the only new code, opt-in; a tool invoked without the
flag can never produce it.

### Attribution

The exception surface belongs to a library version, not to the application
that wrote the file, and a gap recorded against one version is evidence about
that version only. The generator block gains the versions actually imported,
read at runtime through `importlib.metadata` (version numbers illustrative):

    "generator": {"name": "pptx-extract", "version": "1.0.0",
                  "libraries": {"python-pptx": "9.9.9"}, ...}

### Where the code lives

`probe`, `probe_call`, `ABSENT` and the gap-row constructor go in the shared
module, now `src/extract_for_ai/common.py`. `pptx-extract`, `docx-extract`
and `xlsx-extract` import it for them, as the other three already did. Three
tools gain a line.

`xlsx-extract` swallowed where `pptx-extract` aborted. The position here is
that both are the same fault. Its bare `except Exception` clauses become
probes. Where a catch is deliberate, it keeps a comment saying what it covers
and why the miss is not worth a row, as one in `docx-extract` already did.

## Alternatives considered

**Widen the catch tuples.** The obvious repair, and the one already tried:
`(AttributeError, ValueError)` became the site of the first failure. Dozens
of raise sites in the library alone, undocumented, moving between versions;
the tuple has to be right at every call site. Wrong once, the cost is a
document.

**Catch per unit, not per access.** One `try` around each slide, no probes.
Cheap. It does stop the abort. It also produces a gap row that says a slide
failed and nothing about which access failed or what survived, so the next
reader is back to reading source with a stack trace. Diagnosability is most
of the value here.

**Keep using `context.notes`.** The mechanism exists and prints warnings. It
is not counted, not in the manifest, and gone with the terminal scrollback,
which fails the rule in `AGENTS.md` that the manifest counts whatever the
format hides. Making notes structured and mandatory would produce this
proposal under another name.

**Exit 5 for any gap, unconditionally.** Tempting, and it answers the "which
was it" question directly. It also changes what zero means for every caller
already written against a published contract; those callers test for success
far more often than for failure. `--strict` gives the same answer to whoever
asks for it.

**A per-tool copy of the probe.** Six copies drift, which is the fork problem
reproduced inside one repository on purpose.

**Fix the two known failures and stop.** Defensible if the pattern were rare.
Two instances turned up in one reading, in code whose whole job is reading
undocumented third-party structures.

## Cross-cutting concerns

Trees already on disk, written before this change, carry no `gaps` key.
Nothing reads that key yet, so nothing breaks. For a reader, absent means
unknown, never zero; `generator.version` distinguishes the two.

An aborted run, as things stood, left a partial tree behind: a directory
holding the marker and the copied source and nothing else, which is a tree
that claims a rendering that does not exist. Fewer runs abort after this
change. A document-level failure still should not leave one; that fix
belongs with this work, and it is small.

The tools install nothing and hold no state between runs, so there is no
migration and no idempotency question beyond the one the trees already
answer: every run reseeds its tree wholesale.

Rollback is a revert. Nothing persisted by this change is read by anything
that would not survive its absence.

## Verification criteria

1. `pptx-extract` on a deck holding a group shape exits 0, writes every
   slide, and records no gap. The fix is a group-shape guard, so there is
   nothing to record: the access is never attempted.
2. `pptx-extract` on a deck whose chart type tag the library cannot map exits
   0, writes the slide with its text, and records exactly one gap whose
   `access` names the chart type and whose `scope` is `shape`.
3. `pptx-extract --strict` exits 5 on the same input.
4. Every manifest written by each of the six tools contains a `gaps` array
   and `generator.libraries`, checked by a test that runs all six over the
   fixtures.
5. `python3 -m pytest test -q` exits 0.
6. No `except Exception` remains in the tools that neither records a gap nor
   carries a comment saying what it covers.

## Decisions

Settled through the decision ladder; the tier that discriminated is named
beside each, and the full statements live in
`doc/proposal/pypi-readiness.md`.

The three standalone tools import the shared module for this machinery in
Phase 2 of the phase plan in `doc/proposal/pypi-readiness.md`, and
consolidate fully in its Phase 5, "Consolidate the three standalone tools
onto the shared module". Settled by that plan, which puts tests first.

One `gaps` array. Each row carries a `kind`, so that a deliberate omission
and an unintended one are counted together and still tell apart. Tier 5.

`--strict` exits 5. Tier 5.

`docx-extract` gets probes in the same phase as the rest. Tier 3.

Nothing here is left for the operator.

## Amendment, 2026-09-12: content carried but not read

Status: accepted 2026-09-12

### What the original missed

The design above answers one question well: what did a library refuse to
give up? It has nothing to say about a second kind of silence, which is more
common and, for this family's readers, more expensive.

Take an invented deck, `onboarding.pptx`, holding an org chart drawn as a
picture. The picture is extracted, written under `asset/`, listed in
`assets`, and linked from the body as `![Figure 2](asset/005-image-01.png)`.
Nothing failed. No row appears, the run exits 0, and `--strict` says the tree
is clean. Yet the content of that chart, which may be the only statement of
who reports to whom anywhere in the document, is in the tree as bytes and
nowhere in it as text. A consumer reading the body sees a filename.

That is silence, and the rule this repository was built on is that silence
reads as absence. The bytes being present do not repair it, because what was
lost is not the object but its meaning, and a consumer cannot tell the
difference between a picture nobody described and a picture with nothing in
it.

`doc/proposal/enhancements.md` said of exactly these cases that they were
already gaps, correctly recorded. That was written before the machinery
existed and was never checked against it. It was false, and the sentence is
corrected as part of this change.

### Two accesses, both declared

Every row this amendment adds is `kind: "declared"`: an omission the tool
intends, which is what the field was built to mark. They divide by what a
later pass could do about them.

    access: "interpretation"   the bytes are in the tree; nothing read them
    access: "extraction"       the object is in the document; its bytes are
                               not in the tree at all

A row for an extracted image names the asset, because the asset path is what
a later pass has to open:

    {"unit": {"kind": "slide", "number": 5},
     "object": "005-image-01.png",
     "access": "interpretation",
     "error": null,
     "detail": "an image; its content is not in the body",
     "scope": "shape",
     "kind": "declared"}

The second access covers content that never reached the tree. `pptx-extract`
already met one such case and answered it in a private vocabulary: an
embedded media shape became `{"note": "embedded media not extracted"}` plus a
sentence in the tool's own `notes` array. That is the same private-vocabulary
pattern already removed from `docx-extract`, and it survived here. The note
goes; the row replaces it. `pdf-extract` under `--no-images` is the same
shape of omission on a larger scale, and gets one row per document naming
the flag that caused it.

### What gets a row

An asset gets a row when the tree carries its bytes and not its content.
That is `kind: "image"` everywhere it appears, and `kind: "attachment"` in
`docx-extract`, and the attachments array in `msg-extract`, which is a
separate array for a good reason but not a different situation.

An asset of `kind: "data"` gets none. A table rendered to CSV is the content,
transposed; the rows are in the tree and a reader can have them.

`accdb-extract` gains nothing, and that is a fact about databases rather than
an exemption. Everything it extracts is data.

There is no ceiling on these rows. A deck with a hundred pictures produces a
hundred, which is the right number: the array is a work list, and a work list
that stops partway is worse than one nobody reads.

### What `--strict` now does

A document containing one undescribed photograph exits 5 under `--strict`.
That is a real change in behavior for real documents, and it is the option
keeping its published promise rather than breaking it. `--strict` is
documented as exiting 5 if anything was recorded as a gap, and something was:
the tool carried a picture it could not read. A caller who wants to fail only
on errors has exit codes 1 through 4 and should not pass the flag.

The suite's "clean input exits zero under strict" cases use fixtures with no
images, so none of them moves. That is luck rather than design, and the cases
are worth keeping exactly as they are, since they now certify that a document
with nothing uninterpreted in it still exits 0.

### How this meets the description work

When the hook of `doc/proposal/enhancements.md` lands, an asset that receives
a description loses its `interpretation` row, because the content is then in
the tree. An asset whose description is attempted and fails keeps a row, of
`kind: "unintended"`, carrying the command's failure. The array is a work
list before the pass and a receipt after it, which is the property that makes
a describe run resumable without a second bookkeeping file.

### Alternatives considered

Exempt `interpretation` rows from `--strict` unless a description was asked
for. Rejected. It makes one flag's meaning depend on another flag's presence,
which is a rule nobody can enforce except by remembering it, and it gives a
caller a `--strict` that passes on a document the tool admits it did not
read.

A count in the format block rather than rows, on the model of
`pages_without_text`. Rejected at tier 1. A count says how many, never which,
so it cannot be acted on; and `pages_without_text` itself survives only
because a page is not an asset and has no name to give.

One summarizing row per document. Rejected for the same reason, with the
added cost that it would be the only row in the array that does not name an
object.

### Verification criteria

1. A deck carrying one picture with no accessibility description exits 0,
   writes the asset, and records exactly one row whose `access` is
   `interpretation` and whose `object` is the asset filename.
2. The same deck under `--strict` exits 5.
3. A deck carrying a picture whose author wrote an accessibility description
   records the same row. The description is the author's label, not a
   reading of the image, and the body already carries it.
4. A deck carrying an embedded media shape records one `extraction` row, and
   the tool's private `notes` array no longer mentions media.
5. `pdf-extract --no-images` records one `extraction` row naming the flag;
   with images on, one `interpretation` row per extracted image.
6. A workbook, a document and a message each record one `interpretation` row
   per image, embedded object and attachment respectively.
7. `accdb-extract` records none of either on a database of tables and
   queries.
8. A CSV asset never produces a row, in any tool.
9. `python3 -m pytest test -q` exits 0.

### One case deferred, and why

A PDF page that yields no extractable text is the same silence in a different
place. A scan, a page of diagrams and a genuinely blank page all arrive
empty, and `pdf-extract` counts them in `document.pages_without_text` rather
than naming them in a row. `doc/design/tool/pdf.md` claimed the row already
existed. It did not, and that claim is corrected rather than quietly
implemented.

It is not settled here because of how the suite's PDFs are built. Every PDF
the suite wrote carried no text at all: the fixture writes pages with a
MediaBox and no content stream, so `pages_without_text` equals the page count
in every case in the module. A row would therefore fire everywhere, and the
cases that certify a clean run would have to be rewritten around a fixture
that cannot produce the thing they mean by clean. Certifying it properly
means teaching the fixture to carry text first, which is worth doing and is
not this change.

One smaller thing is left alone deliberately. `pptx-extract` still writes its
sentence about a linked picture into the per-slide file and the console,
beside the new row. That vocabulary is a reader's convenience where a
sentence reads better, and the objection was never to the sentence: it was
to the sentence being the only record. The media case had no row at all,
which is why its note goes.

### Decisions

The rows are per asset rather than per document. Tier 1: a consumer has to
be able to act on one, and an aggregate cannot be acted on.

`interpretation` and `extraction` are separate accesses. Tier 5: a describe
pass can do something about the first and nothing about the second, so a
consumer that cannot separate them has to parse English out of `detail`.

`--strict` trips on them. Tier 1, as argued above.

Attachments are included. Tier 5, for consistency: a reader asking what this
tree does not carry should not have to know which array an object landed in.

Nothing here is left for the operator.
