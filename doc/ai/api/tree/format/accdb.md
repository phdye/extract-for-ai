# The accdb block

Read when: you are parsing a manifest whose `generator.name` is
`accdb-extract`.

Body file `database.md`. Units under `table/` and `query/`, numbered from 001
within each.

## `database`

    driver                the ODBC driver that read the file
    table_count           how many tables
    query_count           how many saved queries
    unreadable            tables and queries that would not read
    missing_dependencies  the external objects they wanted, sorted, deduped
    unnamed_dependencies  how many blocked objects named nothing parseable
    query_sql_available   always false
    rows                  total rows across the tables

`missing_dependencies` is what this tool exists to produce. An Access
database used as a front end links to tables held elsewhere, and a copy taken
away from the network cannot reach them, so the query fails naming the object
it wanted. Collected across a folder of such files, this array is the list of
external objects the Access layer reaches into, and often nothing else
records it.

`unnamed_dependencies` counts the ones whose name could not be recovered. The
name comes out of the driver's error message, which is localized text rather
than an interface, so a phrasing nobody anticipated leaves the object blocked
by something unnamed. That is deliberate: a miss is a gap with no name rather
than a wrong name.

`query_sql_available` is false because the SQL lives in `MSysQueries` and the
driver refuses the system catalogs unless somebody grants that permission from
inside Access. A query is therefore described by its result columns, obtained
by executing it, and never by its text.

## `tables`

    number, name, columns, rows, readable, missing_dependency,
    markdown "table/NNN.md", json "table/NNN.json"

## `queries`

    number, name, columns, readable, missing_dependency,
    markdown "query/NNN.md"

No `json` for a query, and no row count: a query is described, not extracted.

## Also at the top level

`assets`, kind `data` only — each table as CSV, under `--data`, which
defaults on. Nothing here carries an `interpretation` row, and that is a fact
about databases rather than an exemption: everything this tool extracts is
data, and the rows reach the tree as CSV.
