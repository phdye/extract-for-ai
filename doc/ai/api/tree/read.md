# Reading a tree, for an agent

Read when: you have a tree and a budget, and you want the content without
reading anything twice.

## The recipe

1. Read the marker, `.*-extract`. Take the tool name from the filename and
   the body filename from the `body:` line.
2. Read `manifest.json`. Take `source.filename`, `source.sha256`, the unit
   array, and `gaps`.
3. Read **either** the body file **or** the unit files. Never both.
4. If `gaps` is non-empty, decide what to do about it before concluding
   anything about what the document says.

Step 3 is the one that costs tokens if you get it wrong. The tree holds the
document's text twice, whole and split, so a reader that takes both counts
every claim twice and will find the document agreeing with itself everywhere.

## Which of the two

Take the body file when you want the document: it is in reading order, it is
one file, and it is what the marker points at.

Take the unit files when you are retrieving rather than reading — you know
you want slide 14 or sheet "FY26", and the manifest's unit array has told you
which file that is. Each unit file stands alone.

Take the `NNN.json` beside a unit only when you need the structure the
markdown flattens: cell types and formulas, shape geometry and z-order, block
styles and list levels.

## What the manifest saves you

The unit array is an index. Each entry carries the number, the title or name,
and the relative path of the markdown and JSON. Read the path from there
rather than building it, and use the titles to decide which units are worth
opening instead of opening all of them.

Counts in the format block answer questions without opening anything:
`document.pages_without_text` says how much of a PDF is not in the tree,
`workbook.unevaluated_formulas` says how much of a spreadsheet was never
computed, `database.missing_dependencies` names the external objects an
Access file reaches for, `recording.reconciliations` says how far each
document rebuilt from a recording agrees with the count its window
showed.

## Reading the gaps before trusting the text

An empty array means the run was clean. A missing array means unknown, never
zero.

Rows whose `access` is `interpretation` name files under `asset/` that are in
the tree and unread — usually images. If the answer you are after could be in
a picture, that is where it is, and a later pass can describe them. Rows
whose `access` is `extraction` name content that never arrived; no amount of
work on this tree recovers it.

A row with `scope` naming the whole document is worth attention before any
other reading. One naming a single shape usually is not.

## Tables

A table appears twice on purpose: rendered inline in the markdown, where it
reads, and as CSV under `asset/`, where it computes. Take the CSV whenever
you are going to do arithmetic. The CSV is the same content, so do not count
it as an additional source.

## Across a corpus

`source.sha256` is the join key. The same document extracted twice produces
the same digest and, given the same options and tool version, a
byte-identical tree; a different digest is a different document however
similar the filename.

For a census over a folder of trees, read only each `manifest.json`. The four
common keys plus the format block answer most corpus-level questions without
opening a single body file.
