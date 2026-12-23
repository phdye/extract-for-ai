# Large sheets: a unit a reader can afford, and a profile of the rest

Author: Philip Dye
Date: 2026-09-17
Status: accepted 2026-09-17; implemented and landed

`xlsx-extract` should stop rendering a data sheet whole into `sheet/NNN.md`.
Above fifty rows the unit holds the header, the first five rows and a
profile of every column, and says where the rest is; `workbook.md`, the
sheet's JSON and its CSV go on holding every row. Nothing leaves the tree,
no gap is recorded, and `format_version` stays at 1.

## Context

A tree holds its text twice so that a reader can take the smallest part that
answers: `doc/design/Tree-Format.md` calls the unit file "retrieval sized".
For a worksheet that is a dump of records the unit is nothing of the kind.
Picture `orders.xlsx` with a sheet of a few thousand order lines: its unit
file comes out at tens of thousands of tokens, and a reader who opens it to
learn what the sheet holds has spent a context window on order numbers. The
same rows are in `workbook.md`, in the sheet's JSON and in its CSV.

Workbooks seen in practice mix two kinds of sheet. Most are small models,
a few dozen rows at most, that ought to be read whole; a few are dumps of
thousands of rows that nobody should read at all, only search.

`accdb-extract` met this first and settled it: `table/NNN.md` carries a
table's columns, keys and five sample rows; `asset/NNN-*.csv` carries
the rows. A worksheet of records is the same object reached through a
different file format; the family renders it two ways.

## Goals

1. No unit file of a workbook costs a reader more than a few thousand tokens
   because of row count alone.
2. A reader learns what a large sheet holds, its columns, how full each is
   and what values dominate, from the unit and without opening the CSV.
3. Every row stays in the tree, findable by `grep`; every consumer that
   reads the body reads what it reads today.
4. Two runs over one workbook still produce identical trees.

## Non-goals

**Tables inside documents.** `docx-extract` and `pdf-extract` write tables as
markdown and as CSV too; a long one has the same problem. None has been
measured; the unit there is a section with prose around the table, so
the cut is a different design.

**A profile for Access tables.** `accdb-extract` already shows a sample;
the database engine could count distinct values more cheaply than this tool
can. It may want the same columns table later; it is not this change.

**Shrinking the tree on disk.** The JSON is the largest file a sheet writes
and the only place a formula, a number format and a merge survive for every
cell. Disk is not what a reader pays in.

**Unit sizes in the manifest.** `doc/proposal/one-command.md` adds
`characters` to every unit entry, for every tool. This proposal adds only
`rendered_rows`, which says how much of a sheet its unit shows.

## The design

### What decides that a sheet is large

Rows under the header, compared with `--sample-over N`, default 50; zero
means never sample. The option has `XLSX_EXTRACT_SAMPLE_OVER` and the
configuration key `sample_over`, with the family's precedence.

Rows, not bytes. A sheet of a dozen wide rows is a model and is read whole
to be understood; a sheet of thousands of narrow rows is a log. Row count
tells them apart, which a byte limit does not, and it is known before
anything is rendered.

### What the unit holds

For a sheet at or under the threshold, what it holds today. Over it, for an
illustrative sheet `Orders` of 3,000 rows (a made-up figure):

    # Orders

    *3,000 rows under the header; the first 5 are shown. Every row is in
    [asset/002-orders.csv](../asset/002-orders.csv) and in workbook.md.*

    | sku | warehouse |
    | --- | --- |
    ...five rows...

    ## Columns

    | column | filled | distinct | most frequent |
    | --- | --- | --- | --- |
    | sku | 3,000 | 400 | up to three values, each with its count |
    | warehouse | 2,950 | 6 | the same |

The preamble above a header, the notes about hidden state, unevaluated
formulas and filled merges, and the asset links all stay as they are. Five
is `accdb-extract`'s `SAMPLE_ROWS`, which moves to `common` so the two
tools cannot drift apart on it.

The profile is computed from the cell values the CSV is written from:
`filled` counts non-empty cells, `distinct` counts distinct rendered
values, and `most frequent` lists up to three values with their counts,
most frequent first and ties broken by the value itself, so the order never
depends on a dictionary. A value is cut at 40 characters. For a column
whose cells are all numbers or all dates the last column gives the minimum
and maximum instead, since the commonest of thousands of distinct amounts
says nothing. Where formulas sit below the rows shown, the note says how
many, because the markdown was the one human-readable place a formula
appeared and the JSON still has each.

### What the manifest says

Each `sheets` entry gains `rendered_rows`, the number of data rows the unit
shows. It equals `rows` less the header for a sheet rendered whole. The
profile is not copied into the manifest: a wide workbook would double its
size, and the manifest is an index.

`sheet/NNN.json` gains the profile under `profile`, as data, beside the
cells.

### What does not change

`workbook.md` renders every sheet whole. `doc/design/Tree-Format.md`
promises that the file named by `body:` holds the whole document, and a
consumer that builds an index from the body alone holds the family to it.
Cutting the body is under Alternatives.

No gap row: a gap names what the tree does not hold; the tree holds
every row three times. `doc/design/Tree-Format.md` already says a table
rendered to CSV carries no row because the rows are in the tree;
`accdb-extract` samples without one. A sampled sheet therefore leaves
`--strict` alone.

## Decisions, with the tier that settled each

Tiers are those of the decision ladder.

1. Cut the unit and leave the body whole. Tier 1 "correctness": the body is
   promised whole, and a consumer that reads only the body would silently
   lose by the other choice.
2. Decide by rows, not bytes. Tier 1 "correctness": a byte limit cuts the
   wide model sheet that has to be read whole.
3. Default threshold 50. Tier 7 "default": at 50 only the record dumps are
   cut, the units of a workbook shrink to a small fraction of their former
   size, and the largest remaining unit is a model sheet a reader can
   afford. A higher threshold leaves mid-sized dumps whole; a lower one
   starts cutting sheets a reader could have afforded whole, for little
   saving. It is an option because the operator is the party who knows the
   reader's budget.
4. Five rows shown. Tier 4 "battle-tested", such as it is: the family's one
   existing answer.
5. No gap row and no `format_version` advance. Tier 1 "correctness" against
   the text of `doc/design/Tree-Format.md`: nothing is absent from the tree;
   the list of what a reader may rely on never included a unit holding
   every row, which `table/NNN.md` has not done since `accdb-extract` was
   written. `doc/design/Tree-Format.md` gains that sentence under what a
   reader may not rely on.

## Alternatives considered

**Cut the body as well.** It removes a second copy and makes `workbook.md`
readable. But a consumer that indexes references out of the body loses a
large share of them when long sheets are cut to five rows: those rows name
the scripts and programs a workbook lists, which is what such a reader is
there to find. It also breaks a stated promise, so it would advance
`format_version` for all seven tools to fix one. Rejected at tier 1
"correctness".

**Split a large sheet into pages of rows**, `sheet/002-01.md` onward. Every
file is then affordable and none is useful: a reader looking for one order
has no way to know which of fifty files holds it; `grep` over the CSV
answers in one line. Pages suit prose, which has an order a reader follows.

**A profile and no cut.** The profile lands at the top of a file of tens of
thousands of tokens. A reader that opens the file with a tool that reads
whole files has paid for all of it before seeing the first line.

**Drop the markdown for a large sheet altogether**, leaving the CSV. The
unit is where the manifest points and where `doc/design/Tree-Format.md`
says a unit's text is; a missing file is a broken promise. The sample is
what tells a reader whether the CSV is worth searching.

**Sample from the middle or at random.** A random sample is a clock in the
tree unless seeded; a seeded one is no more representative than the
head for a log in date order. The profile is what speaks for the rows not
shown.

## Cross-cutting

### Compatibility

Additive in the manifest and the JSON; the unit file for a large sheet
changes content and keeps its path. A consumer that read `sheet/NNN.md` to
get every row gets five and a sentence saying so. `--sample-over 0`
restores the earlier output exactly.

### Migration

Trees already written change only when re-extracted. The diff touches only
the large sheets of each workbook, and is best made once, deliberately, in
its own commit.

### Idempotency

Counts and ordering are functions of the cells: nothing reads a clock or
iterates an unordered container into the output.

### Failure

A column whose values cannot be rendered for counting is a gap recorded
through `Gaps.record` against that sheet, scope `column`, and the profile
row says `not counted`; the sample and the CSV are unaffected.

### Dependencies

None added.

## Verification criteria

1. For a fixture sheet of 51 rows under its header, `sheet/NNN.md` holds
   the header, five rows, a line naming 51 and the CSV, and a Columns
   table; `workbook.md` holds 51 rows; the CSV holds 51; the manifest entry
   has `rendered_rows: 5`.
2. For 50 rows the unit is byte-identical to what 1.3.0 writes;
   `rendered_rows` is 50.
3. `--sample-over 0`, `XLSX_EXTRACT_SAMPLE_OVER=0` and `sample_over = 0`
   each produce a tree identical to 1.3.0's apart from `rendered_rows`;
   the command line outranks the environment, which outranks the file.
4. A fixture column of known contents reports the right `filled` and
   `distinct`, lists its commonest value first, and breaks a tie the same
   way on two runs; an all-numeric column reports its minimum and maximum.
5. A sampled sheet with a formula in row 30 says one formula is not shown;
   `sheet/NNN.json` carries it.
6. A workbook that is otherwise clean exits 0 under `--strict` with a
   sampled sheet; its `gaps` array is empty.
7. Two runs over the fixture produce identical trees, `generator.generated`
   set aside, as the existing idempotency cases compare them.
8. `test/test_cli_contract.py` and `test/test_config.py` hold the new
   option to its environment variable and its key.
9. `doc/design/tool/xlsx.md`, the sentence in `doc/design/Tree-Format.md`,
   `doc/ai/cli/tool/xlsx.md` and `doc/ai/api/tree/format/xlsx.md` move in
   the same commit as the code; `ai-docs-check` passes.
10. `python3 -m pytest test -q` and the console-entry run are green on the
    designated host.
11. Over a set of real workbooks, outside this repository's suite: after
    re-extraction no workbook unit exceeds a few thousand tokens, and a
    consumer that reads only the bodies finds the same references as before.

## Open questions

None is left open. The threshold is the one judgment here, it is an option
with a default; changing it is one line.

## Decision log

2026-09-17. Drafted. The first recommendation had been to cut the body
too; a measurement of what a body-reading consumer would lose reversed it
the same day.

2026-09-17, later. The first draft made unit sizes in the manifest a
non-goal, on an argument about byte counts and line endings. It had not read
`doc/proposal/enhancements.md`, which proposed per-unit extents on
2026-09-08; two tools already write `characters`, and a character count has
no line-ending problem. The non-goal now points at the proposal that takes
it up.

2026-09-17, accepted and implemented. Built in parallel with
`doc/proposal/one-command.md`, since the two are independent, and landed
together. One question the proposal did not settle came up in
implementation and was decided rather than escalated: a sheet whose header
was never found is rendered whole, because the threshold counts rows under
the header and the profile's column names come from it, so sampling one
would mean inventing them. Tier 1 "correctness". Recorded in
`doc/design/tool/xlsx.md` and pinned by a case.
