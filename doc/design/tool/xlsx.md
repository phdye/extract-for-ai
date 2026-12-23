# xlsx-extract

## What this format hides

A workbook is two documents in the same file: the formulas an author wrote,
and the values Excel last computed from them. `openpyxl` will surrender
either one and never both, so this tool loads the file twice and merges the
readings. Neither reading alone is the workbook — on the values sheet a cell
computing a total is indistinguishable from an empty one when Excel has never
evaluated it.

Three more things are invisible to anything that reads cells in order.

A merged cell holds its value only in the top-left of the span; every other
cell in it reads as empty, so a row label merged down three rows attaches to
the first row and the other two lose it. The span is filled, and the manifest
records how many cells were filled so nothing pretends the source held a
value in each.

The used rectangle is not what `max_row` and `max_column` report: both count
any row or column that has ever held formatting, so a sheet somebody styled
to the bottom reports thousands of empty rows.

A hidden sheet is still a sheet. It is extracted and marked, because "hidden"
is a presentation choice and not a statement about content.

## What the library refuses, and which refusals become gaps

Rows are written for:

- an image the library will not decode, which without Pillow is every image
  and was silent until the gap machinery made it visible
- every image it does write out, declared as carried but not read
- rows beyond the cell ceiling, naming how many of how many were read and the
  option that raises it
- a legacy `.xls` whose conversion failed or overran its budget — exit 3,
  since the conversion is the only path to any content

A formula with no cached result is counted as unevaluated rather than
rendered as blank. That is not a gap row: the cell is in the tree with what
the document actually holds, which is a formula and no value.

## The tree, and this format's block

    workbook.md          every sheet
    sheet/NNN.md         one sheet as a table, sampled above --sample-over
    sheet/NNN.json       the same as data
    asset/*-NNN.csv      each sheet as CSV, and embedded images
    manifest.json

`workbook` carries `sheet_count`, `hidden_sheets`, `unevaluated_formulas`,
`merged_cells_filled` and the per-sheet extents. Each `sheets` entry carries
`rendered_rows`, how many data rows that sheet's unit shows.

## A sheet nobody should read whole

A worksheet that is a dump of records is a different object from a worksheet
somebody wrote to be read, and the unit file `Tree-Format.md` calls retrieval
sized is nothing of the kind for the first. Picture, as an illustrative
example, an `orders-export.xlsx` whose second sheet holds some ten thousand
order lines: rendered whole, its `sheet/002.md` runs to hundreds of
kilobytes, and a reader who opened it to learn what the sheet held would
spend a context window on order numbers.

Above `--sample-over` rows under the header, default 50, the unit holds the
header, the first five rows, a line saying how many rows there are and naming
the CSV and the body, and a table profiling every column: how full it is, how
many distinct values it holds, and either its commonest few values with their
counts or, for a column that is all numbers or all dates, its range. A value
is cut at 40 characters, and ties are broken by the value itself so that no
order depends on a dictionary's. Where formulas sit below the rows shown the
line says how many, because the markdown was the one human-readable place a
formula appeared.

`workbook.md`, `sheet/NNN.json` and the CSV still hold every row. The body is
promised whole, and the corpus's document reader takes its references from
the body alone: cutting it was measured and would have lost half of them.
Nothing is missing from the tree, so nothing is a gap and `format_version`
stays at 1. Five rows is `common.SAMPLE_ROWS`, which `accdb-extract` samples
its tables by, so the two cannot drift.

The profile is in `sheet/NNN.json` under `profile` and not in the manifest: a
wide workbook would double the manifest, which is an index. A column whose
values will not count is a gap row scoped to the column, and its profile row
says `not counted`.

A sheet whose header was never found is rendered whole. There are no rows
under a header to count, and no column names to profile.

## Where it departs from the common contract

`--hidden` and `--formulas` both default on, `--sample-over` is the only
option in the family that decides how much of a unit is rendered, and
`--max-cells` bounds the workbook rather than the sheet: a ten-megabyte file can describe a sheet with
more cells than the host has memory, and a run that dies to the allocator
says nothing about why.

The `--json` envelope key is `workbooks`.

The first bytes decide what is legacy, not the name: a compound file is
converted and a zip is read directly, and a compound file holding
`EncryptedPackage`, a password-protected workbook, is refused with exit 4
before a converter sees it (decision 0014). Under a `.xls` name such a file
used to convert into a workbook of ciphertext and exit 0 with no gaps.

Legacy `.xls` is converted by LibreOffice first. This tool used to pass
`--soffice` straight to `subprocess.run`, so an absent binary surfaced as
`FileNotFoundError` and reached the caller as exit 1; a caller reading exit 1
goes looking for a defect in the document, and one reading exit 3 installs
LibreOffice.

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency. A merged
span is filled and counted. An unevaluated formula is counted rather than
blanked. A sheet over the threshold shows five rows, says so, profiles its
columns and keeps every row elsewhere in the tree; one at the threshold is
byte for byte what `--sample-over 0` writes; the profile's counts and its
order are the same on two runs. A legacy run leaves no converted copy of the source in the temp
directory — that one is a reproduction kept as a case, because the defect
leaked document content.

## Not verified

A column whose values will not count is a gap row by construction and not by
a case: every value has been rendered to text before the counting sees it, so
no fixture the suite can write makes that count raise. What is held is that
the tool records rather than swallows one.

The threshold's default was read off a corpus of five workbooks that cannot
be tracked here, so nothing in this repository reproduces the measurement.

Charts are not extracted at all, and their absence is not recorded as a gap.
Nothing reads a chart part, so nothing knows one is there.

Conditional formatting, data validation and defined names are not read.
