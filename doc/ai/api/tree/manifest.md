# manifest.json

Read when: you are parsing a manifest, or writing one.

## Four keys every manifest carries

A manifest missing one of these is a defect rather than a variation.

    {
      "format_version": 1,
      "generator": { ... },
      "source":    { ... },
      "gaps":      [ ... ]
    }

`format_version` is first in the file on purpose, so a reader that stops
after the opening object already knows which format it holds. It is an
integer belonging to the family: a change to any tool's block advances it for
all seven. It is not the tool's version.

A manifest with no `format_version` was written before the format was
versioned. Absence is not version zero, and nothing may read it as a number.

## generator

    name         the tool that wrote this tree
    version      the tool's version
    generated    when, to the second, ISO 8601, local time
    body         the file holding the whole document
    libraries    third-party versions actually imported

`libraries` appears where the tool names any: `pptx-extract`, `xlsx-extract`,
`pdf-extract` and `screencast-extract` today. It is worth its space because a gap belongs to the
release that refused an access and not to the format. Evidence recorded
against one pinned parser is evidence about that parser.

## source

    filename     the basename, never a path
    sha256       of the source bytes
    size_bytes   of the source
    converted    true when LibreOffice converted a legacy binary first

The filename and not the path. A path is relative to wherever the tool ran
and resolves against nothing in the tree, so a manifest carrying one would
tell a later reader something false about a machine it cannot see. If you
need to know where the document came from, record it yourself alongside;
the tree will not do it for you.

`sha256` is the honest join key across runs and across corpora.

## gaps

An array, present on every manifest, empty on a clean run. That is the whole
point: a reader can tell "nothing was lost" from "nothing was looked for".
`gap.md` has the row.

## What a manifest may carry

`assets` is optional and optional on purpose — a message has no slides and a
workbook of numbers has no pictures, so requiring the key would make a tool
write an array it has no meaning for. Six of seven write it; `msg-extract`
does not, because an attachment is a part of the message rather than
something extracted from one, and its attachments are their own array.

`descriptions` and `descriptions_owed` are optional; `pdf-extract` and
`screencast-extract` write them. `descriptions` maps the SHA-256 of each
image under `asset/` to a description record; `descriptions_owed` lists the
digests whose record is not written, least-read first. The record and the
context bundle it names are in `asset.md`.

A run writes every record never-attempted and never fills one. A description
enters from outside the run, and the digest keys it so that it survives a
reseed.

## What varies

Exactly one block named for the format, holding the counts and properties
that only make sense for it, and the arrays of units the format has:

    docx    document    sections
    pptx    deck        slides
    xlsx    workbook    sheets
    pdf     document    pages
    msg     message     attachments
    accdb   database    tables, queries
    screencast  recording   segments, screens, documents

A block may carry a record that is not a unit array.
`recording.reconciliations` is one: a row per rebuilt document, written
whatever the comparison found.

Two blocks are both named `document` and share no keys, which is a fact about
the two formats rather than a convention. `format/<name>.md` describes each
in full.

## A wart

`xlsx-extract` writes `workbook.gaps` as an integer count beside the
top-level `gaps` array. One name, two types, one manifest. Read the array.
