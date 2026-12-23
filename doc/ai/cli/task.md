# Task to command

Read when: you know what you want and not which options say it.

## Extract one document

    docx-extract report.docx              # writes report/ beside it
    pdf-extract --output /tmp/out a.pdf   # writes /tmp/out/a/

## Extract a folder, keeping the trees together

    mkdir -p out
    pdf-extract --output out corpus/*.pdf

One tree per document. A document that fails does not stop the rest, and the
process returns the worst code any of them produced.

## Find out what a document was not able to give up

    pdf-extract report.pdf
    jq '.gaps' report/manifest.json

Or, for the shape of the loss rather than every row:

    jq '[.gaps[] | {kind, access}] | group_by(.) | map({k: .[0], n: length})' \
       report/manifest.json

`access` is `interpretation` for bytes that reached the tree unread, and
`extraction` for content that never arrived. The first is actionable; the
second is not. See `../api/tree/gap.md`.

## Fail a pipeline when anything was unreadable

    pdf-extract --strict corpus/*.pdf || echo "something was not recovered"

Exit 5 means the run was otherwise clean and the trees do not hold
everything. Note that a single undescribed photograph trips this, because the
tool carried a picture it could not read. If you want to fail only on errors,
drop the flag and check for codes 1 through 4.

`accdb-extract` declares a gap for every saved query, its SQL being
unreachable, so any database holding one exits 5 here.

## Extract a screen recording

    screencast-extract --model-path ~/models \
        --redact-pattern 'token=[A-Za-z0-9]+' demo.mp4

Needs ffmpeg, Tesseract, whisper-cli and the sherpa-onnx diarizer; nothing
is downloaded. Every word in the tree is OCR or machine transcription.
`recording.reconciliations` in the manifest says how far each rebuilt
document agrees with the count its window showed. See
`tool/screencast.md`.

## Get the diagrams out of a PDF

    pdf-extract report.pdf
    jq '.assets[] | select(.role == "figure" or .kind == "vector")' \
       report/manifest.json

Rendering is on by default. Each drawing is `asset/NNN-fig-KK.svg`, readable
as text with its labels, beside `NNN-fig-KK.png`. See `tool/pdf.md`.

## Read a scanned PDF

    pdf-extract --ocr scanned.pdf

Needs Tesseract. The OCR text lands in the pages, marked as OCR, and
`ocr/page-NNN.json` holds each line's confidence. See `tool/pdf.md`.

## Hand the unread pictures to a describer

    jq -r '.descriptions_owed[] as $d | .descriptions[$d] |
           [.asset, .context.path] | @tsv' report/manifest.json

Each line is a picture under `asset/` and the bundle under `context/` to show
beside it, least-read first. A describer writes its result into the record
for that digest; nothing in these tools does. See `../api/tree/asset.md`.

## Drive a batch from a script

    pdf-extract --json --quiet corpus/*.pdf > run.json

Whole report on stdout, diagnostics suppressed, stderr free for real
failures. The envelope key differs by tool, so take the object's key that is
not `config` rather than matching a name. `config` lists the configuration
files the run read. See `report.md`.

## Check a batch before writing anything

    pptx-extract --dry-run --output out decks/*.pptx

Names the destination for each deck and writes nothing, which is how to catch
a slug collision before forty trees land on top of each other.

## Read a tree you did not create

Open the marker first. It names the tool that wrote the tree and the file
holding the whole document:

    cat report/.pdf-extract

Then read that file, and nothing else. The tree holds the text twice, once
whole and once split by unit, so a reader that takes both counts every claim
twice. `../api/tree/read.md` is the full recipe.

## Re-run over an existing tree

Just run it again. A tool replaces a tree it wrote; the tree is derived and
every run reseeds it, so hand edits inside one do not survive. A directory
without this tool's marker is refused until `--force`.

## Read a legacy .doc, .ppt or .xls

Install LibreOffice, then run the tool normally — conversion happens first
and is invisible except in `source.converted` and the run time. If the binary
is not on PATH:

    docx-extract --soffice /usr/bin/soffice old.doc

Exit 3 means the converter was needed and missing, or its conversion failed
or overran `--convert-timeout`.

## Keep person-naming metadata

    docx-extract --no-redact report.docx

Redaction is on by default and drops author and last-modified-by from the
manifest only. It does not scrub the body, and the names stay recoverable
from the source document either way.

## Bound what one document may cost

    xlsx-extract --max-cells 200000 suspicious.xlsx
    pdf-extract --max-pages 100 huge.pdf

Whatever was not read becomes a gap naming the ceiling and the option that
raises it, so a truncated document is distinguishable from a small one. Zero
lifts any ceiling. See `ceiling.md`.
