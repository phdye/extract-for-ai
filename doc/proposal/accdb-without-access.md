# Reading Access databases without Access

Status: tabled 2026-09-09; nothing in it may be built
Date: 2026-09-09
Analyzed against: `accdb-extract` as it stood on that date, with `pyodbc==5.2.0` as pinned
Depends on: `doc/proposal/pypi-readiness.md`, accepted 2026-09-08
Note: this proposal was tabled on the operator's instruction at the moment of
writing, before any disposition on its merits. It was written then because
the question was asked then and the answer is perishable; it authorizes
nothing.

## Context and scope

When this was written, five of the six tools needed no Microsoft software to
do what their usage text promises. `pdf-extract`, `msg-extract`,
`docx-extract`, `pptx-extract` and `xlsx-extract` read their modern formats
with pinned Python libraries, and reach for LibreOffice only for the three
legacy binary formats, which is what `--soffice` and exit 3 exist for.

`accdb-extract` is the exception, and not a small one. It reaches an Access
database through `pyodbc` and a Microsoft Access ODBC driver: the Access
Database Engine redistributable, Windows-only, and required to match the
interpreter's bitness. The publishing proposal already names this as
something package metadata cannot carry, alongside LibreOffice. The two are
not comparable, and the difference is the whole of this document: LibreOffice
is a free download for every platform, and the Access Database Engine is a
Microsoft product for one.

The consequences show in the repository. The publishing plan has to skip two
cases that measure the platform rather than the code. Its CI matrix cannot
run this tool on a Linux leg at all. And the tool's own manifest records
`"query_sql_available": false`, because the ODBC driver will not read
`MSysQueries`: the tool has to tell every reader that the one thing a saved
query is made of is unavailable.

This document settles what an implementation without Microsoft software would
be, if one is ever authorized. It does not settle whether to build it.

## What LibreOffice cannot do here

Given that LibreOffice is already a dependency of three tools, the obvious
first thought is to use it for this one too. It does not work, for three
separate reasons, recorded so the idea is not proposed again.

LibreOffice Base's native Access driver on Linux is backed by mdbtools, whose
documentation describes only Jet 3 and Jet 4, which is `.mdb`. Reading
`.accdb`, the Access 2007 ACE format, is not delivered there. Roughly half of
what this tool exists to read would be out of reach.

On Windows, LibreOffice Base reaches Access through ADO or ODBC, which means
through the same Microsoft ACE driver. Routing the dependency through another
program does not remove it.

And `soffice --convert-to` has no useful behavior for a database. It converts
a document to another document; there is no per-table CSV path, so the shape
of the existing legacy-format integration (hand a file to a converter, get a
file back) does not transfer.

LibreOffice is the right answer for `.doc`, `.ppt` and `.xls`. It is not an
answer here.

## Goals

1. `accdb-extract` reads `.accdb` and `.mdb` on Linux, macOS and Windows with
   no Microsoft software installed.
2. What the tree holds does not shrink. Tables, saved queries described by
   their result columns, row data as CSV, and the blocked-dependency record
   that is this tool's distinctive output all survive.
3. The bitness question disappears. It is a property of the ODBC layer and of
   nothing else here.
4. Exit 3 keeps its meaning: a runtime was needed and is missing. Only which
   runtime changes.
5. The platform skips become unnecessary, and the CI matrix runs this tool on
   every leg.

## Non-goals

**Writing to a database.** Every tool here reads. The libraries below can
write, which is a capability to decline rather than acquire.

**A SQL engine.** `accdb-extract` issues `SELECT * FROM [name]` and otherwise
reads the catalog. It has never needed query planning, and "The design" turns
on that fact.

**Replacing LibreOffice anywhere.** The three converting tools are correct as
they are.

**Password-protected databases, in the first cut.** See "Still open".

## The design

### Jackcess directly, not UCanAccess

The cross-platform reader for this format is Jackcess: pure Java, Apache
licensed, with no native components. UCanAccess is the better-known name, and
is a JDBC driver built on Jackcess that adds HSQLDB to provide a SQL engine
over it.

This tool should use Jackcess directly. The SQL engine is the whole of what
UCanAccess adds, and the non-goal above says this tool has never wanted one.
The JDBC route would load every table into HSQLDB in order to issue a
`SELECT *` that Jackcess answers by iterating the table, and would carry a
second large dependency to do it. The shorter path is also the one whose
failure modes are easier to describe.

Jackcess also exposes, as API rather than as inference, the two things this
tool works hardest to recover:

    List<Query> getQueries()          the saved queries, including their SQL
    boolean isLinkedTable(Table)      whether a table is a link
    TableMetaData                     per table, including the linked name
    List<Relationship> getRelationships()

Compare what the tool does today. It recovers the name of an unreachable
linked object with a regular expression over a localized ODBC error string,
and the proposal that accepted that says plainly that a miss is expected.
Under Jackcess the linked table's name and its source database are catalog
fields. The regular expression goes away, and with it the whole class of
failure where a driver's wording changes or is translated and the tool
silently stops recognizing it.

`"query_sql_available": false` becomes true for the same reason.

### A helper process, not an in-process JVM

Python reaches Jackcess one of two ways: in-process, through JPype and
jaydebeapi, which embeds a JVM in the interpreter; or out-of-process, as a
small Java program invoked like any other subprocess, reading the database
and writing JSON on stdout.

The second. On the decision ladder, tier 2 "reliability" discriminates: JPype
embeds the JVM in the tool's own process, so a JVM fault, a classpath problem
or a shutdown-ordering bug takes the tool down rather than the document.
Every tool here scopes failure to one source and moves to the next, and an
in-process JVM is the one dependency that could not honor that. A subprocess
crash costs the document it was reading, which is what the contract already
promises. Tier 3 "robustness" agrees for the same reason, and tier 5
"diagnosability" adds that a helper's exit code and stderr can be inspected
where a JVM abort inside CPython cannot.

It also replaces a compiled Python dependency with none. `pyodbc` needs a
system ODBC runtime to build, and the publishing proposal names a failed
build of a compiled dependency as the worst first impression available.

The integration then has a shape this repository already uses: a runtime that
may not be present, found on PATH or named by an option, exit 3 when it is
missing, and a subprocess boundary with a defined output. The Java helper is
to `accdb-extract` what LibreOffice is to `xlsx-extract`, and the option that
names it should read like `--soffice`.

### What crosses the boundary

One JSON document per database on the helper's stdout, holding the catalog
and the rows: tables with their columns, types, primary keys, linked-table
status and source; queries with their columns and their SQL; relationships;
and the row data, subject to the existing `--rows` ceiling. The helper
enforces that ceiling rather than the caller, so a large table is never fully
materialized in either process.

That interface is also the seam for tests, and a better one than exists now.
Testing this tool without a driver today takes a `pyodbc` stub on
PYTHONPATH; a helper that emits JSON is stubbed by a script that emits JSON,
with no import machinery involved.

## Alternatives considered

**mdbtools.** Free, packaged widely, and the first answer a search returns.
It reads Jet 3 and Jet 4 only. Discarded at tier 1 "correctness": it cannot
be made correct for `.accdb`, half the tool's stated input.

**LibreOffice Base as a driver host.** Covered above. Discarded at tier 1 on
Linux, where it is mdbtools underneath, and at tier 1 on Windows, where it is
the Microsoft driver underneath.

**UCanAccess through JDBC.** Correct, reliable and battle-tested; it survives
to tier 6 "flexibility" and loses there. It carries HSQLDB to provide a SQL
engine this tool does not use, and reaching a `SELECT *` through a staging
database is a longer path to the same rows. Worth revisiting only if a later
requirement wants real SQL against these files.

**UCanAccess's bundled console, driven as a subprocess.** Discarded at
tier 1. Its output is formatted for a person, so the tool would be parsing a
human-facing rendering: the same defect as the error-string regular
expression this proposal removes, reintroduced on purpose.

**JPype and jaydebeapi.** Discarded at tier 2, as above.

**Rewrite `accdb-extract` in Java.** It would remove the boundary. It would
also make one tool unlike the others in language, packaging, testing and
every rule in `AGENTS.md`, to save a subprocess.

**Leave it as it is, and say so.** Entirely defensible, and the status quo
this document is tabled behind. The tool works where the driver exists, and
where it does not, it says so clearly rather than failing obscurely. The cost
is that one tool is Windows-only, cannot be tested on a Linux CI leg, and
cannot read the SQL of the objects it exists to describe.

## Cross-cutting concerns

**The manifest changes shape, and that is a contract change.**
`database.driver` names an ODBC driver today; it would name a reader and its
version. `query_sql_available` flips to true and the queries gain a field.
Most significantly, `missing_dependency` changes provenance: today it is a
name recovered from a message and often absent, and it would become a catalog
field present whenever the link is. A reader written against the current
manifest is not broken by that, but a reader that treats a present
`missing_dependency` as evidence of a failed read would be, because a linked
table would carry one whether or not the read failed. That distinction needs
its own field before this lands.

For illustration, take an invented `orders.accdb` whose `Customers` table is
linked to a second file, `contacts.mdb`. Today, if `contacts.mdb` is absent,
the manifest names it only when the driver's error message happens to match
the expression. Under Jackcess, `Customers` names `contacts.mdb` as its
source whether or not that file is present, and a separate field says whether
its rows were read.

**Rows behind ODBC links stay unreachable, and the labeling improves.** The
Access engine can follow a live ODBC link and return rows from the other
system. Jackcess reads the file and opens no outbound connection, so those
rows remain out of reach, which is what the tool already records as blocked.
The change is that the reason becomes a fact read from the catalog rather
than a guess made from an error string.

**A JRE is a dependency, and not a pip one.** This trades a Microsoft runtime
for a Java runtime. It is a better trade, being free and cross-platform, but
it is not the removal of a dependency.

**The jar has to be built and shipped.** This is the real cost, and the
reason this is not a small change. A Java artifact in a Python distribution
means a build step, a license audit for the bundled dependency, and a
decision about whether the jar ships in the wheel or is fetched. That touches
the packaging and CI phases of the publishing plan, not the tool.

**Version floors need confirming before any work starts.** The minimum Java
version for the Jackcess release actually chosen is a fact to establish when
the work starts, not to inherit from this paragraph.

**Rollback is a revert,** as with everything else here. Nothing is persisted
that would not survive the change's absence, and trees already on disk are
untouched.

## Verification criteria

1. `python3 -m pytest test -q` exits 0 on the designated host.
2. The same suite passes on a machine with no Access ODBC driver installed,
   with no case skipped for that reason. The two platform skips are deleted
   rather than made conditional.
3. `accdb-extract` extracts a fixture `.accdb` and a fixture `.mdb` with
   exit 0 on Linux.
4. A database holding a table linked to another database yields a manifest
   naming the linked source, with no dependence on the wording of any error
   message.
5. The error-string regular expression and the function that applies it are
   gone from `src/`.
6. A saved query's SQL appears in the tree, and `query_sql_available` is true.
7. With no Java runtime present, the tool exits 3 and names what to install.
8. `--rows N` is enforced by the helper: extracting a table larger than N with
   `--rows N` never holds more than N rows in either process, measured.
9. `grep -rn pyodbc` matches nothing outside the changelog.

## Decisions

Settled through the decision ladder, with the tier that discriminated named.
None of them is authorized by being written here.

**Jackcess rather than UCanAccess.** Tier 6 "flexibility", and only tier 6:
both are correct, reliable and proven. UCanAccess's SQL engine is flexibility
this tool does not use, and flexibility is preferred only where it costs
nothing secured above. Here it costs a second large dependency and a staging
load.

**A helper process rather than an embedded JVM.** Tier 2 "reliability". An
in-process JVM is the one dependency that could take the tool down rather
than the document, against a contract every other tool keeps.

**JSON on stdout rather than a shared file or a socket.** Tier 5
"diagnosability". It can be inspected by hand, stubbed by a script, and it is
the boundary a test already wants.

**Password support is deferred rather than declined.** Tier 8 "ask": the
ladder does not discriminate without knowing whether such files are
encountered, which is the operator's fact and not this document's.

## Still open

**Whether to build this at all.** Tabled. The status quo is defensible and is
recorded above as an alternative rather than as a failure.

**Encrypted and password-protected databases.** Jackcess handles them through
a separate extension, Jackcess Encrypt, which brings Bouncy Castle with it.
Whether that is in scope depends on whether such files are encountered.

**What happens to `--driver`.** It names an ODBC driver, which would no longer
exist. Retiring an option is a contract change; keeping it as an alias for the
reader is a lie. It should be decided with the manifest change rather than
after it.

**Whether the `accdb` extra survives as an extra.** With no compiled Python
dependency left, the tool's pip-installable half has nothing in it. The extra
may become empty, which is a packaging question for the publishing plan and
an argument for tabling this until after it.
