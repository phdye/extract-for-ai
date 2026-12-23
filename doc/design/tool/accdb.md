# accdb-extract

## What this format hides

Access hides more than it shows, and two limits shape what this tree can
hold.

**The saved queries' SQL is not reachable.** It lives in `MSysQueries`, and
the ODBC driver refuses to read the system catalogues unless someone grants
that permission from inside Access itself. So a query is described by its
result columns, obtained by executing it, and never by its text. This is a
real gap and the manifest says so rather than letting a reader infer the
queries held nothing.

**A query that will not execute is the more interesting case.** An Access
database used as a front end links to tables held elsewhere, and a copy taken
away from the network cannot reach them, so the query fails naming the object
it wanted. That name is the point: collected across a directory of such
files, the missing dependencies are the list of external systems the
application depends on, which is usually what somebody opened the file to
find out.

## What the library refuses, and which refusals become gaps

`pyodbc` raises whatever the driver said, in the driver's own words, which
are localised. The dependency name is recovered from the message by pattern,
and the patterns are known to miss: a message in a language nobody
anticipated leaves the object blocked by something unnamed, which is recorded
as exactly that rather than as no gap at all.

Rows are written for:

- a table or query that would not read, carrying the driver's message
- every saved query, declaring that its SQL is unreachable

Nothing here carries an `interpretation` row, and that is a fact about
databases rather than an exemption from the family's rule. Everything this
tool extracts is data, and the rows reach the tree as CSV.

The domain fields stay beside the rows. `missing_dependency` on a table is
the answer this tool exists to give and no generic row carries it;
`unreadable`, `readable` and `query_sql_available` likewise. The row makes
the loss legible to a reader who does not know this format, and countable by
anything aggregating across a folder of mixed documents.

## The tree, and this format's block

    database.md          the schema, the tables, the queries
    table/NNN.md         one table
    table/NNN.json       the same as data
    query/NNN.md         one query, by its result columns
    asset/*.csv          each table as CSV
    manifest.json

`database` carries the driver name, the table and query counts, `unreadable`,
`missing_dependencies`, `unnamed_dependencies`, `query_sql_available` (always
false) and the total row count.

## Where it departs from the common contract

**It is Windows-only.** The Access Database Engine is a Microsoft product for
one platform, which makes this the one tool that cannot run on the Linux CI
leg and the one whose extra is not installed there. Its cases skip with a
reason where no driver is present, decided once through the interface rather
than at each case.

`--rows N` bounds rows per table and is the precedent every other ceiling in
the family follows: zero means all.

`--driver NAME` names an ODBC driver. If the tabled proposal to read these
files without Access is ever accepted, this option goes; until then it
describes what ships.

## The bar

Tree shape, marker, manifest fields, exit codes, reseed idempotency, and the
blocked-dependency path specifically: the name is recovered from the driver's
message where the message is one of the shapes seen in the field, the query
is marked unreadable, a readable table beside it still extracts, and a
message naming nothing leaves the query blocked by nothing rather than
inventing a name.

The fixtures replace `pyodbc` with a stand-in on `PYTHONPATH`, which is what
lets any machine exercise the one fact these files hold that nothing else
does — which linked object a query wanted and could not reach.

## Not verified

Relationships, indexes beyond the primary key, and macros are not read.

The dependency-name patterns are asserted against three driver messages. A
fourth phrasing is a miss, and the design is that a miss is a gap with no
name rather than a wrong name.
