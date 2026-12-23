# A tool for conversations captured as pixels: `chat-extract`

Author: Philip Dye
Date: 2026-09-18
Status: draft 2026-09-18, awaiting acceptance
Depends on: `doc/proposal/extension-proposes-the-tool-disposes.md`

A conversation captured as screenshots should be extracted by
`chat-extract`. It segments bubbles out of a client's pixels, reads them
with the recognizer two tools in this family already carry, and joins a
scrolled series into one document. It writes a gap row for every seam it
could not close. No tool in the package declares an image extension, so a
capture of a conversation has no tool, no tree and no way into a corpus.

## Context

The occasion was a single PNG capture of a desktop chat client in a dark
theme. Its features are common to most such clients. One speaker's bubbles
sit on the right with a timestamp and no name. The other side's bubbles
carry an avatar and a group header naming the participants and a time. A
bubble carries a reaction pill, and the bottom edge cuts through the
composer. Running `extract-for-ai` over such a file answers `no extractor`,
which is correct and useless.

For illustration, the rest of this document uses an invented conversation.
Two neighbors, Ana and Ben, plan a garden swap. The left side opens with
the header `Ana, Ben  Tue 9:40`, then "Do you still want the tomato
seedlings?" Ana answers on the right with "Yes, six if you have them", and
Ben's "ok" carries a thumbs-up pill.

A conversation is longer than a viewport, so whoever captured one image
captured others above and below it. That is the shape of the problem, and
no existing tool has that shape. Six tools read a document out of a file.
The seventh reads a recording; it already knows that a presented state can
outrun its window, which is why it carries a `documents` array beside its
`screens`.

Two documents this one leans on are not yet settled.
`doc/proposal/extension-proposes-the-tool-disposes.md` is what routes an
image to this tool at all, and what proposes a series of images to it as
one document; without it, nothing hands a PNG to anything.
`doc/proposal/html-extract.md` is a draft awaiting acceptance, so the tool
described here is the eighth or the ninth depending on which lands first.
The counts of tools in `doc/design/Tree-Format.md`,
`doc/design/Architecture.md`, `AGENTS.md` and `README.md` move accordingly.

## Goals

1. One conversation, across however many captures carry it, becomes one
   tree that keeps the whole contract in `doc/design/Tree-Format.md`.
2. Every message the pixels show reaches the body in order, with its
   speaker, its side and its timestamp recorded as read.
3. Every seam the tool could not close, and every message it could not read
   whole, is a gap row a consumer filters on by a fixed access.
4. Nothing is invented to fill a field.

## Non-goals

The tool does not understand what a conversation means, and it summarizes
nothing. It recognizes no face and names no person beyond the characters
printed beside a bubble. Emoji are not read as glyphs: a reaction is a
countable pill and an `interpretation` row. Link targets are gone, since
pixels carry no href; so are threads, edits and read receipts. Beyond
choosing a skin, the tool does not identify which client a capture came
from, and it reports no such identification. It scrapes no service and
opens no socket. It carries no layout model and no table-structure model;
`doc/proposal/reading-pixels-and-describing-them.md` already leaves that
ground to dedicated document-layout tools.

## The design

### Shape

    <slug>/
        .chat-extract       body: conversation.md
        manifest.json
        conversation.md     every message, in order, seams marked
        message/NNN.md      one turn
        screen/NNN.md       one source capture, and what was read from it
        asset/              each source image; avatar crops, when asked for
        context/*.json      what a describer of each image is shown
        ocr/*.json          each read region's lines, boxes, confidences

The format block is `conversation`; there are two unit arrays, `screens` and
`messages`.

    conversation.title      the group header as read, where one was read
    conversation.skin       the skin used, how it was chosen
    conversation.screens    how many captures contributed
    conversation.join       method, score per seam, and the order settled on
    screens[]               number, asset, geometry, ocr, regions, markdown
    messages[]              number, screen or screens, side, speaker, time as
                            read, text, reactions, markdown

`source` is the one place the contract bends; the bend is named in the open
questions below rather than settled here.

### Reading one capture

A skin names the background, the bubble fills, the alignment axis, the
avatar box and the shape of a group header. With one in hand, segmentation
is arithmetic over runs of fill against background. The boxes it returns go
to `src/extract_for_ai/reading.py` exactly as a screencast screen's crops
do: enlarged twice, inverted where dark, read word by word with boxes and
confidences, scored for ink coverage. A bubble whose coverage falls below
the threshold keeps what was read and carries the row that says so. The
reaction pill is counted, not decoded. The skin identifies the composer, the
sidebar and the top bar, and they are excluded from the message stream,
which is what lets the join work at all.

### Joining a series

Chat scroll is vertical translation of a fixed-width viewport, so alignment
is one-dimensional. Two independent signals find it. A message signature is
the alignment side, the box shape, the text read and the digest of the
avatar region. A pixel offset is the vertical shift that best registers one
scrolling region against another. The signature is required and the offset
corroborates it; both are recorded per seam.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder, named rather than numbered.

1. OCR is not optional here; it runs on every capture. The non-goal agreed
   in `doc/proposal/enhancements.md`, which `pdf-extract` also keeps, is
   "off by default, deterministic, offline", not "never". The same proposal
   records that the screencast tool is different by nature, because its
   screen half is nothing without OCR. A chat capture has no text layer at
   all, so a tool with the reader off writes an empty tree, which is the
   silence `AGENTS.md` forbids. Tier 1, correctness. The family's rule
   against sockets is untouched: Tesseract runs from weights on disk through
   a program on `PATH`, and is already how two tools here read pixels.

2. The series is the document, not the screenshot. `AGENTS.md` says "One
   tree per document... a tool never merges into a tree", and
   `doc/design/Tree-Format.md` says every extractor turns one document into
   one directory. The prohibition has to be read with the clause that
   follows it, "and reseeded on every run": what it forbids is a later run
   reaching into an existing tree and adding to it. A series reseeded
   wholesale from its members on every run breaks no part of that. What it
   does change is `source`, which today is one filename, one digest and one
   size; that change is an open question below rather than a decision here.
   The reason to take it on is tier 1. A conversation captured across, say,
   five viewports is one document. Five trees hold five fragments, each
   truthfully declaring itself a fragment, while the document itself is in
   no tree at all.

3. Two kinds of unit, following the seventh tool. A `screen` unit per source
   image holds what was read from it; a `message` unit per turn holds the
   turn, in order, naming the screen or screens it came from. This is the
   shape `screencast-extract` already carries, where `documents` are rebuilt
   from contributing `screens` and each records how well the rebuild
   matched. Tier 4, battle-tested: proportionate and auditable, on the
   family's own precedent. One consequence is worth stating plainly.
   `common.measure_units` counts characters per unit array, so text present
   in both a screen and a message is counted twice, exactly as the
   screencast tree already counts it.

4. Clients are described by data, not by code paths. A purely generic
   segmenter died at tier 1, correctness. Some clients draw no bubbles at
   all, only flat rows beside an avatar gutter, so a rule reaching for the
   largest fill-colored rectangles finds nothing there, and the tool is
   meant to be general. Data then beat per-client code at tier 2,
   reliability: one code path and a growing file of skins age together,
   where a path per client ages unevenly. Shipped skins plus operator
   additions, through the existing layered configuration, sit at tier 6,
   flexibility. A skin file is a path, the settings record already digests
   those, and `--if-changed` therefore sees a changed skin.

5. The skin is detected and the detection recorded; `--skin` pins it.
   Tier 5, diagnosability. An auto-detected skin nobody wrote down turns
   every misread into one that cannot be attributed.

6. A join rests on message signature, corroborated by pixel offset.
   Signature survives a window resized between captures, where bubbles
   reflow and pixel correlation cannot work at all. Offset is exact when it
   applies, with one trap worth naming: the top bar, the composer and the
   sidebar do not scroll, so they register perfectly at offset zero, and a
   false join follows unless the scrolling region is identified first.
   Tier 2, reliability. Signature is required, offset corroborates, and
   both are recorded. When the two disagree, that is a declared gap rather
   than a silent choice between them.

7. A join that cannot be made costs the join, never the series.
   `doc/proposal/gaps-not-aborts.md` settles the policy; this applies it.
   Every image is extracted and one tree is written. The seam becomes a gap
   row carrying the method attempted, the best score reached, and whether
   the missing span is bounded. Exit 0, because every image parsed; exit 4
   keeps its published meaning. Tier 1, on the family's own contract.

8. A failed join needs a new `access` spelling, and `continuity` is it.
   `doc/design/Tree-Format.md` fixes a vocabulary consumers filter on:
   `interpretation`, `extraction`, `reconciliation`, `redaction`,
   `recognition`, `rendering`. Reuse died at tier 1. `extraction` means the
   object is in the document but its bytes are not in the tree at all,
   which is false when the text is in the tree and only its place in the
   conversation is unknown; `reconciliation` means a rebuilt text
   disagreeing with a count. Tier 7, a reasonable default, chose
   `continuity` over `stitching`, because it generalizes past this tool: a
   multi-part scan, or a recording with a break in it, wants the same word.
   This enters a published vocabulary, so it is a one-way door.

9. An unbounded loss is marked as unbounded. A bubble touching the frame
   edge is a detectable clip, its extent bounded by the frame. A pair of
   captures with no overlap at all is not: nothing in the pixels says
   whether one message is missing or a hundred. `scope` today carries
   `shape`, `unit`, `document` and a few others, none of which says "extent
   unknown". A consumer without that has to parse English out of `detail`,
   which is the very argument `doc/proposal/gaps-not-aborts.md` makes for
   separating `interpretation` from `extraction`. Tier 5.

10. Captures that are not the same conversation are refused as a group, not
    stitched. Zero overlap together with different participants and
    different group headers is evidence against the group, not a gap in it.
    Tier 1: a tree claiming a document that does not exist is the lie the
    whole contract is written against. The tool reports which members it
    joined and extracts the rest on their own, which is the disposal half of
    the routing proposal. One consequence needs naming. A tool that writes
    more than one tree from what the dispatcher handed it as one item
    returns records the dispatcher's per-source indexing does not expect
    today, so the two proposals have to agree on that shape before either
    lands.

11. Nothing is invented to fill a field. In the example, Ana's bubbles on
    the right carry a timestamp and no name, so the role is recorded and
    the name is null, with a gap row saying why; a label like "Me" is a
    fabrication the tree would carry forever. `Tue 9:40` is recorded as
    read, with no date, because a date taken from the capture file's
    modification time is a fact about a filesystem rather than about the
    conversation. A display-text link loses its target permanently. Tier 1
    throughout.

12. Avatar crops are not written unless asked for. Identity clustering needs
    the digest of the cropped region, not the file, so the clustering
    survives without the crop. A chat capture is almost always personal data
    about third parties. `--redact` is on by default and reaches text
    through `reading.Reading.redact`, but nothing it does can reach a face
    in an image. Tier 3, robustness: writing third-party faces into a tree
    bound for a corpus is an exposure the default should not create, and
    withholding the crop costs nothing secured above. An option turns them
    on, and the operator can reverse this call.

13. Each source image is an asset, linked from its screen unit.
    `test/test_conformance.py` asserts that every file under `asset/`
    resolves from some markdown in the tree; `common.asset_prefix` and
    `common.asset_link` are where that is kept right. Tier 1.

14. Fixtures are synthesized, never a real capture.
    `doc/proposal/html-extract.md` sets the precedent on licensing, as the
    OCR reading measurement did when it synthesized its stills. There is a
    sharper reason here. A real chat capture carries real names, real faces
    and real addresses, and a fixture is committed forever. The capture that
    prompted this proposal is not a candidate.

15. The body holds the whole conversation, seams and all.
    `doc/design/Tree-Format.md` lets a reader rely on the body file named
    by `body:` holding the whole document, so an unjoined series still
    produces one body, with the break marked inside it, rather than a tree
    with no front door. Tier 1.

## Alternatives considered

**One tree per screenshot.** The cheapest design, and it leaves `source`
untouched. It dies at tier 1: the conversation is the document, and it
would exist in no tree.

**Pixel correlation alone for the join.** Dies at tier 2 on a window resized
between captures, which is an ordinary thing for a person to do rather than
an exotic one.

**Requiring pixel offset and signature to agree.** Dies at tier 1 for the
same reason in the opposite direction: it refuses joins that are real.

**Asking the operator to supply the order and the overlap.** Dies at tier 5,
because the tool then records the operator's claim as though it were
evidence. It survives as an override that is recorded as an override.

**A generic `image-extract` that OCRs anything and writes a description
record.** A reasonable tool, but not this one. It decides nothing about
conversation structure, and it would claim the same extensions.

## Cross-cutting

### Compatibility

A new tool, a new block and one new `access` spelling; nothing existing
changes. The `continuity` access is additive to a list a reader already
handles, so by decision 0002 the format version does not advance.

### Dependencies

Pillow, which the family already pins, and Tesseract as a required converter
rather than an optional one: exit 3 when it is absent, which is the
published meaning of that code. No model is fetched; the traineddata digest
is recorded per read as `reading.py` records it.

### Migration

None. Nothing on disk predates this tool.

### Idempotency

Nothing reads a clock but `generator.generated`. Screens are numbered by the
settled order and assets by screen, so a reseed over the same inputs writes
the same bytes.

### Security

The tool parses hostile input by definition, executes nothing, fetches
nothing, and writes only under the tree. Asset names come from kinds and
counters through `slugify`, never from text read out of a capture.
Redaction runs before the tree is written; the OCR evidence goes through the
same replacement as the body, which is what `reading.Reading.redact` exists
for.

### What adding a tool owes

From `doc/ai/api/python/new-tool.md` and what the seventh tool touched: the
module; a `chat-extract` wrapper in `bin/` and its requirements file; the
script entry and the extra in `pyproject.toml`; `MANIFEST.in`; a `chat.md`
design page in `doc/design/tool/` and its line in
`test_design_docs.REQUIRED`; a `chat.md` page in each of `doc/ai/cli/tool/`
and `doc/ai/api/tree/format/`, with regenerated route tables; a fixture
and a row in the conformance and command-line contract cases; the import
table in `test/test_recording.py`, which gains an edge to `reading`; a
decision record; the changelog.

## Verification criteria

1. A single capture produces a tree whose body holds every message in
   order.
2. A three-capture series with real overlap produces one tree, one body,
   and no message written twice.
3. The same three, shuffled, produce the same tree.
4. A series with a deliberate scroll jump produces one tree carrying a
   `continuity` gap whose scope says the extent is unknown.
5. Two captures of different conversations produce two trees, and a report
   naming the rejected group.
6. A capture whose bottom bubble is clipped carries a bounded gap.
7. `--redact` replaces a matched address in the body and in the unit files.
8. No file under `asset/` is unreachable from markdown.
9. `--strict` exits 5 on any of the gaps above.
10. `python3 -m pytest test -q` is green on the designated host, against
    the wrappers and against an installed distribution.

## Implementation plan

Leaves first, and the least understood leaf first.

1. Segmentation against synthesized fixtures on one shipped skin, with the
   measurement the open questions ask for.
2. The join, against fixtures built by cutting one tall synthesized
   conversation into overlapping viewports, with and without a resize.
3. The tree, the manifest, conformance and idempotency.
4. The documents and the moved counts, in the same commits as the code they
   describe.
5. The release.

## Open questions

Each of the first two is a fact owed a measurement before implementation: a
page under `doc/design/measurement/`, a `measure.sh` beside it, a
dated transcript whose `verdict` words a rerun reproduces, and a row in
`test/spike-regen.tsv`.

How much overlap a series needs before a join stops being ambiguous, and
what score separates a real join from a coincidental one on short repeated
turns such as "ok" and "thanks". Page to be written: `chat-stitching.md`.

Whether bubble segmentation on a known skin is as near-deterministic as it
looks, across the clients the shipped skins cover, and what happens at the
small text heights of a native-resolution capture. Body text in such
captures sits at the low end of the heights
`doc/design/measurement/ocr-reading.md` covered. That page reads only
synthesized stills, and its own "Not verified" section warns that its
tie in frame choice may not survive real frames. Page to be written:
`chat-segmentation.md`.

One question is reserved to the operator. Is the tool's scope
conversations, `chat-extract`, or captured interfaces at large,
`screenshot-extract`, with chat as one skin among several? It cannot be
deferred. The console script, the packaging extra, the module, the marker
file `.chat-extract` and the route tables in the documentation all carry
the name. Renaming a shipped tool is a migration this family has already
paid for once: `deck-extract` became `pptx-extract`, and
`prepare_destination` grew a `legacy` parameter to keep the old trees
readable.

The change to `source` is the third open item. A tree built from five files
has five filenames, five digests and five sizes, and
`doc/design/Tree-Format.md` publishes `source` as one of four keys a reader
may rely on. Whether that becomes an array, or a synthesized record with the
members beneath it, belongs to the routing proposal and to a format
decision taken with it.

## Not verified

No segmentation has been run, and no join. The design rests on one capture
from one client in one theme, read by eye, and on measurements taken over
synthesized stills of screen text at heights this material sits at the
bottom of. Whether a reaction pill, a quoted reply block and a system
message are separable from a bubble by fill alone is assumed and unmeasured.
Nothing here has met a light theme.

## Decision log

2026-09-18. First draft. The tier citations above are the reasoning as it
stood when the document was written; entries are appended here as the
implementation settles what this draft leaves open.
