#!/usr/bin/env python3
"""Render an Access database into a file tree an AI agent can read.

Usage:
  accdb-extract [options] <database>...
  accdb-extract -h | --help
  accdb-extract -V | --version

Arguments:
  <database>                An .accdb or .mdb file.

Options:
  -o, --output DIR          Parent directory for the per-database output
                            trees.  [default: the directory holding
                            <database>]
  -f, --force               Replace an existing output tree not written by
                            this tool.
      --no-force            Refuse to touch such a tree.  [default]
  -n, --dry-run             Report what would be written; write nothing.
      --no-dry-run          Write.  [default]
  -r, --redact              Omit person-naming metadata from manifest.json.
                            [default]
      --no-redact           Keep it.
      --data                Write each table's rows to asset/ as CSV.
                            [default]
      --no-data             Schema, row counts and dependencies only.
      --source              Keep a copy of the database as source.accdb.
      --no-source           Do not; the original is usually beside the tree.
                            [default]
      --rows N              Stop after N rows per table.  0 means all.
                            [default: 0]
      --driver NAME         ODBC driver to use.  [default: the first
                            installed Access driver]
      --strict              Exit 5 when the run recorded any gap.
      --no-strict           A gap does not change the exit code.  [default]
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
  many <database> arguments and each gets its own tree, named for the database, so an
  option naming a single destination could not express the ordinary case.

Environment:
  Every option above has an ACCDB_EXTRACT_<OPTION> counterpart, uppercased
  with dashes as underscores (ACCDB_EXTRACT_OUTPUT, ACCDB_EXTRACT_DRIVER,
  ...).  Precedence: command line, environment, configuration file, built-in
  default.  ACCDB_EXTRACT_CONFIG and ACCDB_EXTRACT_CONFIG_STOP are --config
  and --config-stop.

Configuration files:
  Read least specific first; each overrides only the keys it sets.

    /etc/accdb-extract.conf
    <dir>/accdb-extract/config.toml
    <dir>/accdb-extract/conf.d/*.toml
        for each <dir> in $XDG_CONFIG_DIRS, the first entry last
        [default: /etc/xdg]
    ~/.accdb-extract.toml
    $XDG_CONFIG_HOME/accdb-extract/config.toml
    $XDG_CONFIG_HOME/accdb-extract/conf.d/*.toml
        [default: ~/.config]
    .accdb-extract.toml in the working directory and each parent the
        walk reaches, the nearest last

  Each file is TOML, keyed by the option names with underscores:

    rows = "100"
    data = false

  A flag takes true or false, a path a string, and every other option a string
  or an integer.  A relative path is taken from the directory of the file that
  sets it.  An unknown key, or a value of the wrong type, is exit 2 naming the
  file.  ~ is $HOME when it is set.

  --config FILE, or ACCDB_EXTRACT_CONFIG, replaces the whole stack rather than
  adding to it: the named file is the entire configuration, unlike git's -c.
  Either is named on stderr whenever it takes effect.

  --config-stop MODE, or ACCDB_EXTRACT_CONFIG_STOP, bounds the walk for
  project files: a comma-separated set, stopping at the first reached.
  ownership stops below a directory someone else could write; mount below a
  change of filesystem; project at a .git or .hg; group at a
  .accdb-extract-root sentinel, or as project where there is none; home at
  $HOME; depth:N N levels up; root nowhere, and only alone.  config_stop
  cannot be set from a file, and one there is ignored with a warning.  A
  Windows interpreter cannot check ownership, and says so whenever a project
  file is read.

  -v names each file as it is read; --json lists them under "config".

Exit codes:
  0  success                      2  usage error
  1  general failure              3  no Access ODBC driver is installed
                                  4  a database could not be opened
                                  5  gaps were recorded, under --strict

Output tree, one directory per database:

  <slug>/
    database.md        schema, queries and dependencies: read this first
    manifest.json      provenance, table index, query index, dependencies
    table/NNN.md       one table's columns, keys and sample rows
    table/NNN.json     the same as data
    asset/NNN-*.csv    each table's rows
    query/NNN.md       one saved query: its columns, or what blocks it

Access hides more than it shows, and two limits shape what this tree can
hold.

The saved queries' SQL is not reachable.  It lives in `MSysQueries`, and the
ODBC driver refuses to read the system catalogs unless someone grants that
permission from inside Access itself.  So a query is described by its result
columns, obtained by executing it, and never by its text.  This is a real
gap and the manifest says so rather than letting a reader infer the queries
held nothing.

A query that will not execute is the more interesting case.  An Access
database used as a front end links to tables held elsewhere, and a copy
taken away from the network cannot reach them, so the query fails naming
the object it wanted.  That name is the point.  Collected across a
directory of such files, the missing dependencies are the list of external
objects the Access layer reaches into, and often nothing else records it.

The dependency name is recovered from the driver's error message, which is
localized text and not an interface.  When it cannot be parsed the raw
message is kept instead, and the query is recorded as blocked by something
unnamed rather than as holding nothing.
"""

import os
import re
import shutil
import sys


from . import __version__
from . import common
from .common import SourceError


PROG = "accdb-extract"
ENV_PREFIX = "ACCDB_EXTRACT_"
MARKER = ".accdb-extract"
BODY = "database.md"
NATIVE = (".accdb", ".mdb")

# One constant for the family; xlsx-extract samples a large sheet with the
# same number.
SAMPLE_ROWS = common.SAMPLE_ROWS

# "cannot find the input table or query 'Orders_remote'".  Localized text,
# so a miss here is expected rather than exceptional.
MISSING_OBJECT = re.compile(
    r"(?:input table or query|Object|table)\s+'([^']+)'", re.I)


def access_drivers():
    import pyodbc
    return [d for d in pyodbc.drivers() if "Access" in d and "accdb" in d]


def connect(source, driver, console):
    import pyodbc
    if not driver:
        available = access_drivers()
        if not available:
            raise SourceError(
                "no Access ODBC driver is installed; the Access Database "
                "Engine redistributable provides one, and it must match this "
                "interpreter's bitness. Drivers seen: %s"
                % (", ".join(pyodbc.drivers()) or "none"),
                common.EXIT_CONVERT)
        driver = available[0]
    console.detail("driver: %s" % driver)
    try:
        return pyodbc.connect("DRIVER={%s};DBQ=%s;" % (driver, source),
                              readonly=True), driver
    except Exception as error:                                # noqa: BLE001
        raise SourceError("%s: %s" % (source, error), common.EXIT_PARSE)


def missing_object(error):
    """The object an unexecutable query wanted, or None."""
    m = MISSING_OBJECT.search(str(error))
    return m.group(1) if m else None


def columns_of(connection, name):
    cursor = connection.cursor()
    found = []
    for row in cursor.columns(table=name):
        found.append({
            "name": row.column_name,
            "type": row.type_name,
            "size": row.column_size,
            "nullable": bool(row.nullable),
        })
    cursor.close()
    return found


def keys_of(connection, name, console):
    """The primary key, if the driver will say.  It often will not for a
    linked or query-backed object, and that is not a failure."""
    try:
        cursor = connection.cursor()
        keys = [row.column_name for row in cursor.primaryKeys(table=name)]
        cursor.close()
        return keys
    except Exception as error:                                # noqa: BLE001
        console.debug("no primary key for %s: %s" % (name, error))
        return []


def read_rows(connection, name, limit, console):
    """(columns, rows, error).  A table that will not read is described by
    what stopped it, which is usually a link to a table held elsewhere."""
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT * FROM [%s]" % name)
    except Exception as error:                                # noqa: BLE001
        cursor.close()
        return [], [], error
    columns = [d[0] for d in cursor.description]
    rows = []
    while True:
        row = cursor.fetchone()
        if row is None:
            break
        rows.append(["" if v is None else str(v) for v in row])
        if limit and len(rows) >= limit:
            console.detail("%s: stopped at %d rows" % (name, limit))
            break
    cursor.close()
    return columns, rows, None


def read_objects(connection, kind, limit, console, gaps):
    cursor = connection.cursor()
    names = sorted(r.table_name for r in cursor.tables(tableType=kind))
    cursor.close()
    found = []
    for number, name in enumerate(names, start=1):
        console.detail("%s %d: %s" % (kind.lower(), number, name))
        columns, rows, error = read_rows(connection, name, limit, console)
        found.append({
            "number": number,
            "name": name,
            "kind": kind.lower(),
            "columns": columns or [c["name"] for c in
                                   columns_of(connection, name)],
            "schema": columns_of(connection, name) if error is None else [],
            "primary_key": keys_of(connection, name, console)
            if error is None else [],
            "row_count": len(rows) if error is None else None,
            "rows": rows,
            "readable": error is None,
            "missing_dependency": missing_object(error) if error else None,
            "error": str(error).strip() if error else None,
        })
        # The domain fields above stay: `missing_dependency` is the whole
        # value of this tool on a machine cut off from the network, and a
        # generic row would not carry it.  The row is what makes the loss
        # legible to a reader who does not know this format -- and to
        # anything that aggregates across a folder of mixed documents.
        if error is not None:
            gaps.record(
                common.unit(kind.lower(), number), name, "rows", error,
                scope=kind.lower())
            if missing_object(error):
                found[-1]["missing_dependency"] = missing_object(error)
        if kind == "VIEW":
            gaps.declare(
                common.unit("query", number), name, "SQL text",
                "the query's SQL lives in MSysQueries, which the ODBC "
                "driver will not read without a permission granted from "
                "inside Access; these are its result columns",
                scope="query")
    return found


def object_markdown(item, standalone, asset=None):
    heading = "#" if standalone else "##"
    lines = ["%s %s" % (heading, item["name"]), ""]
    if not item["readable"]:
        if item["missing_dependency"]:
            lines.append("*Cannot be read: it needs `%s`, which this "
                         "database does not contain. The name is what a "
                         "linked table to another system is called here.*"
                         % item["missing_dependency"])
        else:
            lines.append("*Cannot be read. The driver said:*")
            lines.append("")
            lines.append("```")
            lines.append(item["error"] or "nothing")
            lines.append("```")
        lines.append("")
        return "\n".join(lines)

    if item["kind"] == "view":
        lines.append("*A saved query. Its SQL is in `MSysQueries`, which the "
                     "ODBC driver will not read; these are its result "
                     "columns.*")
        lines.append("")
    lines.append("%d row(s), %d column(s)."
                 % (item["row_count"], len(item["columns"])))
    if item["primary_key"]:
        lines.append("")
        lines.append("Primary key: %s."
                     % ", ".join("`%s`" % k for k in item["primary_key"]))
    lines.append("")
    if item["schema"]:
        lines.append("| Column | Type | Size | Null |")
        lines.append("| --- | --- | --- | --- |")
        for column in item["schema"]:
            lines.append("| `%s` | %s | %s | %s |"
                         % (column["name"], column["type"], column["size"],
                            "yes" if column["nullable"] else "no"))
        lines.append("")
    if item["rows"]:
        shown = item["rows"][:SAMPLE_ROWS]
        lines.append("First %d row(s):" % len(shown))
        lines.append("")
        lines.append("| " + " | ".join(item["columns"]) + " |")
        lines.append("|" + "|".join([" --- "] * len(item["columns"])) + "|")
        for row in shown:
            lines.append("| " + " | ".join(
                common.md_escape_cell(v) for v in row) + " |")
        lines.append("")
    if asset:
        # The markdown shows a sample; the CSV is every row.  Linked here
        # because a file the text never mentions is reachable only by a
        # reader who opens the manifest.
        lines.append("*Every row as data: %s*"
                     % common.asset_link(asset, standalone, embed=False))
        lines.append("")
    return "\n".join(lines)


def write_tree(destination, source, tables, queries, options, console):
    import csv
    os.makedirs(os.path.join(destination, "table"), exist_ok=True)
    os.makedirs(os.path.join(destination, "query"), exist_ok=True)
    asset_dir = os.path.join(destination, "asset")
    os.makedirs(asset_dir, exist_ok=True)
    if options.source:
        shutil.copy2(source, os.path.join(
            destination, "source" + os.path.splitext(source)[1].lower()))

    assets = []
    if options.data:
        for item in tables:
            if not item["readable"]:
                continue
            name = "%03d-%s.csv" % (item["number"],
                                    common.slugify(item["name"]))
            with open(os.path.join(asset_dir, name), "w", newline="",
                      encoding="utf-8") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow(item["columns"])
                writer.writerows(item["rows"])
            assets.append({"asset": name, "table": item["name"],
                           "kind": "data"})

    by_table = {record["table"]: record["asset"] for record in assets}

    blocked = [q for q in queries + tables if not q["readable"]]
    body = ["# %s" % os.path.basename(source), "",
            "Source: `%s` — %d tables, %d saved queries. Derived by "
            "accdb-extract; do not hand edit."
            % (os.path.basename(source), len(tables), len(queries)), ""]
    if blocked:
        wanted = sorted(set(q["missing_dependency"] for q in blocked
                            if q["missing_dependency"]))
        body.append("## Objects this database depends on and does not hold")
        body.append("")
        if wanted:
            for name in wanted:
                body.append("- `%s`" % name)
        else:
            body.append("None could be named; see the individual queries.")
        body.append("")
    body.append("## Tables")
    body.append("")
    for item in tables:
        body.append(object_markdown(item, standalone=False,
                                    asset=by_table.get(item["name"])))
    body.append("## Saved queries")
    body.append("")
    for item in queries:
        body.append(object_markdown(item, standalone=False))
    common.write_text(os.path.join(destination, "database.md"),
                      "\n".join(body).rstrip() + "\n")

    for item in tables:
        stem = "%03d" % item["number"]
        common.write_text(
            os.path.join(destination, "table", stem + ".md"),
            object_markdown(item, standalone=True,
                            asset=by_table.get(item["name"])).rstrip() + "\n")
        payload = {k: v for k, v in item.items() if k != "rows"}
        payload["sample"] = item["rows"][:SAMPLE_ROWS]
        common.write_json(os.path.join(destination, "table", stem + ".json"),
                          payload)
    for item in queries:
        stem = "%03d" % item["number"]
        common.write_text(os.path.join(destination, "query", stem + ".md"),
                          object_markdown(item, standalone=True).rstrip()
                          + "\n")
    return assets


def write_manifest(destination, source, driver, tables, queries, assets,
                   console, gaps):
    blocked = [o for o in tables + queries if not o["readable"]]
    dependencies = sorted(set(o["missing_dependency"] for o in blocked
                              if o["missing_dependency"]))
    manifest = common.manifest_core(PROG, __version__, source, NATIVE, gaps,
                                    BODY)
    table_entries = [
        {"number": o["number"], "name": o["name"],
         "columns": len(o["columns"]), "rows": o["row_count"],
         "readable": o["readable"],
         "missing_dependency": o["missing_dependency"],
         "markdown": "table/%03d.md" % o["number"],
         "json": "table/%03d.json" % o["number"]}
        for o in tables]
    query_entries = [
        {"number": o["number"], "name": o["name"],
         "columns": len(o["columns"]), "readable": o["readable"],
         "missing_dependency": o["missing_dependency"],
         "markdown": "query/%03d.md" % o["number"]}
        for o in queries]
    characters = common.measure_units(destination, table_entries,
                                      query_entries)
    manifest.update({
        "database": {
            "characters": characters,
            "driver": driver,
            "table_count": len(tables),
            "query_count": len(queries),
            "unreadable": len(blocked),
            "missing_dependencies": dependencies,
            "unnamed_dependencies": sum(1 for o in blocked
                                        if not o["missing_dependency"]),
            "query_sql_available": False,
            "rows": sum(o["row_count"] or 0 for o in tables),
        },
        "tables": table_entries,
        "queries": query_entries,
        "assets": assets,
    })
    common.write_json(os.path.join(destination, "manifest.json"), manifest)
    return manifest


def extract_one(source, options, console):
    if not os.path.isfile(source):
        raise SourceError(f"{source}: no such file")
    console.info(os.path.basename(source))

    # Before the ODBC connection: a current tree should not cost a driver
    # search, a connection and two reads of every object.
    destination = os.path.join(
        options.output or os.path.dirname(os.path.abspath(source)),
        common.slugify(os.path.splitext(os.path.basename(source))[0]))
    current = common.current_tree(source, destination, MARKER, PROG,
                                  __version__, options, console)
    if current is not None:
        return current

    try:
        limit = int(options.rows or 0)
    except ValueError:
        raise SourceError("--rows %r is not a number" % options.rows,
                          common.EXIT_USAGE)

    gaps = common.Gaps()
    connection, driver = connect(os.path.abspath(source), options.driver,
                                 console)
    try:
        tables = read_objects(connection, "TABLE", limit, console, gaps)
        queries = read_objects(connection, "VIEW", limit, console, gaps)
    finally:
        connection.close()

    if options.dry_run:
        console.info("  would write %s: %d tables, %d queries"
                     % (destination, len(tables), len(queries)))
        return {"source": source, "destination": destination,
                "tables": len(tables), "queries": len(queries),
                "gaps": len(gaps), "dry_run": True}

    common.prepare_destination(destination, MARKER, PROG, __version__,
                               options.force, console, BODY)
    assets = write_tree(destination, source, tables, queries, options,
                        console)
    manifest = write_manifest(destination, source, driver, tables, queries,
                              assets, console, gaps)

    database = manifest["database"]
    console.info("  %d tables, %d queries, %d rows%s"
                 % (len(tables), len(queries), database["rows"],
                    ", %d unreadable" % database["unreadable"]
                    if database["unreadable"] else ""))
    for name in database["missing_dependencies"]:
        console.detail("depends on %s, which is not in this file" % name)
    return {
        "source": source,
        "destination": destination,
        "tables": len(tables),
        "queries": len(queries),
        "rows": database["rows"],
        "unreadable": database["unreadable"],
        "missing_dependencies": database["missing_dependencies"],
        "gaps": len(gaps),
        "sha256": manifest["source"]["sha256"],
    }


def main(argv=None):
    return common.run(PROG, __version__, ENV_PREFIX, __doc__, "<database>",
                      extract_one, requires=(("pyodbc", "pyodbc"),),
                      flags_on=("data",), flags_off=("source",),
                      values=(("rows", "N"), ("driver", "NAME")), argv=argv)


if __name__ == "__main__":
    sys.exit(main())
