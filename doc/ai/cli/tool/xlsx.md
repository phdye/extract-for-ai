# xlsx-extract

Read when: you are running xlsx-extract on a workbook, or want what it
alone does: sheets as CSV, formulas, the cell ceiling, the sampling of a
large sheet.

Shared behavior is in `../option.md`.

    xlsx-extract [options] <workbook>...

    reads      .xlsx  .xlsm  .xltx  .xltm, and .xls (converted first)
    writes     <slug>/ with workbook.md, sheet/NNN.{md,json}, asset/*
    marker     .xlsx-extract
    env        XLSX_EXTRACT_
    extra      pip install "extract-for-ai[xlsx]"
    json key   workbooks
    config     .xlsx-extract.toml and the rest in ../config.md

The first bytes choose the reader, not the name: a zip is read directly
whatever it is called, and an OLE2 compound file goes to LibreOffice. A
compound file holding `EncryptedPackage` is a password-protected workbook
and exits 4 saying "encrypted"; one holding no `Workbook` or `Book` stream
exits 4 too. Anything else whose name does not end in a native extension is
handed to LibreOffice, so a misnamed file surfaces as exit 3 or 4 rather
than 2.

## Its own options

    --hidden                render hidden sheets, marked hidden  [default]
    --no-hidden             index them in the manifest, do not render
    --formulas              show a formula beside its value  [default]
    --no-formulas           values only
    --max-cells N           stop after N cells  [default: 5000000, 0 lifts]
    --sample-over N         sample a sheet with more data rows than this
                            [default: 50, 0 never]
    --soffice PATH          LibreOffice binary, for .xls
    --convert-timeout SEC   give up on a conversion  [default: 300]

A hidden sheet is still a sheet. Hidden is a presentation choice, not a
statement about content, which is why the default renders it.

## A large sheet is sampled in its unit

A sheet with more than `--sample-over` rows under its header renders in
`sheet/NNN.md` as the header, the first five rows, a line saying how many
rows there are and naming the CSV and `workbook.md`, and a `## Columns` table
giving each column's filled count, distinct count and either its commonest
few values with their counts or, for a column of numbers or dates, its
minimum and maximum. Values are cut at 40 characters.

`workbook.md`, `sheet/NNN.json` and the CSV hold every row, so this is not a
gap and `--strict` is unaffected. `sheets[].rendered_rows` in the manifest
says how many rows the unit shows; `sheet/NNN.json` carries the profile under
`profile`. `--sample-over 0` renders every sheet whole, which is what the
tool did before the option existed.

Where formulas sit below the rows shown the line says how many, because the
markdown is the only human-readable place a formula appears. A sheet whose
header was never found is rendered whole.

## Two documents in one file

A workbook holds the formulas an author wrote and the values Excel last
computed from them. `openpyxl` surrenders either one per load and never
both, so the file is opened twice and the readings are merged. Neither alone
is the workbook: on the values sheet, a cell computing a total is
indistinguishable from an empty one when Excel has never evaluated it.

A formula with no cached result is counted as `unevaluated_formulas` rather
than rendered blank. That is not a gap row — the cell is in the tree with
what the document actually holds, which is a formula and no value.

## Merged cells and extents

A merged cell holds its value only in the top-left of its span, so a row
label merged down three rows would attach to the first row and the other two
would lose it. The span is filled, and `merged_cells_filled` records how many
cells were filled so nothing pretends the source held a value in each.

The used rectangle is not what `max_row` and `max_column` report: both count
any row or column that has ever held formatting, so a sheet somebody styled
to the bottom reports thousands of empty rows. The manifest's per-sheet
extents are the trimmed ones.

## Gaps you will see

An image the library will not decode, which without Pillow is every image.
Every image it does write, declared `interpretation`. A column of a sampled
sheet whose values will not count, scoped `column`, whose profile row then
says `not counted`. Rows beyond the cell
ceiling, naming how many of how many were read. A legacy `.xls` whose
conversion failed or overran, which is exit 3, since conversion is the only
path to any content.

## A wart

The manifest carries `workbook.gaps` as an integer count beside the top-level
`gaps` array. One name, two types, one file. Read the array.

## Not done

Charts are not extracted, and their absence is not recorded, because nothing
reads a chart part and so nothing knows one is there. Conditional formatting,
data validation and defined names are not read.
