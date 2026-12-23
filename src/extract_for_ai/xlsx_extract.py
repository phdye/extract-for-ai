#!/usr/bin/env python3
"""Render a spreadsheet into a file tree an AI agent can read.

Usage:
  xlsx-extract [options] <workbook>...
  xlsx-extract -h | --help
  xlsx-extract -V | --version

Arguments:
  <workbook>                A .xlsx, .xlsm or .xltx file.  Legacy binary .xls
                            is converted with LibreOffice first.

Options:
  -o, --output DIR          Parent directory for the per-workbook output
                            trees.  [default: the directory holding
                            <workbook>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming workbook metadata (author,
                            last-modified-by) from manifest.json.  [default]
      --no-redact           Keep it.  The names stay recoverable from the
                            source workbook either way.
      --hidden              Render hidden sheets as well, marked as hidden.
                            [default]
      --no-hidden           Index them in the manifest but do not render.
      --formulas            Show a cell's formula beside its value where the
                            two differ.  [default]
      --no-formulas         Values only.
      --strict              Exit 5 when anything could not be read.  The gaps
                            reach manifest.json either way; this only decides
                            whether they reach the exit status.
      --no-strict           Report the gaps and exit 0.  [default]
      --json                Emit the run report as JSON on stdout.
      --no-json             Human-readable report.  [default]
  -v, --verbose             More detail; repeatable.
  -t, --terse               Minimal output.
  -q, --quiet               Errors only.
  -d, --debug               Trace output; implies --verbose.
      --no-verbose          Refuse a verbose level set in the environment.
      --no-terse            Refuse a terse level set in the environment.
      --no-quiet            Refuse a quiet level set in the environment.
      --no-debug            Refuse a debug level set in the environment.
      --color WHEN          auto | always | never.  [default: auto]
      --no-color            Alias for --color never.
      --if-changed          Leave a tree alone when it was written by this
                            version of this tool, from a source with this
                            digest, under these options.  --force wins.
      --no-if-changed       Re-extract regardless.  [default]
      --timestamp WHEN      What generator.generated says: seconds since the
                            epoch, or an ISO 8601 date and time.  Pin it and
                            two runs over an unchanged document write
                            identical trees.  Below this option sits
                            SOURCE_DATE_EPOCH, and below that the clock.
                            [default: the clock]
      --max-cells N         Stop reading a workbook after N cells.  The
                            loss is recorded as a gap.  0 means no ceiling.
                            [default: 5000000]
      --sample-over N       Render a sheet with more data rows than this as
                            its header, the first five rows and a profile
                            of every column.  0 renders every sheet whole.
                            [default: 50]
      --soffice PATH        LibreOffice binary used for .xls conversion.
      --convert-timeout SECONDS
                            Give up on a conversion that has not
                            finished.  [default: 300]
      --config FILE         Read this configuration file and no other.
      --config-stop MODE    Where the search for project files stops.
                            [default: ownership,home]
  -h, --help                This text; exit 0.
  -V, --version             Version; exit 0.

Volume and format are separate axes:
  Volume decides how much this tool says about the run, on stderr: --quiet,
  --terse, the default, --verbose, --debug.  Format decides the shape of the
  run report on stdout: prose, or --json.  Neither silences the other.
  `-q --json` still writes the whole report, because the report is a result
  and volume governs diagnostics only; `-v` without `--json` still writes
  prose.  Results go to stdout and diagnostics to stderr, at every level.

  `--output` diverges from the option standard on purpose, and the exception
  is deliberate rather than an oversight: it names the parent directory the
  output trees are created in, not a destination to write.  One run takes
  many <workbook> arguments and each gets its own tree, named for the workbook, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has an XLSX_EXTRACT_<OPTION> counterpart, uppercased with
  dashes as underscores (XLSX_EXTRACT_OUTPUT, XLSX_EXTRACT_SOFFICE, ...).
  Precedence: command line, environment, configuration file, built-in default.
  XLSX_EXTRACT_CONFIG and XLSX_EXTRACT_CONFIG_STOP are --config and
  --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/xlsx-extract.conf
    <dir>/xlsx-extract/config.toml
    <dir>/xlsx-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.xlsx-extract.toml
    $XDG_CONFIG_HOME/xlsx-extract/config.toml
    $XDG_CONFIG_HOME/xlsx-extract/conf.d/*.toml
        [default: ~/.config]
    .xlsx-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    soffice = "/opt/libreoffice/program/soffice"
    hidden = false

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or XLSX_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or XLSX_EXTRACT_CONFIG_STOP, bounds the walk for project
  files: a comma-separated set, stopping at the first reached.  ownership
  stops below a directory someone else could write; mount below a change of
  filesystem; project at a .git or .hg; group at a .xlsx-extract-root
  sentinel, or as project where there is none; home at $HOME; depth:N N levels
  up; root nowhere, and only alone.  config_stop cannot be set from a file,
  and one there is ignored with a warning.  A Windows interpreter cannot check
  ownership, and says so whenever a project file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      3  LibreOffice conversion failed
  1  general failure              4  a workbook could not be parsed
  2  usage error                  5  a gap was recorded, under --strict only

Whatever the tool could not read is a row in manifest.json's `gaps` array
rather than a message that dies with the terminal.  The array is always
present, and empty when the run was clean.

Output tree, one directory per workbook:

  <slug>/
    source.xlsx        the parsed artifact (converted, when input was .xls)
    workbook.md        every sheet in order: the file to read first
    manifest.json      provenance, core properties, sheet index, asset map,
                       and the gaps: what could not be read
    sheet/NNN.md       one worksheet, retrieval sized
    sheet/NNN.json     cells with type, formula, number format and merges
    asset/NNN-*.csv    each sheet as data, not a picture of data
    asset/NNN-img-*    embedded pictures, named by originating sheet

A spreadsheet keeps two things that a plain dump of cell values throws away,
and preserving them is most of what this tool is for.

A formula and its result are different facts.  `=SUM(B2:B9)` says how a figure
was derived and `4128` says what it came to, and a reader that needs to know
whether a total was computed or typed needs both.  openpyxl surrenders one or
the other per load, never both at once, so the workbook is opened twice and
the two readings are merged.  A cell whose formula has never been evaluated by
Excel has no cached result, and that is recorded as unevaluated rather than
quietly rendered as empty.

A merged cell holds its value only in the top-left of the span; every other
cell in it reads as empty.  Left alone, a row label merged down three rows
attaches to the first row and the other two lose it.  The span is filled, and
the manifest records which cells were filled so nothing pretends the source
had a value in each.

A sheet of records is not read the way a sheet somebody wrote to be read is.
Above --sample-over rows under the header, sheet/NNN.md holds the header, the
first five rows, a line saying how many rows there are and where they are,
and a profile of every column: how full it is, how many distinct values it
holds, and either its commonest few values or, for a column of numbers or
dates, its range.  workbook.md, sheet/NNN.json and the CSV still hold every
row, so nothing leaves the tree and no gap is recorded.

The tree is wholly derived.  Each run reseeds it from the source, so hand
edits inside it do not survive.
"""

import contextlib
import csv
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile


from . import __version__
from . import common
from .common import SourceError


PROG = "xlsx-extract"
ENV_PREFIX = "XLSX_EXTRACT_"
MARKER = ".xlsx-extract"
BODY = "workbook.md"

EXIT_CONVERT = common.EXIT_CONVERT
EXIT_PARSE = common.EXIT_PARSE



NATIVE = (".xlsx", ".xlsm", ".xltx", ".xltm")

# Read by converting first; see the note in docx_extract.py.
LEGACY = (".xls",)

# Five million cells is a workbook nobody hand-made and this host can still
# hold.  It is a ceiling rather than a limit: 0 lifts it.
MAX_CELLS = 5000000

# A header is found rather than assumed.  A sheet written for people to read
# routinely opens with a title and a block of metadata above the grid, so row
# 1 is the header on some sheets of a workbook and not on others.  Nothing is
# dropped either way -- the search only decides where the table starts.
HEADER_SEARCH_DEPTH = 12
HEADER_MIN_CELLS = 3

# A sheet with more data rows than this renders in its unit file as a sample
# and a profile rather than whole.  Measured against a private corpus of
# workbooks on 2026-09-17: at fifty, a minority of sheets are cut, the unit
# files shrink to about a fifth of their size, and the largest one left is
# a small sheet somebody wrote to be read whole.  It is an
# option because the operator is the party who knows their reader's budget,
# and 0 means never.
SAMPLE_OVER = 50

# How much of one value the profile shows.  A subject line is longer than any
# column of a summary table wants to be.
PROFILE_VALUE = 40

# How many of a column's values the profile names.  Three shows a column that
# is one value repeated and shows a column that is not; a fourth says little
# the distinct count has not already said.
PROFILE_VALUES = 3












def iso(value):
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    return value




def render_value(value):
    """One cell as text.  Numbers keep the repr Python gives them; a float
    that is integral loses the trailing `.0`, because `2026.0` for a year
    reads as a defect in the source rather than in the renderer."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return iso(value)
    return str(value).strip()


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------



def convert_timeout(options):
    """--convert-timeout, as a number.  Absent means the shared default."""
    raw = getattr(options, "convert_timeout", None)
    if raw in (None, ""):
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise SourceError("--convert-timeout %r is not a number" % raw,
                          common.EXIT_USAGE)
    if value <= 0:
        raise SourceError("--convert-timeout must be greater than zero",
                          common.EXIT_USAGE)
    return value


def extent(values_sheet, formula_sheet):
    """The used rectangle, which is not what max_row and max_column report.

    Both count any row or column that has ever held formatting, so a workbook
    someone styled to the bottom of the sheet reports thousands of empty rows.
    Trailing empties are walked back until a cell holds something.

    Both readings decide what "holds something" means.  A formula Excel has
    never evaluated has no cached result, so on the values sheet alone a cell
    computing a total is indistinguishable from an empty one, and a sheet
    that is all formulas walks back to nothing and renders as empty.
    """
    def occupied(row, column):
        return (values_sheet.cell(row=row, column=column).value is not None
                or formula_sheet.cell(row=row, column=column).value is not None)

    rows = max(values_sheet.max_row or 0, formula_sheet.max_row or 0)
    columns = max(values_sheet.max_column or 0, formula_sheet.max_column or 0)
    while rows > 0:
        if any(occupied(rows, c) for c in range(1, columns + 1)):
            break
        rows -= 1
    while columns > 0:
        if any(occupied(r, columns) for r in range(1, rows + 1)):
            break
        columns -= 1
    return rows, columns


def merge_map(sheet):
    """{(row, column): (anchor_row, anchor_column)} for every covered cell.

    A merged span keeps its value in the top-left cell and leaves the rest
    empty, so a row label merged down three rows would attach to the first row
    only.  Filling the span is a rendering decision, and the manifest records
    which cells were filled so the tree never claims the source held a value
    in each of them."""
    covered = {}
    for span in sheet.merged_cells.ranges:
        anchor = (span.min_row, span.min_col)
        for row in range(span.min_row, span.max_row + 1):
            for column in range(span.min_col, span.max_col + 1):
                if (row, column) != anchor:
                    covered[(row, column)] = anchor
    return covered


def find_header(grid, depth=HEADER_SEARCH_DEPTH):
    """Index of the row that heads the grid, or None.

    A header is a row of at least three non-empty cells with another such row
    directly under it.  A sheet that opens with a title and a metadata block
    has its header further down, and assuming row 1 turns the title into
    column names."""
    limit = min(depth, len(grid))
    for index in range(limit):
        filled = sum(1 for cell in grid[index] if cell["text"])
        if filled < HEADER_MIN_CELLS:
            continue
        if index + 1 >= len(grid):
            return None
        below = sum(1 for cell in grid[index + 1] if cell["text"])
        if below >= HEADER_MIN_CELLS:
            return index
    return None


def read_sheet(values_sheet, formula_sheet, number, options, budget=0,
               gaps=None):
    """One worksheet as a grid of cell records, plus what describes it.

    `budget` is how many cells are left to this workbook.  A sheet that does
    not fit is truncated by rows and the loss is recorded, because a
    ten-megabyte file can describe a sheet with more cells than this host has
    memory, and a run that dies to the allocator says nothing about why.
    """
    rows, columns = extent(values_sheet, formula_sheet)
    if budget and columns and rows * columns > budget:
        kept = max(0, budget // columns)
        if gaps is not None:
            gaps.declare(
                common.unit("sheet", number), values_sheet.title,
                "rows beyond the cell ceiling",
                "%d of %d rows read; the cell ceiling is %d and this sheet "
                "wanted %d cells. Raise it with --max-cells."
                % (kept, rows, budget, rows * columns),
                scope="sheet")
        rows = kept
    covered = merge_map(values_sheet)
    hidden_rows = set(
        index for index, dimension in values_sheet.row_dimensions.items()
        if dimension.hidden)
    hidden_columns = set(
        letter for letter, dimension in values_sheet.column_dimensions.items()
        if dimension.hidden)

    grid = []
    unevaluated = 0
    filled = 0
    for row in range(1, rows + 1):
        record = []
        for column in range(1, columns + 1):
            cell = values_sheet.cell(row=row, column=column)
            source = formula_sheet.cell(row=row, column=column)
            value = cell.value
            anchor = covered.get((row, column))
            if value is None and anchor:
                value = values_sheet.cell(row=anchor[0],
                                          column=anchor[1]).value
                if value is not None:
                    filled += 1
            formula = source.value if source.data_type == "f" else None
            # A formula whose result was never cached: Excel writes the cache,
            # and a workbook produced by a library has none.  Saying so beats
            # rendering the cell as empty, which reads as missing data.
            if formula is not None and cell.value is None:
                unevaluated += 1
            # Absent keys mean the default.  Carried in full, a cell record
            # is three nulls and a copy of its own text; measured on a pair
            # of large private workbooks, that came to many times the size
            # of the source in cell JSON.  `value` earns its place only where
            # it differs from the rendering -- a number, a date, a boolean --
            # because there the text is a rendering and the value is the
            # datum.
            text = render_value(value)
            record.append(dict(
                [("text", text)]
                + ([("value", iso(value))]
                   if value is not None and str(value) != text else [])
                + ([("formula", formula)] if formula is not None else [])
                + ([("merged_from", list(anchor))] if anchor else [])
                + ([("number_format", cell.number_format)]
                   if cell.number_format != "General" else [])
            ))
        grid.append(record)

    header = find_header(grid)
    return {
        "number": number,
        "title": values_sheet.title,
        "state": values_sheet.sheet_state,
        "rows": rows,
        "columns": columns,
        "header_row": None if header is None else header + 1,
        "grid": grid,
        "merged_ranges": [str(span) for span in
                          values_sheet.merged_cells.ranges],
        "merged_cells_filled": filled,
        "unevaluated_formulas": unevaluated,
        "hidden_rows": sorted(hidden_rows),
        "hidden_columns": sorted(hidden_columns),
    }


def core_properties(workbook, package, redact, console):
    if not common.carries_core_properties(package):
        # The document carries no core-properties part.  The library will
        # invent one, stamped with the clock, if asked; a manifest saying a
        # document was modified at the moment it was read is worse than one
        # that says nothing about it.
        console.detail("the workbook carries no core properties")
        return {}
    properties = workbook.properties
    fields = {
        "title": properties.title,
        "subject": properties.subject,
        "keywords": properties.keywords,
        "category": properties.category,
        "description": properties.description,
        "created": iso(properties.created),
        "modified": iso(properties.modified),
        "revision": properties.revision,
    }
    if redact:
        console.debug("omitting person-naming properties from the manifest")
    else:
        fields["creator"] = properties.creator
        fields["last_modified_by"] = properties.lastModifiedBy
    return {name: value for name, value in fields.items() if value is not None}


# --------------------------------------------------------------------------
# A large sheet: a sample, and a profile of the rest
# --------------------------------------------------------------------------

NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def as_number(text):
    """`text` as a float, or None where it is not a number.

    The pattern and not float() alone: float accepts `nan`, `inf` and `1_0`,
    and a column holding one of those has a minimum and a maximum that say
    nothing or that raise.
    """
    if not NUMBER.match(text):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def as_moment(text):
    """`text` as a datetime, date or time, or None.

    Every date in a rendering came through render_value, which writes ISO,
    so this parse is that rendering read backwards.
    """
    for parse in (dt.datetime.fromisoformat, dt.date.fromisoformat,
                  dt.time.fromisoformat):
        try:
            return parse(text)
        except ValueError:
            continue
    return None


def column_kind(values):
    """(kind, comparable values) where a column holds one kind throughout.

    `number` and `date` are the two a range describes better than a tally:
    the commonest of two thousand distinct amounts says nothing, and the
    smallest and the largest say what the column is.  Anything else, and any
    mixture, is text.  A date and a datetime are a mixture, because the two
    do not compare with each other.
    """
    if not values:
        return "text", None
    numbers = [as_number(value) for value in values]
    if all(number is not None for number in numbers):
        return "number", numbers
    moments = [as_moment(value) for value in values]
    if (all(moment is not None for moment in moments)
            and len({type(moment) for moment in moments}) == 1):
        return "date", moments
    return "text", None


def column_summary(name, values):
    """One column of the data rows, counted.

    `filled` is the cells holding something and `distinct` the distinct
    renderings of them.  For text, the commonest few values with their
    counts; for a column of numbers or dates, its range.

    Ties are broken by the value itself.  An order that fell out of a
    dictionary would be an order that could differ between two runs over one
    workbook, which is the guarantee this tree rests on.
    """
    present = [value for value in values if value]
    counts = {}
    for value in present:
        counts[value] = counts.get(value, 0) + 1
    kind, comparable = column_kind(present)
    record = {"column": name, "kind": kind, "filled": len(present),
              "distinct": len(counts)}
    if comparable is not None:
        pairs = list(zip(comparable, present))
        record["minimum"] = min(pairs)[1]
        record["maximum"] = max(pairs)[1]
    else:
        record["most_frequent"] = [
            {"value": value[:PROFILE_VALUE], "count": count}
            for value, count in
            sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            [:PROFILE_VALUES]]
    return record


def column_profile(sheet, rows, gaps):
    """Every column of `rows`, counted, in the sheet's own column order.

    A column whose values will not count is a gap row rather than a silence.
    The profile is what speaks for the rows the unit does not show, and a
    column missing from it reads as a column the sheet does not have.
    """
    header = sheet["grid"][sheet["header_row"] - 1]
    where = common.unit("sheet", sheet["number"], sheet["title"])
    profile = []
    for index in range(sheet["columns"]):
        name = header[index]["text"] if index < len(header) else ""
        try:
            profile.append(column_summary(
                name, [row[index]["text"] for row in rows
                       if index < len(row)]))
        except Exception as error:                        # noqa: BLE001
            gaps.record(where, name or "column %d" % (index + 1),
                        "column values", error, scope="column")
            profile.append({"column": name, "counted": False})
    return profile


def plan_sample(sheet, limit, gaps):
    """Whether this sheet's unit shows a sample, and what it says instead.

    Rows under the header, against `--sample-over`.  Rows and not bytes: a
    sheet of eighteen wide rows is a model somebody wrote to be read whole
    and a sheet of three thousand narrow ones is a log, the row count tells
    them apart, and a byte limit cuts the wrong one of the two.

    A sheet whose header was never found is rendered whole.  There are no
    rows under a header to count and no column names to profile.
    """
    header = sheet["header_row"]
    body = sheet["grid"] if header is None else sheet["grid"][header:]
    sheet["data_rows"] = len(body)
    sheet["rendered_rows"] = len(body)
    sheet["sampled"] = False
    sheet["hidden_formulas"] = 0
    sheet["profile"] = None
    if header is None or not limit or len(body) <= limit:
        return
    shown = body[:common.SAMPLE_ROWS]
    sheet["sampled"] = True
    sheet["rendered_rows"] = len(shown)
    # The markdown was the one human-readable place a formula appeared, and
    # a reader who meets five rows of a thousand has no way to know that the
    # rest of the column is computed.  The JSON still carries each one.
    sheet["hidden_formulas"] = sum(
        1 for row in body[len(shown):] for cell in row
        if cell.get("formula"))
    sheet["profile"] = column_profile(sheet, body, gaps)


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def cell_markdown(cell, show_formulas):
    text = common.md_escape_cell(cell["text"])
    formula = cell.get("formula")
    if not show_formulas or not formula:
        return text
    # The formula is worth showing only where it says something the value
    # does not.  A cell reading `4128` computed by `=SUM(B2:B9)` is a
    # different fact from one somebody typed.
    if not text:
        return f"`{common.md_escape_cell(str(formula))}` (unevaluated)"
    return f"{text} `{common.md_escape_cell(str(formula))}`"


def table_markdown(rows, show_formulas):
    """A markdown table from a header row and the rows under it."""
    if not rows:
        return []
    width = max(len(row) for row in rows)
    lines = []
    for index, row in enumerate(rows):
        cells = [cell_markdown(cell, show_formulas) for cell in row]
        cells += [""] * (width - len(cells))
        lines.append("| " + " | ".join(cells) + " |")
        if index == 0:
            lines.append("|" + "|".join([" --- "] * width) + "|")
    return lines


def asset_lines(assets, standalone):
    """The sheet's own files, linked from its prose.

    The grid is in the markdown and again in the CSV, and a picture is only
    in `asset/`.  Naming both here is what makes the body the front door it
    claims to be: a reader who never opens the manifest still arrives at
    every file the run wrote for this sheet."""
    lines = []
    for record in assets:
        if record["kind"] == "data":
            lines.append("*This sheet as data: "
                         + common.asset_link(record["asset"], standalone,
                                             embed=False) + "*")
        else:
            lines.append(common.asset_link(record["asset"], standalone))
        lines.append("")
    return lines


def sample_note(sheet, assets):
    """The line that says what the unit is not showing, and where it is.

    It names the CSV and the body because a reader who has just met five
    rows of a thousand needs the file holding the other nine hundred and
    ninety-five, and the unit is where that reader is standing.
    """
    data = next((record["asset"] for record in assets
                 if record["kind"] == "data"), None)
    where = (common.asset_link(data, True, embed=False) if data
             else "this sheet's CSV")
    text = ("*{0:,} rows under the header; the first {1} are shown. Every "
            "row is in {2} and in {3}.".format(
                sheet["data_rows"], sheet["rendered_rows"], where, BODY))
    if sheet["hidden_formulas"]:
        text += (" {0} formula(s) below the rows shown are not here; each is "
                 "in sheet/{1:03d}.json.".format(sheet["hidden_formulas"],
                                                 sheet["number"]))
    return [text + "*", ""]


def profile_markdown(profile):
    """The columns table: what the rows nobody is shown are made of."""
    lines = ["## Columns", "",
             "| column | filled | distinct | most frequent |",
             "| --- | --- | --- | --- |"]
    for record in profile:
        name = common.md_escape_cell(record["column"])
        if not record.get("counted", True):
            lines.append("| %s |  |  | not counted |" % name)
            continue
        if record["kind"] in ("number", "date"):
            last = "minimum %s, maximum %s" % (
                common.md_escape_cell(record["minimum"]),
                common.md_escape_cell(record["maximum"]))
        else:
            last = "; ".join(
                "%s (%s)" % (common.md_escape_cell(item["value"]),
                             format(item["count"], ","))
                for item in record["most_frequent"])
        lines.append("| %s | %s | %s | %s |"
                     % (name, format(record["filled"], ","),
                        format(record["distinct"], ","), last))
    return lines


def sheet_markdown(sheet, show_formulas, standalone, assets=()):
    """One worksheet as markdown.

    Rows above the header become their own table, because that is what they
    are: a block of key and value pairs describing the sheet, which reads as
    nonsense folded into the grid's columns.

    A sheet over `--sample-over` shows its header, five rows and a profile
    here and every row in the body: `Tree-Format.md` promises that the file
    named by `body:` holds the whole document, and the unit it calls
    retrieval sized is the one that has to become affordable."""
    heading = "#" if standalone else "##"
    lines = [f"{heading} {sheet['title']}", ""]

    notes = []
    if sheet["state"] != "visible":
        notes.append(f"hidden sheet ({sheet['state']})")
    if sheet["unevaluated_formulas"]:
        notes.append(f"{sheet['unevaluated_formulas']} formula(s) with no "
                     "cached result")
    if sheet["merged_cells_filled"]:
        notes.append(f"{sheet['merged_cells_filled']} cell(s) filled from a "
                     "merged span")
    if notes:
        lines.append("*" + "; ".join(notes) + ".*")
        lines.append("")

    if not sheet["grid"]:
        lines.append("*Empty sheet.*")
        lines.append("")
        lines.extend(asset_lines(assets, standalone))
        return "\n".join(lines)

    header = sheet["header_row"]
    sampled = standalone and sheet.get("sampled")
    if header is None:
        lines.extend(table_markdown(sheet["grid"], show_formulas))
    else:
        preamble = sheet["grid"][:header - 1]
        if preamble:
            for row in preamble:
                cells = [cell_markdown(c, show_formulas) for c in row]
                while cells and not cells[-1]:
                    cells.pop()
                if not cells:
                    continue
                if len(cells) == 1:
                    lines.append(cells[0])
                else:
                    lines.append("| " + " | ".join(cells) + " |")
            lines.append("")
        rows = sheet["grid"][header - 1:]
        if sampled:
            lines.extend(sample_note(sheet, assets))
            lines.extend(table_markdown(
                rows[:1 + sheet["rendered_rows"]], show_formulas))
            lines.append("")
            lines.extend(profile_markdown(sheet["profile"]))
        else:
            lines.extend(table_markdown(rows, show_formulas))
    lines.append("")
    lines.extend(asset_lines(assets, standalone))
    return "\n".join(lines)


def sheet_csv_rows(sheet):
    """The grid as data.  Values only: a CSV carrying `4128 =SUM(B2:B9)` in
    one field is a spreadsheet nobody can compute with."""
    return [[cell["text"] for cell in row] for row in sheet["grid"]]


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------

def write_tree(destination, source, xlsx_path, workbook, sheets, options,
               gaps, console):
    os.makedirs(os.path.join(destination, "sheet"), exist_ok=True)
    asset_dir = os.path.join(destination, "asset")
    os.makedirs(asset_dir, exist_ok=True)

    if os.path.abspath(xlsx_path) != os.path.abspath(
            os.path.join(destination, "source.xlsx")):
        shutil.copy2(xlsx_path, os.path.join(destination, "source.xlsx"))

    assets = []
    for sheet in sheets:
        stem = f"{sheet['number']:03d}"
        name = f"{stem}-{common.slugify(sheet['title'])}.csv"
        with open(os.path.join(asset_dir, name), "w", newline="",
                  encoding="utf-8") as handle:
            # LF, not the RFC 4180 CRLF: every consumer of this tree is a
            # Unix-shaped reader, and CRLF churns in version control.
            csv.writer(handle, lineterminator="\n").writerows(
                sheet_csv_rows(sheet))
        assets.append({"asset": name, "sheet": sheet["number"],
                       "kind": "data"})

    for sheet in sheets:
        for index, image in enumerate(sheet.pop("images", []), start=1):
            name = f"{sheet['number']:03d}-img-{index:02d}{image['extension']}"
            with open(os.path.join(asset_dir, name), "wb") as handle:
                handle.write(image["blob"])
            assets.append({"asset": name, "sheet": sheet["number"],
                           "kind": "image"})
            gaps.uninterpreted(
                common.unit("sheet", sheet["number"], sheet["title"]), name,
                "an image; its content is not in the body")

    # Each sheet's files are linked from that sheet's markdown, in both
    # copies of the text.  A file named only in the manifest is reachable
    # only by a reader who opens the manifest, and the tree does not promise
    # that reader.
    by_sheet = {}
    for record in assets:
        by_sheet.setdefault(record["sheet"], []).append(record)

    rendered = [s for s in sheets
                if options.hidden or s["state"] == "visible"]
    title = workbook.properties.title or os.path.basename(source)
    body = [f"# {title}", "",
            f"Source: `{os.path.basename(source)}` — {len(sheets)} sheets. "
            "Derived by xlsx-extract; do not hand edit.", ""]
    for sheet in rendered:
        body.append(sheet_markdown(sheet, options.formulas, standalone=False,
                                   assets=by_sheet.get(sheet["number"], ())))
    skipped = len(sheets) - len(rendered)
    if skipped:
        body.append(f"*{skipped} hidden sheet(s) not rendered; see "
                    "manifest.json for the index.*")
        body.append("")

    text = "\n".join(body).rstrip() + "\n"
    with open(os.path.join(destination, "workbook.md"), "w", encoding="utf-8",
              newline="\n") as handle:
        handle.write(text)

    for sheet in sheets:
        stem = f"{sheet['number']:03d}"
        with open(os.path.join(destination, "sheet", f"{stem}.md"), "w",
                  encoding="utf-8", newline="\n") as handle:
            handle.write(sheet_markdown(
                sheet, options.formulas, standalone=True,
                assets=by_sheet.get(sheet["number"], ())).rstrip() + "\n")
        payload = {key: sheet[key] for key in
                   ("number", "title", "state", "rows", "columns",
                    "header_row", "merged_ranges", "merged_cells_filled",
                    "unevaluated_formulas", "hidden_rows", "hidden_columns")}
        # Beside the cells, as data.  Only where the unit samples: a sheet
        # rendered whole has a profile of nothing the reader cannot see.
        if sheet["profile"] is not None:
            payload["profile"] = sheet["profile"]
        payload["cells"] = sheet["grid"]
        with open(os.path.join(destination, "sheet", f"{stem}.json"), "w",
                  encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False,
                      default=str)
            handle.write("\n")
    return assets


def write_manifest(destination, source, workbook, sheets, assets, gaps,
                   options, console, converted=None):
    # The libraries are named because an exception surface belongs to a
    # pinned release rather than to the format: a gap recorded here is
    # evidence about this openpyxl and no other.
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY, libraries=("openpyxl",),
                                    converted=converted)
    entries = [
        {
            "number": sheet["number"],
            "title": sheet["title"],
            "state": sheet["state"],
            "rows": sheet["rows"],
            "columns": sheet["columns"],
            "header_row": sheet["header_row"],
            "rendered_rows": sheet["rendered_rows"],
            "markdown": f"sheet/{sheet['number']:03d}.md",
            "json": f"sheet/{sheet['number']:03d}.json",
            "assets": [a["asset"] for a in assets
                       if a["sheet"] == sheet["number"]],
        }
        for sheet in sheets
    ]
    characters = common.measure_units(destination, entries)
    manifest.update({
        "workbook": {
            "characters": characters,
            "sheet_count": len(sheets),
            "hidden_sheets": sum(1 for s in sheets if s["state"] != "visible"),
            "unevaluated_formulas": sum(s["unevaluated_formulas"]
                                        for s in sheets),
            "merged_cells_filled": sum(s["merged_cells_filled"]
                                       for s in sheets),
            "gaps": len(gaps),
            "core_properties": core_properties(
                workbook, os.path.join(destination, "source.xlsx"),
                options.redact, console),
        },
        "sheets": entries,
        "assets": assets,
        # Always present, empty when the run was clean.  A manifest with no
        # `gaps` key predates this and means unknown, never none.
        "gaps": gaps.rows,
    })
    with open(os.path.join(destination, "manifest.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return manifest




def read_images(values_workbook, sheets, gaps):
    """Pictures anchored on a sheet.

    openpyxl exposes these only as a private attribute and drops them on a
    read-only load, so the access is guarded: a workbook whose images cannot
    be reached is still a workbook worth extracting.  A picture whose bytes
    the library will not give up becomes a gap row against the sheet it was
    anchored on, because a reader missing a picture otherwise has no way to
    learn that there was one.
    """
    for sheet in sheets:
        sheet["images"] = []
    by_title = {sheet["title"]: sheet for sheet in sheets}
    for worksheet in values_workbook.worksheets:
        target = by_title.get(worksheet.title)
        if target is None:
            continue
        where = common.unit("sheet", target["number"], worksheet.title)
        for index, image in enumerate(
                getattr(worksheet, "_images", []) or [], start=1):
            label = os.path.basename(
                str(getattr(image, "path", "") or "")) or f"image {index}"
            blob = gaps.probe_call(where, "image._data()", image._data,
                                   name=label)
            if blob is common.ABSENT:
                continue
            extension = os.path.splitext(
                getattr(image, "path", "") or ".png")[1] or ".png"
            target["images"].append({"blob": blob, "extension": extension})


def extract_one(source, options, console):
    import openpyxl

    # Read before the workbook is opened.  A threshold that is not a number
    # is a usage error rather than a fact about this file, and a run that
    # reported it only after parsing would name the two failures together.
    limit = common.ceiling(options, "sample_over", SAMPLE_OVER)
    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    console.info(f"{os.path.basename(source)}")

    # The bytes choose the reader where they and the extension disagree, and
    # an encrypted package is refused here rather than converted.
    container = common.office_container(source, "workbook",
                                        ("Workbook", "Book"))
    legacy = (container == "legacy"
              or (container is None and not source.lower().endswith(NATIVE)))

    # Before the conversion and the two loads, so a current tree costs a
    # stat and a digest rather than a LibreOffice run.
    destination = os.path.join(
        options.output or os.path.dirname(os.path.abspath(source)),
        common.slugify(os.path.splitext(os.path.basename(source))[0],
                       "workbook"))
    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console)
    if current is not None:
        return current

    gaps = common.Gaps()
    with contextlib.ExitStack() as run_scope:
        xlsx_path = source
        if legacy:
            # The converted workbook lives no longer than this run: it is
            # copied into the tree as source.xlsx before the scope closes.
            staging = run_scope.enter_context(
                tempfile.TemporaryDirectory(prefix="xlsx-extract-"))
            binary = (options.soffice or shutil.which("soffice")
                      or shutil.which("libreoffice"))
            if not binary:
                raise SourceError(
                    f"{source} is a legacy .xls and no LibreOffice was "
                    "found; pass --soffice PATH", EXIT_CONVERT)
            xlsx_path = common.soffice_convert(
                source,
                os.path.join(staging, os.path.splitext(
                    os.path.basename(source))[0] + ".xlsx"),
                "xlsx", binary, console, PROG,
                convert_timeout(options))

        # Two loads, because openpyxl surrenders either the formulas or the
        # cached results and never both.  Neither reading alone is the
        # workbook.
        # openpyxl refuses a path by its extension, so a workbook whose name
        # disagrees with its bytes goes in as an open file.
        def load(data_only):
            if xlsx_path.lower().endswith(NATIVE):
                return openpyxl.load_workbook(xlsx_path, data_only=data_only)
            with open(xlsx_path, "rb") as handle:
                return openpyxl.load_workbook(handle, data_only=data_only)

        try:
            values = load(True)
            formulas = load(False)
        except Exception as error:                            # noqa: BLE001
            raise SourceError(f"{source}: {error}", EXIT_PARSE)

        cells = common.ceiling(options, "max_cells", MAX_CELLS)
        sheets = []
        for number, worksheet in enumerate(values.worksheets, start=1):
            console.detail(f"sheet {number}: {worksheet.title}")
            spent = sum(s["rows"] * s["columns"] for s in sheets)
            sheets.append(read_sheet(worksheet, formulas[worksheet.title],
                                     number, options,
                                     max(0, cells - spent) if cells else 0,
                                     gaps))
        read_images(values, sheets, gaps)

        for sheet in sheets:
            plan_sample(sheet, limit, gaps)

        if options.dry_run:
            console.info(f"  would write {destination}: {len(sheets)} sheets")
            return {"source": source, "destination": destination,
                    "sheets": len(sheets), "gaps": len(gaps),
                    "dry_run": True}

        common.prepare_destination(destination, MARKER, PROG, __version__,
                                   options.force, console, BODY,
                                   noun="workbook")
        assets = write_tree(destination, source, xlsx_path, values, sheets,
                            options, gaps, console)

    manifest = write_manifest(destination, source, values, sheets, assets,
                              gaps, options, console, converted=legacy)

    hidden = manifest["workbook"]["hidden_sheets"]
    unevaluated = manifest["workbook"]["unevaluated_formulas"]
    console.info(f"  {len(sheets)} sheets, {len(assets)} assets"
                 + (f", {hidden} hidden" if hidden else "")
                 + (f", {unevaluated} unevaluated formulas"
                    if unevaluated else "")
                 + (f", {len(gaps)} gap{'' if len(gaps) == 1 else 's'}"
                    if gaps else ""))
    if unevaluated:
        console.warn(f"{os.path.basename(source)}: {unevaluated} formula(s) "
                     "carry no cached result; the workbook has not been "
                     "opened by Excel since they were written")
    for row in gaps:
        console.warn("{0} {1}: {2} could not be read: {3}".format(
            row["unit"].get("kind"), row["unit"].get("name"),
            row["object"], row["detail"]))
    return {
        "source": source,
        "destination": destination,
        "sheets": len(sheets),
        "hidden_sheets": hidden,
        "assets": len(assets),
        "unevaluated_formulas": unevaluated,
        "gaps": len(gaps),
        "sha256": manifest["source"]["sha256"],
    }


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------













def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<workbook>",
                      extract_one, requires=(("openpyxl", "openpyxl"),),
                      flags_on=("hidden", "formulas"),
                      values=("soffice", ("convert_timeout", "SECONDS"),
                              ("max_cells", "N"), ("sample_over", "N")),
                      json_key="workbooks", argv=argv)


if __name__ == "__main__":
    sys.exit(main())
