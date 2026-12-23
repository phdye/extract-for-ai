# Reading this family, for an agent

Read when: you are using extract-for-ai from another repository -- running
its tools, reading the trees they write, or calling its Python package -- and
have not yet found the page for your question.

Layered reference for `extract-for-ai`. Every page below is self-contained
and small; read the one that answers the question in front of you and stop.
Nothing here asks you to read a page to understand another page.

Design docs live in `doc/design/`. They explain why. These explain what,
in the order a caller needs it.

Most questions are answered by the section below without opening anything
else. Read it first; route onward only if your question is not in it.

## What is always true

Seven extractors, one contract, and two commands above them. These hold for
every tool, and a tool that breaks one is defective rather than different.

    invocation    <name>-extract [options] <document>...
    output        one directory per document, named for the document,
                  wholly derived and reseeded on every run
    --output DIR  the parent directory trees go in, never a tree to write
    exit codes    0 ok  1 failure  2 usage  3 converter missing
                  4 unparseable  5 gaps recorded, under --strict only
    batching      many documents per run; the process returns the worst
                  code any of them produced

Every tree carries a marker `.<name>-extract`, written first, whose `body:`
line names the one file holding the whole document. The tree holds the text
twice, once whole and once split by unit, so a reader that takes both counts
everything twice.

Every `manifest.json` carries four keys and may carry more:

    format_version   the tree format's version, first in the file
    generator        name, version, generated, settings, body, libraries
    source           filename, sha256, size_bytes, converted
    gaps             what this tree does not hold; empty on a clean run

Every entry naming a unit's markdown file carries `characters`, the length
of that file as written, and the format block carries their sum. Size a
retrieval from those rather than by opening the files.

`generator.generated` is the clock unless the run pinned it with
`--timestamp` or `SOURCE_DATE_EPOCH`; `generator.settings` is the options
that decided what the tree holds, where they were not left at their default.
Those two and `source.sha256` are what `--if-changed` compares.

Two commands are not extractors. `extract-for-ai` takes files and folders
and gives each file to the tool that reads it; `extract-for-ai-map` writes
`MAP.md` above the trees, which is how you choose a tree without opening
one.

`gaps` is the thing this family does that its neighbors do not. A row names
the unit, the object, and the access that failed. Six spellings of
`access` are fixed across the family: `interpretation` means the bytes are
in the tree and nothing read them, which a later pass can act on;
`extraction` means the content never arrived at all, which it cannot;
`reconciliation` means a rebuilt text disagrees with the count its source
showed, or nothing showed one; `redaction` means text matching an
operator's pattern was replaced before the tree was written; `recognition`
means text was read from pixels with low confidence; `rendering` means a
page's drawings could not be rendered.

Pictures are prepared for a describer that runs later, never described
here: `pdf-extract` and `screencast-extract` give every image a description
record in `descriptions`, a context bundle under `context/`, and list the
records still owed in `descriptions_owed`. No tool opens a socket or loads
a model other than Tesseract and, for screencasts, the speech models on
disk.

What destroys or leaks: every run replaces the tool's own tree, so an edit
made inside one is lost; `--force` replaces a directory the tool did not
write, deleting what was in it; `--no-redact` keeps person-naming metadata in
the manifest; `--source` copies the document itself into the tree.

Every flag has a `--no-` counterpart, and every option a `<NAME>_EXTRACT_`
environment counterpart and a key in the tool's layered TOML configuration
files. Precedence is command line, environment, file, default. `--config`
replaces the files; `--json` lists the ones a run read.

Enforced by the suite: this tree's structure and route tables
(`ai-docs-check`), every option a tool accepts appearing in these pages, the
four manifest keys, across all seven tools against a
fixture of each tool's own type; that each tool's help text and its parser
name the same option set; and `--strict` turning a gap into exit 5, per tool
where that tool owns a gap fixture. Stated and not checked: the naming rule,
the compatibility rules in `api/tree/compatibility.md`, and the layer rule in
`api/python/index.md`.

## The whole map in one command

Every page opens with a line saying when to read it, so the index below has a
cheaper equivalent that cannot go stale:

    grep -rn '^Read when:' doc/ai/

## The two halves

    cli/    running the seven tools: options, environment, exit codes, reports
    api/    the Python package, and the tree the tools write

## Route

<!-- route-table:begin -->
| Read when | Page |
|---|---|
| you are calling this family from code, or reading what it wrote. | [api/index.md](api/index.md) |
| you are about to run one of the seven tools, or you have just run one and want to know what it told you. | [cli/index.md](cli/index.md) |
<!-- route-table:end -->

## The seven tools, in one table

| Tool | Reads | Body file | Units | Manifest block |
|---|---|---|---|---|
| `docx-extract` | `.docx` `.dotx` `.doc` | `document.md` | `section/` | `document` |
| `pptx-extract` | `.pptx` `.potx` `.ppt` | `deck.md` | `slide/` | `deck` |
| `xlsx-extract` | `.xlsx` `.xlsm` `.xltx` `.xltm` `.xls` | `workbook.md` | `sheet/` | `workbook` |
| `pdf-extract` | `.pdf` | `document.md` | `page/` | `document` |
| `msg-extract` | `.msg` | `message.md` | none | `message` |
| `accdb-extract` | `.accdb` `.mdb` | `database.md` | `table/` `query/` | `database` |
| `screencast-extract` | `.mp4` `.mkv` `.webm` `.mov` `.m4v` `.avi` `.wmv` | `recording.md` | `segment/` `screen/` `document/` | `recording` |

`<name>` is the extension a tool reads, except `screencast`: a recording has
no one extension, so that tool is named for what it reads.

## Why the format is shaped this way

Because an empty tree and an unread document are different states, and every
other tool in this space renders them the same. A converter that reports a
quality score tells you how much to trust a document; this family tells you
which object is missing from it. That is what `gaps` is for, it is why the
array is present and empty rather than absent on a clean run, and the rest of
the contract above follows from making it true seven times.

## Version and halves

This tree describes extract-for-ai 1.3.0, tree `format_version` 1.

Both halves exist: `cli/` for the seven commands and `api/` for the Python
package and the tree format. Nothing is absent.
