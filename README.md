# extract

Seven command-line tools that render a binary document, or a screen
recording, into a file tree of markdown, data and assets — one tree per
source, reseeded on every run.

They exist because the useful contents of a `.docx`, `.pptx`, `.xlsx`, `.pdf`,
`.msg` or `.accdb` are not reachable by anything that reads text. A document
converted once, badly, is worse than one left alone: the reader cannot tell
which parts survived.

| Tool | Reads | Writes |
|---|---|---|
| `docx-extract` | `.docx`, `.dotx`, `.doc` | `document.md`, sections, tables as CSV, embedded attachments |
| `pptx-extract` | `.pptx`, `.potx`, `.ppt` | `deck.md`, one file per slide, speaker notes |
| `xlsx-extract` | `.xlsx`, `.xlsm`, `.xls` | `workbook.md`, one file per sheet, each sheet as CSV |
| `pdf-extract` | `.pdf` | `document.md`, one file per page, embedded images |
| `msg-extract` | `.msg` | `message.md`, headers, attachments |
| `accdb-extract` | `.accdb`, `.mdb` | `database.md`, schema, saved queries, tables as CSV |
| `screencast-extract` | `.mp4`, `.mkv`, `.webm`, `.mov`, `.m4v`, `.avi`, `.wmv` | `recording.md`, speech by speaker, screens, rebuilt documents checked against their own counts |

## Installing

One extra per format, so a user who reads one format installs one format's
dependencies. The base install has none at all.

    pip install "extract-for-ai[docx]"
    pip install "extract-for-ai[all]"

Legacy `.doc`, `.ppt` and `.xls` additionally need LibreOffice on the host,
and `.accdb` needs a Microsoft Access ODBC driver matching the interpreter's
bitness. Neither is a pip dependency; each tool says so when it needs one and
cannot find it.

`screencast-extract` needs ffmpeg, Tesseract, whisper.cpp's `whisper-cli`
and sherpa-onnx's `sherpa-onnx-offline-speaker-diarization` on PATH, and the
models' weights in a directory named by `--model-path`. It downloads
nothing; `doc/design/tool/screencast.md` lists the files.

## Running one

    docx-extract report.docx

That writes `report/` beside the source. Every tool takes `--output` to put
it elsewhere, `--dry-run` to say what it would write, `--force` to replace a
tree it did not create, `--strict` to turn any recorded gap into exit 5, and
`--help`.

From a checkout, `bin/docx-extract` does the same thing and builds its own
virtualenv on first use.

## What a tree looks like

    <slug>/
      .<tool>-extract    marker: which tool owns this tree, and its body file
      manifest.json      provenance, source digest, index of the parts
      <body>.md          the whole document, in order: read this first
      <part>/NNN.md      one section, slide, sheet, page or table
      <part>/NNN.json    the same as data
      asset/*            tables as CSV, images, embedded files

The whole document appears twice, once entire and once split. A reader that
takes both counts everything twice, so it should take one: the marker's
`body:` line names the entire one. Asking the tree means a reader needs no
table of tools, and one it has never heard of still works.

## What they refuse to guess

This is the part worth reading twice, because it is the thing nothing else in
this space does.

Every converter will tell you how much to trust a document — a confidence
score, a quality grade per page. None of them tells you *which object is
missing from the output*. These tools do: whatever could not be recovered is
a row in `gaps`, naming the unit it belonged to, what was attempted, and the
exception if there was one. The array is in every manifest and is empty on a
clean run, so a reader can tell "nothing was lost" from "nothing was looked
for".

    "gaps": [
      {"unit": {"kind": "slide", "number": 14},
       "object": "Diagram 3", "access": "shape.text_frame",
       "error": "NotImplementedError", "detail": "...",
       "scope": "shape", "kind": "unintended"}
    ]

`--strict` turns any row into exit 5, for a caller who wants the stronger
guarantee. Without it a gap is a fact about the document rather than a
failure of the run.

Concretely:

- a PDF page that yields no text is a scan or a diagram, not an empty page
- a spreadsheet formula with no cached result was never evaluated by Excel,
  which is different from a blank cell
- an Access saved query whose SQL is unreachable is described by its result
  columns, and one that cannot run at all is recorded with the linked object
  it wanted
- a message body that exists only as HTML is marked as such, because the
  markup was flattened to get it

## Tests

    python -m pytest test -q

The suite drives every tool through its wrapper as a subprocess rather than
importing it, so what gets checked is the exit codes and the tree on disk:
the interface a caller actually has. It has its own dependencies, pinned in
`test/suite.requirements.txt`.

## Requirements

Python 3.12 or later, for the tools and for the suite alike.
`accdb-extract` needs a Microsoft Access ODBC driver matching the
interpreter's bitness, and reports which drivers it can see when it cannot
find one. `docx-extract` and `pptx-extract` need LibreOffice only for
legacy `.doc` and `.ppt` input.

## Documents

`doc/design/Tree-Format.md` and `doc/design/Command-Line.md` are what a
stranger integrates against. `CONTRIBUTING.md` says what a patch must
satisfy, `SECURITY.md` what the tools guarantee against a hostile document,
and `doc/design/decisions/` why the settled questions were settled that way.

`doc/ai/` is the same ground in reference form, split so that a reader — or
an agent working to a budget — can take one page and stop: `doc/ai/cli/` for
running the tools, `doc/ai/api/` for the Python package and for the tree a
run leaves behind. Start at `doc/ai/index.md`, which is a routing table and
nothing else.

## License

Apache-2.0. See `LICENSE`.
