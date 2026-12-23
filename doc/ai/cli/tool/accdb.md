# accdb-extract

Read when: you are running accdb-extract on an Access database, or want what it
alone does: tables, saved queries, the ODBC driver.

Shared behavior is in `../option.md`.

    accdb-extract [options] <database>...

    reads      .accdb  .mdb
    writes     <slug>/ with database.md, table/NNN.{md,json},
               query/NNN.md, asset/*.csv
    marker     .accdb-extract
    env        ACCDB_EXTRACT_
    extra      pip install "extract-for-ai[accdb]"
    json key   results
    config     .accdb-extract.toml and the rest in ../config.md

**Windows only.** The Access Database Engine is a Microsoft product for one
platform, so this is the one tool that cannot run on a Linux CI leg and the
one whose extra is not installed there. It needs an ODBC driver matching the
interpreter's bitness, and reports the drivers it can see when it cannot find
one.

## Its own options

    --data                  write each table's rows to asset/ as CSV [default]
    --no-data               schema, row counts and dependencies only
    --source                keep a copy of the database as source.accdb
    --no-source             do not  [default]
    --rows N                stop after N rows per table  [default: 0, all]
    --driver NAME           ODBC driver  [default: first installed Access one]

`--rows` is the precedent every other ceiling in the family follows: zero
means all.

## The saved queries' SQL is not reachable

It lives in `MSysQueries`, and the driver refuses to read the system catalogs
unless somebody grants that permission from inside Access. So a query is
described by its result columns, obtained by executing it, and never by its
text. `database.query_sql_available` is always false, and every query carries
a gap row saying so rather than letting a reader infer the queries held
nothing.

## The answer this tool exists to give

An Access database used as a front end links to tables held elsewhere, and a
copy taken away from the network cannot reach them, so a query fails naming
the object it wanted. That name is the point. Collected across a directory of
such files, `database.missing_dependencies` is the list of external objects
the Access layer reaches into, and often nothing else records it.

The name is recovered from the driver's error message, which is localized
text rather than an interface. The patterns are known to miss: a phrasing
nobody anticipated leaves the object blocked by something unnamed, counted in
`database.unnamed_dependencies` and recorded as exactly that rather than as a
wrong name or as no gap at all.

## No interpretation rows

Nothing this tool writes carries one, and that is a fact about databases
rather than an exemption. Everything it extracts is data, and the rows reach
the tree as CSV.

## `--strict`, and what it took to make it work

It fires. Until 2026-09-12 it did not: the tool recorded its gaps and wrote
them to the manifest, and the per-document record carried no count, so the
shared loop had nothing to decide on and the run exited 0 however much was
unreadable. Nothing said so.

Every saved query declares a gap, since its SQL is unreachable. A database
with any saved query therefore exits 5 under `--strict`, before a single
blocked dependency is counted. That is the flag keeping its promise rather
than breaking it, and it is the reason to reach for `--strict` here only
when you mean it.

## Not done

Relationships, indexes beyond the primary key, and macros are not read.
