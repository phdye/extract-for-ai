# The xlsx block

Read when: you are parsing a manifest whose `generator.name` is
`xlsx-extract`.

Body file `workbook.md`. Units under `sheet/`, numbered from 001.
`generator.libraries` names `openpyxl`.

## `workbook`

    sheet_count           how many sheets the workbook has
    hidden_sheets         how many are not visible
    unevaluated_formulas  formulas with no cached result
    merged_cells_filled   cells filled from the top-left of a merged span
    gaps                  an integer count; see the wart below
    core_properties       author, title, dates; emptied under --redact

`unevaluated_formulas` is the number to read before trusting any total. A
formula Excel has never evaluated has no cached result, and the cell is in
the tree holding a formula and no value rather than being rendered blank.

`merged_cells_filled` says how many cells hold a value the source did not
literally store there. Without the fill, a row label merged down three rows
would attach to the first row only.

## `sheets`

    number         001 upward
    title          the sheet name
    state          visible, hidden or veryHidden
    rows           the trimmed row extent
    columns        the trimmed column extent
    header_row     the row taken as headers, where one was found
    rendered_rows  how many data rows sheet/NNN.md shows
    markdown       "sheet/NNN.md"
    json           "sheet/NNN.json"
    assets         the asset names belonging to this sheet

The extents are trimmed. `max_row` and `max_column` in the file count any row
or column that has ever held formatting, so a sheet somebody styled to the
bottom would otherwise report thousands of empty rows.

A hidden sheet is extracted and marked under the default `--hidden`. Under
`--no-hidden` it is indexed here and not rendered.

`rendered_rows` is `rows` less the header for a sheet rendered whole. Where
it is smaller, the unit shows a sample: a sheet with more rows under its
header than `--sample-over` (default 50) renders as the header, five rows, a
line saying how many rows there are and where they are, and a `## Columns`
profile. Every row is still in `workbook.md`, in `sheet/NNN.json` and in the
CSV, so a sampled sheet is not a gap. `--sample-over 0` never samples.

## The wart

`workbook.gaps` is an integer count, and the top-level `gaps` is the array.
One name, two types, one manifest. Read the array.

## What `sheet/NNN.json` adds

Cells with their type, formula, cached value, number format, and the merge
ranges. The markdown renders values; the CSV under `asset/` is the same
sheet as data.

A sampled sheet also carries `profile`, one record per column, beside the
cells:

    column         the header cell's text
    kind           "text", "number" or "date"
    filled         cells holding something
    distinct       distinct renderings of them
    most_frequent  text only: up to three {value, count}, commonest first,
                   ties broken by the value, values cut at 40 characters
    minimum        number and date only: the smallest, as rendered
    maximum        number and date only: the largest, as rendered

A column that could not be counted has `"counted": false` and nothing else;
the gaps array carries a row for it, scoped `column`. A sheet rendered whole
has no `profile` key: absence here means the unit shows every row.
