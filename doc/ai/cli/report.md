# The run report

Read when: you are parsing the tool's output, or deciding between `--json`
and the tree.

Answers: what is on stdout, the `--json` envelope keys, the per-document
record for each of the seven.

## Two streams

Results go to stdout, diagnostics to stderr, at every volume level. `--json`
changes the shape of stdout and nothing else; `-q` changes stderr and
nothing else.

## Prose form

One line naming the document and its destination, then an indented line of
counts. At `--verbose` each gap is printed as its own line. The prose form
is for a human at a terminal and is not a parsing target; nothing in the
suite holds its wording.

## JSON form

`--json` writes one object to stdout, with two keys: the tool's own, whose
value is the array of per-document records, and `config`, the configuration
files the run read.

    {"documents": [ { ... }, { ... } ],
     "config": ["/etc/xdg/docx-extract/config.toml", ".docx-extract.toml"]}

`config` lists the files in merge order, the least specific first, as paths
the tool's interpreter spelled. It is empty when no file was read, and holds
the one file under `--config` or `<PREFIX>CONFIG`. `config.md` says which
files those are.

The key differs by tool, and three of the seven use the default:

    docx-extract    documents
    pptx-extract    decks
    xlsx-extract    workbooks
    pdf-extract     results
    msg-extract     results
    accdb-extract   results
    screencast-extract  recordings

That asymmetry is what shipped. A consumer handling more than one tool
should take the object's key that is not `config` rather than matching a
name. Until 2026-09-17 the tool's key was the only one.

## The per-document record

Every tool writes `source`, `destination` and `sha256`. Under `--dry-run`
the record carries `"dry_run": true` and stops after the counts the tool
could reach without writing.

    docx    sections, tables, images, attachments, gaps
    pptx    slides, slides_with_notes, assets, gaps
    xlsx    sheets, hidden_sheets, assets, unevaluated_formulas, gaps
    pdf     pages, pages_without_text, images, gaps
    msg     body_form, characters, attachments, quoted_lines, gaps
    accdb   tables, queries, rows, unreadable, missing_dependencies, gaps
    screencast  duration_s, screens, segments, documents, gaps

`gaps` is a count, not the rows. The rows are in each tree's
`manifest.json`; see `../api/tree/gap.md`.

The count is what `--strict` decides on, so a tool that records gaps owes it
on every record that is not a dry run. One that omits it is refused with an
error naming the tool; `accdb-extract` shipped that way until 2026-09-12 and
is the reason the check exists.

## Which to read

The report answers "did this run do anything, and how much", across a batch,
in one object. The manifest answers "what is in this tree, and what is
missing from it", for one document, in full. A caller driving a batch wants
the report; a caller about to read a document wants the manifest.

    pdf-extract --json --quiet corpus/*.pdf > run.json

That writes the whole report and nothing else, which is the intended shape
for a pipeline: the counts on stdout, the detail on disk, and stderr free
for anything that actually went wrong.
