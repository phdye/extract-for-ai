# The tree format

What a run writes, and what a reader may rely on.

Every extractor in this family turns one document into one directory. The
directory's shape is common to all seven; what fills it is not. This document
is the contract: the parts that are the same everywhere, the parts that vary
by format, and the rule for how the whole thing may change.

`doc/design/Command-Line.md` describes how a run is asked for. This describes
what it leaves behind.

## The version

Every manifest opens with it.

    {
      "format_version": 1,
      "generator": { ... },
      ...
    }

An integer, first in the file, so a reader that stops after the opening
object already knows which format it is holding. It belongs to the family
rather than to one tool: a change to any tool's block advances it for all
seven. Seven independent numbers over one shared contract is how shared parts
drift apart, and it would leave a reader working out which of the seven
governs the field in front of it.

It is not the tool's version. `generator.version` carries that, and the two
answer different questions in both directions. Two tools at different
versions write the same shape. One tool can change shape without its version
moving. A reader that wanted to know whether a manifest has the field it is
about to read would otherwise need a table mapping seven version histories onto
format changes, maintained by somebody who does not have it.

It advances when a reader written against the previous version would be
wrong. It does not advance when a field is added that such a reader ignores.

A manifest with no `format_version` was written before the format was
versioned. Absence is not version zero, and nothing may read it as a number.

## One tree per document

    <slug>/
      .<name>-extract     the marker, written first
      manifest.json       provenance, counts, and the index
      <body>.md           the whole document, in reading order
      <unit>/NNN.md       one unit, retrieval sized
      asset/...           what was extracted rather than rendered
      context/*.json      what a describer of each image is shown
      ocr/*.json          each OCR-read unit's lines, boxes, confidences

The slug comes from the document, and the tree is named for it. `--output`
names the parent directory the tree is created in, never the tree itself,
because one run takes many documents and each gets its own.

The tree is wholly derived. Every run reseeds it, so an edit made inside one
does not survive the next run.

`context/` and `ocr/` are written by the two tools that meet pixels,
`pdf-extract` and `screencast-extract`. Neither is linked from the text:
each file belongs to one asset or one unit, and the manifest names it. They
are directories of their own rather than files under `asset/` or beside a
unit's markdown, so that each directory holds one kind of file and every
file under `asset/` stays content a reader follows.

### The marker

`.<name>-extract`, written before anything else, is how a tool knows a
directory is its own to replace. A tool refuses to delete a directory it did
not write unless `--force` says otherwise, and the marker is the only file a
tree is guaranteed to have: it is written first, and a manifest can be absent
or unparseable when a run fails partway.

It carries a `body:` line naming the file that holds the whole document.
That filename differs per tool -- `document.md`, `deck.md`, `workbook.md`,
`message.md`, `database.md`, `recording.md` -- and a tree holds the text twice, once whole
and once split by unit. A reader that takes both counts every claim twice,
so the tree has to say which file is the whole one.

## The manifest

### What every manifest carries

Four things. Every tool writes all four, and a manifest missing one is a
defect rather than a variation.

`format_version`, above.

`generator` -- who wrote this tree.

    name        the tool
    version     the tool's version
    generated   when, to the second, in ISO 8601
    settings    the options that decided what this tree holds
    body        the file holding the whole document
    libraries   the third-party versions actually imported, where the tool
                names any

`generated` is the clock unless a run pinned it. `--timestamp WHEN` takes
seconds since the epoch or an ISO 8601 date and time; below it sits
`SOURCE_DATE_EPOCH`, and below that the clock. Pin it and two runs over an
unchanged document write identical trees, manifest included, which is what
lets a tree be committed beside the document it came from. A number is read
as UTC, so a tree pinned to one is the same tree on every host.

`settings` is the settled value of every option that changes what the tree
holds, where this run did not leave it at its default -- only the
differences, because a block listing every option at its default would grow
with the option set and say nothing. A value whose option takes a path or a
regular expression is recorded as `sha256:` and its digest: a path is a fact
about the extracting machine, which is why `source` carries no path either,
and a redaction pattern is often the secret it exists to remove. Volume,
color, `--output`, `--force`, `--dry-run`, `--json`, `--strict` and the two
configuration options are not in it; none of them changes what the tree
holds.

Together with `version` and `source.sha256`, `settings` is what `--if-changed`
compares. A tree is left alone when all four agree, and rebuilt when any one
of them does not.

`libraries` is worth its space because a gap belongs to the release that
refused an access and not to the format. Evidence recorded against one
pinned version of a parser is evidence about that version.

`source` -- where the tree came from.

    filename    the basename, never a path
    sha256      of the source bytes
    size_bytes  of the source
    converted   true when the input was a legacy binary format that
                LibreOffice converted before this tool read it

The filename and not the path. A path is relative to wherever the tool ran
and resolves against nothing in the tree, so a manifest carrying one tells a
later reader something false about a machine it cannot see.

`gaps` -- everything this tree does not hold. An array, present on every
manifest, empty on a clean run. See the section below for the row.

It is in the core rather than beside it, and that is the one thing this
format promises that its neighbours do not. A converter that reports a
quality score tells a reader how much to trust a document; this one tells a
reader which object is missing from it. A tool that cannot say what it lost
is not a tool with a feature switched off -- it is not doing the thing this
family exists to do, and half a family that does it is worth much less than
none, because a consumer cannot tell which half it is holding.

### What a manifest may carry

`assets` is optional, and optional on purpose: a message has no slides and a
workbook of numbers has no pictures, so requiring the key would make a tool
write an array it has no meaning for. Six of seven write it. Each element
names a file under `asset/`, the unit it came from, and its `kind`: `image`
for extracted media or a rendering, `data` for a table rendered as CSV,
`vector` for a drawing written as SVG, `attachment` for an embedded file
that is none of these. `msg-extract` has none; its attachments are
their own array, because an attachment is a part of the message rather than
something extracted from one.

An optional block and a core claim are different things, and the difference
is whether every format has one. Every format hides something, which is why
`gaps` is not on this list.

### What a unit costs to read

Every entry that names a unit's markdown file carries `characters`: the
length of that file as written, and of the file rather than of the text that
went into it, because the file is what a reader opens. The format block --
`document`, `deck`, `workbook`, whichever noun the tree's body is named for
-- carries their sum, so a reader budgeting for the whole document and one
budgeting per unit read the same number.

Characters and not bytes. A checkout that converts line endings changes the
byte count of every unit in every tree and nothing about what a reader pays.
Divide by four for tokens, to first order, for English prose.

A tree whose body is its only markdown file has no unit array; there the
format block counts the body, which is the same rule with one unit.

### What the document said, and only that

A property the source does not carry is absent rather than defaulted. The
three OOXML libraries each synthesize a core-properties part, stamped with
the clock, for a package that has none, so a manifest built by asking the
library reported a modification time the document never had -- wrong before
it was unstable, and unstable is only how it was noticed. The package is
asked instead of the library, and a document with no core properties gets an
empty block.

### Description records

`descriptions` is optional; `pdf-extract` and `screencast-extract` write it,
one record for every image under `asset/`. It maps the image's SHA-256 to
what decision 0004 calls a description record:

    asset              the file it describes
    state              never_attempted, failed, or written
    context            {path, sha256} of its context bundle, or null
    text               the description
    summary            a sentence of it
    kind               diagram, chart, table, screenshot, photo or other
    transcribed_text   text read off the picture
    entities           what a diagram names
    relationships      what it connects
    data               a chart's or table's rows
    model              the model that wrote it, where known
    writer             what wrote it
    written            when

A run writes the record in its never-attempted state, with every field but
`asset` and `context` null, and never fills it. A description enters from
outside the run, and the digest is the key so that it survives a reseed.
Decision 0007 added the fields after `context`; a record without them was
written before, and reads as never attempted.

`descriptions_owed` lists the digests whose record is `never_attempted` or
`failed`: an image with no measured coverage first, then the lowest
coverage, then by asset name, so a pass that fills them starts where the
most is missing.

The context bundle, `context/<asset stem>.json`, is what the describer is
shown beside the picture: the asset and its digest, its unit, and whatever
the tool knows around it -- the image's box and resolution, labels inside
it, a caption near it, text before and after it, lines already read from it
and how much of its ink they cover, and, for a screen, what was said while
it was up. The record's `context.sha256` is the digest of the bundle as
written, so a description can be traced to what its writer was shown.

### OCR evidence

Where a tool reads text from pixels, the unit's manifest entry carries an
`ocr` block -- the engine and its version, the traineddata digest per
language, the language, scale, page segmentation mode and treatment, the
operator's vocabulary as a term count and digest where one was handed to
the engine as user words, the length-weighted mean confidence, the ink
coverage, whether the unit counts as read, and counts of lines and labels
-- and names its evidence file,
`ocr/<unit>-NNN.json`, which holds every line with its box and confidence
and the labels the label pass found. Boxes are pixels of the image that was
read. A unit counts as read when at least half of its ink lies inside words
read with confidence 60 or more; the measurement behind that is
`measurement/ocr-reading.md`.

### Every asset is linked from the text that owns it

A file under `asset/` is named by the markdown for the unit it came from --
the page, the slide, the sheet, the section -- and by a path that resolves
from the file doing the naming. The tree holds its text twice, so that is
two links: `asset/NNN-img-01.png` from the body at the root, `../asset/`
from the unit file one directory down.

The manifest is not a substitute. Its `assets` array names every one of
these files, and a reader who has it open can find them; the contract is
that the body is the document and the unit files are its parts, so a tool
that writes content somewhere the text does not point at is relying on a
reader the tree never promised. The same tree format must not need two
reading strategies depending on which tool wrote it.

Stated 2026-09-13, after a measurement over a private document corpus where
four tools kept this by habit and two did not: a PDF put dozens of images in
`asset/` and linked none of them, and a workbook did the same with its one. `test_conformance`
now asserts it -- every file under `asset/` resolves from some markdown in
the tree -- which is why the rule is here rather than in each tool's page.
Resolution, not the bare filename, is what is asserted: checking only that
the name appears somewhere passes a tree whose links all point nowhere,
which `pptx-extract` had been writing into its per-slide files.

### What varies

Exactly one block named for the format -- `document`, `deck`, `workbook`,
`message`, `database`, `recording` -- holding the counts and properties that
only make sense for it, and the arrays of units the format has:

    pdf          document    pages
    docx         document    sections
    pptx         deck        slides
    xlsx         workbook    sheets
    msg          message     (attachments)
    accdb        database    tables, queries
    screencast   recording   segments, screens, documents

A block may also carry a record of its own that is not a unit array.
`recording.reconciliations` is one: a row per rebuilt document comparing
what was recovered with the count the recording showed, written whatever
the comparison found. A reader filters its gap rows on the access
`reconciliation`, below, and reads the record for the numbers.

Each tool's own document under `doc/design/tool/` describes its block and its
unit array in full. Two of the blocks are both named `document` and share no
keys, which is a fact about the two formats rather than a convention.

## Gaps

Whatever the format hides, the tree says so and the manifest counts it.
Silence reads as absence, and absence is a lie when the content was simply
unreachable.

A gap row records one access a library refused, or one omission the tool
intends:

    unit      what it happened to: kind, and number or name
    object    what the object was called
    access    the attribute path or operation attempted
    error     the exception type, or null for a declared omission
    detail    the message, or the reason for the omission
    scope     how much was lost
    kind      unintended, or declared

The array is present and empty on a clean run, so a reader can tell
"nothing was lost" from "nothing was looked for". A manifest without the key
was written by a tool that predates this rule or by one that is not finished;
absence means unknown, never zero, and it is a defect to be fixed rather than
a state to be handled.

`--strict` turns any row into exit 5. Without it the rows are still written
and the exit code is unchanged, because a gap is a fact about the document
rather than a failure of the run.

### Content the tree carries but does not read

Some accesses have a fixed spelling, because a consumer filters on the
access and not on the sentence beside it:

    interpretation   the bytes are in the tree; nothing read them
    extraction       the object is in the document; its bytes are not in the
                     tree at all
    reconciliation   a rebuilt text disagrees with the count its source
                     showed, or nothing showed one
    redaction        text matching an operator's pattern was replaced before
                     the tree was written
    recognition      text read from pixels averages below the run's
                     confidence floor, and may be misread
    rendering        a page that draws vector content was not rendered, and
                     its drawings are not in the tree

Every image written under `asset/` carries an `interpretation` row naming the
asset, unless the tool read its content into a unit, and so does every
attachment and embedded object. Read means read in the sense above: most of
the image's ink inside confidently read words. A screen `screencast-extract`
read, or a scan `pdf-extract --ocr` read, is the case that exception is for:
its content is in the unit, and a row saying nothing read it would be false.
An image some text came off but most of whose ink is lines or picture -- a
diagram under a heading -- carries the row, and so does one nothing was read
from. Stated 2026-09-17; before, any text at all counted as read, and a
diagram under a heading was absent from the rows. Stated
2026-09-15; without it every recording tree would exit 5 under `--strict`
by construction, since the tool keeps a frame for every chapter. A CSV asset carries
none: a table rendered to CSV is the content, transposed, and the rows are in
the tree for anyone who wants them. An SVG drawing carries none for the same
reason: it is the drawing as the file stores it, labels included, while the
PNG of the same drawing carries the row. An author's alt text does not settle the
question either, because it is a label the body already carries rather than a
reading of the image.

The split is what makes the array usable by a later pass. Something can be
done about an `interpretation` row, which names bytes on disk; nothing can be
done about an `extraction` row, which names content that never arrived.

One consequence is worth stating where it will be found. A document holding a
single undescribed photograph exits 5 under `--strict`, because the tool
carried a picture it could not read. A caller who wants to fail only on
errors has exit codes 1 through 4 and should not pass the flag.

## Compatibility

A reader may rely on:

- `format_version`, `generator`, `source` and `gaps` in every manifest, with
  the keys above.
- The marker existing, naming its tool, and carrying `body:`.
- The body file named by `body:` holding the whole document.
- A unit's markdown file being where its manifest entry says it is.
- Every file under `asset/` being linked from the markdown for its unit, by
  a path that resolves from the file carrying the link.
- A path named in `ocr.evidence` or in a description record's `context`
  existing in the tree.

A reader may not rely on:

- Any block or array outside the four common keys being present. `assets`
  is the common optional one, in six of seven.
- Key order beyond `format_version` coming first.
- The absence of keys. New ones may be added without advancing the version,
  and a reader that fails on an unrecognized key will break.
- A unit file holding every row of a table or a sheet. `table/NNN.md` has
  shown a sample and named the CSV since `accdb-extract` was written, and
  `sheet/NNN.md` does the same above `--sample-over` rows; the body, the
  unit's JSON and the CSV hold every row either way, and the manifest entry
  says in `rendered_rows` how many the unit shows. The file named by `body:`
  is the whole document; a unit file is retrieval sized, which is a
  different promise.
- Anything about `MAP.md`. It is written above the trees rather than inside
  one, by `extract-for-ai-map`, and it is not part of this format.

## Not verified

The compatibility rules above are stated, not enforced. Nothing in the suite
asserts that a manifest is readable by a consumer written against an earlier
version, because no such consumer exists in this repository; the rule that
absence of `format_version` is not version zero has no reader to hold it.

The four-key core above is enforced as of 2026-09-11: `test_conformance.py`
holds every tool to it, against a fixture of each tool's own type, and
`manifest_core` is the one place the four keys are written so that a tool has
to go out of its way to omit one.

Two inconsistencies are recorded rather than fixed:

- `source_record` and `generator` are shared helpers that three and one tools
  respectively still inline, identically. They agree today by inspection, not
  by construction.
- `xlsx-extract` writes `workbook.gaps` as an integer count beside the
  top-level `gaps` array. One name, two types, one manifest.
