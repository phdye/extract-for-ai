# pptx-extract

## What this format hides

A slide is a bag of shapes at coordinates. Nothing in the file says which
shape is the point and which is decoration, and a great deal of a deck's
meaning is carried by things that are not text at all: a diagram built from
grouped autoshapes, a chart whose numbers live in an embedded workbook, a
picture that is the whole argument.

Two structures matter and are easy to lose. A group is a shape containing
shapes, arbitrarily deep, and a walk that does not recurse silently drops
everything inside it. A placeholder inherits from the layout and the master,
so a title that appears on screen may have no text of its own anywhere in the
slide part.

Speaker notes are in a separate part per slide and are frequently where the
author said what the slide means.

## What the library refuses, and which refusals become gaps

`python-pptx` raises `NotImplementedError` for shape types it does not model
and `KeyError` or `AttributeError` on parts of the object graph that are
optional in the format and assumed present in the library.

This is the tool where refusing to guess matters most, and where the family's
rule was first broken: a single grouped shape used to abort a thirty-slide
deck, and an untypeable chart did the same. Both are now rows.

Rows are written for:

- a shape whose type the library will not model, scoped to the shape
- a shape whose walk raised, scoped to the slide, which is then marked
  partial rather than complete
- a chart whose data the library cannot type
- a picture that is a link rather than a copy, which the file names and does
  not carry
- an embedded movie, whose bytes this tool does not extract at all
- every picture it does write out, declared as carried but not read
- slides beyond `--max-slides`

The last two are the family's common vocabulary rather than anything about
PowerPoint; `doc/design/Tree-Format.md` says what `interpretation` and
`extraction` mean. A chart's CSV is not among them, because the numbers are
in the tree.

`Gaps.probe()` walks a dotted attribute path as a string for exactly this
reason: the access that fails is recorded as the path that was attempted, so
a reader knows what was wanted and not merely that something went wrong.

## The tree, and this format's block

    deck.md              every slide in order
    slide/NNN.md         one slide, with its notes
    slide/NNN.json       the same as data
    asset/*              pictures and other embedded media
    manifest.json

`deck` carries `slide_count`, the geometry in EMU and in inches, the number
of slides with speaker notes, and the gap count.

The body file is `deck.md` rather than `document.md`, and the `--json`
envelope key is `decks`. The tool is named for the extension it reads; the
body is named for what the file holds.

## Where it departs from the common contract

This tool was called `deck-extract` until 2026-09-10. A tree written before
then carries a `.deck-extract` marker, and it is accepted as ours for one
release so that an existing tree does not suddenly demand `--force`. The
acceptance is removed in the release after the first published one, and the
constant carrying it is the only place in the shipped code where the old name
appears.

Legacy `.ppt` is converted by LibreOffice first. What counts as legacy is
decided by the first bytes once the name has passed as a PowerPoint one,
and a password-protected deck, a compound file holding `EncryptedPackage`,
is refused with exit 4 under either name (decision 0014).

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency, and the
two abort defects specifically: a grouped shape and an untypeable chart each
cost their own shape and not the deck. The members of a group reach the body.
A slide short of its shapes is marked partial. `--strict` turns any of it
into exit 5.

## Not verified

Placeholder inheritance is not resolved: a title that lives only on the
layout is not recovered, and nothing records that as a gap because nothing
looks.

Chart data is described rather than extracted; the embedded workbook is not
read.
