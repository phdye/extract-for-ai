# Making Extract for AI more useful, and harder to break

Status: deferred 2026-09-08, except the description work, which was
un-deferred 2026-09-09 -- see the addendum of that date
Date: 2026-09-08
Depends on: `doc/proposal/pypi-readiness.md` and
`doc/proposal/gaps-not-aborts.md`, both accepted 2026-09-08

## Context and scope

The two accepted proposals make this repository publishable and make it stop
lying by omission. Neither makes it better. This one covers what would, in
four directions the operator named: more useful, modestly more flexible, more
reliable, more secure.

Every decision below turns on one positioning claim. The field of
document-to-markdown converters is crowded, well funded and moving, and
competing on PDF fidelity against tools that carry layout models is a fight
this project loses. What it has instead is a tree with a manifest where
everyone else emits one markdown string, a rule that says what could not be
recovered, and no machine learning anywhere: no model weights, no network
call, no API key, deterministic output, pinned dependencies. That combination
can be installed, and defended, in locked-down environments where the other
tools are not permitted at all.

So every item here faces one question: does it make the tools more useful
without spending that? One item comes close. The description hook needs its
own argument, and gets one below.

## Goals

Somebody with a folder of mixed documents gets one tree per document, from one
command.

The default path reaches no network and loads no model, after this proposal
as before it.

What a machine guessed is never confusable with what a document said.

Work that costs time or money is not repeated on input that has not changed.

The failure modes that hang a run, or exhaust a host, are bounded rather than
discovered.

## Non-goals

OCR, layout models and vision by default. They are the dependency weight, and
the nondeterminism, this project exists without; adding them by default trades
its one durable advantage for a weaker copy of what the layout-model
converters already do.

A daemon, a service or an index server. These are batch tools that run and
exit.

Chunking, embedding and vector storage. The tree is the input to whatever does
that; owning both ends means owning somebody else's retrieval opinions.

PDF fidelity. `pdf-extract` keeps reporting a page that yields no text rather
than guessing at it. That is the honest behavior, and it is also the limit.

## The design

### One command for a mixed folder

`extract-for-ai` reads its arguments, decides each file by extension, and
hands it to the right extractor. It adds one name to the PATH, deliberately
not `extract`, and does nothing the individual tools cannot do one at a time.
What it buys is the case none of them handles alone: a folder holding, say,
`board-deck.pptx`, `budget.xlsx`, `forecast.xlsx` and `inbox-export.msg`.
Folders like that are common.

The dispatcher says which extractor ran, per file. That line is the debugging:
a batch that reports only that most of its files succeeded is a batch nobody
can debug, and every batch eventually needs debugging.

### The manifest says more, uniformly

Three facts belong in every manifest. One is already in some of them.

Extents. `msg-extract` and `pdf-extract` already record `characters`; the
other tools record nothing of the kind. A retrieval layer deciding what to
pull into a context window wants per-unit sizes from the manifest rather than
from opening every file, and that is the repository's stated purpose. Finish
the idea that is already half built.

Library versions, from the accepted gaps proposal, because a gap recorded
against one version of a parsing library is evidence about that version and
not about the format.

A schema number. A consumer reading trees written across many releases needs
one integer to branch on, and it costs one key.

### Reproducible trees

Every manifest embeds `generated` from the clock, so two runs over an
unchanged document differ in exactly one file. The suite already asserts the
body is byte-identical across runs; the manifest is the one artifact that
cannot be. An extracted tree therefore cannot be committed to version control
without noise, nor addressed by its content. That is a defect.

Honor `SOURCE_DATE_EPOCH` when it is set, and keep the field. Dropping it would
lose evidence a diagnosis wants; making it settable makes the tree
reproducible for anyone who cares, and changes nothing for anyone who does
not.

### `--if-changed`

The manifest already carries the source SHA-256 for every tree it writes.
Reading the existing manifest, comparing, and skipping on a match turns a
large folder (illustratively, a thousand documents of which three changed)
from a full re-extraction into a walk. The reseed rule survives: a tree that
is rebuilt is still rebuilt wholesale, and `--force` still replaces
regardless.

It matters more once descriptions exist, because a repeated run then costs
money, not only time.

### `-j`, `--jobs`

Documents are independent and the loop is sequential. The option standard
lists this as recommended where it fits, and it fits. The run report follows
input order regardless of completion order, so output stays comparable
between runs.

### The body says where it came from

A `document.md` copied out of its tree, which is what happens to it, says
nothing about its origin. Three lines of front matter naming the source
filename, its digest and the tool survive that copy, and that copy is the
journey these files exist to make.

### Descriptions of what the format hides

Some content is not text, and no amount of parsing recovers it: a grouped
diagram with no text frame, a scanned page, an embedded image carrying the
only version of a process chart.

An earlier version of this document claimed these were already gaps,
correctly recorded and empty. They were not: the sentence was written before
the machinery existed and never checked against it, and an extracted image
produced no row at all. The amendment of 2026-09-12 in
`doc/proposal/gaps-not-aborts.md` makes it true for images, attachments and
embedded objects. A scanned page is still counted rather than rowed.

The hook is one option:

    --describe-command CMD    (env <NAME>_EXTRACT_DESCRIBE_COMMAND)

It takes the path of one asset and returns text on standard output. It is off
by default. Nothing else about it is specified, because specifying more means
taking a position on somebody's model, license or terms.

Four rules make it safe.

It is opt-in per run. A tool that reads confidential documents does not
acquire the ability to send them somewhere as a side effect of an upgrade.

Its output is never the document's words. A description lands in its own
field, carrying the command that produced it, a prompt identifier and a
timestamp, so a reader much later can separate what a machine guessed from
what a file said. It never appears inline in the body. With descriptions off,
the body is byte-identical to what it is today, which keeps the idempotency
case meaningful.

A failure is a gap, never silence and never an invented caption. This matters
concretely: an obvious backend, a model vendor's command-line client run in
print mode, exits 0 on success and a generic non-zero otherwise, without
separate codes for rate limiting, exhausted quota or failed authentication.
A caller cannot tell them apart, so the tool records what it saw and moves
on.

Results cache on the asset digest. A reseed does not re-describe an unchanged
image.

The manifest records that descriptions were enabled and which command produced
them, because a tree that phoned somewhere should say so.

### What the wrappers never clean up

Each wrapper builds a virtual environment under `~/.venv/<tool>` and reseeds
it when the pinned requirements change. None removes one whose tool is gone.
Rename a tool, retire one, or change a name during development, and its
environment stays on disk with nothing to claim it.

The idempotency rule these wrappers are written to requires reaping items
retired from the managed set. They do the reseeding half and not the reaping
half. A shared step that removes any `~/.venv/*` no current wrapper claims
finishes it, and the first tool rename is the first case that needs it. No
persistent data is at stake: a virtual environment is derived, wholly
rebuildable, and already thrown away on every requirements change.

### Bounding what a hostile document can do

At the time of writing, no `subprocess.run` call carried a `timeout`. A
LibreOffice conversion that wedges wedges the tool, with no recovery but a
signal. One keyword argument each turns a converter that exceeds its budget
into a recorded gap rather than a hang.

LibreOffice also runs against the invoking user's own profile, a second hazard
behind the first. Passing `-env:UserInstallation` with a per-run directory
isolates the conversion, and sidesteps the documented case where a headless
conversion misbehaves because the user already has LibreOffice open, which on
a desktop is most of the time.

Nothing bounds expansion. A small OOXML file (say, a few megabytes) can
describe an enormous sheet, and these tools read documents supplied by
whoever sent them. `accdb-extract` already carries `--rows`, and it is the
precedent: a ceiling on what one document may cost, recorded as a gap when it
bites rather than ending in a crash. The same shape belongs on cells, pages,
slides and extracted bytes.

`shutil.rmtree` ran with no `islink` check in every copy of
`prepare_destination`. That is not demonstrably exploitable, since the
destination derives from the source filename, but it is a two-line guard on
the function whose job is deleting a directory tree.

### What is already safe, and what that rests on

Worth writing down, because a later change can lose it silently.

No `shell=True` anywhere; every subprocess call passes a list. A
document-supplied name never becomes a path: `msg-extract`'s `safe_name`
replaces separators, strips dots and spaces from both ends and falls back to
an index name, so an attachment named `../../evil` lands as `_.._evil`;
`docx-extract` takes only the extension from an embedded object's name and
builds the rest from a counter; the other tools name assets from counters
alone.

The XML entity surface is closed, and it is not this repository that closes
it. `python-docx` and `python-pptx` both construct their parser with
`resolve_entities=False`, and `openpyxl` uses `defusedxml` where it is
installed. That protection is a property of the pinned versions, which is
exactly why it needs a sentence in the design and a case in the suite: the
next dependency bump is where it would quietly stop being true.

### Formats worth adding

Ranked by what the field leaves empty, and by what the addition costs. The
first two are nearly free.

| Tool | Reads | Cost | Why |
|---|---|---|---|
| `sqlite-extract` | `.sqlite`, `.db` | standard library only | Mirrors `accdb-extract`: schema, saved queries, tables as CSV. No new dependency |
| `eml-extract` | `.eml`, `.mbox` | standard library only | The companion to `msg-extract`; a folder holding one often holds the other |
| `vsdx-extract` | `.vsdx` | a zip and XML reader | Diagram files that no converter reaches, and shape text is exactly what vanishes today |
| `odf-extract` | `.odt`, `.ods`, `.odp` | LibreOffice, already required | Converts, then reuses three existing tools |
| `rtf-extract` | `.rtf` | LibreOffice, already required | Same argument, smaller |

Two are expensive enough to want their own proposals: `.pst` and `.ost` need
a native library and are a project rather than a tool, and `.mpp`'s usable
library is Java.

The extension rule needs one tiebreak for families: a tool is named for the
modern format and lists the rest in its usage text. `docx-extract` already
does this for `.doc` and `.dotx`. So the OpenDocument trio is one tool, and
`odf` names the family rather than any one extension.

### The tree, as something others could target

The most valuable thing here may not be the programs at all. Comparable tools
return one markdown string; none emits a tree with a marker, a manifest,
per-unit files and a count of what it could not recover. Written down as a
short specification, that becomes a format other tools could produce and other
readers consume, and this repository becomes its reference implementation
rather than one more converter.

That is a strategic question rather than a design one, so it went to the
decision page rather than being settled here. What is settled is the
prerequisite: `doc/design/Tree-Format.md` describes the tree precisely enough
to be implemented by somebody who has not read the code.

## Alternatives considered

**Build the description feature on a vendor's agent tooling directly.** The
natural first answer, eliminated at tier 1 "correctness" of the decision
ladder. The vendor's terms do not let third-party products offer its
subscription login or rate limits; its SDK requires an API key; and its
command-line client in bare print mode never reads a subscription login at
all. A published package therefore cannot use a user's subscription, and
requiring an API key would contradict the offline positioning that makes this
project worth publishing. A generic hook lets an operator wire that client up
on their own machine with their own login, which is a different thing.

**Ship pluggable backends: one adapter per hosted model, one per local
runtime.** More convenient than a hook. It also means carrying every backend's
failure modes, authentication shapes and version drift inside a tool whose
value is having almost no dependencies. One contract (a command, a path,
standard output and an exit code) has one failure mode.

**Put descriptions inline in the body.** What a naive reader wants, and the
change that would do the most damage: the body would mix what the document
says with what a model guessed, in a repository whose distinguishing claim is
that it never confuses the two.

**OCR and layout models in the default path.** The largest usefulness gain
available. It would also replace a defensible position with an
undifferentiated one: a heavier install, nondeterministic output, and PDF
handling still behind the tools built around those models. The hook covers
the case for anyone who wants it, at their choice.

**A daemon or a protocol server rather than commands.** Fits how these
documents get consumed. It is also a different product, with its own
lifecycle, security surface and failure modes. The tree is already the
integration point.

**Cache descriptions in a shared user-level directory rather than in the
tree.** Survives a reseed, which is the point of a cache. It also means a tree
is no longer self-contained, and a stale entry outlives the run that made it.
Cache in the tree, keyed on the asset digest, with `--if-changed` covering the
reseed case.

**Do none of this.** The tools work, and every item above is optional in the
strict sense. What argued against it was that four of them were defects
dressed as enhancements. Two of those, the missing timeouts and the unbounded
expansion, moved on 2026-09-10 to the accepted packaging plan. The unreaped
virtual environments and the irreproducible manifest remain here, and are why
this proposal cannot be dismissed wholesale.

## Cross-cutting concerns

The manifest gains `schema`, `libraries`, extents and description records.
Together with `gaps` from the accepted proposal, that is one schema change,
landing in one release rather than four.

Descriptions send document content to whatever the operator wires up. That is
opt-in per run, recorded in the manifest, off in every default, and stated in
the README in the same paragraph as the offline claim rather than in a
footnote to it.

Reproducibility interacts with the existing idempotency cases: with
`SOURCE_DATE_EPOCH` set, the whole tree becomes byte-comparable across runs,
which strengthens a case that currently has to exclude one file.

The dispatcher adds one more name to the user's PATH. That is the whole cost,
and the distinct name keeps it from claiming a common word.

Bounding expansion changes behavior on documents that currently succeed,
slowly. Every ceiling is an option with a documented default, and every one
records a gap when it bites. A truncated extraction is never mistaken for a
complete one.

## Verification criteria

1. `python3 -m pytest test -q` exits 0 on the designated host at every phase.
2. `extract-for-ai` over a folder holding one file of each supported type
   writes one tree per file, exits 0, and names the extractor used for each.
3. With `SOURCE_DATE_EPOCH` set, two consecutive runs over the same document
   produce byte-identical trees, manifest included.
4. A second run with `--if-changed` over an unchanged document writes nothing
   and reports the skip.
5. Every manifest carries `schema`, `libraries`, `gaps` and per-unit extents.
6. `-j 4` over a dozen documents produces the same trees and the same report
   ordering as `-j 1`.
7. Each body file opens with front matter naming the source filename, its
   digest and the tool.
8. With `--describe-command` unset, no run opens a network socket and no body
   file differs from the pre-change output.
9. With `--describe-command` pointed at a script that always fails, the run
   exits 0 and records one gap per attempted asset, with no description field
   written.
10. With `--describe-command` pointed at a script that echoes fixed text, the
    description appears only in its own field, carrying the command and a
    timestamp, and a second run reuses the cache without re-invoking it.
11, 12 and 13 moved on 2026-09-10 to the accepted packaging plan, where they
    carry that plan's own numbers. They are left vacant here rather than
    reused, because the phases below cite criteria by number.
14. Running any wrapper removes a `~/.venv/` entry that no current wrapper
    claims, and leaves every claimed one alone.
15. A case asserts that the three OOXML libraries still parse with entity
    resolution disabled, and fails if a dependency bump changes that.

## Implementation plan

This follows the accepted packaging plan rather than interleaving with it, so
phases are numbered from its end.

| Phase | Work | Gate |
|---|---|---|
| 12 | Virtual environment reaping in the wrapper set | 1, 14 |
| 13 | Manifest: schema, extents, reproducibility, body front matter | 1, 3, 5, 7 |
| 14 | `--if-changed` and `-j` | 1, 4, 6 |
| 15 | The dispatcher | 1, 2 |
| 16a | The description record, its three states, and the in-tree cache | 1, 16, 17 |
| 16b | The `--describe-command` hook and its provenance record | 1, 8, 9, 10 |
| 17 | The entity-resolution regression case and the security section of the spec | 1, 15 |
| 18 | New formats, one per series, in the order the decision page settles | 1, and the tool's own cases |

Phase 11 is gone. Its four items were defects rather than enhancements, and on
2026-09-10 they moved to the accepted packaging plan, which schedules them
itself. Nothing replaced them here. Phase 16 comes last of the core set
because it is the only one whose default anyone could object to, and it
should land on a codebase that is otherwise settled.

## Decisions

Settled through the decision ladder, with the tier that discriminated.

**A generic command hook, not a vendor integration.** Tier 1 "correctness"
eliminates building on a vendor's agent tooling, on the documented restriction
above; tier 3 "robustness" then prefers one contract over several backends,
each with its own failure modes.

**Descriptions are recorded separately, never inline.** Tier 1 "correctness".
Inline output cannot be made correct for a repository whose contract is that
the tree never implies content it did not read.

**A failed description is a gap.** Tier 5 "diagnosability", reinforced by a
fact: the obvious backend does not distinguish rate limiting from failure in
its exit code, so guessing at the cause would be invention.

**Keep `generated`, honor `SOURCE_DATE_EPOCH`.** Tier 5 "diagnosability" keeps
the field, since a diagnosis wants it; tier 6 "flexibility" adds the override,
which costs nothing.

**Cache in the tree, keyed on the asset digest.** Tier 5 "diagnosability". A
cache outside the tree lets a stale entry outlive the run that produced it,
and the tree stops being self-contained.

**One tool per format family, named for the modern extension.** Tier 7
"default", and the repository's own precedent: `docx-extract` already covers
`.doc` and `.dotx` this way.

**Reap unclaimed virtual environments.** Tier 2 "reliability". The rule these
wrappers are written to requires it, and the first tool rename produces the
first orphan.

## Still open

Answered on the decision page of 2026-09-08, with the proposal itself
deferred.

**The tree format is worth writing up as a specification.** Agreed as a
position; no work is authorized by that agreement, and nothing here starts it.

**OCR and layout models stay a non-goal.** Agreed. The description hook is the
route for anyone who wants that, at their own choice and on their own machine.

**Which formats to add, and in what order** is deferred with the proposal.

**Whether the description hook ships in the first public release** is settled.
The addendum of 2026-09-09 reads `proceed` as a carve-out from the deferral,
splits the work in two, and names the caller it is built for first.

## Addendum, 2026-09-09: the description work is un-deferred, and its shape changed

The operator ruled that there is no reason to leave this deferred. The ruling
is narrow on purpose, and this addendum records its extent: the description
work is out of the deferral; everything else in this proposal stays deferred
where the disposition of 2026-09-08 left it.

It also resolves the standing contradiction. `proceed` on the description hook
against `defer` on the proposal containing it now reads one way, as a
carve-out, and nothing further needs confirming.

### What changed in the design

The hook is unchanged. `--describe-command` is still the mechanism, still
opt-in per run, still recording into its own field, still caching on the asset
digest, still turning a failure into a gap.

What changed is which caller it is built for first. The intended first use is
not a model invoked by the tool at all. The tool records that an asset carries
no description; a later assistant session, one that already holds the
extracted trees, started by the operator on the operator's own login, reads
the manifest, looks at the assets, and writes the descriptions back into the
tree through the same records the hook writes.

### Why that is a better first caller than the hook's own

It avoids the tier-1 elimination rather than arguing with it. Building on a
vendor's agent tooling directly was eliminated because a published package
cannot use a subscription and an API key contradicts the offline positioning.
Here the published package calls nothing: it opens no socket, reads no key,
and carries no backend. The positioning is intact by construction rather than
by default, a stronger claim than the one this proposal otherwise makes.

It disposes of the exit-code problem named above. There is no exit code to
misread, because there is no subprocess.

It places confidentiality the same way. Document content reaches a model only
inside a session the operator opened, with what the operator chose to open.

### What it costs, stated plainly

Provenance is weaker. A command is reproducible; a session is not. A record
saying a session wrote this cannot be re-run by a reader, so the field claims
less than the hook's field claims. What is knowable is recorded: that the text
was written in an assistant session rather than by a command, when, and
against which asset digest. Nothing beyond that is invented.

Nothing guarantees it happens. A hook runs or fails during the run; this
happens later or never. So the absence has to be legible in the tree rather
than inferred from a missing field, which is the one substantive addition
below.

The trigger is a convention, not a mechanism. The tree cannot make a session
occur; it can only be unambiguous about what is still owed when one does.

### What the tool actually needs

Less than expected. The read side needs nothing: the manifest already lists
assets with `kind: "image"`, which is all a later session has to find. The
write side is Phase 16's record and cache, already specified here: in-tree,
keyed on the asset digest, with `--if-changed` covering the reseed.

One thing is new. An asset's description has three states, not two, and a
reader must be able to tell them apart: never attempted, attempted and failed,
and written. A missing field conflates the first two.

### Phasing

Phase 16 splits. Neither half changes any other phase.

| Phase | Work | Gate |
|---|---|---|
| 16a | The description record, its three states, and the in-tree cache | 1, 16, 17 |
| 16b | The `--describe-command` hook and its provenance record | 1, 8, 9, 10 |

16a is the write target and has no caller in it, so nothing about its default
is objectionable and it need not wait for a settled codebase. 16b keeps Phase
16's original position, last of the core set, for the reason given there.

### Verification criteria added

16. A tree whose image asset has no description says so explicitly, and a
    reader can distinguish never attempted from attempted and failed.
17. A description written into a tree by hand survives a re-run over the
    unchanged document; a re-run over a document whose asset has changed does
    not carry the old description forward.

## Addendum, 2026-09-17: five sections are taken up elsewhere

`doc/proposal/one-command.md` takes up the dispatcher, extents, reproducible
trees, `--if-changed` and `--jobs`, because a large mixed import turned out to
need all five at once. It changes three of them. The dispatcher runs the tools
as processes, since in a checkout they cannot share an interpreter. `--jobs`
sits on the dispatcher alone. `--if-changed` compares the tool's version and
its settings as well as the digest. If that proposal is accepted, those five
sections are superseded by it; until then they stand as written, deferred.

Everything else here is untouched by it: front matter in the body, the
`--describe-command` hook, virtual environment reaping, the entity-resolution
case, the new formats, and the question of the tree as a specification.
